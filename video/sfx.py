import json,numpy as np,wave,subprocess
SR=48000;END=json.load(open('cfg.json'))['F']/30;N=int(END*SR);T=json.load(open('times.json'));W,L=T['W'],T['L'];C=[0]+[x-.09 for x in L[1:]];mix=np.zeros(N);rg=np.random.default_rng(3)
def add(t,x,g):
    i=int(t*SR)
    if i<0:x=x[-i:];i=0
    n=min(len(x),N-i)
    if n>0:mix[i:i+n]+=x[:n]*g
tt=lambda d:np.arange(int(d*SR))/SR
def band(x,lo,hi):
    F=np.fft.rfft(x);f=np.fft.rfftfreq(len(x),1/SR);F*=1/(1+(lo/np.maximum(f,1))**4)/(1+(f/hi)**4);return np.fft.irfft(F,len(x))
nz=lambda d:rg.standard_normal(int(d*SR))
def norm(x):return x/np.max(np.abs(x))
def whoosh(d=.5,lo=250,hi=2600,pk=.35):
    t=tt(d);p=t/d;e=np.where(p<pk,(p/pk)**2.2,((1-p)/(1-pk))**1.8);return norm(band(nz(d),lo,hi)*.6+band(nz(d),lo*2.5,hi*1.8)*.5*p)*e
def click(f=1900,d=.05):t=tt(d);return norm(np.sin(2*np.pi*f*t)*np.exp(-t*160)+band(nz(d),1500,7000)*np.exp(-t*380)*.6)
def knock(f=240,d=.16):t=tt(d);return norm(np.sin(2*np.pi*f*t)*np.exp(-t*45)+.5*np.sin(2*np.pi*f*2.7*t)*np.exp(-t*80)+band(nz(d),400,3000)*np.exp(-t*160)*.5)
def pop(d=.12):t=tt(d);return norm(np.sin(2*np.pi*(420*t+1700*t*t))*np.exp(-t*34))
def tick(f=2600,d=.06):t=tt(d);return norm(band(nz(d),1800,9000)*np.exp(-t*300)+.6*np.sin(2*np.pi*f*t)*np.exp(-t*170))
def thud(d=.45):t=tt(d);return norm(np.sin(2*np.pi*(62*t+22*(1-np.exp(-t*22))/22))*np.exp(-t*9)+band(nz(d),60,500)*np.exp(-t*40)*.4)
def bellr(d=1.3):
    t=tt(d);x=sum(a*np.sin(2*np.pi*f*t)*np.exp(-t*q) for f,a,q in[(1870,1,4),(2510,.6,6),(4320,.35,9),(5900,.2,14)]);return norm(x*(.55+.45*np.abs(np.sin(2*np.pi*13*t)))*np.minimum(1,t*200)*np.exp(-t*1.6))
# room tone, slow swell
b=band(rg.standard_normal(N),50,420);mix+=norm(b)*.012*(1+.25*np.sin(np.arange(N)/SR*.9))
def step(q):t=tt(.12);return norm(band(nz(.12),120,900)*np.exp(-t*55)+.5*np.sin(2*np.pi*q*t)*np.exp(-t*60))
def suck(d=.4):t=tt(d);return norm(np.sin(2*np.pi*(300*t+500*t*t))*np.exp(-((t-d*.6)/.12)**2)*.6+band(nz(d),500,3200)*(t/d)**2*np.minimum(1,(d-t)*30))
def scratch(d=.5):t=tt(d);return norm(band(nz(d),1800,5200)*(.35+.65*np.abs(np.sin(t*34)))*np.sin(np.pi*t/d)**.5)
def bubble(d=.12):t=tt(d);return norm(np.sin(2*np.pi*(260*t+1800*t*t))*np.exp(-t*30))
def rain(d):t=tt(d);return norm(band(nz(d),900,4200)*np.minimum(1,t*4)*np.minimum(1,(d-t)*2.5))
c=json.load(open('cfg.json'));END=c['F']/30;S=list(map(float,open('t.txt').read().split()));VO=L[c['recap']]-.1;CTA=L[-1]-.02
import re as R_
TR=['cut']+R_.findall(r"tr:'(\w+)'",open('scenes.js').read())
def base():
    add(0,whoosh(1.6,150,900,.5),.05)
    for k,x in enumerate(S[1:],1):
        if TR[k]=='cut':add(x,thud(.4),.24)
        elif TR[k]=='zoom':add(x-.3,suck(.36),.10);add(x,thud(.4),.16)
        else:add(x-.14,whoosh(),.17)
    add(VO-.07,whoosh(.6,150,1300,.4),.11)
    for i in range(6):add(VO+.25+i*.09,tick(1500+60*i),.07)
    add(CTA,pop(),.16);add(CTA,bellr(.9),.07)
def save(p,x):
    w=wave.open(p,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((np.clip(x,-1,1)*32767).astype('<i2').tobytes());w.close()

base();exec(open("fx.py").read());save("audio/sfx.wav",mix)
subprocess.run("ffmpeg -y -v error -i audio/vo2.wav -i audio/sfx.wav -filter_complex \"[0]aresample=48000,loudnorm=I=-15:TP=-2,aresample=48000,apad[v];[1]volume=1.0[s];[v][s]amix=2:duration=shortest:normalize=0,alimiter=limit=0.84:level=0,aresample=48000[o]\" -map \"[o]\" -t %.3f audio/mix.wav"%END,shell=True,check=True)