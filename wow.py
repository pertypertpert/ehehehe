import numpy as np
import soundfile as sf
import math
import pygame

pi=np.pi
data, sr= sf.read("aud.mp3",dtype="int16")

def audio_from_channel(channel:np.ndarray,max_amplitude_begin,max_amplitude_end):

    if max_amplitude_end<max_amplitude_begin:
        raise ValueError
    
    l=channel.flatten()
    sigfftl=np.fft.rfft(l)
    sigfftfreql=np.fft.rfftfreq(len(l),d=1/sr)

    #smooth cutoff generator
    ar=max_amplitude_end-max_amplitude_begin
    cutoff_begin=max(max_amplitude_begin-ar/10,0)
    cutoff_end=max_amplitude_end+ar/10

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
    return laudsignorm

if len(data[0])==2:
    a=np.hsplit(data,2)
    
    laudsignorm=audio_from_channel(a[0],30,600)
    raudsignorm=audio_from_channel(a[1],30,600)
    audsig=np.column_stack((laudsignorm,raudsignorm))
    sf.write("eheh.wav",audsig,sr)




