import sys
from enum import Enum
import numpy as np
from PySide6 import QtCore
from multiprocessing import Process, Queue, synchronize
from pyscope import daq_utils

class DataCtrlCommands(Enum):
    QUIT = 1
    UPDATE_CONFIG = 2
    BEGIN = 3
    STOP = 4
    NULL = 5

class Emitter(QtCore.QThread):
    """ Emitter waits for data from the capitalization process and emits a signal for the UI to update its text. """
    daqDataAvailable = QtCore.Signal(np.ndarray,np.ndarray)  # Signal indicating new daq data is available.
    daqTimeoutReached = QtCore.Signal()

    def __init__(self, fromProcess: Queue):
        super().__init__()
        self.dataFromProcess = fromProcess
        self._running = True

    def run(self):
        while self._running:
            if not self.dataFromProcess.empty():
                ts,data = self.dataFromProcess.get()
                if (ts is None):
                    break
                else:
                    if (data is None):
                        # send stop continuous signal
                        self.daqTimeoutReached.emit()
                    else:
                        self.daqDataAvailable.emit(ts,data)

class DataCollector(Process):
    """ Process to capitalize a received string and return this over the pipe. """

        # def __init__(self,rate,startTime,endTime,portAI,ctrIn,portAqc):
    def __init__(self, toEmitter: Queue, fromParent: Queue, stopCollectionEvent: synchronize.Event,
                 daemon: bool = False, rate: float = 0, startTime: float = 0, nSamples: int = 0,
                 portAI: str = '', ctrIn: str = '', portAqc: str = '', edge: str = '',
                 voltageRange: float = 0, terminalConfig: str = '',timeout: float = 0,):
        super().__init__()
        # ideally we don't want this to be a daemon so that the child process can gracefully close all tasks on the ni daq card upon quitting
        self.daemon = daemon
        self.toEmitter = toEmitter
        self.dataFromParent = fromParent
        self.active = False
        self.running = True
        self.okayToStart = False


        self.DAQ_kwargs = {
            'rate'                : rate,
            'start'               : startTime,
            'nSamples'            : nSamples,
            'portAI'              : portAI,
            'ctrIn'               : ctrIn,
            'portAqc'             : portAqc,
            'edge'                : edge,
            'voltageRange'        : voltageRange,
            'terminalConfig'      : terminalConfig,
            'timeout'             : timeout,
            'stopCollectionEvent' : stopCollectionEvent,
        }

    def handleCommands(self,cmd,args):
        match cmd:
            case DataCtrlCommands.QUIT:
                # print('Quitting')
                self.running = False # stop child process
                self.toEmitter.put((None,None)) # stop emitter thread
            case DataCtrlCommands.UPDATE_CONFIG:
                self.DAQ_kwargs.update(args) # must receive one update command firt
                # print('updating with: ',args)
                if not self.okayToStart:
                    self.okayToStart = True
            case DataCtrlCommands.BEGIN:
                if self.okayToStart: # only begin if initial update of parameters has been received
                    self.active = True
            case DataCtrlCommands.STOP:
                self.active = False
            case DataCtrlCommands.NULL:
                pass

    def loopActive(self):
        """ Check if there are commands from parent, and then collect data from DAQ """
        while not self.dataFromParent.empty():
            cmd, args = self.dataFromParent.get()
            self.handleCommands(cmd,args)
            if (not self.active) or (not self.running):
                return # don't proceed if quitting # this causes zombie process
   
        data,interrupted,timedOut = daq_utils.record(**self.DAQ_kwargs) # this will timeout in principle
        ts = self.timeArray()
        if timedOut:
            self.handleCommands(DataCtrlCommands.STOP,None) # stop collection and don't restart
            # data is None if timeout
            self.toEmitter.put((ts,None))
            return
        if interrupted: # this is useful to update data without unpressing Continuous
            # something triggered a restart # don't update and try again
            return
        self.toEmitter.put((ts,data))

    def timeArray(self):
        start = self.DAQ_kwargs['start']
        dt = 1000/self.DAQ_kwargs['rate']
        nSamples = self.DAQ_kwargs['nSamples']
        return np.arange(nSamples)*dt + start

    def loopInactive(self):
        """ Check for commands from parent with blocking queue.get() and do not collect data from DAQ """
        cmd, args = self.dataFromParent.get()
        self.handleCommands(cmd,args)

    def run(self):
        """ Main while loop for child process """
        while self.running:
            if self.active:
                self.loopActive()
            else:
                self.loopInactive()
