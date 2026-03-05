import warnings
from threading import Thread
import numpy as np
from PySide6 import QtWidgets, QtCore, QtGui
from pyscope._classes import StaticSweepHandler
from pyscope import daq_utils
from pyscope.errorHandler import showWarning

class ColorMap:
    def __init__(self):
        self.colors = [
            '#1f77b4',
            '#ff7f0e',
            '#2ca02c',
            '#d62728',
            '#9467bd',
            '#8c564b',
            '#e377c2',
            '#7f7f7f',
            '#bcbd22',
            '#17becf',
        ]
    
    def getColor(self,index):
        N = len(self.colors)
        return self.colors[index%N]
    
    def getQColor(self,index):
        return QtGui.QColor(self.getColor(index))

class QComboBoxExclusion(QtWidgets.QComboBox):
    def __init__(self,*args,column,table,exclusions,**kwargs):
        super(QComboBoxExclusion,self).__init__(*args,**kwargs)
        self.exclusions = exclusions
        self.currentIndexChanged.connect(self.currentIndexChangedCallback)
        self.column = column
        self.table = table
        self.oldText = ''

    def getItems(self):
        itemText = []
        for index in range(self.count()):
            itemText.append(self.itemText(index))
        return itemText

    def addItem(self,text):
        super(QComboBoxExclusion,self).addItem(text)
        if text in self.exclusions:
            self.addExclusion(text)
        itemText = self.getItems()
        for i in range(len(itemText)):
            if itemText[i] not in self.exclusions:
                self.setCurrentIndex(i)
                self.oldText = itemText[i]
                return

    def addFlag(self,text,flag):
        index = self.findText(text)
        if index == -1:
            return
        item = self.model().item(index)
        item.setFlags(item.flags() | flag)
    
    def removeFlag(self,text,flag):
        index = self.findText(text)
        if index == -1:
            return
        item = self.model().item(index)
        item.setFlags(item.flags() & ~ flag)

    def addExclusion(self,text):
        self.removeFlag(text,QtCore.Qt.ItemFlag.ItemIsSelectable)

    def removeExclusion(self,text):
        self.addFlag(text,QtCore.Qt.ItemFlag.ItemIsSelectable)

    def currentIndexChangedCallback(self):
        if self.oldText:
            if self.currentText() == "Gaussian":
                if (not self.table.sourceAxesWidget.axesHandler.showFit) or (self.table.sourceAxesWidget.fitTableWidget.label.text() != "Gaussian"):
                    showWarning("Gaussian fit is not enabled")
            self.table.updateExclusions(columnToSkip=self.column,add=self.currentText(),remove=self.oldText)
            self.oldText = self.currentText()

class QTableWidgetItemValue(QtWidgets.QTableWidgetItem):
    def __init__(self,*args,format,**kwargs):
        super(QTableWidgetItemValue,self).__init__(*args,**kwargs)
        self.format = format
    
    def value(self):
        text = self.text()
        if text:
            return float(text)
        else:
            return None

    def setValue(self,value):
        text = self.format.format(value)
        self.setText(text)


