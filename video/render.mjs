import {createRequire} from 'module';import fs from 'fs';import {spawn} from 'child_process';const {chromium}=createRequire(import.meta.url)('playwright');
const [mode,a,b,out]=process.argv.slice(2);const br=await chromium.launch({args:['--allow-file-access-from-files']});const p=await br.newPage({viewport:{width:1080,height:1920}});p.on('pageerror',e=>{console.error(e.message);process.exit(1)});await p.goto('file://'+process.cwd()+'/index.html');await p.waitForFunction('window.ready');
const get=async(t,ty)=>Buffer.from((await p.evaluate(([t,ty])=>{renderAt(t);return document.getElementById('c').toDataURL(ty,.96)},[t,ty])).split(',')[1],'base64');
if(mode=='stills'){fs.mkdirSync(b,{recursive:true});for(const t of a.split(','))fs.writeFileSync(`${b}/${(+t).toFixed(2).padStart(5,'0')}.jpg`,await get(+t,'image/jpeg'))}
else{const f=spawn('ffmpeg',['-y','-v','error','-f','image2pipe','-c:v','mjpeg','-r','30','-i','-','-c:v','libx264','-crf','14','-preset','fast','-pix_fmt','yuv420p',out]);for(let i=+a;i<+b;i++)if(!f.stdin.write(await get(i/30,'image/jpeg')))await new Promise(r=>f.stdin.once('drain',r));f.stdin.end();await new Promise(r=>f.on('close',r))}
await br.close();
