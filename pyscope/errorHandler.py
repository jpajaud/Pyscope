import sys, traceback, platform
from PySide6 import QtWidgets, QtGui, QtCore


if platform.system() == "Windows":
    import winsound
    def playWarningBeep():
        winsound.MessageBeep()
else:
    def playWarningBeep():
        sys.stdout.write('\a\r')

#     winsound.MessageBeep()

def showTraceback(etype,value,tb,app:QtWidgets.QApplication):
    err_msg = traceback.format_exception(etype,value,tb)
    err_box = QtWidgets.QMessageBox()
    err_box.setWindowTitle("Error Traceback")
    err_box.finished.connect(lambda :app.closeAllWindows())
    err_box.setText(''.join(err_msg))
    err_box.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Abort)
    response = err_box.exec()
    # match response:
    #     case QtWidgets.QMessageBox.StandardButton.Ignore:
    #         return
    #     case QtWidgets.QMessageBox.StandardButton.Abort:
    #         app.closeAllWindows()


def showWarning(msg):
    warn_box = QtWidgets.QMessageBox()
    stylesheet = """QMessageBox {
    background-color: black;
    }

    QMessageBox QLabel {
        color: red;
        background-color: black;
        min-width: 15em;
        font: 18pt;
    }"""
    warn_box.setStyleSheet(stylesheet)
    
    warn_box.setWindowTitle("System Warning")
    warn_box.setBaseSize
    warn_box.setText(msg)
    warn_box.exec()
