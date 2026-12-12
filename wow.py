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
win=pygame.display.set_mode((900,500))
run=True

#inits
pygame.font.init()
f=pygame.font.SysFont("Verdana",100)


#globals
storedffts=dict()
left=0
right=0
segleft=0
segright=0
audls=[]
channels=[]
drawlist=[]
sliderlist=[]

#standby screen
win.fill((255,0,0))
txt=f.render("Please Stand By",True,(255,255,255))
win.blit(txt,(50,100))
pygame.display.update()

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
    small=sigfftl[0:np.searchsorted(sigfftfreql,cutoff_end)]
    laudsig=np.fft.irfft(small,len(channel)).astype(np.int16)
    return laudsig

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


def segment(s1,s2):
    if s2>(len(left)-1):
        return (left[s1:len(left)-1],right[s1:len(right)-1])
    return (left[s1:s2],right[s1:s2])

def divgen_worker(div,divindex):
    global segleft,segright
    l,r=audio_from_channel(segleft,div[0],div[1]),audio_from_channel(segright,div[0],div[1])
    audsig=np.column_stack((l,r))
    np.save(f"tempo//{divindex}",audsig)


def genaudir(divs:list):
    global sr

    if Path("tempo").exists():
        shutil.rmtree("tempo")
    Path("tempo").mkdir()
    firstdiv=True
    runningthreads=[]
    for i in range(len(divs)):
        #build cache with first div
        div=divs[i]
        if firstdiv:
            divgen_worker(div,0)
            firstdiv=False
        else:
            t=Thread(target=divgen_worker,args=(div,i,))
            runningthreads.append(t)
            t.start()
    for thread in runningthreads:
        thread.join()

def mixer_build():
    pygame.mixer.init(frequency=sr)
    for i in range(n):
        channels.append(pygame.sndarray.make_sound(np.load(f"tempo//{i}.npy")))
    for auds in channels:
        auds:pygame.mixer.Sound
        auds.play()
        audls.append(auds)

def ui_init():
    xax=10
    f=pygame.font.SysFont("Verdana",8)
    for i in range(len(divs)):
        a=ui_elements.Slider(win,(xax,10),(20,300))
        r=f.render(f"{int(divs[i][0])}",True,(0,255,0))
        r2=f.render(f"{int(divs[i][1])}",True,(0,255,0))
        drawlist.append((r,(xax,310)))
        drawlist.append((r2,(xax,320)))
        sliderlist.append(a)
        xax+=30


if len(data[0])==2:
    a=np.hsplit(data,2)
    n=25
    divs=gendivs(n)
    left=a[0]
    right=a[1]
    seg=segment(0,sr*20)
    segleft=seg[0]
    segright=seg[1]
    genaudir(divs)
else:
    print("please input stereo audio")

mixer_build()
ui_init()

while run:
    for event in pygame.event.get():
        if event.type==pygame.QUIT:
            run=False
    win.fill((0,0,0))
    m=pygame.mouse.get_pressed()
    for drawable in drawlist:
        win.blit(drawable[0],drawable[1])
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




