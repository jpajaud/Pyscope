import os
from PyQt6 import QtGui
# from pythonnet import load as netload

from  pyscope import constants

netload('netfx')
import clr
clr.AddReference('C:\\Windows\\assembly\\GAC_MSIL\\System.Speech\\3.0.0.0__31bf3856ad364e35\\System.Speech.dll')
from System.Speech import Synthesis


class SpeechSynth:
    def __init__(self, toolbutton, output=True, voice='Microsoft Zira Desktop'):
        self._synth = Synthesis.SpeechSynthesizer()
        self._toolbutton = toolbutton
        self._output = output
        self._synth.SetOutputToDefaultAudioDevice()
        self._synth.SelectVoice(voice)
        self._speech_on_icon = QtGui.QIcon(os.path.join(constants.ICON_PATH,'./Pictogrammers-Material-Account-voice.png'))
        self._speech_off_icon = QtGui.QIcon(os.path.join(constants.ICON_PATH,'./Pictogrammers-Material-Account-voice-off.png'))
        self._toolbutton.setIcon(self._speech_on_icon)

    @property
    def output(self):
        return self._output
    
    @output.setter
    def output(self,value):
        assert isinstance(value,bool), 'SpeechSynth.output must be boolean value'
        self._output = value
        if value:
            self._toolbutton.setIcon(self._speech_on_icon)
        else:
            self._toolbutton.setIcon(self._speech_off_icon)

    def toggle_output(self):
        self.output = not self.output

    def SpeakAsync(self,string):
        if self._output:
            self._synth.SpeakAsync(string)
    
    def Speak(self,string):
        if self._output:
            self._synth.Speak(string)