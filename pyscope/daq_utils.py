import os, sys, warnings
import numpy as np
import nidaqmx as daq
import pyvisa
from pyscope import showWarning, playWarningBeep

import time

local_system = daq.system.System()
try:
    local_system.devices.device_names
    daq_available = True
except:
    daq_available = False

def enforce_port_format(port):
    if port[0] != '/':
        port = '/'+port
    return port

if daq_available:


    def record(*,rate,start,nSamples,portAI,ctrIn,portAqc,edge,voltageRange,terminalConfig,timeout,stopCollectionEvent):
        
        # start and end in ms
        if start is None:
            start = 0
        if timeout is None:
            timeout = 10

        init_delay = start/1000

        # putting port names in correct format for nidaqmx to recognize
        ctrIn = enforce_port_format(ctrIn)
        portAqc = enforce_port_format(portAqc)
        portAI = enforce_port_format(portAI)

        edge = daq.constants.Edge.RISING if (edge == "Rising") else daq.constants.Edge.FALLING

        match terminalConfig:
            case "Default":
                terminalConfig = daq.constants.TerminalConfiguration.DEFAULT
            case "Differential":
                terminalConfig = daq.constants.TerminalConfiguration.DIFF
            case "Pseudo-diff.":
                terminalConfig = daq.constants.TerminalConfiguration.PSEUDO_DIFF
            case "RSE":
                terminalConfig = daq.constants.TerminalConfiguration.RSE
            case "NRSE":
                terminalConfig = daq.constants.TerminalConfiguration.NRSE
            case _:
                raise RuntimeError("Unexpected terminal configuration")


        task_timing = daq.task.Task('counter') # counter for timing read
        co2 = task_timing.co_channels.add_co_pulse_chan_freq(ctrIn,units=daq.constants.FrequencyUnits.HZ,
                                                             idle_state=daq.constants.Level.LOW,initial_delay=init_delay,
                                                             freq=rate,duty_cycle=.5)
        task_timing.timing.cfg_implicit_timing(sample_mode=daq.constants.AcquisitionType.CONTINUOUS,samps_per_chan=1000) # watch here
        task_timing.triggers.start_trigger.cfg_dig_edge_start_trig(portAqc,trigger_edge=edge)

        task_analog = daq.task.Task('analog in') # ai channel for reading data
        ai = task_analog.ai_channels.add_ai_voltage_chan(portAI,min_val=-voltageRange,max_val=voltageRange,units=daq.constants.VoltageUnits.VOLTS,
                                                         terminal_config=terminalConfig)
        task_analog.timing.cfg_samp_clk_timing(rate=rate,source=ctrIn+'InternalOutput',active_edge=daq.constants.Edge.RISING,
                                               sample_mode=daq.constants.AcquisitionType.FINITE,samps_per_chan=nSamples)


        try:
            task_timing.start()
            task_analog.start()


            # it takes roughly .2 seconds or so to get here

            interrupted = False # need to subtract the loop time from the timeout
            timedOut    = False
            start_time  = time.time()
            # this loop allows the read task to be interrupted because task.read is a blocking call
            while True:
                if task_analog.in_stream.avail_samp_per_chan == nSamples:
                    break
                if (time.time()-start_time)>timeout:
                    interrupted = True
                    timedOut = True
                    break
                if stopCollectionEvent.is_set():
                    interrupted = True
                    stopCollectionEvent.clear()
                    break

            if not interrupted:
                data = np.array(task_analog.read(daq.constants.READ_ALL_AVAILABLE,timeout=1)) # this should only occur if there are enough samples in the buffer
            else: # timed out or interruption
                data = None
            # data = np.array(task_analog.read(nSamples,timeout=timeout))

            task_timing.stop()
            task_analog.stop()
        except:
            data = None # signifier to tell emitter to give pause signal
            interrupted = True
            timedOut = True
            showWarning('Task could not acquire data')
        finally:
            task_timing.close()
            task_analog.close()

        return data, interrupted, timedOut
    
    def uploadProbeData(showProbe):

        fsmp = 625_000 # sample rate
        dt = 1/fsmp      # time step

        ms = round(.001/dt) # integer corresponding to number of samples for 1ms

        V_fin = 9.995 if showProbe else 0 # final voltage for aligning probe


        # x value cannot be more than 16299
        # y value is in range -10,9.995 >> as integer it is between -2048 and 2047
        # y range can be changed with AMPL command
        data = np.array([
            [0       , V_fin],
            [1       , 0    ],
            [2*ms    , 0    ],
            [2*ms+1  , 3    ],
            [17*ms   , 3    ],
            [17*ms+1 , 0    ],
            [22*ms   , 0    ],
            [22*ms+1 , V_fin],
        ],dtype=np.float64)



        N_vert = data.shape[0]
        data = data.flatten(order='C') # interleave data
        data[1::2] *= (1<<11)/10 # convert data to 12 bit signed integer for SRS

        data = np.round(data).astype(np.int16)
        check_sum = np.sum(data,dtype=np.int16) # dtype is necessary to restrict output to 16 bit signed integer
        raw_data = np.concatenate((data,[check_sum])).tobytes()


        GPIB_addr = "GPIB0::20::INSTR"

        rm = pyvisa.ResourceManager()
        try:
            srs345 = rm.open_resource(GPIB_addr)

            srs345.write(f"AMPL 1.00E+1VP;FSMP {fsmp:d};FUNC5;MTYP5;MENA1")
            status = srs345.query(f"LDWF?1,{N_vert:d}")
            # print(status)
            if status == '1':
                raise RuntimeError()
            srs345.write_raw(raw_data)

        except Exception as e:
            playWarningBeep()
            if isinstance(e,pyvisa.errors.VisaIOError):
                if e.error_code == pyvisa.errors.StatusCode.error_resource_not_found:
                    showWarning("Resource not found")
                else:
                    showWarning("Error encountered in probe waveform upload")
                    srs345.close()
            else:
                raise e

    def uploadSRSParameters(address,amplitude,frequency):
        if (amplitude is None) and (frequency is None):
            playWarningBeep()
            showWarning("SRS uploading no parameters")
            return


        rm = pyvisa.ResourceManager()
        try:
            srs345 = rm.open_resource(address)
            if amplitude is not None:
                srs345.write(f"AMPL {amplitude:E}VP")
            if frequency is not None:
                srs345.write(f"FREQ {frequency:E}")
        except Exception as e:
            playWarningBeep()
            if isinstance(e,pyvisa.errors.VisaIOError):
                if e.error_code == pyvisa.errors.StatusCode.error_resource_not_found:
                    showWarning("Resource not found")
                else:
                    showWarning("Error encountered in probe waveform upload")
                    srs345.close()


    def uploadSRSCommand(address,command):
        rm = pyvisa.ResourceManager()
        try:
            srs345 = rm.open_resource(address)
            srs345.write(command)
        except Exception as e:
            playWarningBeep()
            if isinstance(e,pyvisa.errors.VisaIOError):
                if e.error_code == pyvisa.errors.StatusCode.error_resource_not_found:
                    showWarning("Resource not found")
                else:
                    showWarning("Error encountered in probe waveform upload")
                    srs345.close()

    def uploadWW2571A_gaussian(*,frequency:float,duration:float,sigma:float,delay:float):
        
        PAD = 2
        nSamples   = round(duration*frequency)
        
        ts         = np.arange(nSamples)/frequency
        data       = np.pad(np.exp(-.5*( (ts-ts[-1]/2)/sigma )**2),PAD)

        N_data = len(data)
        n_extra = (4 - (N_data%4))%4
        data = np.concatenate((data,np.zeros(n_extra))) # length of data must be a multiple of 4

        data_bin   = (np.round(data*(2**15-1))+0x8000).astype(np.uint16) # 0x8000 shift is zero point, values less than are negative voltages
        data_bytes = data_bin.tobytes()
        
        N_data = len(data)
        N_bytes = 2*N_data # data is sent in 2 byte words

        rm = pyvisa.ResourceManager()

        # *IDN? should return 'Tabor Electronics,WW2571A,0,2.0'
        # *OPT? should return 2
        try:
            # possibly loop through devices to find the correct address
            # at the moment, address can be retrieved from os.environ['WW2571A_ADDR']
            address = os.environ['WW2571A_ADDR']
            dev = rm.open_resource(address)
            dev.baud_rate = 115200
            dev.write_termination = '\n'

            dev.write( '*CLS') # clears any errors in principle # I don't think this does what it sounds like it does
            dev.write( '*RST')

            idn = dev.query('*IDN?')
            opt = dev.query('*OPT?')

            dev.write(f':INIT:CONT OFF;:TRIG:GATE OFF;:TRIG:BURS OFF;:TRIG:DEL ON;:TRIG:DEL:TIME {delay:E}')
            dev.write( ':FUNC:MODE USER')
            dev.write( ':OUTP ON')
            # dev.write( ':VOLT 1.00') # TODO need to debug this
            dev.write(f':FREQ:RAST {frequency:e}')


            # need to write data in batches
            dev.flush(pyvisa.constants.BufferOperation.discard_receive_buffer)
            err = dev.query(f':TRAC:DEF 1,{N_data:d};:TRAC:SEL 1;:SYST:ERR?')
            # print(err.encode('utf-8'))
            # err will be '0\n' if all goes well
        
            # write binary data
            header = '#'+str(len(str(N_bytes)))+str(N_bytes)
            dev.flush(pyvisa.constants.BufferOperation.discard_receive_buffer)
            dev.write_raw(f':TRAC:DATA {header}\n'.encode('utf-8'))
            # wait for instrument to signal ready to receive
            ret = dev.read_bytes(1) # read without termination character
            # ret = dev.read_raw(1) # this will actually read 2 bytes because it expects a termination
            i = 0
            chunk_size = 1000
            while i<N_bytes:
                chunk = slice(i,min(i+chunk_size,N_bytes),None)
                dev.write_raw(data_bytes[chunk])
                i += chunk_size

            err = dev.query(':SYST:ERR?')
        
        except Exception as e:
            print(e) # I am not sure if this actually resolves errors, I think the visa library may have its own error handler
            playWarningBeep()
            if isinstance(e,pyvisa.errors.VisaIOError):
                if e.error_code == pyvisa.errors.StatusCode.error_resource_not_found:
                    warnings.warn("Resource not found")
                else:
                    warnings.warn("Error encountered in probe waveform upload")
                    dev.close()
                    rm.close()



