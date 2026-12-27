// Drawing library: canvas, brand colours, easing, people, props, light, text. build.py puts the reel's scenes.js after it.
const NAVY='#041729',WH='#FAFAFA',BL='#2E9BFF',GR='#8A9BB0',LB='#8CCBFF';
const cv=document.getElementById('c'),main=cv.getContext('2d');
const mk=()=>{const c=document.createElement('canvas');c.width=1080;c.height=1920;return c};
const off=mk(),og=off.getContext('2d'),o2=mk();let g=main;
const PI=Math.PI,TAU=2*PI,cl=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),mix=(a,b,p)=>a+(b-a)*p;
const E={io:p=>p<.5?4*p*p*p:1-Math.pow(-2*p+2,3)/2,out:p=>1-Math.pow(1-p,3),in:p=>p*p*p,expo:p=>p>=1?1:1-Math.pow(2,-10*p),back:p=>1+2.4*Math.pow(p-1,3)+1.4*Math.pow(p-1,2),sine:p=>.5-.5*Math.cos(PI*p)};
const seg=(t,a,b,e=E.io)=>e(cl((t-a)/(b-a)));
const damp=(t,t0,amp,f,d)=>t<t0?0:amp*Math.exp(-d*(t-t0))*Math.sin(TAU*f*(t-t0));
const VO=__VO__,END=__END__,CTA=__CTA__;
let sd=7;const rnd=()=>{sd=sd+0x6D2B79F5|0;let t=Math.imul(sd^sd>>>15,1|sd);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
const STARS=[...Array(230)].map(()=>({x:rnd()*1500-210,y:rnd()*1960,r:.8+rnd()*2.1,p:rnd()*TAU,s:.6+rnd()*1.3,k:rnd()<.07,b:rnd()<.5}));
const rgba=(h,a)=>`rgba(${parseInt(h.slice(1,3),16)},${parseInt(h.slice(3,5),16)},${parseInt(h.slice(5,7),16)},${a})`;
// ---- primitives
function circ(x,y,r,f){g.beginPath();g.arc(x,y,Math.max(0,r),0,TAU);g.fillStyle=f;g.fill()}
function ell(x,y,a,b,f,rot=0){g.beginPath();g.ellipse(x,y,a,b,rot,0,TAU);g.fillStyle=f;g.fill()}
function rr(x,y,w,h,r,f){g.beginPath();g.roundRect(x,y,w,h,r);g.fillStyle=f;g.fill()}
function glow(x,y,r,col,a){const q=g.createRadialGradient(x,y,0,x,y,r);q.addColorStop(0,rgba(col,a));q.addColorStop(.4,rgba(col,a*.38));q.addColorStop(1,rgba(col,0));g.fillStyle=q;g.fillRect(x-r,y-r,2*r,2*r)}
function ln(x1,y1,x2,y2,w,c){g.beginPath();g.moveTo(x1,y1);g.lineTo(x2,y2);g.lineWidth=w;g.lineCap='round';g.strokeStyle=c;g.stroke()}
function at(x,y,rot,s,f){g.save();g.translate(x,y);g.rotate(rot);g.scale(s,s);f();g.restore()}
function star5(x,y,r,f,rot=0){g.beginPath();for(let i=0;i<10;i++){const a=rot-PI/2+i*PI/5,q=i%2?r*.48:r;g.lineTo(x+Math.cos(a)*q,y+Math.sin(a)*q)}g.closePath();g.fillStyle=f;g.strokeStyle=f;g.lineWidth=r*.25;g.lineJoin='round';g.stroke();g.fill()}
function moonIcon(x,y,r,a=1){glow(x,y,r*4.2,BL,.55*a);glow(x,y,r*2.2,WH,.35*a);g.save();g.globalAlpha*=a;circ(x,y,r,WH);g.beginPath();g.arc(x,y,r,0,TAU);g.clip();circ(x-r*.62,y-r*.05,r*1.02,'#BBD0E6');circ(x-r*.3,y+r*.35,r*.16,'#A3BCD6');circ(x-r*.5,y-r*.3,r*.22,'#A3BCD6');g.restore()}
// ---- background
function bg(t,k,par,dawn=0){
  const q=g.createLinearGradient(0,0,0,1920);q.addColorStop(0,'#03101E');q.addColorStop(.55,NAVY);q.addColorStop(1,'#072542');g.fillStyle=q;g.fillRect(0,0,1080,1920);
  glow(540,1250,900,'#1257A0',.26);
  if(dawn>0){g.save();g.globalAlpha=dawn;const d=g.createLinearGradient(0,500,0,1920);d.addColorStop(0,'rgba(46,155,255,0)');d.addColorStop(.6,'rgba(46,155,255,.35)');d.addColorStop(1,'rgba(200,230,255,.75)');g.fillStyle=d;g.fillRect(0,0,1080,1920);g.restore()}
  const sx=-(k*70)%160+par*.25-6*Math.sin(t*.25);
  for(const s of STARS){const a=(.35+.4*(.5+.5*Math.sin(t*s.s*2+s.p)))*(1-dawn*.85);g.globalAlpha=a;const x=s.x+sx;if(s.k){const r=9;g.beginPath();g.moveTo(x,s.y-r);g.quadraticCurveTo(x,s.y,x+r,s.y);g.quadraticCurveTo(x,s.y,x,s.y+r);g.quadraticCurveTo(x,s.y,x-r,s.y);g.quadraticCurveTo(x,s.y,x,s.y-r);g.fillStyle='#CFE7FF';g.fill()}else circ(x,s.y,s.r,s.b?'#4E7FB0':'#CFE0F2')}
  g.globalAlpha=1;
  // one far planet, its place changes with every shot
  const P=[[930,1640,150],[120,1700,190],[960,1560,95],[90,1600,110],[930,1690,210],[150,1640,140],[960,1650,120],[110,1660,170],[950,1700,160],[120,1620,100],[940,1680,180],[940,1680,180]][k];
  const px=P[0]+par*.45,py=P[1],pr=P[2];glow(px,py,pr*1.7,'#1C5FA8',.28);circ(px,py,pr,'#0F355C');g.save();g.beginPath();g.arc(px,py,pr,0,TAU);g.clip();ell(px+pr*.35,py-pr*.3,pr*.34,pr*.2,'#174A7D');ell(px+pr*.1,py+pr*.35,pr*.26,pr*.13,'#174A7D');ell(px+pr*.6,py+pr*.15,pr*.14,pr*.1,'#174A7D');circ(px-pr*.55,py+pr*.12,pr*1.12,'rgba(3,14,28,.72)');g.restore();
}
function head(x,y,r){circ(x,y,r,WH);g.save();g.beginPath();g.arc(x,y,r,0,TAU);g.clip();circ(x-r*.5,y+r*.45,r*1.05,'rgba(120,150,184,.42)');g.restore();g.beginPath();g.arc(x,y,r-2,-1.35,.35);g.lineWidth=4;g.strokeStyle=BL;g.lineCap='round';g.stroke()}
// ---- text
function txt(parts,y,size,t,o={}){ // parts: [[text,color,time]]
  g.font=`${size}px ${o.f||'Osw'}`;g.letterSpacing=(o.ls||0)+'px';g.textAlign='left';const ws=parts.map(p=>g.measureText(p[0]).width),tw=ws.reduce((a,b)=>a+b,0);let x=o.x??540-tw/2;if(o.right)x=o.right-tw;
  parts.forEach((p,i)=>{const a=p[2]===undefined?1:seg(t,p[2]-.04,p[2]+.1,E.out);if(a>0){g.save();g.globalAlpha=a*(o.a??1);if(p[1]===BL){g.shadowColor=rgba(BL,.75);g.shadowBlur=size*.22}g.fillStyle=p[1];g.fillText(p[0],x,y+(1-a)*16);g.restore()}x+=ws[i]});g.letterSpacing='0px'}
function pill(x,y,s,t,t0,col=BL,fg=WH,size=34){const p=t<t0?0:E.back(cl((t-t0)/.3));if(p<=0)return;g.font=`${size}px Int`;const w=g.measureText(s).width+size*1.3,h=size*1.75;at(x,y,-.03,p,()=>{g.save();g.shadowColor=rgba(col,.6);g.shadowBlur=24;rr(-w/2,-h/2,w,h,h*.36,col);g.restore();g.font=`${size}px Int`;g.textAlign='center';g.fillStyle=fg;g.fillText(s,0,size*.36)})}
// ---- colours and sky
const hex=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
const cm=(a,b,p)=>{const A=hex(a),B=hex(b);return'#'+A.map((v,i)=>Math.round(mix(v,B[i],cl(p))).toString(16).padStart(2,'0')).join('')};
const GY=1440;
function sky(cyc,o={}){const f=cyc*TAU,d=.5+.5*Math.cos(f),gr=o.grey||0,G=(a,b)=>cm(cm(a,b,d),'#1A222C',gr);
  const q=g.createLinearGradient(0,0,0,GY);q.addColorStop(0,'#03101E');q.addColorStop(.38,cm(NAVY,'#0B3A6B',d*(1-gr)));q.addColorStop(.72,G('#0A2D52','#2F84D0'));q.addColorStop(1,G('#0F3A66','#A9D5FB'));g.fillStyle=q;g.fillRect(-200,-200,1480,2400);
  if(gr<1)for(const s of STARS){g.globalAlpha=(1-d)*(1-gr)*(s.b?.35:.7);circ(s.x,s.y*.72,s.r,'#CFE0F2')}g.globalAlpha=1;
  if(!o.noSun){for(const[k,p]of[[0,f],[1,f+PI]]){const x=540+470*Math.sin(p),y=1330-420*Math.cos(p);if(y>GY+80)continue;g.save();g.globalAlpha=1-gr;if(k)moonIcon(x,y,30);else{glow(x,y,250,'#E6F3FF',.7);circ(x,y,50,WH)}g.restore()}}return d}
function hills(sx,d,gr=0){const L=[[.12,1330,70,.0045,'#0C3157','#2C78BE'],[.3,1375,46,.007,'#0A2846','#1E5F9F']];for(const[k,y,a,f,n,dy]of L){g.beginPath();g.moveTo(-60,GY+40);for(let x=-60;x<=1140;x+=20){const u=x+sx*k;g.lineTo(x,y-a*Math.sin(u*f)-a*.4*Math.sin(u*f*2.3+1))}g.lineTo(1140,GY+40);g.closePath();g.fillStyle=cm(cm(n,dy,d*.8),'#141C26',gr);g.fill()}}
function ground(d,gr=0){const q=g.createLinearGradient(0,GY,0,1920);q.addColorStop(0,cm(cm('#0B2C4E','#174F87',d),'#10171F',gr));q.addColorStop(1,'#041729');g.fillStyle=q;g.fillRect(-200,GY,1480,700);g.fillStyle=cm(cm('#1C5A97','#5FA5E0',d),'#2A3541',gr);g.fillRect(-200,GY,1480,7)}
// ---- the mannequin: joints solved from hands and feet
function ik(x1,y1,x2,y2,a,b,s){let dx=x2-x1,dy=y2-y1,D=Math.hypot(dx,dy)||1;const m=Math.min(D,(a+b)*.999);if(D>m){x2=x1+dx/D*m;y2=y1+dy/D*m;dx=x2-x1;dy=y2-y1;D=m}const q=Math.acos(cl((a*a+D*D-b*b)/(2*a*D),-1,1)),t=Math.atan2(dy,dx)+s*q;return[x1+Math.cos(t)*a,y1+Math.sin(t)*a,x2,y2]}
function limb(p,w1,w2,far){const c=far?'#B9CCDF':'#F2F7FC',[a,b,m,n,x,y]=p;ln(a,b,m,n,w1,c);ln(m,n,x,y,w2,c);if(!far){ln(a-w1*.2,b,m-w1*.2,n,w1*.42,'rgba(120,150,184,.34)');ln(m-w2*.2,n,x-w2*.2,y,w2*.42,'rgba(120,150,184,.34)')}circ(m,n,w1*.43,far?'#A9BED3':'#DCE7F2')}
// o: hip, lean (forward +), nod, hands hN hF, feet fN fF, bends
function man(o){const L=o.lean||0,H=o.hip,T=118,sx=H[0]+Math.sin(L)*T,sy=H[1]-Math.cos(L)*T,eb=o.eb??1,kb=o.kb??-1;
  const arm=(h,f)=>{const p=ik(sx,sy+10,h[0],h[1],70,66,eb);limb([sx,sy+10,...p],27,23,f);circ(p[2],p[3],15,f?'#B9CCDF':'#F2F7FC')};
  const leg=(h,f)=>{const p=ik(H[0],H[1],h[0],h[1]-10,88,86,kb);limb([H[0],H[1],...p],36,28,f);const r=h[2]||0;at(p[2],p[3],r,1,()=>{rr(-16,-8,54,22,11,f?'#A9BED3':'#E4ECF4')})};
  if(o.fF)leg(o.fF,1);if(o.hF)arm(o.hF,1);
  if(o.mid)o.mid(sx,sy);
  ln(H[0],H[1]-4,sx,sy+20,58,'#F2F7FC');ln(H[0]-13,H[1]-4,sx-13,sy+20,26,'rgba(120,150,184,.32)');ln(H[0]+27,H[1],sx+27,sy+24,4,BL);
  const n=L+(o.nod||0);ln(sx,sy+8,sx+Math.sin(n)*30,sy-Math.cos(n)*30,20,'#C9D8E6');head(sx+Math.sin(n)*62,sy-Math.cos(n)*62,40);
  if(o.fN)leg(o.fN,0);if(o.prop)o.prop(sx,sy);if(o.hN)arm(o.hN,0)}
function bed(x,w,hr,t,o={}){
  const y=FY-2,mh=o.mh??34,leg=o.leg??26,top=y-leg-22-mh,l=x-w/2,r=x+w/2,br=1+.05*Math.sin(t*2.1);
  ell(x,y+4,w*.56,11,'rgba(3,16,32,.4)');
  rr(l-14,top-(o.hb??74),20,y-top+(o.hb??74),9,'#0D2F52');rr(r-6,top-(o.fb??18),18,y-top+(o.fb??18),8,'#0D2F52');
  rr(l-4,y-leg-26,w+8,26,8,'#12406E');
  rr(l,top,w,mh+4,12,'#D7E3EF');rr(l,top+mh-10,w,14,7,'#A9BDD2');
  rr(l+6,top-hr*.62,hr*2.5,hr*.95,hr*.42,'#C3D3E4');rr(l+10,top-hr*.62,hr*2.4,hr*.6,hr*.3,'#EAF2FA');
  const hx=l+hr*1.5,hy=top-hr*1.02;head(hx,hy,hr);
  const bx=hx+hr*.55,bh=hr*1.75*br,ex=r-8;
  g.beginPath();g.moveTo(bx,top+mh-6);g.lineTo(bx,top-hr*.5);g.bezierCurveTo(bx+hr*.3,top-bh*1.12,bx+hr*1.6,top-bh*1.1,bx+(ex-bx)*.42,top-bh*.86);
  g.bezierCurveTo(bx+(ex-bx)*.62,top-bh*.72,bx+(ex-bx)*.72,top-bh*.55,ex-hr*1.1,top-bh*.62);g.bezierCurveTo(ex-hr*.4,top-bh*.75,ex+4,top-bh*.5,ex+6,top+4);g.lineTo(ex+6,top+mh-2);g.closePath();
  g.save();g.fillStyle='#2476C9';g.fill();g.clip();
  g.fillStyle='rgba(5,28,56,.34)';g.beginPath();g.moveTo(bx-10,top+60);g.lineTo(bx-10,top-hr*.3);g.bezierCurveTo(bx+(ex-bx)*.4,top-hr*.55,bx+(ex-bx)*.7,top+hr*.1,ex+10,top+mh*.4);g.lineTo(ex+10,top+80);g.fill();
  rr(bx-6,top-bh*1.4,hr*.95,bh*2+mh,8,'#8CCBFF');rr(bx-6,top-hr*.2,hr*.95,bh+mh,8,'#5FA5E0');
  if(o.dots)for(let i=0;i<9;i++)circ(bx+hr*1.6+i*hr*1.05,top-hr*.25+(i%2)*hr*.7,hr*.13,'rgba(250,250,250,.55)');
  if(o.str)for(let i=0;i<5;i++)rr(bx+hr*1.7+i*hr*1.5,top-bh*1.3,hr*.34,bh*2+mh,3,'rgba(140,203,255,.35)');
  g.restore();return{top,l,r,hx,hy}
}
function zzz(x,y,t,t0){for(let i=0;i<3;i++){const p=((t-t0)*.42+i/3)%1;if(t<t0)continue;const s=mix(16,44,p);g.save();g.globalAlpha=Math.sin(p*PI)*.85;g.font=`${s}px Osw`;g.textAlign='center';g.fillStyle=LB;g.fillText('Z',x+p*62+10*Math.sin(p*5),y-E.out(p)*92);g.restore()}}
function clock(x,y,R,hour,o={}){const sh=o.shake||0;at(x+sh*5,y,sh*.035,1,()=>{
  for(const s of[-1,1]){ln(s*R*.5,R*.86,s*R*.68,R*1.12,22,'#12406E');at(s*R*.62,-R*.86,s*.62+sh*.08*s,1,()=>{g.beginPath();g.arc(0,0,R*.36,PI,0);g.closePath();g.fillStyle=s<0?'#1F5C98':'#5FA5E0';g.fill();rr(-6,-R*.45,12,20,4,'#8CCBFF')})}
  ln(0,-R*.95,sh*8,-R*1.2,12,GR);circ(sh*8,-R*1.22,17,WH);
  circ(0,0,R*1.06,'#12406E');g.beginPath();g.arc(0,0,R*1.02,-1.2,.5);g.lineWidth=9;g.lineCap='round';g.strokeStyle=BL;g.stroke();circ(0,0,R*.9,'#E9F1F9');g.save();g.beginPath();g.arc(0,0,R*.9,0,TAU);g.clip();circ(-R*.42,R*.3,R*1.0,'rgba(138,165,196,.28)');g.restore();
  if(o.min>0){g.beginPath();g.moveTo(0,0);g.arc(0,0,R*.8,-PI/2-o.min/60*TAU,-PI/2);g.closePath();g.fillStyle='rgba(46,155,255,.4)';g.fill()}
  if(o.arc>0){g.beginPath();g.moveTo(0,0);g.arc(0,0,R*.8,-PI/2+(7-o.arc)/12*TAU,-PI/2+7/12*TAU);g.closePath();g.fillStyle='rgba(46,155,255,.32)';g.fill()}
  for(let i=0;i<12;i++){const a=i*PI/6-PI/2;ln(Math.cos(a)*R*.76,Math.sin(a)*R*.76,Math.cos(a)*R*(i%3?.7:.62),Math.sin(a)*R*(i%3?.7:.62),i%3?7:12,'#12406E')}
  const hA=hour/12*TAU,mA=hour*TAU;at(0,0,mA,1,()=>rr(-6,-R*.66,12,R*.76,6,'#12406E'));at(0,0,hA,1,()=>{rr(-10,-R*.46,20,R*.56,10,BL)});circ(0,0,17,'#12406E');circ(0,0,7,WH)})}
function write(t,p,done){const dx=600,dy=GY-190;rr(dx-190,dy,440,20,8,'#5FA5E0');ln(dx-160,dy+20,dx-160,GY,14,'#3B86CC');ln(dx+220,dy+20,dx+220,GY,14,'#3B86CC');
  rr(330,GY-116,130,18,8,'#5FA5E0');ln(350,GY-98,342,GY,11,'#3B86CC');ln(440,GY-98,448,GY,11,'#3B86CC');
  // finished pages fly to a pile that becomes a book
  const px=dx+170,N=36,n=p*N;for(let i=0;i<Math.floor(n);i++)rr(px-62+((i*7)%5-2),dy-4-i*3.1,124,3.4,1,i%2?'#EAF2FA':'#BCCDDE');
  if(p<1){const q=n%1,e=E.io(q),x=mix(dx-20,px,e),y=mix(dy-10,dy-10-Math.floor(n)*3.1,e)-120*Math.sin(q*PI);at(x,y,q*TAU*.5*0+.5*Math.sin(q*PI),1,()=>rr(-50,-6,100,12,3,WH))}
  if(done>0){const e=E.back(cl(done));g.save();g.globalAlpha=cl(done*3);const y=dy-4-N*3.1;rr(px-70,y-10-(1-e)*90,140,14,5,BL);rr(px-70,dy-12,140,12,5,BL);rr(px-74,y-8,14,N*3.1+14,6,'#1F6FC0');g.restore()}
  const w=t*17,hx=dx-34+18*Math.sin(w*.35),hy=dy-14+4*Math.sin(w);rr(dx-82,dy-7,104,8,2,WH);
  man({hip:[402,GY-138],lean:.3,nod:.42,fF:[560,GY-4],fN:[520,GY-4],hF:[dx-70,dy-10],hN:[hx,hy],eb:1,kb:-1,prop:()=>{ln(hx+8,hy+8,hx+30,hy-52,8,BL)}})}
const fit=(p,y,z,t,o)=>{g.font=`${z}px Osw`;const w=p.reduce((a,b)=>a+g.measureText(b[0]).width,0);txt(p,y,Math.min(z,z*850/w),t,o)};
// ---- small helpers for this reel
const chk=(x,y,s,p,c=WH)=>{if(p<=0)return;const a=cl(p/.4),b=cl((p-.4)/.6);ln(x-s,y,x-s+s*.7*a,y+s*.65*a,s*.42,c);if(b>0)ln(x-s*.3,y+s*.65,x-s*.3+s*1.3*b,y+s*.65-s*1.35*b,s*.42,c)};
const D0=k=>C[k];
function pillAt(x,y,s,z=46,c=BL){g.font=`${z}px Osw`;const w=g.measureText(s).width+z*1.1,h=z*1.6;g.save();g.shadowColor=rgba(c,.6);g.shadowBlur=22;rr(x-w/2,y-h/2,w,h,h/2,c);g.restore();g.textAlign='center';g.fillStyle=WH;g.fillText(s,x,y+z*.36);g.textAlign='left'}
const SCN={};const wall=c=>{const q=g.createLinearGradient(0,0,0,GY);q.addColorStop(0,'#03101E');q.addColorStop(.3,NAVY);q.addColorStop(.62,c);q.addColorStop(1,c);g.fillStyle=q;g.fillRect(-200,-200,1480,1700)};

const FY=GY;
const plant=(x,y,p,t,s=1,dry=0)=>at(x,y,0,s,()=>{const h=40+230*p,sw=Math.sin(t*1.7+x)*5*p,c=dry?'#5C7088':'#5FA5E0',n=Math.round(1+6*p);ell(0,2,74,10,'rgba(3,16,32,.4)');
  g.beginPath();g.moveTo(0,-74);g.quadraticCurveTo(dry*26,-74-h*.5,sw+dry*50,-74-h*(1-.18*dry));g.lineWidth=11;g.lineCap='round';g.strokeStyle='#3B86CC';g.stroke();
  for(let i=0;i<n;i++){const q=cl((p*7+1-i)),u=(i+1)/(n+.2),yy=-74-h*u*(1-.1*dry),xx=sw*u*u+dry*50*u*u,z=(i%2?1:-1);at(xx,yy,z*(.5-.35*u)+dry*z*.6,E.back(cl(q)),()=>{const w=54-16*u;g.beginPath();g.moveTo(0,0);g.quadraticCurveTo(z*w*.5,-w*.75,z*w*1.25,-w*.25);g.quadraticCurveTo(z*w*.6,w*.3,0,0);g.fillStyle=i%2?c:(dry?'#6E8299':'#8CCBFF');g.fill()})}
  if(p>.93){const q=E.back(cl((p-.93)/.07));at(sw,-74-h-8,t*.3,q,()=>{glow(0,0,110,BL,.6);for(let i=0;i<8;i++){const a=i*PI/4;ell(Math.cos(a)*24,Math.sin(a)*24,20,12,WH,a)}circ(0,0,15,BL)})}
  g.beginPath();g.moveTo(-62,-84);g.lineTo(62,-84);g.lineTo(46,0);g.lineTo(-46,0);g.closePath();g.fillStyle=WH;g.fill();g.beginPath();g.moveTo(-62,-84);g.lineTo(-20,-84);g.lineTo(-18,0);g.lineTo(-46,0);g.closePath();g.fillStyle='rgba(120,150,184,.34)';g.fill();rr(-70,-96,140,22,9,BL)});
const can=(x,y,r,t,on)=>{at(x,y,r,1,()=>{ln(30,-6,92,-44,15,'#3B86CC');rr(78,-62,26,22,6,'#8CCBFF');g.beginPath();g.arc(-44,-8,30,PI*.5,PI*1.5);g.lineWidth=11;g.strokeStyle='#3B86CC';g.stroke();rr(-44,-44,84,74,12,BL);rr(-44,-44,24,74,12,'rgba(4,23,41,.22)')});if(on>0){const c=Math.cos(r),s=Math.sin(r),X=x+98*c+48*s,Y=y+98*s-48*c;for(let i=0;i<14;i++){const q=(t*1.9+i/14)%1;g.save();g.globalAlpha=on*(1-q*.4);circ(X+8+q*30+((i*7)%5)*5,Y+q*q*150+q*24,6,'#CFE7FF');g.restore()}}};
// walking or running figure, feet on y
const goer=(x,y,s,ph,o={})=>at(x,y,0,s,()=>{const r=o.run?1:0,S=o.still||0,A=(58+34*r)*(1-S),f=a=>[Math.cos(a)*A+(S?(a>ph?-24:26)*S:0),-4-Math.max(0,Math.sin(a))*(34+30*r)*(1-S),-.3*Math.max(0,Math.sin(a))*(1-S)],up=o.up||0,b=-6*Math.abs(Math.sin(ph))*(1-S);const n=f(ph),e=f(ph+PI),w=Math.cos(ph)*(1-S);
  const Y=-176+b,sy=Y-112,lx=(o.lean??(.08+.14*r))*118;man({hip:[0,Y],lean:(o.lean??(.08+.14*r)),nod:o.nod||0,fN:n,fF:e,hN:[mix(lx-w*78+12+26*r,lx+74,up),mix(Y-18-34*r-10*Math.abs(w),sy-122,up)],hF:[mix(lx+w*78+12+26*r,lx-74,up),mix(Y-18-34*r,sy-118,up)],eb:up>.5?1:-1,kb:-1})});
const big=(s,x,y,z,c,a=1,sh=1)=>{g.save();g.globalAlpha=a;g.font=z+'px Osw';g.textAlign='center';if(sh){g.shadowColor=rgba(BL,.7);g.shadowBlur=z*.2}g.fillStyle=c;g.fillText(s,x,y);g.restore();g.textAlign='left'};

const AM='#FFC46B',AD='#E08A3C';
const say=(t,y0,rows,o={})=>{const O=o.out===undefined?1:1-seg(t,o.out-.12,o.out);if(O<=0)return;let y=y0;for(const r of rows){let z=r.z||130;g.font=z+'px Osw';let w=0;const sp=z*(r.w.length>1&&r.w.some(p=>p[1]=='box')?.40:.24);const ms=r.w.map(p=>{const m=g.measureText(p[0]).width;w+=m;return m});w+=sp*(ms.length-1);const k=Math.min(1,840/w);z*=k;let x=540-w*k/2;y+=z*1.0;
  r.w.forEach((p,i)=>{const m=ms[i]*k,t0=p[2]??-9,q=cl((t-t0+.05)/.26);if(q>0){const e=E.back(q),a=cl(q*2.4)*O;g.save();g.globalAlpha=a;g.translate(x+m/2,y-z*.36);g.scale(mix(1.28,1,E.out(q)),mix(1.28,1,E.out(q)));g.translate(0,(1-E.out(q))*26);if(p[1]=='box'){const bw=cl((t-t0)/.2);g.save();g.shadowColor=rgba(BL,.7);g.shadowBlur=30;g.fillStyle=BL;g.beginPath();g.roundRect(-m/2-z*.16,-z*.52,(m+z*.32)*E.out(bw),z*1.04,z*.14);g.fill();g.restore()}
    g.font=z+'px Osw';g.textAlign='center';if(q<.7)g.filter=`blur(${((.7-q)*12).toFixed(1)}px)`;g.fillStyle=p[1]=='box'?WH:p[1];if(p[1]!=WH&&p[1]!='box'){g.shadowColor=rgba(p[1],.6);g.shadowBlur=z*.2}g.fillText(p[0],0,z*.36);g.restore()}x+=m+sp*k});y+=z*.14+(r.gap||0)}g.textAlign='left'};
const warm=(x,y,r,a)=>r>1&&a>0&&glow(x,y,r,AM,a);
const cone=(x,y,w0,w1,h,a,c=AM)=>{const q=g.createLinearGradient(0,y,0,y+h);q.addColorStop(0,rgba(c,a));q.addColorStop(1,rgba(c,0));g.fillStyle=q;g.beginPath();g.moveTo(x-w0,y);g.lineTo(x+w0,y);g.lineTo(x+w1,y+h);g.lineTo(x-w1,y+h);g.fill()};
const lampC=(x,y,on=1)=>{ln(x,600,x,y,5,'#0B2C4E');if(on>0){cone(x,y+44,56,330,GY-y-44,.30*on);warm(x,y+60,300,.42*on)}g.beginPath();g.moveTo(x-64,y+46);g.lineTo(x+64,y+46);g.lineTo(x+26,y);g.lineTo(x-26,y);g.closePath();g.fillStyle='#8CCBFF';g.fill();ell(x,y+46,60,9,on>.3?'#FFE9C4':'#5FA5E0')};
const DUST=[...Array(26)].map(()=>({x:rnd()*1300-110,y:rnd()*1700+100,r:5+rnd()*22,s:.4+rnd(),p:rnd()*TAU}));
const spr=(()=>{const c=document.createElement('canvas');c.width=c.height=64;const n=c.getContext('2d'),q=n.createRadialGradient(32,32,0,32,32,32);q.addColorStop(0,'rgba(255,255,255,.9)');q.addColorStop(.5,'rgba(255,255,255,.35)');q.addColorStop(1,'rgba(255,255,255,0)');n.fillStyle=q;n.fillRect(0,0,64,64);return c})();
const face=(x,y,r,o={})=>{circ(x,y,r,WH);g.save();g.beginPath();g.arc(x,y,r,0,TAU);g.clip();circ(x-r*.5,y+r*.45,r*1.05,'rgba(120,150,184,.42)');if(o.rim){g.globalAlpha=o.ra??1;g.beginPath();g.arc(x,y,r-6,-1.3,.5);g.lineWidth=r*.09;g.strokeStyle=o.rim;g.stroke()}g.restore()};
function hand(x,y,r){at(x,y,r,1,()=>{const cap=(x1,y1,x2,y2,w)=>{ln(x1,y1,x2,y2,w,'#F4F8FC');ln(x1-w*.2,y1,x2-w*.2,y2,w*.5,'rgba(120,150,184,.32)');ln(x1+w*.42,y1,x2+w*.42,y2,4,BL)};cap(0,190,0,1100,84);circ(0,150,42,'#DCE7F2');cap(0,62,0,108,86);cap(0,6,0,60,40);ln(-46,92,-60,52,32,'#E4ECF4')})}

const w=W;function C2(i){return L[i]-.09}
// text of a shot: tx=[[from,y,rows,to?],...]
function TEXT(t){let k=0;while(k<SH.length-1&&t>=SH[k+1].t)k++;const e=k<SH.length-1?SH[k+1].t-.02:VO+.05,T=SH[k].tx||[];T.forEach((q,i)=>{const to=T[i+1]?T[i+1][0]:e;if(t>=q[0]-.02&&t<to)say(t,q[1],q[2],{out:to})})}
const night2=(a='#03101E',b='#0C3157',c='#123F6C')=>{const q=g.createLinearGradient(0,0,0,GY);q.addColorStop(0,a);q.addColorStop(.6,b);q.addColorStop(1,c);g.fillStyle=q;g.fillRect(-400,-1400,1900,3600)};
const stars=(a=.7)=>{for(const s of STARS){g.globalAlpha=a;circ(s.x,s.y*.8,s.r,'#CFE0F2')}g.globalAlpha=1};
const list=(R,y0,dy,t,b)=>{R.forEach((r,i)=>{const y=y0+i*dy;g.globalAlpha=b;rr(130,y-98,820,2,1,'rgba(138,155,176,.25)');rr(130,y-68,86,86,20,BL);chk(173,y-28,20,seg(t,VO+.2+i*.1,VO+.45+i*.1));g.font='66px Osw';g.textAlign='left';const z=Math.min(66,66*700/g.measureText(r[0]+r[1]).width);txt([[r[0],WH],[r[1],LB]],y,z,t,{x:250,a:b})});g.globalAlpha=1};
const note=(s,y,b)=>{g.globalAlpha=b*.85;g.font='25px Int';g.fillStyle=GR;g.textAlign='center';g.fillText(s,540,y);g.textAlign='left';g.globalAlpha=1};
const bedWall=(c)=>{const q=g.createLinearGradient(0,0,0,GY);q.addColorStop(0,'#03101E');q.addColorStop(.45,'#082440');q.addColorStop(1,c);g.fillStyle=q;g.fillRect(-300,-200,1700,1700);for(let i=0;i<9;i++)rr(-100+i*160,700,3,GY-700,0,'rgba(140,203,255,.05)');ground(.15);rr(-300,GY-26,1700,26,0,'rgba(140,203,255,.14)')};
