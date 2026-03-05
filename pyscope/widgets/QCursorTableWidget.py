import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from pyscope._classes import Direction
from pyscope.validators import QFormatKeyDoubleValidator
from matplotlib import colors

import os
from PySide6 import QtCore, QtGui, QtWidgets
# from pyscope.validators import QFormatKeyDoubleValidator
from pyscope import constants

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

class CursorColumnManager:
    def __init__(self,tableWidget,column,direction,axesWidget):
        self.column = column
        self.row = None
        self.direction = direction
        self.tableWidget = tableWidget
        self.axesWidget = axesWidget
        self.cid = []
        self.index = []
        self.cidIncrement = 0
        self.cidCount = 0

    def refresh(self):
        
        self.tableWidget.clearColumn(self.column)
        self.axesWidget.axesHandler.clearCursors(self.direction)

    def selectActionCallback(self,row,column):
        self.index.append([row,column])
        if len(self.index) > 1:
            return # TODO this is a quick fix because it is producing unexpected behavior
        self.cid.append(self.axesWidget.canvas.mpl_connect('button_press_event', self.canvasSelectCallback))
        
    def canvasSelectCallback(self,event):
        # BUG sometimes the callback stops working
        if self.cidIncrement == 0:
            self.cidCount = len(self.cid)
        self.cidIncrement += 1
        if self.cidIncrement != self.cidCount:
            return
        else:
            self.cidIncrement = 0 # only execute last callback and then reset counter


        xdata = event.xdata
        ydata = event.ydata
        if xdata is None:
            return
        if self.direction == Direction.HORIZONTAL:
            value = ydata
        elif self.direction == Direction.VERTICAL:
            value = xdata
        # check possibility of no data
        self.tableWidget.insertContextMenuValue(*self.index[-1],value) # tableWidget will store row and column when creating context menu # possible bug if context menu is created twice
        self.axesWidget.canvas.mpl_disconnect(self.cid[-1])
        del self.cid[-1]
        del self.index[-1]

    def peakActionCallback(self,row,column):
        xpeak,ypeak = self.axesWidget.axesHandler.getDataPeakXY()
        if xpeak is None:
            return
        if self.direction == Direction.HORIZONTAL:
            value = ypeak
        elif self.direction == Direction.VERTICAL:
            value = xpeak
        # check possibility of no data
        self.tableWidget.insertContextMenuValue(row,column,value)
        # this will also emit the closeEditor signal

    def updateCursors(self,index,value,**line_kwargs):
        # item closeEditor will have a row and a column, column specifies cursorColumn object and row is index        
        if value is None:
            self.axesWidget.axesHandler.removeCursor(self.direction,index)
            return

        self.axesWidget.axesHandler.updateCursorValue(self.direction,index,value,draw=True,**line_kwargs)
        
    def clearCursors(self):
        self.axesWidget.axesHandler.clearCursors(self.direction)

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
        text = self.format.format(value)
        self.setText(text)

