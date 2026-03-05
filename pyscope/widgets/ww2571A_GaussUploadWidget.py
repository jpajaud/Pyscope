import sys, os

from PySide6 import QtCore, QtGui, QtWidgets

from pyscope.widgets.QNumericLineEdit import QNumericLineEdit
from pyscope import daq_utils, playWarningBeep

class ww2571A_GaussUploadWidget(QtWidgets.QWidgetAction):
    def __init__(self,*args,MainWindow,**kwargs):
        
        super(ww2571A_GaussUploadWidget,self).__init__(*args,**kwargs)
        self.MainWindow = MainWindow


    def createWidget(self,parent):

        centralWidget = QtWidgets.QWidget(parent=parent)
        # centralWidget.resize(150, 100)
        centralWidget.gridLayout = QtWidgets.QGridLayout(centralWidget)
        centralWidget.gridLayout.setObjectName(u"gridLayout")


        centralWidget.durationLineEdit = QNumericLineEdit(centralWidget)
        centralWidget.durationLineEdit.setObjectName(u"durationLineEdit")
        centralWidget.gridLayout.addWidget(centralWidget.durationLineEdit, 0, 1, 1, 1)
        centralWidget.durationLineEdit.initProperties(vmin=0,vmax=None,format='{:.2f}',window=self.MainWindow)
        centralWidget.durationLineEdit.setValue(3)

        centralWidget.sigmaLineEdit = QNumericLineEdit(centralWidget)
        centralWidget.sigmaLineEdit.setObjectName(u"sigmaLineEdit")
        centralWidget.gridLayout.addWidget(centralWidget.sigmaLineEdit, 1, 1, 1, 1)
        centralWidget.sigmaLineEdit.initProperties(vmin=0,vmax=None,format='{:.2f}',window=self.MainWindow)
        centralWidget.sigmaLineEdit.setValue(.5)

        centralWidget.delayLineEdit = QNumericLineEdit(centralWidget)
        centralWidget.delayLineEdit.setObjectName(u"delayLineEdit")
        centralWidget.gridLayout.addWidget(centralWidget.delayLineEdit, 2, 1, 1, 1)
        centralWidget.delayLineEdit.initProperties(vmin=0,vmax=None,format='{:.2f}',window=self.MainWindow)
        centralWidget.delayLineEdit.setValue(7)

        centralWidget.rateLineEdit = QNumericLineEdit(centralWidget)
        centralWidget.rateLineEdit.setObjectName(u"rateLineEdit")
        centralWidget.gridLayout.addWidget(centralWidget.rateLineEdit, 3, 1, 1, 1)
        centralWidget.rateLineEdit.initProperties(vmin=0,vmax=None,format='{:.2e}',window=self.MainWindow)
        centralWidget.rateLineEdit.setValue(1e8)

        centralWidget.durationLabel = QtWidgets.QLabel("Duration (ms)",parent=centralWidget)
        centralWidget.durationLabel.setObjectName(u"durationLabel")
        centralWidget.durationLabel.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight|QtCore.Qt.AlignmentFlag.AlignTrailing|QtCore.Qt.AlignmentFlag.AlignVCenter)
        centralWidget.gridLayout.addWidget(centralWidget.durationLabel, 0, 0, 1, 1)

        centralWidget.sigmaLabel = QtWidgets.QLabel(u"\u03c3 (ms)",parent=centralWidget)        
        centralWidget.sigmaLabel.setObjectName(u"sigmaLabel")
        centralWidget.sigmaLabel.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight|QtCore.Qt.AlignmentFlag.AlignTrailing|QtCore.Qt.AlignmentFlag.AlignVCenter)
        centralWidget.gridLayout.addWidget(centralWidget.sigmaLabel, 1, 0, 1, 1)

        centralWidget.delayLabel = QtWidgets.QLabel("Delay (ms)",parent=centralWidget)
        centralWidget.delayLabel.setObjectName(u"delayLabel")
        centralWidget.delayLabel.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight|QtCore.Qt.AlignmentFlag.AlignTrailing|QtCore.Qt.AlignmentFlag.AlignVCenter)
        centralWidget.gridLayout.addWidget(centralWidget.delayLabel, 2, 0, 1, 1)

        centralWidget.rateLabel = QtWidgets.QLabel("Rate (Hz)",parent=centralWidget)
        centralWidget.rateLabel.setObjectName(u"rateLabel")
        centralWidget.rateLabel.setAlignment(QtCore.Qt.AlignmentFlag.AlignRight|QtCore.Qt.AlignmentFlag.AlignTrailing|QtCore.Qt.AlignmentFlag.AlignVCenter)
        centralWidget.gridLayout.addWidget(centralWidget.rateLabel, 3, 0, 1, 1)

        centralWidget.uploadPushButton = QtWidgets.QPushButton(parent=centralWidget)
        centralWidget.uploadPushButton.setObjectName(u"uploadPushButton")
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(centralWidget.uploadPushButton.sizePolicy().hasHeightForWidth())
        centralWidget.uploadPushButton.setSizePolicy(sizePolicy)
        centralWidget.uploadPushButton.setMinimumSize(QtCore.QSize(100, 0))
        centralWidget.uploadPushButton.setText("Upload")
        centralWidget.gridLayout.addWidget(centralWidget.uploadPushButton, 4, 1, 1, 1)

        centralWidget.uploadPushButton.clicked.connect(lambda :self.uploadGaussian(centralWidget))
        
        return centralWidget

    def uploadGaussian(self,widget):
        duration = widget.durationLineEdit.value()
        sigma    = widget.sigmaLineEdit.value()
        delay    = widget.delayLineEdit.value()
        rate     = widget.rateLineEdit.value()

        for item in [duration,sigma,delay,rate]:
            if item is None:
                playWarningBeep()       
                return
        
        daq_utils.uploadWW2571A_gaussian(frequency = rate,
                                         duration  = duration/1000,
                                         sigma     = sigma/1000,
                                         delay     = delay/1000)