else:
    # def record(*,start,rate,nSamples,**kwargs):
        
    #     # for debugging
    #     time.sleep(1)
    #     ts = np.arange(nSamples)*1000/rate + start
    #     return np.sin(2*np.pi*.1*ts) + np.random.randn(nSamples)*.05
    

    def record(*,start,rate,nSamples,stopCollectionEvent,**kwargs):
        
        # for debugging
        time.sleep(2)
        t = time.time()

        A = np.sin(t/5)**12        
        ts = np.arange(nSamples)*1000/rate + start
        mean = np.mean(ts)
        interrupted = stopCollectionEvent.is_set()
        if interrupted:
            stopCollectionEvent.clear()

        return 8*A*np.exp(-.5*((ts-mean)/2)**2)+.2 + np.random.randn(nSamples)*.05, interrupted, False
    
    def uploadProbeData(showProbe):
        print(f"Probe is {"shown" if showProbe else "not shown"}")

    def uploadSRSParameters(address, amplitude, frequency):

        if amplitude is not None:
            print(f"Writing \"AMPL {amplitude:E};")
        if frequency is not None:
            print(f"FREQ {frequency:E};\" to address {address:s}")

    def uploadSRSCommand(address,command):
        print(f"Writing: {command} to {address}")

    def uploadWW2571A_gaussian(*,frequency:float,duration:float,sigma:float,delay:float):
        address = "ASRL3::INSTR"
        print(f"Uploading\naddr: {address}\nfreq: {frequency:E}\ndur:  {duration:f}\nsig:  {sigma:f}\ndel:  {delay:f}")




