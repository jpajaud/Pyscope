import re, sys
from PySide6 import QtCore, QtWidgets
from pyscope.validators import QFormatKeyDoubleValidator
from pyscope import _reset_focus, playWarningBeep

def presenter(editField,format,window):
    value = float(editField.text())
    formatC = re.sub('d','.0f',format)
    newText = ('{:'+formatC+'}').format(value)
    editField.setText(newText)
    window.setFocus()   

class QNumericLineEdit(QtWidgets.QLineEdit):
    def __init__(self,*args,**kwargs):
        super(QNumericLineEdit,self).__init__(*args,**kwargs)
        self.errorState = False

    def initProperties(self,*,vmin,vmax,format,window):
        self.format = format
        self.setValidator(QFormatKeyDoubleValidator(format=format,vmin=vmin,vmax=vmax))
        self.editingFinished.connect(lambda: self.editingFinishedCallback(window))
        

    def editingFinishedCallback(self,window):
        _reset_focus(window)
        if self.errorState and (self.text()):
            self.setStyleSheet(self.standardStyleSheet)
            self.errorState = False # recovered from errorState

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
        
    def setErrorState(self):
        self.standardStyleSheet = self.styleSheet()
        stylesheet = """
        QLineEdit { border-color : red }
        """ 
        self.setStyleSheet(stylesheet)
        QtWidgets.QToolTip.hideText()
        self.errorState = True
        playWarningBeep() # sound an error chime
    
    def event(self,event):
        if event.type() == QtCore.QEvent.Type.ToolTip:
            if hasattr(event,'msg'):
                pos = self.mapToGlobal(QtCore.QPoint(0,0))
                x = pos.x()
                y = pos.y()
                QtWidgets.QToolTip.showText(QtCore.QPoint(x-50,y-25),event.msg,msecShowTime=100000)
                return True

        return super(QNumericLineEdit,self).event(event)