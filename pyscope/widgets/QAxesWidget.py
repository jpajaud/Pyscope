from enum import Enum
from PySide6 import QtWidgets, QtCore
import qdarktheme
import numpy as np
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg, NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from pyscope.widgets import QNumericLineEdit
from pyscope._classes import AxesHandler, Direction

class ContextType(Enum):
    LIMIT = 1
    STANDARD = 2

class LimitType(Enum):
    XMIN = 1
    XMAX = 2
    YMIN = 3
    YMAX = 4
    NULL = 5

QMENU_WIDTH = 120
QMENU_LINEEDIT_PAD = 10


class QNumericLineEditAction(QtWidgets.QWidgetAction):

    def __init__(self,*args,mainWindow,**kwargs):
        super(QNumericLineEditAction,self).__init__(*args,**kwargs)
        self.mainWindow = mainWindow

    def createWidget(self,parent):
        lineedit = QNumericLineEdit(parent=parent)
        lineedit.initProperties(vmin=None,vmax=None,format='{:g}',window=self.mainWindow)
        self.lineedit = lineedit
        self.lineedit.setMaximumWidth(QMENU_WIDTH-QMENU_LINEEDIT_PAD)

        f = self.lineedit.font()
        f.setPointSize(16) # sets the size to 27
        self.lineedit.setFont(f)

        self.lineedit.editingFinished.connect(self.updateAxesLimits)
        return lineedit
    
    def updateAxesLimits(self):
        parent = self.parent().parent()
        xlim = list(parent.canvas.axes.get_xlim())
        ylim = list(parent.canvas.axes.get_ylim())

        value = self.lineedit.text()
        if value == '':
            return
        value = float(value)
        match parent.limitID:
            case LimitType.XMIN:
                xlim[0] = value
            case LimitType.XMAX:
                xlim[1] = value
            case LimitType.YMIN:
                ylim[0] = value
            case LimitType.YMAX:
                ylim[1] = value
            case _:
                raise RuntimeError('Context menu for axes limit adjust encountered error with invalid limit type')

        parent.updateLimits(xlim,ylim)
        self.triggered.emit()
    
    # on press enter, it must both reset focus and clear the line and then do something to the plot
class QCheckBoxAction(QtWidgets.QWidgetAction):

    def __init__(self,*args,direction,**kwargs):
        super(QCheckBoxAction,self).__init__(*args,**kwargs)
        self.direction = direction
        parent = self.parent().parent()
        if self.direction == Direction.HORIZONTAL:
            self.initial_state = parent.axesHandler.autoscaleX
        else:
            self.initial_state = parent.axesHandler.autoscaleY

    def createWidget(self,parent):
        title = "X Autoscale" if self.direction == Direction.HORIZONTAL else "Y Autoscale"
        self.checkbox = QtWidgets.QCheckBox(title,parent=parent)
        self.checkbox.setChecked(self.initial_state)
        # self.lineedit.setMaximumWidth(QMENU_WIDTH-QMENU_LINEEDIT_PAD)

        # f = self.lineedit.font()
        # f.setPointSize(16) # sets the size to 27
        # self.lineedit.setFont(f)

        self.checkbox.stateChanged.connect(self.setAutoscale)
        return self.checkbox
    
    def setAutoscale(self,arg):

        parent = self.parent().parent()
        parent.axesHandler.setAutoscale(self.checkbox.isChecked(),self.direction)