# function [status,msg] = ww2571a_upload_bin_file_fn(file,address,freq)

# % address  : character string representing visa resource name (default is 'ASRL3::INSTR')

# % file points to binary file
# % this file is the result of ArbConnections Wave composer save waveform as -> *.wav
# % the data is stored in little endian format and the final amplitude must be shifted by 0x8000
# fid = fopen(file);
# data = cast(fread(fid),'uint16');
# data = reshape(data,2,[]);
# amp = reshape(data(1,:) + data(2,:)*0x0100,[],1);

# %%%%%% Preparing Binary Data to send

# % turn floating point numbers to integers to send to ww2571a


# N_pts = length(amp);

# [~,~,endian] = computer;
# % assuming column
# % shift of 0x8000 is because the 0 point of the voltage is set at 2^15 = round( (2^16-1)/2 )
# bamp = typecast(amp+0x8000,'uint8'); % amp is a 12 bit number so expect 2 bytes
# bamp = reshape(bamp,2,N_pts);
# if strcmp(endian,'B')
#     bamp = flipud(bamp); % flip bytes if data is Big Endian
# end

# data = bamp;
# data = reshape(data,[],1).';
# % data is now a sequence of bytes that are ready to be sent to the tabor

# % save('byte_sequence.mat','data')
# vr = visadev(address);

