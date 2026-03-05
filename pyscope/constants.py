import os
from importlib import resources
import pyscope

ROOT = resources.files(pyscope)
ICON_PATH = os.path.join(ROOT,'icons')

PROFILE_DEFAULT = {
    'InputChannel'   : 'Dev2/ai0',
    'CounterSource'  : 'Dev2/ctr0',
    'TriggerSource'  : 'Dev2/PFI6',
    'TriggerEdge'    : 'Rising',
    'TerminalConfig' : 'Differential',
    'SetRangeIndex'  : 6, # values are [.1,.2,.5,1,2,5,10]
    'StartTime'      : 121,
    'Duration'       : 100,
    'Rate'           : 1e6,
    'Timeout'        : 4,
    'MaxTime'        : 300,
}

PROFILE_PROBE = {
    'InputChannel'   : 'Dev2/ai5',
    'CounterSource'  : 'Dev2/ctr0',
    'TriggerSource'  : 'Dev2/PFI6',
    'TriggerEdge'    : 'Rising',
    'TerminalConfig' : 'Differential',
    'SetRangeIndex'  : 6, # values are [.1,.2,.5,1,2,5,10]
    'StartTime'      : 45,
    'Duration'       : 17,
    'Rate'           : 1e6,
    'Timeout'        : 4,
    'MaxTime'        : 300,
}
