import numpy as np
import soundfile as sf
import math
from pathlib import Path
import shutil
from threading import Thread
import pygame
import ui_elements

pi=np.pi
data, sr= sf.read("aud.mp3",dtype="int16")

#globals (for audio_from_channel)
storedffts=dict()
left=0
right=0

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
    n1=np.searchsorted(sig,10000)
    print(n1)
    divs=math.floor((sig[n1]-sig[0])/n)
    valprev=sig[0]
    for i in range(n):
        l.append((valprev,valprev+divs))
        valprev+=divs
    print(l)
    return l

def divgen_worker(div):
    global left,right
    l,r=audio_from_channel(left,div[0],div[1]),audio_from_channel(right,div[0],div[1])
    audsig=np.column_stack((l,r))
    sf.write(f"tempo//{divs.index(div)}.wav",audsig,sr)


def genaudir(divs:list):
    global sr

    if Path("tempo").exists():
        shutil.rmtree("tempo")
    Path("tempo").mkdir()

    runningthreads=[]
    for div in divs:
        t=Thread(target=divgen_worker,args=(div,))
        runningthreads.append(t)
        t.start()
    for thread in runningthreads:
        thread.join()




if len(data[0])==2:
    a=np.hsplit(data,2)
    n=10
    divs=gendivs(n)
    left=a[0]
    right=a[1]
    genaudir(divs)
else:
    print("please input stereo audio")


win=pygame.display.set_mode((900,500))
run=True

#to play audio files
pygame.mixer.init()

channels=[]
for i in range(n):
    channels.append(pygame.mixer.Sound(f"tempo//{i}.wav"))

audls=[]
for auds in channels:
    auds:pygame.mixer.Sound
    auds.play()
    audls.append(auds)


xax=10
sliderlist=[]
for div in divs:
    a=ui_elements.Slider(win,(xax,100),(50,300))
    sliderlist.append(a)
    xax+=100

while run:
    for event in pygame.event.get():
        if event.type==pygame.QUIT:
            run=False
    win.fill((0,0,0))
    m=pygame.mouse.get_pressed()
    for i in range(len(sliderlist)):
        slider:ui_elements.Slider=sliderlist[i]
        slider.draw()
        if m[0]:
            slider.touching()
        rv=slider.retval()
        audls[i].set_volume(rv)
    pygame.display.update()

pygame.quit()
shutil.rmtree("tempo")




