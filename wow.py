import numpy as np
import soundfile as sf
import math
from pathlib import Path
import shutil
from threading import Thread
import pygame

pi=np.pi
data, sr= sf.read("aud.mp3",dtype="int16")

#globals (for audio_from_channel)
storedffts=dict()

def audio_from_channel(channel:np.ndarray,max_amplitude_begin,max_amplitude_end):

    if max_amplitude_end<max_amplitude_begin:
        raise ValueError
    
    l:np.ndarray=channel.flatten()
    #avoid unnecessary ffts O(1)

    h=hash(l.tobytes())
    if str(h) in storedffts:
        sigfftl=storedffts[str(h)]["transform"].copy()
        sigfftfreql=storedffts[str(h)]["freq"].copy()
    else:
        a=np.fft.rfft(l)
        afreq=np.fft.rfftfreq(len(l),d=1/sr)
        storedffts[str(h)]={"transform":a,"freq":afreq}
        sigfftfreql=afreq.copy()
        sigfftl=a.copy()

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

def gendivs(n):
    global sr
    l=[]
    a=np.hsplit(data,2)
    sig=np.fft.rfftfreq(len(a[0]),1/sr)
    n1=np.searchsorted(sig,1000)
    print(n1)
    divs=math.floor((sig[n1]-sig[0])/n)
    valprev=sig[0]
    for i in range(n):
        l.append((valprev,valprev+divs))
        valprev+=divs
    print(l)
    return l

def genaudir(divs:list,lchannel,rchannel):
    def divgen_worker(info):
        pass
    global sr
    if Path("tempo").exists():
        shutil.rmtree("tempo")
    Path("tempo").mkdir()

    for div in divs:
        l,r=audio_from_channel(lchannel,div[0],div[1]),audio_from_channel(rchannel,div[0],div[1])
        audsig=np.column_stack((l,r))
        sf.write(f"tempo//{divs.index(div)}.wav",audsig,sr)




if len(data[0])==2:
    a=np.hsplit(data,2)
    #audsig=np.column_stack((laudsignorm,raudsignorm))
    divs=gendivs(10)
    genaudir(divs,a[0],a[1])
    #sf.write("eheh.wav",audsig,sr)
else:
    print("please input stereo audio")




