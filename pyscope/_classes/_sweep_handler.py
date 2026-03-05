import time
from threading import Thread
from numpy import inf
from pyscope import daq_utils

            # create an object with .command(step), step= .init(), step = .next(), and stop_condition .end() function
class SweepHandler:
    def __init__(self,mainApp):
        self.mainApp = mainApp
        self.xlabel = None
        self._address = ''
        self.command = ''

    @property
    def address(self):
        raise NotImplementedError()
    
    @address.setter
    def address(value):
        raise ValueError("Address should not be set")

    def getInitState(self):
        raise NotImplementedError()
    
    def transform(self,state):
        raise NotImplementedError()
    
    def uploadState(self,state):
        if self.command is not None:
            command = self.command.format(state)
            address = self.address
            thread = Thread(target=daq_utils.uploadSRSCommand,args=(address,command))
            thread.start() # the thread will end shortly, this makes the interface more stable
    
    def step(self):
        raise NotImplementedError()
    
    def end(self):
        raise NotImplementedError()
    
    def stop(self):
        # this will set the SRS amplitude to 0 or anything else that shouldn't be left on when everything is over
        pass # do nothing by default
    
    

class NullingSweepHandler(SweepHandler):
    def __init__(self,mainApp):
        super(NullingSweepHandler,self).__init__(mainApp)
        self.xlabel = "Frequency (kHz)"
        self.command = "FREQ {:E}"
        # initialize the amplitude
        address = self.address
        amplitude = self.mainApp.SRSVppEditField.value()
        thread = Thread(target=daq_utils.uploadSRSParameters,args=(address,amplitude,None))
        thread.start() # the thread will end shortly, this makes the interface more stable

    @SweepHandler.address.getter
    def address(self):
        return self.mainApp.VisaResourceEditField.text()
    
    def getInitState(self):
        return self.mainApp.NullingStartEditField.value()
    
    def transform(self,state):
        hpFreq = self.mainApp.HP8672AFreqEditField.value()
        targetFreq = self.mainApp.uWaveFreqEditField.value()
        return (hpFreq - (targetFreq+state/1000))*1e6

    def step(self):
        return self.mainApp.NullingIncrementEditField.value()
        
    def end(self):    
        return self.mainApp.NullingEndEditField.value()        
    
    def stop(self):
        address = self.address
        amplitude = 0
        thread = Thread(target=daq_utils.uploadSRSParameters,args=(address,amplitude,None))
        thread.start() # the thread will end shortly, this makes the interface more stable

class ArbitrarySweepHandler(SweepHandler):
    def __init__(self,mainApp):
        super(ArbitrarySweepHandler,self).__init__(mainApp)
        self.xlabel = "Sweep Parameter"
        self.command = self.mainApp.SRSCommandEditField.text()
        # initialize the frequency
        address = self.address
        frequency = self.mainApp.SRSFreqEditField.value()
        if frequency is not None: # if frequency is None, don't initialize frequency
            frequency *= 1e6 # convert frequency from MHz to Hz
        thread = Thread(target=daq_utils.uploadSRSParameters,args=(address,None,frequency))
        thread.start() # the thread will end shortly, this makes the interface more stable


    @SweepHandler.address.getter
    def address(self):
        return self.mainApp.SRSArbVisaResourceEditField.text()
    
    def getInitState(self):
        return self.mainApp.SRSArbStartEditField.value()
    
    def transform(self,state):
        return state

    def step(self):
        return self.mainApp.SRSArbIncrementEditField.value()
        
    def end(self):    
        return self.mainApp.SRSArbEndEditField.value()        


class StaticSweepHandler(SweepHandler):
    def __init__(self,mainApp):
        super(StaticSweepHandler,self).__init__(mainApp)
        self.xlabel = "Time (s)"
        self.command = None
        self.old_time = -1
    
    @SweepHandler.address.getter
    def address(self):
        return self.mainApp.SRSArbVisaResourceEditField.text()
    
    def getInitState(self):
        self.old_time = time.time()
        return 0
    
    def transform(self,state):
        return state

    def step(self):
        new_time = time.time()
        delta = new_time - self.old_time
        self.old_time = new_time
        return delta
        
    def end(self):    
        return inf
