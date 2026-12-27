import subprocess,sherpa_onnx,glob,numpy as np,os
d=[x for x in glob.glob(os.path.expanduser('~/claude-animation-skills/kit/models/*')) if 'parakeet' in x][0]
f=lambda p:sorted(glob.glob(d+'/'+p))[0]
r=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=f('encoder*'),decoder=f('decoder*'),joiner=f('joiner*'),tokens=f('tokens.txt'),model_type='nemo_transducer',num_threads=4)
for v in["final.mp4"]:
    a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',v,'-ac','1','-ar','16000','-f','f32le','-'],capture_output=True).stdout,np.float32)
    for i in range(0,len(a),16000*25):
        s=r.create_stream();s.accept_waveform(16000,a[i:i+16000*25]);r.decode_stream(s);print(v,i//16000,s.result.text)
