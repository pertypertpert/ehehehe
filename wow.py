import numpy as np
import soundfile as sf
import math
import pygame

pi=np.pi
data, sr= sf.read("aud.mp3",dtype="int16")
data=data
if len(data[0])==2:
    a=np.hsplit(data,2)
    #left channel
    l=a[0].flatten()
    sigfftl=np.fft.rfft(l)
    sigfftfreql=np.fft.rfftfreq(len(l),d=1/sr)

    #smooth cutoff generator
    cutoff_begin=800
    max_amplitude_begin=1000
    max_amplitude_end=1500
    cutoff_end=1700

    mask=np.zeros(len(sigfftfreql))
    smootheningindices=(sigfftfreql>=cutoff_begin) & (sigfftfreql<max_amplitude_begin)
    mask[smootheningindices]=np.sin(((sigfftfreql[smootheningindices]-cutoff_begin)/(max_amplitude_begin-cutoff_begin))*(np.pi/2)) 
    smootheningindices=(sigfftfreql>=max_amplitude_end) & (sigfftfreql<cutoff_end)
    mask[smootheningindices]=np.sin((pi/2)+((sigfftfreql[smootheningindices]-max_amplitude_end)/(cutoff_end-max_amplitude_end))*(pi/2))

    #make band pass
    smootheningindices=(sigfftfreql>=max_amplitude_begin) & (sigfftfreql<=max_amplitude_end)
    mask[smootheningindices]=1
    sigfftl*=mask

    laudsig=np.fft.irfft(sigfftl)
    peak=np.max(np.abs(laudsig))

    laudsignorm=laudsig/peak

    sf.write("eheh.wav",laudsignorm,sr)




