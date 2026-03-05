# Pyscope
An oscilloscope program intended for use with a National Instruments DAQ card which is specialized for use in the Quantum Information and Control Group lab at the University of Arizona.

# Installation

First install the dependencies with
```
python -m pip install -r requirements.txt
```

The application is structured as a python package which can be called as `python -m pyscope`

# Usage

The program allows the user to read data from an analog input and presents the data in a way that is familiar to the interface of a simple oscilloscope. The program is designed for use in the Quantum Information and Control Group lab at the University of Arizona, but it can be modified for use in other situations.

# Acknowledgements

This software uses PySide6 and Qt, available under the LGPLv3 license (https://www.gnu.org/licenses/lgpl-3.0.html) from The Qt Company.