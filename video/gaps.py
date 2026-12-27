import json,wave,sys,numpy as np
gap=json.loads(sys.argv[1]);w=wave.open('audio/vo.wav');sr=w.getframerate();x=np.frombuffer(w.readframes(w.getnframes()),'<i2');L=json.load(open('audio/lines.json'));W=json.load(open('audio/vo.words.json'));S=json.load(open('script.json'))
assert not any('sh' in l for l in L)
cuts=[0]+[int((l['start']-.05)*sr) for l in L[1:]]+[len(x)];out=[];sh=[0]
for i in range(len(L)):
    out+=[x[cuts[i]:cuts[i+1]],np.zeros(int(gap[i]*sr),'<i2')];sh.append(sh[-1]+gap[i])
y=np.concatenate(out);o=wave.open('audio/vo2.wav','wb');o.setnchannels(1);o.setsampwidth(2);o.setframerate(sr);o.writeframes(y.astype('<i2').tobytes());o.close()
i=0
for n,l in enumerate(S):
    for _ in l.split():W[i]['s']+=sh[n];i+=1
    L[n]['start']+=sh[n];L[n]['sh']=1
json.dump(L,open('audio/lines.json','w'));json.dump(W,open('audio/vo.words.json','w'))
c=json.load(open('cfg.json'));c['F']=round((len(y)/sr+1.3)*30);json.dump(c,open('cfg.json','w'));print(c['F']/30,[round(l['start'],2) for l in L])
