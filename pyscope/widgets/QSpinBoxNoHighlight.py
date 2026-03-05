import typing
from PySide6 import QtGui, QtWidgets

class QSpinBoxNoHighlight(QtWidgets.QSpinBox):
    def __init__(self,*args,**kwargs):
        super(QSpinBoxNoHighlight,self).__init__(*args,**kwargs)

    def stepBy(self, steps: int) -> None:
        super(QSpinBoxNoHighlight,self).stepBy(steps)
        self.lineEdit().deselect()
        # if hasattr(self,'_stepByCallback'):
        #     self._stepByCallback()

    ### doesn't work
    # try set callback and then assign reset focus 
    # def setStepByCallback(self, callback):
    #     self._stepByCallback = callback