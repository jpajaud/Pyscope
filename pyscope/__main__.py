
import gc
gc.set_debug(gc.DEBUG_UNCOLLECTABLE) # this is not causing the uncollectable items to be printed for some reason


import ctypes, os, platform, sys, traceback, warnings
from PySide6 import QtCore, QtGui, QtWidgets

import qdarktheme
from pyscope.main_ui import Ui_MainWindow
from pyscope import constants
from pyscope.widgets.ww2571A_GaussUploadWidget import ww2571A_GaussUploadWidget
from pyscope._classes import DataCtrlCommands, Emitter, DataCollector, NullingSweepHandler, ArbitrarySweepHandler, StaticSweepHandler
# from pyscope._classes import Direction
from multiprocessing import Queue, Event, synchronize
# from pyscope.speech import SpeechSynth
from pyscope import _reset_focus
from pyscope import showWarning, showTraceback, playWarningBeep
from pyscope.daq_utils import daq_available, uploadProbeData
from scipy.io import savemat


# this allows window icon to be changed
if platform.system() == 'Windows':
    myappid = 'QuICB.pyscope' # arbitrary string
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)

# pyside6-uic ./pyscope/pyscope.ui -o ./pyscope/main_ui.py  

class Ui_MainWindowMod(Ui_MainWindow):
    def setupUi(self, app: QtWidgets.QApplication, MainWindow: QtWidgets.QMainWindow, stylesheet: str, palette: QtGui.QPalette, toProcessQueue: Queue, emitter: Emitter, stopCollectionEvent: synchronize.Event):
        super(Ui_MainWindowMod,self).setupUi(MainWindow)
        app.setStyleSheet(stylesheet)
        app.setPalette(palette)
        self.app = app
        
        self.toProcessQueue = toProcessQueue
        self.emitter = emitter
        self.emitter.daemon = True
        self.emitter.start()

        self.stopCollectionEvent = stopCollectionEvent

        # DEBUG SYNTH
        # self.synth = SpeechSynth(self.SpeechToolButton)
                
        MainWindow.setFixedSize(MainWindow.size())
        icon = QtGui.QIcon()
        icon.addFile(os.path.join(constants.ICON_PATH,'./main_icon.ico'))
        MainWindow.setWindowIcon(icon)
        app.setWindowIcon(icon)
        self.MainWindow = MainWindow
        # now run modifications to specific cells

        # initialize properties of all user defined classes
        self.StartEditField.initProperties(vmin=0,vmax=1e6,format='{:.2f}',window=MainWindow)
        self.DurationEditField.initProperties(vmin=0,vmax=1e6,format='{:.2f}',window=MainWindow)
        self.RateEditField.initProperties(vmin=0,vmax=1e6,format='{:.2e}',window=MainWindow)
        self.TimeoutEditField.initProperties(vmin=0,vmax=10,format='{:.1f}',window=MainWindow)
        self.MaxTimeEditField.initProperties(vmin=0,vmax=None,format='{:.2f}',window=MainWindow)
        self.NullingStartEditField.initProperties(vmin=0,vmax=1e3,format='{:g}',window=MainWindow)

        self.NullingStartEditField.editingFinished.connect(self.uploadNullingStartFrequency)

        self.NullingIncrementEditField.initProperties(vmin=0,vmax=10,format='{:g}',window=MainWindow)
        self.NullingEndEditField.initProperties(vmin=0,vmax=1e6,format='{:.1f}',window=MainWindow)
        self.NullingWidthEditField.initProperties(vmin=0,vmax=1e6,format='{:.2f}',window=MainWindow)
        self.NullingCenterEditField.initProperties(vmin=0,vmax=1e6,format='{:.3f}',window=MainWindow)
        self.HP8672AFreqEditField.initProperties(vmin=0,vmax=None,format='{:.3f}',window=MainWindow)
        self.uWaveFreqEditField.initProperties(vmin=0,vmax=None,format='{:g}',window=MainWindow)
        self.AveragingTimeEditField.initProperties(vmin=0,vmax=None,format='{:g}',window=MainWindow)
        self.SRSVppEditField.initProperties(vmin=0,vmax=1,format='{:g}',window=MainWindow)
        
        self.SRSVppEditField.editingFinished.connect(self.uploadNullingStartFrequency)

        self.SRSFreqEditField.initProperties(vmin=0,vmax=30e6,format='{:g}',window=MainWindow)
        self.SRSArbStartEditField.initProperties(vmin=None,vmax=None,format='{:g}',window=MainWindow)
        self.SRSArbIncrementEditField.initProperties(vmin=None,vmax=None,format='{:g}',window=MainWindow)
        self.SRSArbEndEditField.initProperties(vmin=None,vmax=None,format='{:g}',window=MainWindow)

        self.mainFitTableWidget.initProperties(label=self.mainFitLabel,format='{:g}',axesWidget=self.MainAxesWidget)
        self.subFitTableWidget.initProperties(label=self.subFitLabel,format='{:g}',axesWidget=self.SubAxesWidget)
        self.cursorTableWidget.initProperties(format='{:.5g}',subAxesWidget=self.SubAxesWidget,mainAxesWidget=self.MainAxesWidget)
        self.autoDAQTableWidget.initProperties(mainApp=self,controlledAxesWidget=self.MainAxesWidget,sourceAxesWidget=self.SubAxesWidget,format='{:g}')

        self.MainAxesWidget.initProperties(mainApp=self,mainWindow=MainWindow,fitTableWidget=self.mainFitTableWidget,placement='lower') # consider adding fitTables here
        self.SubAxesWidget.initProperties(mainApp=self,mainWindow=MainWindow,fitTableWidget=self.subFitTableWidget,autoDAQTableWidget=self.autoDAQTableWidget,placement='upper')

        # connect callbacks for main app interface
        self.actionDefault.triggered.connect(lambda: self.defaultActionCallback(MainWindow))
        self.ContinuousPushButton.clicked.connect(self.ContinuousPushButtonCallback)
        self.actionSave.triggered.connect(self.saveActionCallback)
        # self.actionSave.triggered.connect(lambda : 1/0)
        # self.SpeechToolButton.clicked.connect(self.SpeechToolButtonCallback)
        self.AveragingNumberSpinBox.valueChanged.connect(lambda index: _reset_focus(MainWindow))

        self.InputChannelComboBox.currentTextChanged.connect(self.inputChannelComboBoxChangedCallback)
        self.CounterSourceComboBox.currentTextChanged.connect(self.counterSourceComboBoxChangedCallback)
        self.ExtTrigSourceComboBox.currentTextChanged.connect(self.triggerSourceComboBoxChangedCallback)
        self.EdgeComboBox.currentTextChanged.connect(self.edgeComboBoxChangedCallback)
        self.TerminalConfComboBox.currentTextChanged.connect(self.terminalConfigComboBoxChangedCallback)
        self.SetRangeComboBox.currentTextChanged.connect(self.setRangeComboBoxChangedCallback)
        self.StartEditField.editingFinished.connect(self.startEditFieldEditingFinishedCallback)
        self.DurationEditField.editingFinished.connect(self.durationEditFieldEditingFinishedCallback)
        self.RateEditField.editingFinished.connect(self.rateEditFieldEditingFinishedCallback)
        self.TimeoutEditField.editingFinished.connect(self.timeoutEditFieldEditingFinishedCallback)
        
        self.AveragingWeightingComboBox.currentTextChanged.connect(self.averagingWeightingComboBoxCurrentTextChanged)
        self.AveragingModeComboBox.currentTextChanged.connect(self.averagingModeComboBoxCurrentTextChanged)
        self.AveragingTimeEditField.editingFinished.connect(self.averagingTimeEditFieldEditingFinishedCallback)
        self.AveragingNumberSpinBox.valueChanged.connect(self.averagingNumberSpinBoxValueChanged)
        self.AveragingRestartPushButton.pressed.connect(self.averagingRestartPushButtonPressedCallback)

        self.ViewModeComboBox.currentTextChanged.connect(self.viewModeComboBoxCurrentTextChanged)
        self.ViewWeightingComboBox.currentTextChanged.connect(self.viewWeightingComboBoxTextChanged)


        self.AutoDAQPushButton.clicked.connect(self.AutoDAQPushButtonCallback)

        self.actionDefault.triggered.connect(lambda:self.setProfile(constants.PROFILE_DEFAULT))
        self.actionProbe.triggered.connect(lambda:self.setProfile(constants.PROFILE_PROBE))

        self.actionDebug_On.triggered.connect(lambda:uploadProbeData(showProbe=True))
        self.actionDebug_Off.triggered.connect(lambda:uploadProbeData(showProbe=False))

        uploadAction = ww2571A_GaussUploadWidget(self.menuWW2571A_Gauss,MainWindow=MainWindow)
        self.menuWW2571A_Gauss.addAction(uploadAction)

        pbarStyleSheet = """
        QProgressBar::chunk {
            background-color: rgba(26.000, 117.000, 38.000, 1.000);
            border-radius: 3px;
        }
        QProgressBar::chunk:disabled {
            background-color: rgba(26.000, 117.000, 38.000, 1.000);
        }"""

        self.AverageProgressBar.setStyleSheet(pbarStyleSheet)

        # this signal is called whenever the child process receives the trigger and collects data
        self.emitter.daqDataAvailable.connect(self.DataReceivedCallback)
        self.emitter.daqTimeoutReached.connect(self.stopContinuous)

        self.retranslateUi(MainWindow) # this will set the labels to default values, must call copyFitState after
        MainWindow.setFocus()

        self.mainFitTableWidget.copyFitState("Gaussian")
        self.subFitTableWidget.copyFitState("Gaussian")

    def uploadNullingStartFrequency(self):
        sweepHandler = NullingSweepHandler(self)
        initState = sweepHandler.getInitState()
        transformedState = sweepHandler.transform(initState)
        sweepHandler.uploadState(transformedState)
        if self.SRSVppEditField.value() == 0:
            self.SRSVppEditField.setErrorState()
            helpEvent = QtGui.QHelpEvent(QtCore.QEvent.Type.ToolTip,QtCore.QPoint(0,0),QtCore.QPoint(0,0))
            helpEvent.msg = "Amplitude is automatically zeroed after AutoDAQ"
            self.app.sendEvent(self.SRSVppEditField,helpEvent)

    def getAllConfigOptions(self):
        rate = self.RateEditField.value()
        duration = self.DurationEditField.value()
        if (duration is not None) and (rate is not None):
            duration /= 1000
            nSamples = round(rate*duration)
        else:
            nSamples = 0

        configOptions = {
            'rate'           : rate,
            'start'          : self.StartEditField.value(),
            'nSamples'       : nSamples,
            'portAI'         : self.InputChannelComboBox.currentText(),
            'ctrIn'          : self.CounterSourceComboBox.currentText(),
            'portAqc'        : self.ExtTrigSourceComboBox.currentText(),
            'edge'           : self.EdgeComboBox.currentText(),
            'voltageRange'   : float(self.SetRangeComboBox.currentText()[1:]),
            'terminalConfig' : self.TerminalConfComboBox.currentText(),
            'timeout'        : self.TimeoutEditField.value(),
        }
        return configOptions

    def ContinuousPushButtonCallback(self):
        
        if self.ContinuousPushButton.isChecked():
            self.stopCollectionEvent.clear()
            configOptions = self.getAllConfigOptions()
            if self.checkConfig(configOptions):
                self.toProcessQueue.put((DataCtrlCommands.UPDATE_CONFIG,configOptions))
                self.toProcessQueue.put((DataCtrlCommands.BEGIN,None))
            else:
                return
        else:
            self.stopCollectionEvent.set()
            self.toProcessQueue.put((DataCtrlCommands.STOP,None))
            if self.AutoDAQPushButton.isChecked():
                playWarningBeep()
                self.AutoDAQPushButton.setChecked(False)
                self.AutoDAQPushButtonCallback()

    def blockCaptureSettingSignals(self,state):
        self.InputChannelComboBox.blockSignals(state)
        self.CounterSourceComboBox.blockSignals(state)
        self.ExtTrigSourceComboBox.blockSignals(state)
        self.EdgeComboBox.blockSignals(state)
        self.TerminalConfComboBox.blockSignals(state)
        self.SetRangeComboBox.blockSignals(state)
        

    def setProfile(self,profile):
        
        self.blockCaptureSettingSignals(True)
        self.InputChannelComboBox.setCurrentText(profile['InputChannel'])
        self.CounterSourceComboBox.setCurrentText(profile['CounterSource'])
        self.ExtTrigSourceComboBox.setCurrentText(profile['TriggerSource'])
        self.EdgeComboBox.setCurrentText(profile['TriggerEdge'])
        self.TerminalConfComboBox.setCurrentText(profile['TerminalConfig'])
        self.SetRangeComboBox.setCurrentIndex(profile['SetRangeIndex'])
        self.blockCaptureSettingSignals(False)
        # these calls don't emit editingFinished signals
        self.StartEditField.setValue(profile['StartTime'])
        self.DurationEditField.setValue(profile['Duration'])
        self.RateEditField.setValue(profile['Rate'])
        self.TimeoutEditField.setValue(profile['Timeout'])
        self.MaxTimeEditField.setValue(profile['MaxTime'])

        configOptions = self.getAllConfigOptions()
        self.updateConfigOptions(configOptions)
        

    def checkConfig(self,options):
        # for each option, check if valid string, and then set focus on problem widget
        # event to trigger tool tip to inform what needs to be changed
        # TODO reimplement the error state as a new class that inherits from QLabel but is child of main app
        helpEvent = QtGui.QHelpEvent(QtCore.QEvent.Type.ToolTip,QtCore.QPoint(0,0),QtCore.QPoint(0,0))
        
        # TODO this may want to check that the port names are all valid
        maxTime = self.MaxTimeEditField.value()
        if (maxTime is None) or (maxTime == 0):
            self.MaxTimeEditField.setErrorState()
            self.MaxTimeEditField.setFocus()
            self.ContinuousPushButton.setChecked(False)
            helpEvent.msg = "Max Time must be greater than 0"
            self.app.sendEvent(self.MaxTimeEditField,helpEvent)
            return False
        
        start = options['start']
        if (start is None) or (start > maxTime):
            self.StartEditField.setErrorState()
            self.StartEditField.setFocus()
            self.ContinuousPushButton.setChecked(False)
            helpEvent.msg = f"Start time must be less than {maxTime:.2f} ms"
            self.app.sendEvent(self.StartEditField,helpEvent)
            return False
        
        # duration = options['duration']
        duration = self.DurationEditField.value()
        if (duration is None) or (start + duration > maxTime):
            self.DurationEditField.setErrorState()
            self.DurationEditField.setFocus()
            self.ContinuousPushButton.setChecked(False)
            helpEvent.msg = f"Duration must be less than {maxTime-start:.2f} ms"
            self.app.sendEvent(self.DurationEditField,helpEvent)
            return False
        
        rate = options['rate']
        if (rate is None) or (rate > 1e6):
            self.RateEditField.setErrorState()
            self.RateEditField.setFocus()
            self.ContinuousPushButton.setChecked(False)
            helpEvent.msg = "Sample rate must be less than 1 MS/s"
            self.app.sendEvent(self.RateEditField,helpEvent)
            return False
        
        timeout = options['timeout']
        if timeout is None:
            self.TimeoutEditField.setErrorState()
            self.TimeoutEditField.setFocus()
            self.ContinuousPushButton.setChecked(False)
            helpEvent.msg = "Timeout must be greater than 0"
            self.app.sendEvent(self.MaxTimeEditField,helpEvent)
            return False

        return True


    def AutoDAQPushButtonCallback(self):
        
        
        if self.AutoDAQPushButton.isChecked():

            # set SRS amplitude to whatever it needs to be
            sweepIndex = self.AutoDAQSweepTabWidget.currentIndex()
            sweepType = self.AutoDAQSweepTabWidget.tabText(sweepIndex)
            
            if sweepType == "Nulling":
                sweepHandler = NullingSweepHandler(self)
            elif sweepType == "Arbitrary":
                sweepHandler = ArbitrarySweepHandler(self)
            elif sweepType == "Statistics":
                sweepHandler = StaticSweepHandler(self)
            else:
                return

            self.SubAxesWidget.axesHandler.startAutoDAQ(sweepHandler) # perhaps pass sweep command here
            self.MainAxesWidget.axesHandler.releaseControl(sweepHandler.xlabel) # this tells axesHandler to ignore calls to updateData

        else:
            # when this is turned off, the SRS amplitude will be set to zero
            self.SubAxesWidget.axesHandler.stopAutoDAQ()
            self.MainAxesWidget.axesHandler.aqcuireControl()
            
    
    def stopAutoDAQ(self):
        self.AutoDAQPushButton.setChecked(False)
        self.AutoDAQPushButtonCallback()
    
    def averagingRestartPushButtonPressedCallback(self):
        averagingMode = self.AveragingModeComboBox.currentText()
        averagingWeighting = self.AveragingWeightingComboBox.currentText()
        if averagingMode == "None":
            playWarningBeep() # sound an error chime
        self.MainAxesWidget.axesHandler.restartAveraging(averagingMode,averagingWeighting)

    def averagingModeComboBoxCurrentTextChanged(self,value):
        if value == "None":
            self.MainAxesWidget.axesHandler.stopAveraging()
        
        elif value == "Vector":
            self.averagingRestartPushButtonPressedCallback()


    def averagingWeightingComboBoxCurrentTextChanged(self,value):
        if value == "Linear":
            self.AveragingNumberLabel.setText("Number")
            self.AveragingInputStackedWidget.setCurrentIndex(0)
        
        elif value == "Exponential":
            self.AveragingNumberLabel.setText("Avg. Const.")
            self.AveragingInputStackedWidget.setCurrentIndex(1)

        self.averagingRestartPushButtonPressedCallback()

    def averagingNumberSpinBoxValueChanged(self,_):
        self.averagingRestartPushButtonPressedCallback()

    def averagingTimeEditFieldEditingFinishedCallback(self):
        self.averagingRestartPushButtonPressedCallback()

    def viewModeComboBoxCurrentTextChanged(self,value):
        weighting = self.ViewWeightingComboBox.currentText()
        if value == "Time":
            self.MainAxesWidget.axesHandler.setTime()
        elif value == "Frequency":
            self.MainAxesWidget.axesHandler.setFrequency(weighting)

    def viewWeightingComboBoxTextChanged(self,_):
        viewMode = self.ViewModeComboBox.currentText()
        self.viewModeComboBoxCurrentTextChanged(viewMode)

    def updateConfigOptions(self,configOptions):
        # this will handle signaling the child process to temporarily stop collection
        # if self.checkConfig(configOptions):
        self.toProcessQueue.put((DataCtrlCommands.UPDATE_CONFIG,configOptions))
        self.stopCollectionEvent.set() # this should trigger the child process to stop loop early and update kwargs # should have a .2 second delay
        # else: # I don't think this will ever happen, checks are in relevant update functions for QNumericLineEdits
        #     return # don't update to invalid state # this should signal a warning

    def inputChannelComboBoxChangedCallback(self,data):
        configOptions = {'portAI':self.InputChannelComboBox.currentText()}
        self.updateConfigOptions(configOptions)

    def counterSourceComboBoxChangedCallback(self,data):
        configOptions = {'ctrIn':self.CounterSourceComboBox.currentText()}
        self.updateConfigOptions(configOptions)

    def triggerSourceComboBoxChangedCallback(self,data):
        configOptions = {'portAqc':self.ExtTrigSourceComboBox.currentText()}
        self.updateConfigOptions(configOptions)

    def edgeComboBoxChangedCallback(self,data):
        configOptions = {'edge':self.EdgeComboBox.currentText()}
        self.updateConfigOptions(configOptions)

    def terminalConfigComboBoxChangedCallback(self,data):
        configOptions = {'terminalConfig':self.TerminalConfComboBox.currentText()}
        self.updateConfigOptions(configOptions)

    def setRangeComboBoxChangedCallback(self,data):
        value = self.SetRangeComboBox.currentText()[1:]
        try:
            float(value)
            configOptions = {'voltageRange':value}
            self.updateConfigOptions(configOptions)
        except:
            warnings.warn('Set range value is impossible')

    def startEditFieldEditingFinishedCallback(self):
        value = self.StartEditField.value()
        if value is not None:
            configOptions = {'start':value}
            self.updateConfigOptions(configOptions)

    def durationEditFieldEditingFinishedCallback(self):
        duration = self.DurationEditField.value()
        rate     = self.RateEditField.value()
        if (duration is not None) and (rate is not None):
            nSamples = round(rate*(duration/1000))
            configOptions = {'nSamples':nSamples}
            self.updateConfigOptions(configOptions)

    def rateEditFieldEditingFinishedCallback(self):
        duration = self.DurationEditField.value()
        rate     = self.RateEditField.value()
        if (duration is not None) and (rate is not None):
            nSamples = round(rate*(duration/1000))
            configOptions = {'rate':rate,'nSamples':nSamples}
            self.updateConfigOptions(configOptions)

    def timeoutEditFieldEditingFinishedCallback(self):
        value = self.TimeoutEditField.value()
        if value is not None:
            configOptions = {'timeout':value}
            self.updateConfigOptions(configOptions)


    def DataReceivedCallback(self,ts,data):
        # BUG when timeout is experienced
        # if normal continuous mode, send data to both,
        # if autoDAQ send data to only subaxeswidget
        # subaxeswidget will then process data and decide whether to send a new row to mainaxeswidget
        # get data from child process and update the plot
        self.SubAxesWidget.axesHandler.updateData(ts,data)
        self.MainAxesWidget.axesHandler.updateData(ts,data)

    def stopContinuous(self):
        self.ContinuousPushButton.setChecked(False)
        self.ContinuousPushButtonCallback()
        
    def defaultActionCallback(self,MainWindow):
        lambda: self.retranslateUi(MainWindow)
        

    def saveActionCallback(self):

        fname,_ = QtWidgets.QFileDialog.getSaveFileName( caption="Save Data", dir=".", filter="MAT Files (*.mat)")
        if not fname:
            return # indicates cancel was pressed
        
        _,ext = os.path.splitext(fname)
        if ext != '.mat':
            fname += '.mat'
           
        root,_ = os.path.split(fname)
        if not os.path.exists(root):
            os.makedirs(root) # allow for subfolder creation
            # showWarning("File path is invalid")

        captureSettings = {
            'InputChannel'          : self.InputChannelComboBox.currentText(),
            'CounterSource'         : self.CounterSourceComboBox.currentText(),
            'TriggerSource'         : self.ExtTrigSourceComboBox.currentText(),
            'TriggerEdge'           : self.EdgeComboBox.currentText(),
            'TerminalConfiguration' : self.TerminalConfComboBox.currentText(),
            'VoltageRange'          : float(self.SetRangeComboBox.currentText()[1:]),
            'StartTime'             : self.StartEditField.value(),
            'Duration'              : self.DurationEditField.value(),
            'SampleRate'            : self.RateEditField.value(),
            'TimeUnit'              : 'ms'
        }
        
        # TODO add this to save file
        autoDAQParameters = {
            'uWaveBaseFrequency'    : self.uWaveFreqEditField.value(),
            'HPFrequency'           : self.HP8672AFreqEditField.value(),
            'SRSAddress'            : self.VisaResourceEditField.text(),
            'SRSVpp'                : self.SRSVppEditField.value(), # TODO need to make this do something            
        }

        timeAxesData = self.SubAxesWidget.axesHandler.getSaveData()
        secondaryAxesData = self.MainAxesWidget.axesHandler.getSaveData(fourier=True) # fourier indicates it is looking for Fourier data        
        autoDAQData   = self.autoDAQTableWidget.getSaveData()
        
        data = {
            'captureSettings'   : captureSettings,
            'timeAxesData'      : timeAxesData, # each of these will have a copy of fit
            'secondaryAxesData' : secondaryAxesData,
            'autoDAQData'       : autoDAQData, # this should have 'freq','Gaussian','Trapz',... for all elements in the table
        }

        savemat(fname,data)

        # DEBUG SYNTH
        # self.synth.SpeakAsync('Saving output')

    def SpeechToolButtonCallback(self):
        # DEBUG SYNTH
        # self.synth.toggle_output()
        # print(self.)
        pass