class QCursorTableWidget(QtWidgets.QTableWidget):
    def __init__(self,*args,**kwargs):
        super(QCursorTableWidget,self).__init__(*args,**kwargs)#*args,**kwargs)
        self.contextIndex = []
        self.setCornerButtonEnabled(False)
        self.colors = ColorMap()
        

    def initProperties(self,*,format,subAxesWidget,mainAxesWidget):
        self.subAxesWidget = subAxesWidget
        self.mainAxesWidget = mainAxesWidget
        self._contextMenu = QtWidgets.QMenu(self)
        selectAction = self._contextMenu.addAction("Select")
        peakAction = self._contextMenu.addAction("Peak")
        clearAction = self._contextMenu.addAction("Clear")
        selectAction.triggered.connect(self.selectActionCallback)
        peakAction.triggered.connect(self.peakActionCallback)
        clearAction.triggered.connect(self.clearActionCallback)

        self.cursorColumnManagers = [
            CursorColumnManager(self,0,Direction.VERTICAL,self.mainAxesWidget),
            CursorColumnManager(self,1,Direction.HORIZONTAL,self.mainAxesWidget),
            CursorColumnManager(self,2,Direction.VERTICAL,self.subAxesWidget),
            CursorColumnManager(self,3,Direction.HORIZONTAL,self.subAxesWidget),
        ]

        self.delegate = ValidatorDelegate(self,format=format,vmin=None,vmax=None)
        self.setItemDelegate(self.delegate)
        self.itemFormat = format
        self.delegate.closeEditor.connect(self.closeEditorCallback)
        self.setStyleSheet(None)
        self.clearContents()
        self.initiateRowHeaders()

    def getColumnPlacement(self,placement):
        if placement == 'upper':
            return {Direction.VERTICAL:2,Direction.HORIZONTAL:3} # vertical, horizontal
        if placement == 'lower':
            return {Direction.VERTICAL:0,Direction.HORIZONTAL:1} # vertical, horizontal
        else:
            raise ValueError(f"'{placement}' not recognized as placement")

    def selectActionCallback(self):
        index = self.contextIndex[-1]
        self.cursorColumnManagers[index.column()].selectActionCallback(index.row(),index.column())
        del self.contextIndex[-1]

    def peakActionCallback(self):
        index = self.contextIndex[-1]
        self.cursorColumnManagers[index.column()].peakActionCallback(index.row(),index.column())
        del self.contextIndex[-1]

    def clearActionCallback(self):
        index = self.contextIndex[-1]
        self.clearColumn(index.column())
        del self.contextIndex[-1]

    def clearColumn(self,column):
        self.cursorColumnManagers[column].clearCursors()
        for row in range(self.rowCount()):
            item = QTableWidgetItemValue(format=self.itemFormat)
            self.setItem(row,column,item)


    def closeEditorCallback(self):
        # self.fitStateChanged()
        self.mainAxesWidget.mainWindow.setFocus()
        items = self.selectedItems()
        for item in items:
            index = item.row()
            column = item.column()
            self.cursorColumnManagers[column].updateCursors(index,item.value(),color=self.colors.getColor(index))
            item.setSelected(False)

    def clearContents(self):
        for column in range(self.columnCount()):
            for row in range(self.rowCount()):
                item = QTableWidgetItemValue(format=self.itemFormat)
                item.setBackground(self.colors.getQColor(row))
                self.setItem(row,column,item)
        
    def initiateRowHeaders(self):
        for row in range(self.rowCount()):
            item = QtWidgets.QTableWidgetItem(f"■")
            item.setData(QtCore.Qt.ItemDataRole.ForegroundRole,self.colors.getQColor(row))
            self.setVerticalHeaderItem(row,item)

    def contextMenuEvent(self, event):
        
        pos = event.pos()
        index = self.indexAt(pos)
        self.contextIndex.append(index)
        self._contextMenu.exec(self.mapToGlobal(pos))

    def insertContextMenuValue(self,row,column,value):
        item = self.item(row,column)
        item.setValue(value)
        self.closeEditorCallback()

    def insertFirstRow(self,column,value):
        # this won't do anything if all rows are full        
        for row in range(self.rowCount()):
            item = self.item(row,column)
            if item.value() is None:
                item.setValue(value)
                item.setSelected(True) # this is so close editor works, not the best solution
                self.closeEditorCallback() # this will update the cursors on the actual plots
                break


    # def dragEnterEvent(self, event):
    #     if event.mimeData().hasFormat('application/x-qabstractitemmodeldatalist'):
    #         event.accept()
    #     else:
    #         event.ignore()

    # def dragMoveEvent(self, event):
    #     if event.mimeData().hasFormat('application/x-qabstractitemmodeldatalist'):
    #         event.accept()
    #     else:
    #         event.ignore()

    # def dropEvent(self, event):
    #     mime = event.mimeData()
    #     if mime.hasFormat('application/x-qabstractitemmodeldatalist'):
    #         textList = []
    #         stream = QtCore.QDataStream(mime.data('application/x-qabstractitemmodeldatalist'))
    #         while not stream.atEnd():
    #             # we're not using row and columns, but we *must* read them
    #             row = stream.readInt()
    #             col = stream.readInt()
    #             for dataSize in range(stream.readInt()):
    #                 role, value = stream.readInt(), stream.readQVariant()
    #                 if role == QtCore.Qt.ItemDataRole.DisplayRole:
    #                     textList.append(value)
            
    #         if len(textList)!=1:
    #             sys.stdout.write('\a\r')
    #             event.ignore()
    #             return
    #         self.copyFitState(textList[0])
    #         event.accept()
    #     else:
    #        event.ignore()
