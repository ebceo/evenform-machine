# human voice: pt.py VOICE  -> audio/vo.wav + audio/lines.json, one take per line, best of three by length
NT=2
import sys,json,numpy as np,soundfile as sf,torch
from pocket_tts import TTSModel
torch.set_num_threads(2);m=TTSModel.load_model();S=json.load(open('script.json'));v=sys.argv[1];out='audio/' + (sys.argv[2] if len(sys.argv)>2 else 'vo')
st=m.get_state_for_audio_prompt(v);sr=m.sample_rate;O=[];L=[];t=0
for i,x in enumerate(S):
    c=[]
    for k in range(NT):
        torch.manual_seed(10*i+k);a=m.generate_audio(st,x).numpy();q=np.where(np.abs(a)>.012)[0];c.append(a[max(0,q[0]-480):q[-1]+1400])
    a=sorted(c,key=len)[0];a=a/np.sqrt(np.mean(a[np.abs(a)>.02]**2))*.09;n=240;a[:n]*=np.linspace(0,1,n);a[-n:]*=np.linspace(1,0,n)
    L.append(dict(i=i,text=x,start=round(t,3),dur=round(len(a)/sr,3)));g=np.zeros(int(.12*sr),a.dtype);O+=[a,g];t+=(len(a)+len(g))/sr
y=np.concatenate(O);sf.write(out+'.wav',np.clip(y,-1,1),sr,subtype='PCM_16');json.dump(L,open('audio/lines.json','w'));print(v,round(t,1),[l['dur'] for l in L])
