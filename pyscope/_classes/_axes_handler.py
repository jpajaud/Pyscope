# make an axes handler that take the axes widget as an argument
# axes handler will handle cursors and data and everything else that needs to be shown
# main app will just call update_data when necessary
# additionally, cursor widget and table will push to and pull from axes handler
import sys
from copy import deepcopy
from enum import Enum
import numpy as np
from scipy.signal import get_window
from pyscope.fitObjects import gaussFitObject, polarimetryFitObject
from pyscope import playWarningBeep

class AxesStates(Enum):
    ON = 1
    OFF = 2

class Direction(Enum):
    HORIZONTAL = 0
    VERTICAL = 1

class LineManager:

    def __init__(self,canvas):
        self.canvas = canvas
        self.lines = dict()

    def createLine(self,label:str,hidden=False,draw=False,**line_kwargs):
        self.lines[label] = self.canvas.axes.plot([],[],label=label,**line_kwargs)[0]
        if hidden:
            self.lines[label].set_visible(False)
        if draw:
            self.canvas.draw()

    def updateLineData(self,label,xdata,ydata,draw=True):
        self.lines[label].set_data(xdata,ydata)
        if draw:
            self.canvas.draw()

    def getLineData(self,label):
        return self.lines[label].get_data()
    
    def getLineSaveDict(self,label):
        xdata,ydata = self.lines[label].get_data()
        return {label:{'xdata':xdata,'ydata':ydata}}

    def removeLine(self,label,draw=True):
        self.lines[label].remove()
        del self.lines[label]
        if draw:
            self.canvas.draw()

    def __contains__(self,label):
        return label in self.lines.keys()

class CursorsManager:
    
    def __init__(self,parent,canvas,direction):
        if direction == Direction.HORIZONTAL:
            self.cursorLine = canvas.axes.axhline
        elif direction == Direction.VERTICAL:
            self.cursorLine = canvas.axes.axvline

        self.parent = parent
        self.canvas = canvas
        self.cursorArray = dict()
        self.lines = dict()
        self.direction = direction
    
    def __len__(self):
        return len(self.cursorArray)

    def getRange(self):
        return (0,len(self.cursorArray))
        
    def updateLine(self,index:int,value:float,draw:bool,**line_kwargs):
        assert isinstance(index,int), 'Index must be integer'
        assert isinstance(value,float) or isinstance(value,int), 'cursor must be numeric value'
        
        # TODO allow index to be out of the range of cursorArray

        line = self.lines.get(index,None)
        if line is None:
            self.cursorArray[index] = value
            self.lines[index] = self.cursorLine(value,**line_kwargs)
            self.parent.reevaluateFit()
        else:
            self.cursorArray[index] = value
            if self.direction == Direction.HORIZONTAL:
                self.lines[index].set_ydata([value,value])
            elif self.direction == Direction.VERTICAL:
                self.lines[index].set_xdata([value,value])
        
        # if (self.direction == Direction.VERTICAL) and (len(self)==2):

        if draw:
            self.canvas.draw()

    def getCursorValue(self,index):
        if self.cursorArray.get(index,None) is None:
            return None
        return self.cursorArray[index]
    
    def indices(self):
        return list(self.cursorArray.keys())

    def removeCursor(self,index,draw=True):
        # handle deletion of 0 index when list is empty
        
        if self.lines.get(index,None) is None:
            return
        del self.cursorArray[index]
        self.lines[index].remove()
        del self.lines[index]

        # if (self.direction == Direction.VERTICAL) and (len(self)==2):
        self.parent.reevaluateFit()

        if draw:
            self.canvas.draw()

