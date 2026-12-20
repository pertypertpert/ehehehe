import numpy as np
import soundfile as sf
import math
from pathlib import Path
import shutil
from threading import Thread
import sounddevice as sd
import pygame
import ui_elements

pi=np.pi
data, sr= sf.read("aud.mp3",dtype="int16")
win=pygame.display.set_mode((1500,500))
run=True

#inits
pygame.font.init()
f=pygame.font.SysFont("Verdana",100)


#globals
storedffts=dict()
fn=0
stream=None
n=60
lrmat=np.array([1,1],dtype=np.float32)
dv=0
left=0
right=0
firstbuild=True
segleft=0
segright=0
audls=[]
channels=[]
drawlist=[]
sliderlist=[]
asb=False
amps=np.ones(n,dtype=np.float32)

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
    n1=np.searchsorted(sig,18000)
    print(n1)
    divs=math.floor((sig[n1]-sig[0])/n)
    valprev=sig[0]
    for i in range(n):
        l.append((valprev,valprev+divs))
        valprev+=divs
    print(l)
    return l

def segment(s1,s2):
    #Builds segment with 100ms leading/trailing leeway
    leeway=int(0.1*sr)
    typ=0
    if s2+leeway>len(left)-1:
        l,r=left[s1-leeway:len(left)-1],right[s1-leeway:len(right)-1]
        typ=1
    elif s1==0:
        l,r=left[s1:s2+leeway],right[s1:s2+leeway]
        typ=2
    else:
        l,r=left[s1-leeway:s2+leeway],right[s1-leeway:s2+leeway]
        typ=3

    #r2 for opening curve
    r2=np.sin(((np.arange(leeway).astype(np.float32))/leeway)*(np.pi/2))
    r2=np.pad(r2,(0,len(l)-leeway),constant_values=1)
    r2=r2.reshape(-1,1)

    #r3 for closing curve
    r3=np.cos((np.arange(leeway).astype(np.float32)/leeway)*(np.pi/2))
    r3=np.pad(r3,(len(l)-leeway,0),constant_values=1)
    r3=r3.reshape(-1,1)

    #choosing values
    if typ==1:
        l,r=l*r2,r*r2
    if typ==2:
        l,r=l*r3,r*r3
    if typ==3:
        l,r=l*r2*r3,r*r2*r3
    return (l,r)

def divgen_worker(div,divindex,segleft,segright):
    l,r=audio_from_channel(segleft,div[0],div[1]),audio_from_channel(segright,div[0],div[1])
    audsig=np.column_stack((l,r))
    np.save(f"tempo//{divindex}",audsig)


def genaudir(divs:list,segleft,segright):
    global sr

    if Path("tempo").exists():
        shutil.rmtree("tempo")
    Path("tempo").mkdir()
    firstdiv=True
    if firstbuild:
        runningthreads=[]
        for i in range(len(divs)):
            #build cache with first div
            #The lion doesn't concern himself with thread safety
            div=divs[i]
            if firstdiv:
                divgen_worker(div,0,segleft,segright)
                firstdiv=False
            else:
                t=Thread(target=divgen_worker,args=(div,i,segleft,segright,))
                runningthreads.append(t)
                t.start()
        for thread in runningthreads:
            thread.join()
    else:
        #Revert to slower but safer segment generation once initial seggen is complete
        #The lion was forced to care about thread safety :(
        for i in range(len(divs)):
            div=divs[i]
            divgen_worker(div,i,segleft,segright)
        mixer_build()


def callback(outdata,frames,time,status):
    global fn
    ch=np.zeros((512,2),dtype=np.float32)
    for i in range(len(channels)):
        ch+=(channels[i][fn*512:(fn+1)*512])*amps[i]*lrmat
    outdata[:]=ch
    fn+=1


def mixer_build():
    global firstbuild,stream
    for i in range(n):
        a=np.load(f"tempo//{i}.npy").astype(np.float32)
        ma=np.max(a)
        if ma>0:
            a=a/ma
        if firstbuild:
            channels.append(a)
        else:
            r=channels[i].shape[0]
            leeway_length=int(0.1*sr)

            numv=np.linspace(0,np.pi/2,leeway_length)
            fadeout=np.cos(numv)
            fadein=np.sin(numv)

            faded=channels[i][-leeway_length:]*fadeout[:,None]+a[i][:leeway_length]*fadein[:,None]
            channels[i]=np.concatenate((channels[i][0:-leeway_length],faded,a[leeway_length:]),axis=0)

    dv=100*(channels[0].shape[0]/data.shape[0])
    print(f"a{dv} %")
    if firstbuild:
        stream=sd.OutputStream(samplerate=sr,blocksize=512,channels=2,callback=callback,dtype='float32')
        stream.start()

def ui_init():
    xax=10
    f=pygame.font.SysFont("Verdana",8)
    for i in range(len(divs)):
        a=ui_elements.Slider(win,(xax,10),(10,300))
        r=f.render(f"{int(divs[i][0])}",True,(0,255,0))
        r2=f.render(f"{int(divs[i][1])}",True,(0,255,0))
        drawlist.append((r,(xax,310)))
        drawlist.append((r2,(xax,320)))
        sliderlist.append(a)
        xax+=25

if data.shape[1]==2:
    a=np.hsplit(data,2)
    divs=gendivs(n)
    left=a[0]
    right=a[1]
    segstart=0
    segend=sr*20
    seg=segment(segstart,segend)
    segleft=seg[0]
    segright=seg[1]
    genaudir(divs,segleft,segright)
else:
    print("please input stereo audio")

mixer_build()
firstbuild=False
ui_init()
lr=ui_elements.Slider(win,(10,400),(300,50),Horizontal=True)
lr.currval=150

segstart+=sr*20
segend+=sr*20
seg=segment(segstart,segend)
segbuildthread=Thread(target=genaudir,args=(divs,seg[0],seg[1],))
segbuildthread.start()

while run:
    for event in pygame.event.get():
        if event.type==pygame.QUIT:
            run=False
    win.fill((0,0,0))
    m=pygame.mouse.get_pressed()
    mp=pygame.mouse.get_pos()
    for drawable in drawlist:
        win.blit(drawable[0],drawable[1])
    toc=False
    for i in range(len(sliderlist)):
        slider:ui_elements.Slider=sliderlist[i]
        lr.draw()
        slider.draw()
        if m[0]:
            t=slider.touching()
            lt=lr.touching()
            if t:
                m=(f"{int(divs[i][0])}-{int(divs[i][1])}Hz :{int(slider.retval()*100)}")
                r=pygame.Rect(mp[0],mp[1],200,100)
                toc=True
            if lt:
                rvl=lr.retval()
                if rvl>0.5:
                    lrmat[0]=1-rvl
                    lrmat[1]=rvl
                else:
                    lrmat[0]=1-rvl
                    lrmat[1]=rvl
                print(lrmat)

        rv=slider.retval()
        amps[i]=rv
        if toc:
            print(m)
        
    if not segbuildthread.is_alive() and not asb:
        segstart+=sr*20
        segend+=sr*20
        if segstart<=data.shape[0] and dv<=100:
            seg=segment(segstart,segend)
            segbuildthread=Thread(target=genaudir,args=(divs,seg[0],seg[1],))
            segbuildthread.start()
        else:
            asb=True
    pygame.display.update()

pygame.quit()
shutil.rmtree("tempo")