from functools import partial

def terminateProcess(childProcess,toChildQueue):
    toChildQueue.put((DataCtrlCommands.QUIT,None)) # terminate the emitter
    childProcess.join()


# this gracefully closes child processes upon encountering unexpected errors
def error_handler(childProcess, toChildQueue, app, etype, value, tb):
    terminateProcess(childProcess,toChildQueue)
    showTraceback(etype,value,tb,app)
    # app.closeAllWindows()
    # old_excepthook(etype,value,tb)
    # sys.exit()
    

if __name__ == "__main__":
    import sys

    app = QtWidgets.QApplication(sys.argv)
    palette = qdarktheme.load_palette('dark')
    styleSheet = qdarktheme.load_stylesheet('dark')
    
    MainWindow = QtWidgets.QMainWindow()
    ui = Ui_MainWindowMod()


    fromChildQueue = Queue()
    toChildQueue = Queue()
    stopCollectionEvent = Event()

    # prepare classes for multiprocessing and communication
    emitter = Emitter(fromChildQueue)
    childProcess = DataCollector(fromChildQueue, toChildQueue, stopCollectionEvent)
    childProcess.start()
    sys.excepthook = partial(error_handler,childProcess,toChildQueue,app)
    app.aboutToQuit.connect(lambda : terminateProcess(childProcess,toChildQueue))
    ui.setupUi(app,MainWindow,styleSheet,palette,toChildQueue,emitter,stopCollectionEvent)
    MainWindow.show()
    if not daq_available:
        showWarning('No NI DAQ devices found')

    sys.exit(app.exec())
    