class QAutoDAQTableWidget(QtWidgets.QTableWidget):

    def __init__(self,*args,**kwargs):
        super(QAutoDAQTableWidget,self).__init__(*args,**kwargs)

        self._contextMenu = QtWidgets.QMenu(self)
        insertColumn = self._contextMenu.addAction('Insert Column')
        insertColumn.triggered.connect(self.appendColumn)
        self.data = None
        self.currentState = np.NaN
        self.exclusions = []
        self.active = False
        self.colors = ColorMap()
        self.statistics = [('Mean',np.mean),('Max',np.max),('Min',np.min),('STD',np.std)]

    def initProperties(self,*,mainApp,controlledAxesWidget,sourceAxesWidget,format):
        self.setVerticalHeaderLabels([""]+[f"{row:d}" for row in range(self.rowCount()-1)])
        self.mainApp = mainApp
        self.sourceAxesWidget = sourceAxesWidget
        self.controlledAxesWidget = controlledAxesWidget
        self.insertColumn(0)
        self.setHorizontalHeaderItem(0,QtWidgets.QTableWidgetItem(''))
        self.setItem(0,0,QtWidgets.QTableWidgetItem('Freq.'))
        self.fillRows(0)
        self.format = format
        self.itemSelectionChanged.connect(self.itemSelectionChangedCallback)
        self.mainApp.statisticsTableWidget.setRowCount(len(self.statistics))
        for row,stat in enumerate(self.statistics):
            item = QtWidgets.QTableWidgetItem(stat[0])
            self.mainApp.statisticsTableWidget.setVerticalHeaderItem(row,item)



    def contextMenuEvent(self, event):
        self._contextMenu.exec(event.globalPos())

    def initiateColumnHeaders(self):
        for column in range(1,self.columnCount()):
            item = QtWidgets.QTableWidgetItem(f"■")
            item.setData(QtCore.Qt.ItemDataRole.ForegroundRole,self.colors.getQColor(column-1))
            self.setHorizontalHeaderItem(column,item)

    def initiateStatisticsColumn(self,index):
        self.mainApp.statisticsTableWidget.insertColumn(index-1)
        
        for row in range(len(self.statistics)):
            item = QTableWidgetItemValue(format='{:g}')
            flags = item.flags()
            item.setFlags(flags^QtCore.Qt.ItemFlag.ItemIsEditable)
            self.mainApp.statisticsTableWidget.setItem(row,index-1,item)

        for column in range(self.mainApp.statisticsTableWidget.columnCount()):
            item = QtWidgets.QTableWidgetItem(f"■")
            item.setData(QtCore.Qt.ItemDataRole.ForegroundRole,self.colors.getQColor(column))
            self.mainApp.statisticsTableWidget.setHorizontalHeaderItem(column,item)



    def fillRows(self,column):
        rowCount = self.rowCount()
        for row in range(1,rowCount):
            self.setItem(row,column,QtWidgets.QTableWidgetItem(''))

    def appendColumn(self):
        if self.rowCount()==0:
            self.insertRow(self.rowCount())
        
        columnCount = self.columnCount()
        self.insertColumn(columnCount)

        self.initiateStatisticsColumn(columnCount)

        exclusions = [self.cellWidget(0,column).currentText() for column in range(1,columnCount)]

        combobox = QComboBoxExclusion(parent=self,column=columnCount,table=self,exclusions=exclusions)
        combobox.setEditable(False)
        combobox.addItem("Trapz")
        combobox.addItem("VCursor")
        combobox.addItem("Max")
        combobox.addItem("Min")
        combobox.addItem("PTP")
        combobox.addItem("FWHM")
        combobox.addItem("Gaussian") # this doesn't really work that well
        combobox.addItem("Custom")
        newText = combobox.currentText()
        self.setCellWidget(0,columnCount,combobox)
        self.initiateColumnHeaders()

        # need to add current combobox state to all previous column exclusions
        for column in range(1,columnCount):
            self.cellWidget(0,column).addExclusion(newText)

        self.fillRows(columnCount)

    def updateExclusions(self,columnToSkip,add,remove):
        columnCount = self.columnCount()
        for column in range(1,columnCount):
            if column == columnToSkip:
                continue
            self.cellWidget(0,column).addExclusion(add)
            self.cellWidget(0,column).removeExclusion(remove)

    def reset(self):
        rowCount = self.rowCount() # row 0 is reserved for cellWidget
        columnCount = self.columnCount() # column 0 is reserved for sweep parameter
        for row in range(1,rowCount):
            for column in range(columnCount):
                # self.item(row,column).setText('')
                # BUG this line occasionally crashes because item is a Nonetype
                # I don't know why this, happens, but this if statement accounts for it
                # somehow fillRows was not called somewhere
                item = self.item(row,column)
                if item is not None:
                    item.setText('')
        self.mainApp.NullingWidthEditField.setText('')
        self.mainApp.NullingCenterEditField.setText('')
        # self.currentFrequency = self.getCurrentFrequency()
        # self.uploadFrequencyMHz(self.currentFrequency)

    def hideLines(self):
        self.clearSelection()
        self.itemSelectionChangedCallback()
    
    def calculateMetric(self,xdata,ydata,metricType):
        match metricType:
            case "Gaussian":
                metric = self.sourceAxesWidget.fitTableWidget.readProperty('Area (V⋅ms)')
            case "VCursor":
                cursorValue = self.sourceAxesWidget.axesHandler.readVCursorValue()
                if (cursorValue < (xmin:=xdata.min())):
                    metric = xmin
                elif (cursorValue > (xmax:=xdata.max())):
                    metric = xmax
                else:
                    index = np.argmin(np.abs(xdata-cursorValue))
                    metric = np.mean(ydata[ max(index-10,0) : min(index+10,len(xdata)-1) ])
            case "Trapz":
                metric = np.trapz(ydata-ydata[:50].mean(),xdata) # BUG the background subtraction only works with high number of samples
            case "Max":
                metric = ydata.max()
            case "Min":
                metric = ydata.min()
            case "PTP":
                metric = ydata.ptp()
            case "FWHM":
                ymid = (ydata.min()+ydata.max())/2
                key = np.where(ydata>ymid)
                metric = np.ptp(xdata[key])
            case "Custom":
                raise NotImplementedError()
            case _:
                raise NotImplementedError()
        if (metric is None) or np.isnan(metric):
            warnings.warn("Could not estimate Gaussian Area")
            # raise ValueError("Fit metric in autoDAQ sequence encountered unexpected value")
        return metric
    
    def readColumn(self,index):
        if not hasattr(self,'autoDAQIndex'):
            return []
        
        columnData = np.zeros(self.autoDAQIndex)

        for row in range(self.autoDAQIndex):
            text = self.item(row+1,index).text() # first row is reserved for label
            try:
                value = float(text)
            except:
                value = np.NaN

            columnData[row] = value

        return columnData

    def readLabel(self,index):
        if index == 0:
            return self.item(0,index).text()
        else:
            return self.cellWidget(0,index).currentText()

    def getSaveData(self):
        columnCount = self.columnCount()
        saveData = dict()
        for column in range(columnCount):
            label = self.readLabel(column)
            columnData = self.readColumn(column)
            saveData.update({label:columnData})
        return saveData

    def update(self,xdata,ydata):
        stepSize = self.sweepHandler.step()
        end = self.sweepHandler.end()
        
        if stepSize is None:
            return
        
        endOfRun = False
        if end is not None:
            if (self.currentState - end)*(self.currentState+stepSize-end)<0: # crossed boundary defined by end (for both positive and negative step)
                endOfRun = True
        
        columnCount = self.columnCount()
        rowCount = self.rowCount()
        if not endOfRun:
            if self.autoDAQIndex + 2 == rowCount:
                self.insertRow(self.autoDAQIndex+2)
                self.setVerticalHeaderLabels([""]+[f"{row:d}" for row in range(self.rowCount()-1)])

            self.setItem(self.autoDAQIndex+1,0,QtWidgets.QTableWidgetItem(self.format.format(self.currentState)))  
            
            for column in range(1,columnCount):
                metricType = self.cellWidget(0,column).currentText()
                metric = self.calculateMetric(xdata,ydata,metricType)
                self.setItem(self.autoDAQIndex+1,column,QtWidgets.QTableWidgetItem(self.format.format(metric)))
                
                ydata = self.readColumn(column)
                ydata = ydata[np.logical_not(np.isnan(ydata))]
                if len(ydata)>0:
                    for row, stat in enumerate(self.statistics):
                        item = self.mainApp.statisticsTableWidget.item(row,column-1)
                        item.setValue(stat[1](ydata))


        xdata = self.readColumn(0)
        ydata = [self.readColumn(i) for i in self.selected]
        labels = [self.readLabel(i) for i in self.selected]


        # update regardless to allow fit to be modified after data run is over  
        if len(xdata) > 0:
            # only update when data is present
            updateFit = (not isinstance(self.sweepHandler,StaticSweepHandler))
            self.controlledAxesWidget.axesHandler.updateDataAlt(xdata,ydata,labels,updateFit=updateFit) # this will be what spits fit out to the mainAxesWidget
        
        if not endOfRun:
            self.currentState += stepSize
            transformedState = self.sweepHandler.transform(self.currentState)
            if transformedState is None:
                self.active = False
                self.mainApp.stopAutoDAQ()
            self.sweepHandler.uploadState(transformedState)
            self.autoDAQIndex += 1

    def setActive(self,active,sweepHandler):
        self.active = active
        if self.active:

            # hpFreq = self.mainApp.HP8672AFreqEditField.value()
            # targetFreq = self.mainApp.uWaveFreqEditField.value()
            # startFreq = self.mainApp.NullingStartEditField.value()
            self.sweepHandler = sweepHandler
            initState = self.sweepHandler.getInitState()
            transformedState = self.sweepHandler.transform(initState)

            # if (hpFreq is None) or (targetFreq is None) or (startFreq is None):
            if (initState is None) or (transformedState is None):
                self.active = False
                self.mainApp.stopAutoDAQ()

            
            self.itemSelectionChangedCallback()
            # self.uploadFrequencyMHz(hpFreq - (targetFreq+startFreq/1000))
            self.sweepHandler.uploadState(transformedState)

            if not isinstance(sweepHandler,StaticSweepHandler):
                # if it is a static sweep handler, then I am not interested in a Gaussian fit
                self.controlledAxesWidget.fitTableWidget.copyFitState("Gaussian")
                self.controlledAxesWidget.axesHandler.setFitting(showFit=True,showGuess=False,autoGuess=True)

            self.currentState = initState
            # self.currentFrequency = startFreq # convert start freq in kHz to MHz
            self.autoDAQIndex = 0

        else:
            # this can only be called if a sweepHandler has been instantiated
            if hasattr(self,'sweepHandler'):
                if self.sweepHandler is not None:
                    self.sweepHandler.stop()
            self.controlledAxesWidget.axesHandler.setFitting(showFit=False,showGuess=False,autoGuess=True)

        

    def itemSelectionChangedCallback(self):

        self.selected = []
        rowCount = self.rowCount()
        for selectedRange in self.selectedRanges():
            # if there is no data, the first item cannot be selected by itself because it is a combobox
            # the header needs to be clicked in order to select the whole column
            if (selectedRange.rowCount() == rowCount) and (selectedRange.columnCount()==1):
                if (column := selectedRange.leftColumn()) >0:
                    self.selected.append(column)


        first = True
        columnCount = self.columnCount()
        for column in range(1,columnCount):
            label = self.cellWidget(0,column).currentText() # this should be made unique by exclusions
            if self.active: # need this here for self.hideLines to work even if inactive
                if column in self.selected:
                    if label not in self.controlledAxesWidget.axesHandler.lineManager:
                        line_kwargs = {'color':self.colors.getColor(column-1)} # shift colors to left by 1 to account for frequency column
                        self.controlledAxesWidget.axesHandler.lineManager.createLine(label,hidden=False,**line_kwargs)
                    if first: # default to setting the fit on what ever is in the left most selected column
                        self.controlledAxesWidget.axesHandler.setFitLabel(label)
                        first = False
            if column not in self.selected:
                if label in self.controlledAxesWidget.axesHandler.lineManager:
                    self.controlledAxesWidget.axesHandler.lineManager.removeLine(label,draw=False)
        self.controlledAxesWidget.canvas.draw()

    

    # self.controlledAxesWidget.axesHandler.lineManager.createLine(label,hidden=False,**line_kwargs)
    # self.controlledAxesWidget.axesHandler.lineManager.updateLineData(label,xdata,ydata,draw=True)
    # self.controlledAxesWidget.axesHandler.lineManager.getLineData(label)
    # self.controlledAxesWidget.axesHandler.lineManager.removeLine(label,draw=True)