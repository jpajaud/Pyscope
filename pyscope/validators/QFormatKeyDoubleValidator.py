import numpy as np
from PySide6 import QtGui


class ranger:
    def __init__(self,vmin=None,vmax=None):
        assert isinstance(vmin,float) or isinstance(vmin,int) or (vmin is None), 'Range minimum must be numeric value'
        assert isinstance(vmax,float) or isinstance(vmax,int) or (vmax is None), 'Range maximum must be numeric value'
        self._vmin = -np.inf if vmin is None else vmin
        self._vmax =  np.inf if vmax is None else vmax
        assert self._vmax > self._vmin, 'Range maximum must be greater than range minimum'

    def __call__(self,value):
        # return (self._vmin<=value) and (value<=self._vmax)
        if (value < self._vmin):
            return self._vmin
        elif (value > self._vmax):
            return self._vmax
        else:
            return value
        
# TODO allow auto format
# if number is larger than 1000 or 

class QFormatKeyDoubleValidator(QtGui.QValidator):
    def __init__(self,*args,format,keys=[],vmin=None,vmax=None,**kwargs):
        super(QFormatKeyDoubleValidator,self).__init__(*args,**kwargs)
        self._format = format
        self._keys = keys
        self._ranger = ranger(vmin=vmin,vmax=vmax)

    def validate(self,arg1,arg2):
        # first argument is string
        # second argument is integer (don't know that significance of this yet)
        # called with each new character

        # intermediate if just number or character
        # invalid if other symbol
        if not arg1:
            return (QtGui.QValidator.State.Acceptable,arg1,arg2)
        if arg1=='.':
            return (QtGui.QValidator.State.Intermediate,arg1,arg2)
        isdouble, partialflag = self._isdouble(arg1)
        if partialflag:
            return (QtGui.QValidator.State.Intermediate,arg1,arg2)
        if isdouble:
            if self._double_format_check(arg1):
                return (QtGui.QValidator.State.Acceptable,arg1,arg2)
            else:
                return (QtGui.QValidator.State.Intermediate,arg1,arg2)
        
        if len(self._keys)==0:
            return (QtGui.QValidator.State.Invalid,arg1,arg2)
        
        if arg1.isalpha():
            if arg1 in self._keys:
                return (QtGui.QValidator.State.Acceptable,arg1,arg2)
            else:
                return (QtGui.QValidator.State.Intermediate,arg1,arg2)
        else:
            return (QtGui.QValidator.State.Invalid,arg1,arg2)

    def fixup(self,arg1):
        # called after pressing enter
        isdouble, partialflag = self._isdouble(arg1)
        if partialflag:
            return arg1
        if isdouble:
            val = float(arg1)
            return self._format.format(float(self._ranger(val)))
        else:
            return '' # if not a valid key then return blank

    def _isdouble(self,s):
        # need to check e notation as well
        try: # TODO return flag if almost double
            float(s)
            partialflag = False
            return True, partialflag
        except:
            if len(s)>0:
                if s[-1] in ['e','E','+','-']:
                    partialflag = True
                    return self._isdouble(s[:-1]), partialflag
            partialflag = False
            return False, partialflag
        # return s.replace('.','',1).isdigit()

    def _double_format_check(self,s):
        # only called after _isdouble is called
        # only called after passing partialflag test as well
        val = float(s)
        new_s = self._format.format(val)
        return new_s == s
    