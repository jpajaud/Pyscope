import sys
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from pyscope.widgets import QNumericLineEdit # this causes a circular import
from pyscope.validators import QFormatKeyDoubleValidator
from pyscope import playWarningBeep

class ValidatorDelegate(QtWidgets.QStyledItemDelegate):
    def __init__(self,*args,format,vmin,vmax,**kwargs):
        super(ValidatorDelegate,self).__init__(*args,**kwargs)
        self.format = format
        self.vmin = vmin
        self.vmax = vmax

    def createEditor(self, parent, option, index):
        editor = super(ValidatorDelegate, self).createEditor(parent, option, index)
        if isinstance(editor, QtWidgets.QLineEdit):
            editor.setValidator(QFormatKeyDoubleValidator(editor,format=self.format,vmin=self.vmin,vmax=self.vmax))
        return editor
    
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
        if value is None:
            self.setText('')
        else:
            text = self.format.format(value)
            self.setText(text)

class QCheckBoxAction(QtWidgets.QWidgetAction):

    def __init__(self,*args,title,**kwargs):
        super(QCheckBoxAction,self).__init__(*args,**kwargs)
        self.title = title
        self.grandparent = self.parent().parent()

    def createWidget(self,parent):
        self.checkbox = QtWidgets.QCheckBox(self.title,parent=parent)
        self.checkbox.setChecked(False)
        self.checkbox.stateChanged.connect(self.stateChangedCallback)
        return self.checkbox
    
    def stateChangedCallback(self):
        # if self.title == "Show Guess":
        #     state = self.checkbox.isChecked()
        #     if state:
        #         self.grandparent.showFitAction.checkbox.setChecked(False)
        # elif self.title == "Show Fit":
        #     state = self.checkbox.isChecked()
        #     if state:
        #         self.grandparent.showGuessAction.checkbox.setChecked(False)
        self.grandparent.fitStateChanged()

