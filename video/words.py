import json
w=json.load(open('audio/vo.words.json')); s=json.load(open('script.json')); out=[];i=0
for l in s:
    n=len(l.split()); out.append([x['s'] for x in w[i:i+n]]); i+=n
assert i==len(w),(i,len(w))
L=[x['start'] for x in json.load(open('audio/lines.json'))]
open('words.js','w').write('const W='+json.dumps(out)+',L='+json.dumps(L)+';')
json.dump({'W':out,'L':L},open('times.json','w'))
for x in out: print(x)