class MplCanvas(FigureCanvasQTAgg):

    def __init__(self, parent=None, width=5, height=4, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = fig.add_subplot(111)
        self.x1 = .15
        self.x2 = .98
        self.y1 = .15
        self.y2 = .97
        self.axes.set_position([self.x1,self.y1,self.x2-self.x1,self.y2-self.y1])
        super(MplCanvas, self).__init__(fig)


class QAxesWidget(QtWidgets.QWidget):

    def __init__(self,*args,**kwargs):
        super(QAxesWidget,self).__init__(*args,**kwargs)
        canvas = MplCanvas(self, width=5, height=4, dpi=100)
        canvas.axes.set_xlim(0,1)
        canvas.axes.set_ylim(0,1)
        self.canvas = canvas
        self.tick_locator = MaxNLocator(5)
        # canvas.axes.plot([0,1,2,3,4], [10,1,20,3,40])
        pallete = qdarktheme.load_palette('dark')
        # pallete = MainWindow.palette()
        back_color = pallete.color(pallete.ColorRole.Base)
        text_color = pallete.color(pallete.ColorRole.WindowText)
        self._cback = [back_color.redF(),back_color.greenF(),back_color.blueF()]
        self._ctext = [text_color.redF(),text_color.greenF(),text_color.blueF()]
        self.set_figure_color(canvas.figure,canvas.axes,self._cback,self._ctext)
        # toolbar = NavigationToolbar(canvas, self)

        layout = QtWidgets.QVBoxLayout()
        # layout.addWidget(toolbar)
        layout.addWidget(canvas)
        self.canvas.mpl_connect('scroll_event',self.scrollCallback)
        self.canvas.mpl_connect('motion_notify_event',self.mouseMoveCallback)
        self.canvas.draw()

        self.contextID = ContextType.STANDARD
        self.limitID = LimitType.NULL
        self.limit = np.NaN
        self.mouseEventData = None

        self.setLayout(layout)

        self.axesHandler = AxesHandler(self)


    def initProperties(self,*,mainApp,mainWindow,fitTableWidget,autoDAQTableWidget=None,placement='lower'):
        self.cursorColumns = mainApp.cursorTableWidget.getColumnPlacement(placement)
        self.axesLimitMenu = QtWidgets.QMenu(self)
        self.axesLimitMenu.setMaximumWidth(QMENU_WIDTH)
        self.axesLimitAction = QNumericLineEditAction(self.axesLimitMenu,mainWindow=mainWindow)
        self.axesLimitMenu.addAction(self.axesLimitAction)
        
        # action1.triggered.connect(self.action1_triggered)
        
        # TODO this is where I need to make the action of the limit menu change the axes
        # the axesLimitAction will need access to the canvas object

        self._contextMenu = QtWidgets.QMenu(self)
        self.autoscaleXAction = QCheckBoxAction(self._contextMenu,direction=Direction.HORIZONTAL)
        self.autoscaleYAction = QCheckBoxAction(self._contextMenu,direction=Direction.VERTICAL)
        action1 = self._contextMenu.addAction(self.autoscaleXAction)
        action2 = self._contextMenu.addAction(self.autoscaleYAction)
        
        # cursorMenu = QtWidgets.QMenu('Cursors',self)
        cursorMenu = self._contextMenu.addMenu('Cursors')
        clear = cursorMenu.addAction('Clear')
        addHor = cursorMenu.addAction('Add Horizontal')
        addVer = cursorMenu.addAction('Add Vertical')
        clear.triggered.connect(self.clearCursors)
        addHor.triggered.connect(self.addHorizontalCursor)
        addVer.triggered.connect(self.addVerticalCursor)


        # action1.triggered.connect()
        self.mainApp = mainApp
        self.mainWindow = mainWindow
        self.fitTableWidget = fitTableWidget
        self.autoDAQTableWidget = autoDAQTableWidget

    def clearCursors(self):
        for column in self.cursorColumns.values():
            self.mainApp.cursorTableWidget.clearColumn(column)


    def addHorizontalCursor(self):
        value = self.mouseEventData.ydata
        column = self.cursorColumns[Direction.HORIZONTAL]
        self.mainApp.cursorTableWidget.insertFirstRow(column,value)

    def addVerticalCursor(self):
        value = self.mouseEventData.xdata
        column = self.cursorColumns[Direction.VERTICAL]
        self.mainApp.cursorTableWidget.insertFirstRow(column,value)

    def updateFitTable(self,parameters):
        # TODO table rows should be set up in dragdrop function
        raise NotImplementedError()

    def contextMenuEvent(self, event):
        # Show the context menu
        
        if self.contextID == ContextType.LIMIT:
            self.axesLimitAction.lineedit.setText(self.axesLimitAction.lineedit.format.format(self.limit))
            self.axesLimitAction.lineedit.setFocus()
            self.axesLimitAction.lineedit.selectAll()
            pos = event.globalPos()
            posNew = QtCore.QPoint(pos.x()-35,pos.y()-35)
            self.axesLimitMenu.exec(posNew)
            self.contextID = ContextType.STANDARD # make sure it can only be clicked once
            # self.axesLimitMenu.exec(event.globalPos())
            # print(event.globalPos())
        elif self.contextID == ContextType.STANDARD:
            self.autoscaleXAction.checkbox.setChecked(self.axesHandler.autoscaleX)
            self.autoscaleYAction.checkbox.setChecked(self.axesHandler.autoscaleY)
            self.context_mouseEventData = self.mouseEventData # save clicked mouse event data for cursor
            self._contextMenu.exec(event.globalPos())


    def set_figure_color(self,fig,ax,cback,ctext):
        fig.set_facecolor(cback)
        ax.set_facecolor(cback)
        ax.spines['top'].set_color(ctext)
        ax.spines['right'].set_color(ctext)
        ax.spines['bottom'].set_color(ctext)
        ax.spines['left'].set_color(ctext)

        # ax.set_xlabel('Time (ms)',fontsize=14)
        # ax.xaxis.label.set_color(ctext)
        # ax.text(.5,.5,'test')
        self.xlabel = None
        self.ylabel = None
        self.updateAxesLabels(xlabel="Time (ms)",ylabel="Voltage (V)")
        
        ax.tick_params(labelsize=16,colors=ctext)
        ax.minorticks_on()
        ax.grid(axis='both',which='major',color=ctext,alpha=.5,ls='--')
        ax.grid(axis='both',which='minor',color=ctext,alpha=.2,ls='-.')

    def mouseMoveCallback(self,event):
        self.mouseEventData = event
        # event.xdata, event.ydata in data coordinates
        if event.xdata is not None:
            # TODO need a better way to format the string
            message = f"X: {event.xdata:.6g}, Y: {event.ydata:.3g}"
            self.mainApp.statusBar.showMessage(message)

        xticks = self.canvas.axes.get_xticklabels()
        xlim = self.canvas.axes.get_xlim()
        yticks = self.canvas.axes.get_yticklabels()
        ylim = self.canvas.axes.get_ylim()

        xmin_tick = xticks[0]
        xmax_tick = xticks[-1]
        ymin_tick = yticks[0]
        ymax_tick = yticks[-1]

        if xmin_tick.contains(event)[0]:
            self.contextID = ContextType.LIMIT
            self.limitID = LimitType.XMIN
            self.limit = xlim[0]
        elif xmax_tick.contains(event)[0]:
            self.contextID = ContextType.LIMIT
            self.limitID = LimitType.XMAX
            self.limit = xlim[1]
        elif ymin_tick.contains(event)[0]:
            self.contextID = ContextType.LIMIT
            self.limitID = LimitType.YMIN
            self.limit = ylim[0]
        elif ymax_tick.contains(event)[0]:
            self.contextID = ContextType.LIMIT
            self.limitID = LimitType.YMAX
            self.limit = ylim[1]
        else:
            self.contextID = ContextType.STANDARD
            self.limitID = LimitType.NULL
            self.limit = np.NaN
        
    
    def scrollCallback(self,event):
        # w,h = self.canvas.figure.bbox.p1
        xticks = self.canvas.axes.get_xticklabels()
        yticks = self.canvas.axes.get_yticklabels()
        # print(xticks)

        xmin_tick = xticks[0]
        xmax_tick = xticks[-1]
        ymin_tick = yticks[0]
        ymax_tick = yticks[-1]
        s = 1 if event.button=='up' else -1
        scale = .1


        xmin,xmax = self.canvas.axes.get_xlim()
        xspan = 10**(np.log10(xmax-xmin)//1)
        ymin,ymax = self.canvas.axes.get_ylim()
        yspan = 10**(np.log10(ymax-ymin)//1)

        xlim = [xmin,xmax]
        ylim = [ymin,ymax]
        if xmin_tick.contains(event)[0]:
            delta = xspan*s*scale
            xlim[0] += delta
        elif xmax_tick.contains(event)[0]:
            delta = xspan*s*scale
            xlim[1] += delta
        elif ymin_tick.contains(event)[0]:
            delta = yspan*s*scale
            ylim[0] += delta
        elif ymax_tick.contains(event)[0]:
            delta = yspan*s*scale
            ylim[1] += delta

        self.updateLimits(xlim,ylim)

    def updateLimits(self,xlim=None,ylim=None,draw=True):
        if xlim is not None:
            if xlim[1]<xlim[0]:
                xlim.reverse()
            xticks_new = self.getNewTicks(xlim)
            self.canvas.axes.set_xticks(xticks_new)
            self.canvas.axes.set_xlim(xlim)

        if ylim is not None:
            if ylim[1]<ylim[0]:
                ylim.reverse()
            yticks_new = self.getNewTicks(ylim)
            self.canvas.axes.set_yticks(yticks_new)
            self.canvas.axes.set_ylim(ylim)

        if draw:
            self.canvas.draw()

    def updateAxesLabels(self,*,xlabel=None,ylabel=None):
        ax = self.canvas.axes
        fig = self.canvas.figure


        # leave
        if xlabel is not None:
            if self.xlabel is not None:
                self.xlabel.remove()
                del self.xlabel
            self.xlabel = ax.text((self.canvas.x1+self.canvas.x2)/2, 0, xlabel, horizontalalignment='center',
                                  verticalalignment='bottom', transform=fig.transFigure,
                                  color=self._ctext,fontsize=16)
        if ylabel is not None:
            if self.ylabel is not None:
                self.ylabel.remove()
                del self.ylabel
            self.ylabel = ax.text(0, (self.canvas.y1+self.canvas.y2)/2, ylabel, horizontalalignment='left',
                                  verticalalignment='center', transform=fig.transFigure,
                                  color=self._ctext,fontsize=16,rotation='vertical')
        self.canvas.draw()

    def getNewTicks(self,lim):

        # insert the two new values in ascending order and keep track of fixed indices
        # look at average separation and remove any ticks that create an average difference that deviates 
        if lim[0]==lim[1]:
            lim[1] = lim[0]+1 # this avoids a crash when the ticker tries to allocate 61TB of memory
        ticks = self.tick_locator.tick_values(*lim)
                
        
        delta = (ticks[1]-ticks[0])*.2
        
        if np.abs(lim[0]-ticks[0])<delta:
            ticks[0] = lim[0]
        elif np.abs(lim[0]-ticks[1])<delta:
            ticks[1] = lim[0]
            ticks = ticks[1:]
        else:
            ticks = np.concatenate(([lim[0]],ticks))
        
        if np.abs(lim[1]-ticks[-1])<delta:
            ticks[-1] = lim[1]
        elif np.abs(lim[1]-ticks[-2])<delta:
            ticks[-2] = lim[1]
            ticks = ticks[:-1]
        else:
            ticks = np.concatenate((ticks,[lim[1]]))

        return ticks

    def getSaveData(self,fourier=False):
        xdata,ydata = self.axesHandler.lineManager.getLineData('Data') # get xdata and ydata
        saveData = {}
        if fourier and self.axesHandler.fourier:
            saveData.update({'frequency':xdata,'power':ydata})
        else:
            saveData.update({'xdata':xdata,'ydata':ydata})

        if self.axesHandler.showFit:
            xfit,yfit = self.axesHandler.lineManager.getLineData('Fit')
            names,values = self.fitTableWidget.readData()
            saveData.update({'xfit':xfit,'yfit':yfit,'fitLabels':names,'fitValues':values})

        horizontalCursors, verticalCursors = self.axesHandler.readCursorValues()
        saveData.update({'verticalCursors':verticalCursors,'horizontalCursors':horizontalCursors})

        return saveData