class QFitTableWidget(QtWidgets.QTableWidget):
    def __init__(self,*args,**kwargs):
        super(QFitTableWidget,self).__init__(*args,**kwargs)
        self.setAcceptDrops(True)
        self.setCornerButtonEnabled(False)
        # self.transformedColor = QtGui.QColor(235,52,198)
        self.transformedColor = QtGui.QColor(255,140,230)

    def initProperties(self,*,label,format,axesWidget):
        self.label = label
        self.axesWidget = axesWidget
        self._contextMenu = QtWidgets.QMenu(self)
        self.showFitAction = QCheckBoxAction(self._contextMenu,title="Show Fit")
        self.showGuessAction = QCheckBoxAction(self._contextMenu,title="Show Guess")
        self.autoGuessAction = QCheckBoxAction(self._contextMenu,title="Auto Guess")

        self._contextMenu.addAction(self.showFitAction)
        self._contextMenu.addAction(self.showGuessAction)
        self._contextMenu.addAction(self.autoGuessAction)
        self.autoGuess = True
        self.autoGuessAction.checkbox.setChecked(self.autoGuess)
        

        delegate = ValidatorDelegate(self,format=format,vmin=None,vmax=None)
        self.setItemDelegate(delegate)
        self.itemFormat = format
        delegate.closeEditor.connect(self.closeEditorCallback)
        
    def closeEditorCallback(self):
        self.fitStateChanged()
        self.axesWidget.mainWindow.setFocus()
        items = self.selectedItems()
        for item in items:
            item.setSelected(False)

    def clearContents(self):
        for column in range(self.columnCount()):
            for row in range(self.rowCount()):
                item = QTableWidgetItemValue(format=self.itemFormat)
                if row in self.transformedRows:
                    item.setData(QtCore.Qt.ItemDataRole.ForegroundRole,self.transformedColor)
                self.setItem(row,column,item)
        

    def contextMenuEvent(self, event):
        self._contextMenu.exec(event.globalPos())

    def fitStateChanged(self,showFit=None,showGuess=None):
        # allow for input to let mainApp change state without button press
        if showFit is None:
            showFit = self.showFitAction.checkbox.isChecked()
        else:
            self.showFitAction.checkbox.setChecked(showFit)
        if showGuess is None:
            showGuess = self.showGuessAction.checkbox.isChecked()
        else:
            self.showGuessAction.checkbox.setChecked(showGuess)

        self.autoGuess = self.autoGuessAction.checkbox.isChecked()
        self.axesWidget.axesHandler.setFitting(showFit=showFit,showGuess=showGuess,autoGuess=self.autoGuess)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat('application/x-qabstractitemmodeldatalist'):
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat('application/x-qabstractitemmodeldatalist'):
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        mime = event.mimeData()
        if mime.hasFormat('application/x-qabstractitemmodeldatalist'):
            textList = []
            stream = QtCore.QDataStream(mime.data('application/x-qabstractitemmodeldatalist'))
            while not stream.atEnd():
                # we're not using row and columns, but we *must* read them
                row = stream.readInt32()
                col = stream.readInt32()
                for dataSize in range(stream.readInt32()):
                    role, value = stream.readInt32(), stream.readQVariant()
                    if role == QtCore.Qt.ItemDataRole.DisplayRole:
                        textList.append(value)
            
            if len(textList)!=1:
                playWarningBeep()
                event.ignore()
                return
            self.copyFitState(textList[0])
            event.accept()
        else:
           event.ignore()

    def copyFitState(self,fitState): # this is called from __main__.py to instantiate all of the properties
        self.label.setText(fitState)
        fitNames,transformedIndices = self.axesWidget.axesHandler.prepareFitObject(fitState)
        self.transformedRows = transformedIndices
        self.initiateRows(fitNames) # this has to be called after self.transformedRows is created

    def setVerticalHeaderLabelsTransformed(self,labels):
        rows = self.rowCount()
        for row in range(rows):
            item = QtWidgets.QTableWidgetItem(labels[row])
            if row in self.transformedRows:
                item.setData(QtCore.Qt.ItemDataRole.ForegroundRole,self.transformedColor)
                # item.setData(QtCore.Qt.ItemDataRole.ForegroundRole,QtGui.QColor(255,140,230))
            self.setVerticalHeaderItem(row,item)

    def initiateRows(self,parNames):
        self.setRowCount(len(parNames))
        self.setVerticalHeaderLabelsTransformed(parNames)
        self.clearContents()

    # TODO must assert that initiate Rows was called first
    def readGuess(self):
        numPar = self.rowCount()
        self.fitGuess = [0]*numPar
        for row in range(numPar):
            self.fitGuess[row] = self.item(row,0).value()
            if self.fitGuess[row] is None:
                return None
            # DEBUG
            # try:
            #     self.fitGuess[row] = float(value)
            # except:
            #     self.fitGuess[row] = None
            # self.fitGuess[row] = self.cellWidget(row,0).value()
        return self.fitGuess # must check validity after fitFunc.mask
    
    def readProperty(self,text):
        rowCount = self.rowCount()
        matchRow = -1
        for row in range(rowCount):
            if text == self.verticalHeaderItem(row).text():
                matchRow = row
            # items = self.findItems(text,QtCore.Qt.MatchFlag.MatchContains)
        # print(items)
        # if len(items) != 1:
        #     raise RuntimeError("FitTableWidget.readProperty encountered unexpected property")
        
        # row = items[0].row()
        fitItem = self.item(matchRow,1) 
        return fitItem.value()
    
    def readData(self):
        rowCount = self.rowCount()
        names = []
        values = []
        for row in range(rowCount):
            names.append(self.verticalHeaderItem(row).text())
            values.append(self.item(row,1).value())
        return names,values
        

    def updateFitState(self,guess,fitPar):
        numPar = self.rowCount()
        guessEditState = (guess is not None)
        for row in range(numPar):
            fitItem = self.item(row,1)
            if fitPar is None:
                fitItem.setValue(None)
            else:
                if fitPar[row] is None:
                    fitItem.setValue(None)
                else:
                    fitItem.setValue(fitPar[row])

            if guessEditState:
                guessItem = self.item(row,0)
                if guessItem.value() is None:
                    guessItem.setValue(guess[row])
                else:
                    guessEditState = False

        