class AxesHandler:

    def __init__(self,axesWidget):
        self.axesWidget = axesWidget

        self.lineManager = LineManager(self.axesWidget.canvas)
        self.lineManager.createLine('Data',lw=2)
        self.lineManager.createLine('Fit',lw=2,hidden=True)
        # DEBUG
        self.lineManager.createLine('Guess',lw=True,hidden=True)

        self.cursorsManagers = {Direction.HORIZONTAL:CursorsManager(self,self.axesWidget.canvas,Direction.HORIZONTAL),
                                Direction.VERTICAL:CursorsManager(self,self.axesWidget.canvas,Direction.VERTICAL)}

        self.hasControl = True

        self.autoscaleX_old = True
        self.autoscaleX  = True
        self.autoscaleY  = True
        
        self.cursors       = False
        
        self.averaging     = False

        self.fourier       = False
        self.fourierWeighting = ''
        self.averagingNumber = 0
        self.averagingIndex  = 0
        self.averagingWeighting = ''
        
        self.showFit       = False
        self.showGuess     = False
        self.autoGuess     = True
        self.fitFunc       = None
        self.fitGuess      = None
        self.fitLabel      = 'Data'

        self.autoDAQ = False

        self.fitObjects = {'Gaussian':gaussFitObject,'Polarimetry':polarimetryFitObject,'Custom':None}
        # create a line object for data
        # create a line object for fit
        # create a cursors object to handle vertical cursors
        # create a cursors object to handle horizontal cursors
        # create an intersection object to plot overlap between cursors and data

    def readCursorValues(self):

        horizontalCursors = list(self.cursorsManagers[Direction.HORIZONTAL].cursorArray.values())
        horizontalCursors.sort()
        verticalCursors = list(self.cursorsManagers[Direction.VERTICAL].cursorArray.values())
        verticalCursors.sort()
        return horizontalCursors, verticalCursors
    
    def readVCursorValue(self):

        verticalCursors = list(self.cursorsManagers[Direction.VERTICAL].cursorArray.values())
        if len(verticalCursors) == 0: # in case someone forgets to place a cursor
            return np.nan
        verticalCursors.sort()
        return verticalCursors[0]

    def getLinearAveragedData(self,ydata):
        _, ydataOld = self.lineManager.getLineData("Data")
        count = self.averagingIndex + 1
        grandparent = self.axesWidget.mainApp
        if count == self.averagingNumber+1:
            return ydataOld
        elif count == 1:
            self.averagingIndex += 1
            grandparent.AverageProgressBar.setValue(self.averagingIndex)
            return ydata # needed in case ydataOld is empty
        else:
            self.averagingIndex += 1
            grandparent.AverageProgressBar.setValue(self.averagingIndex)
            return ydata/count + ydataOld*(count-1)/count
            
    def getExponentialAveragedData(self,ydata):
        _, ydataOld = self.lineManager.getLineData("Data")
        return ydata*self.averagingConstant + ydataOld*(1-self.averagingConstant)
    
    def getPowerSpectrum(self,xdata,ydata):

        if self.fourierWeighting == "none":
            weights = np.ones_like(xdata)
        else:
            weights = get_window(self.fourierWeighting,len(xdata))

        freq = np.fft.rfftfreq(len(xdata),d=xdata[1]-xdata[0])
        power = np.abs(np.fft.rfft(ydata*weights))**2

        power = 10*np.log10(power)

        return freq,power
    
    def createCursorsKey(self,xdata):
        cursor = self.cursorsManagers[Direction.VERTICAL]
        if len(cursor) == 2:
            limit1,limit2 = cursor.cursorArray.values()
            if limit1 > limit2:
                limit1, limit2 = limit2, limit1
            return np.where(np.logical_and((limit1<xdata),(xdata<limit2)))
        else:
            return slice(None) # return all data
        
    def reevaluateFit(self):
        xdata,ydata = self.lineManager.lines[self.fitLabel].get_data()
        if len(xdata) == 0:
            return
        self.applyFit(xdata,ydata,draw=True)

    def applyFit(self,xdata,ydata,draw=False):
        cursorsKey = self.createCursorsKey(xdata)
        if len(xdata[cursorsKey])<2:
            # don't do anything if not enough data in range for a max and min val
            return

        xfit = np.linspace(xdata[cursorsKey][0],xdata[cursorsKey][-1],1000)
        
        guess = self.fitFunc.createGuess(guess=self.fitGuess,xdata=xdata[cursorsKey],ydata=ydata[cursorsKey],autoGuess=self.autoGuess) # input can be None, return np.NaN if invalid
        guessUpdate = guess if ((self.fitGuess is None) or (self.autoGuess)) else None
        if self.showFit:
            try:
                fitPar = self.fitFunc.fit(xdata[cursorsKey],ydata[cursorsKey],guess)
                xfit,yfit = self.fitFunc.eval(fitPar,xfit)
                self.axesWidget.fitTableWidget.updateFitState(guessUpdate,fitPar)
                self.lineManager.updateLineData('Fit',xfit,yfit,draw=False)
                # self.lineManager.updateLineData('Guess',xfit,yguess)
            except:
                # ignore if no fit can be found
                pass

        elif (self.showGuess == "Guess") and (guess is not None):
            xfit,yfit = self.fitFunc.eval(guess,xfit) # return np.NaN if fitGuess is None
            self.lineManager.updateLineData('Guess',xfit,yfit,draw=False)
        
        if draw:
            self.axesWidget.canvas.draw()
        
    def getSaveData(self,fourier=False):
        
        saveData = dict()
        for key in self.lineManager.lines.keys():
            data = self.lineManager.getLineSaveDict(key)
            if key == 'Data':
                if fourier:
                    if not self.fourier:
                        continue # don't add duplicate data to file
                    else:
                        data['Fourier'] = data['Data'] # rename key to Fourier
                        del data['Data']

            saveData.update(data)
        return saveData

    def updateData(self,xdata,ydata):

        if self.hasControl:
            if self.fourier:
                xdata,ydata = self.getPowerSpectrum(xdata,ydata)

            # do averaging here
            if self.averaging:
                match self.averagingWeighting:
                    case "Linear":
                        ydata = self.getLinearAveragedData(ydata)
                    case "Exponential":
                        ydata  = self.getExponentialAveragedData(ydata)
                        

            self.lineManager.updateLineData('Data',xdata,ydata,draw=False)
            
            if self.showFit or self.showGuess:
                self.applyFit(xdata,ydata)
            
            if self.autoDAQ:
                self.axesWidget.autoDAQTableWidget.update(xdata,ydata)
            
            self.applyAutoscale(xdata,ydata)
            self.axesWidget.canvas.draw()


    def updateDataAlt(self,xdata,ydata,labels,updateFit=True):
        # this is called by AutoDAQTableWidget instead of main app
        # xdata is a list of frequencies, ydata is a list of lists, one for each column of AutoDAQ
        # this must determine if new line needs to be created or destroyed
        
        # data can be np.NaN

        for ys,label in zip(ydata,labels):
            key = np.where(np.logical_not(np.isnan(ys)))

            if label == self.fitLabel:
                self.applyFit(xdata[key],ys[key])
            self.lineManager.updateLineData(label,xdata[key],ys[key],draw=False)
        
        if updateFit:
            width = self.axesWidget.fitTableWidget.readProperty('σ (ms)')
            if width is not None:
                width *= 1000 # convert from kHz to Hz
                self.axesWidget.mainApp.NullingWidthEditField.setValue(width) 
            center = self.axesWidget.fitTableWidget.readProperty('μ (ms)') # this might return None
            if center is not None:
                self.axesWidget.mainApp.NullingCenterEditField.setValue(center) # perhaps this should be done from the axesHandler when releasedcontrol in updateDataAlt

        if len(ydata)>0:
            ytot = np.concatenate(ydata)
            key = np.where(np.logical_not(np.isnan(ytot)))
            self.applyAutoscale(xdata,ytot[key]) # concatenate all ydata for global autoscale
        self.axesWidget.canvas.draw()

    def applyAutoscale(self,xdata=None,ydata=None,force=False):
        xlim = None
        ylim = None
        if (self.autoscaleX or force) and (xdata is not None):
            xlim = [min(xdata),max(xdata)]
        if (self.autoscaleY or force) and (ydata is not None):
            ymin = min(ydata)
            ymax = max(ydata)
            yran = ymax - ymin
            if np.isclose(yran,0):
                yran = 1 # this creates an issue with matplotlib ticker
            ylim = [ymin-.1*yran,ymax+.1*yran]
        self.axesWidget.updateLimits(xlim=xlim,ylim=ylim,draw=False)
        


    def getDataPeakXY(self):
        xdata,ydata = self.lineManager.lines['Data'].get_data()
        L = len(xdata)
        if L == 0:
            return None, None
        imax = ydata.argmax()
        # idelta = max(round(.05*L),5)
        idelta = 10
        key = slice( max(imax-idelta,0),min(imax+idelta,L-1), None  )
        try:
            p = np.polyfit(xdata[key],ydata[key],1)
        except:
            return None,None
        ysmooth = np.polyval(p,xdata[key])
        imax = ysmooth.argmax()
        return xdata[key][imax],ysmooth[imax]

    def getCursorRange(self,direction):
        return self.cursorsManagers[direction].getRange()
        # if direction == Direction.HORIZONTAL:
        #     return self.horizontalCursors.getRange()
        # elif direction == Direction.VERTICAL:
        #     return self.verticalCursors.getRange()
    
    def getCursorValue(self,direction,index:int):
        return self.cursorsManagers[direction].getCursorValue(index)

    def updateCursorValue(self,direction,index,value,draw=True,**line_kwargs):
        self.cursorsManagers[direction].updateLine(index,value,draw,**line_kwargs)
        # TODO if this sets the cursor length to 2, reset the guess

    def removeCursor(self,direction,index,draw=True):
        self.cursorsManagers[direction].removeCursor(index,draw)

    def clearCursors(self,direction,draw=True):
        for index in self.cursorsManagers[direction].indices():
            self.cursorsManagers[direction].removeCursor(index,draw=False)
        if draw:
            self.axesWidget.canvas.draw()
        
    def restartAveraging(self,averagingMode,averagingWeighting):
        # self.averagingMode = averagingMode
        self.averagingWeighting = averagingWeighting
        grandparent = self.axesWidget.mainApp
        averagingConstant = grandparent.AveragingTimeEditField.value()

        if (averagingConstant is None) and (averagingWeighting == "Exponential"):
            return
        
        self.averagingConstant = 1 - .01**(1/averagingConstant)

        self.averaging = (averagingMode != 'None')
        self.averagingIndex = 0
        self.averagingNumber = grandparent.AveragingNumberSpinBox.value()


        # minimum is always 0
        grandparent.AverageProgressBar.setMaximum(max(self.averagingNumber,1))
        grandparent.AverageProgressBar.setValue(0)

    def stopAveraging(self):
        self.averaging = False

    def startAutoDAQ(self,sweepHandler): # pass methods to update steps here
        self.axesWidget.autoDAQTableWidget.reset()
        self.axesWidget.autoDAQTableWidget.setActive(True,sweepHandler)
        self.autoDAQ = True # somehow the autoDAQTableWidget.update can be called before sweepHandler can be stored
        # self.axesWidget.fitTableWidget.copyFitState("Gaussian") # TODO may want to stop this for now
        # self.setFitting(showFit=True,showGuess=False,autoGuess=True)
        # if autoDAQ, just send data to autoDAQTable widget
        # send reset message to autoDAQ table # this will also clear widgets on mainAxesWidget
    
    def stopAutoDAQ(self):
        self.autoDAQ = False
        self.axesWidget.autoDAQTableWidget.hideLines()
        self.axesWidget.autoDAQTableWidget.setActive(False,None)
        self.setFitLabel('Data')
        # if not autoDAQ, then don't send data to autoDAQTable
    
    def releaseControl(self,xlabel): # TODO pass axes label here
        # set data line invisible
        # "Frequency (kHz)", xlabel is sweepObject.xlabel
        self.hasControl = False
        self.axesWidget.updateAxesLabels(xlabel=xlabel,ylabel="Metric")
        self.lineManager.lines['Data'].set_visible(False)
    
    def aqcuireControl(self):
        # remove all lines other than Data and Fit
        # set Data line visible

        self.setFitLabel('Data')
        self.hasControl = True
        self.axesWidget.updateAxesLabels(xlabel="Time (ms)",ylabel="Voltage (V)")
        self.setFitting(showFit=False,showGuess=False,autoGuess=True)
        self.lineManager.lines['Data'].set_visible(True)
        if self.fourier:
            self.setFrequency(self.fourierWeighting) # this is okay because self.fourier == True can only happen if setFrequency was called at least once before
        else:
            self.setTime()

    def setFitLabel(self,label):
        self.fitLabel = label

    def setTime(self):
        self.axesWidget.updateAxesLabels(xlabel="Time (ms)",ylabel="Voltage (V)")
        # self.axesWidget.canvas.axes.set_yscale('linear')
        self.fourier = False
        self.autoscaleX = deepcopy(self.autoscaleX_old) # autoscaleX_old is changed only in setFrequency

    def setFrequency(self,weighting):
        
        self.fourierWeighting = weighting.lower().replace('-','')
        self.axesWidget.updateAxesLabels(xlabel="Frequency (kHz)",ylabel="Power (dB)")
        # self.axesWidget.canvas.axes.set_yscale('log')
        self.fourier = True
        self.autoscaleX_old = deepcopy(self.autoscaleX) # remember state for switching back to time        
        self.autoscaleX = False
        self.applyAutoscale(xdata=[0,30],force=True) # we are typlically interested in data less than 30kHz

    def setFitting(self,showFit,showGuess,autoGuess):
        if (self.fitFunc is None): # Table has not been populated yet
            playWarningBeep()
            return

        self.fitGuess = self.axesWidget.fitTableWidget.readGuess()
        # possibly redundant
        self.axesWidget.fitTableWidget.showFitAction.checkbox.setChecked(showFit) # this is to ensure that check boxes will always show correct state
        self.axesWidget.fitTableWidget.showGuessAction.checkbox.setChecked(showGuess) # regardless of what calls this function
        self.axesWidget.fitTableWidget.autoGuessAction.checkbox.setChecked(autoGuess)

        self.showFit = showFit
        self.showGuess = showGuess        
        self.autoGuess = autoGuess

        # fitGuess can be None to indicate partial or no data in Table
        if showFit:
            self.lineManager.lines['Fit'].set_visible(True)
        else:
            self.lineManager.lines['Fit'].set_visible(False)
        if showGuess:
            self.lineManager.lines['Guess'].set_visible(True)
        else:
            self.lineManager.lines['Guess'].set_visible(False)


    def prepareFitObject(self,fitName):
        self.fitFunc = self.fitObjects[fitName] # this will be a class that has a createGuess function
        
        if fitName == 'Custom':
            raise NotImplementedError()
            # read custom fit text area and attempt to parse it line by line
            # expect function of form f(xdata,*args) = eqn
            # possibly allow creation of guess functions in the future

        if self.fitFunc is None:
            # custom or NotImplemented
            raise NotImplementedError()
        
        return self.fitFunc.parNames, self.fitFunc.transformedIndices


    def setAutoscale(self,state,direction):
        if direction == Direction.HORIZONTAL:
            self.autoscaleX = state
        else:
            self.autoscaleY = state

    # def setCursors(self,state):
    #     pass

    # def updateCursors(self,index,value,direction):
    #     pass

    # def setIntersection(self,state):
    #     pass


    # use self.axesWidget.updateAxesLabels(xlabel=,ylabel=)
    # def updateAxesLabels(self,xlabel,ylabel):
    #     pass