# vr.BaudRate = 115200; %%%% very important

# idn = writeread(vr,'*IDN?');
# opt = writeread(vr,'*OPT?');


# if ~strcmp(idn,'Tabor Electronics,WW2571A,0,2.0')
#     % return with error
#     status = 0;
#     msg = sprintf('IDN query returned %s',idn);
#     clear vr
#     return
# end

# if ~strcmp(opt,'2')
#     % return with error
#     status = 0;
#     msg = sprintf('OPT query returned %s instead of 2',opt);
#     clear vr
#     return
# end


# %
# % *RST
# % :INIT:CONT OFF; :TRIG:GATE OFF;: TRIG:BURS OFF
# % :FUNC:MODE USER
# % :OUTP ON
# % :FREQ:RAST 1.000000000e8
# % :TRAC:DEF 1,300004;:TRAC:SEL 1
# %

# writeline(vr,'*RST');
# writeline(vr,':FUNC:MODE USER');
# writeline(vr,':INIT:CONT OFF;:TRIG:GATE OFF;:TRIG:BURS OFF');
# writeline(vr,':OUTP ON');
# err = writeread(vr,':SYST:ERR?');

# if ~strcmp(err,'0')
#     % something went wrong
#     status = 0;
#     msg = 'Output command sequence error';
#     clear vr
#     return
# end

# freq_str = sprintf('%.9E',freq);
# freq_str = strrep(freq_str,'E+0','E+');

# writeline(vr,sprintf(':FREQ:RAST %s',freq_str));

# err = writeread(vr,sprintf(':TRAC:DEF 1,%d;:TRAC:SEL 1;:SYST:ERR?',N_pts));
# if ~strcmp(err,'0')
#     % something went wrong
#     status = 0;
#     msg = 'Trace definition error';
#     clear vr
#     return
# end

# n_bytes = length(data);
# s = sprintf('%d',n_bytes);
# n_hdr = length(s);
# % #570040 means number of bytes is 5 characters long, and number of bytes is 70040
# hdr = sprintf(':TRAC:DATA #%d%s',n_hdr,s);

# writeline(vr,hdr);
# [~] = read(vr,1,'uint8'); %%%% also very important; must read one byte to make not freeze

# packet_sz = 640; % this is maximum packet size that Matlab uses; can't be changed
# % n_packets = ceil(70040/packet_sz);
# n_packets = ceil(n_bytes/packet_sz);

# % must manually loop through packets to prevent program freezing
# for ii = 1:n_packets
#     i_s = (ii-1)*packet_sz + 1;
#     i_e = ii*packet_sz;
#     if i_e < n_bytes
#         write(vr,data(i_s:i_e),'uint8');
#     else
#         write(vr,data(i_s:end),'uint8');
#     end

# end
# err = writeread(vr,':SYST:ERR?'); % final confirmation
# if ~strcmp(err,'0')
#     % something went wrong
#     status = 0;
#     msg = 'Final system confirmation error';
#     clear vr
#     return
# end

# status = 1;
# msg = '';
# clear vr
# end
