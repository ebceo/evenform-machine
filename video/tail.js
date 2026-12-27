// Camera, transitions with motion blur, bloom, vignette, recap card and button. Comes last.

const nc=document.createElement('canvas');nc.width=nc.height=256;{const n=nc.getContext('2d'),d=n.createImageData(256,256);for(let i=0;i<d.data.length;i+=4){const v=rnd()*255;d.data[i]=d.data[i+1]=d.data[i+2]=v;d.data[i+3]=7}n.putImageData(d,0,0)}
const sm=document.createElement('canvas');sm.width=270;sm.height=480;const sg=sm.getContext('2d');
const acc=mk(),ag=acc.getContext('2d');
function world(t,k){const s=SH[k],e=k<SH.length-1?SH[k+1].t:VO,u=cl((t-s.t)/(e-s.t)),[a,b,px=0,py=0]=s.cam||[1,1.09];const z=mix(a,b,E.sine(u))*(1+.004*Math.sin(t*1.3)),dx=6*Math.sin(t*.9)+px*u,dy=5*Math.sin(t*1.17+1)+py*u;
  g.fillStyle=NAVY;g.fillRect(0,0,1080,1920);g.save();g.translate(540+dx,1130+dy);g.scale(z,z);g.translate(-540,-1130);s.draw(t,u);g.restore();
  g.save();for(const d of DUST){const x=((d.x+t*14*d.s+dx*5)%1300+1300)%1300-110,y=d.y+22*Math.sin(t*.5*d.s+d.p)+dy*4;g.globalAlpha=(s.dust??.16)*(.5+.5*Math.sin(t*d.s+d.p));g.drawImage(spr,x-d.r,y-d.r,d.r*2,d.r*2)}g.restore()}
function renderAt(t){let k=0;while(k<SH.length-1&&t>=SH[k+1].t)k++;const cx=main;
  // velocity of the transition around this frame
  const s=SH[k],n=SH[k+1],OUT=.13,IN=.36;let mode=null,v=0,p=0,dir=1;
  if(k>0&&t<s.t+IN&&s.tr!='cut'){mode=s.tr||'whip';dir=s.dir||1;p=1-E.expo((t-s.t)/IN);v=p}else if(n&&t>n.t-OUT&&n.tr!='cut'){mode=n.tr||'whip';dir=n.dir||1;p=-E.in((t-n.t+OUT)/OUT);v=-p}
  const punch=s.tr=='cut'&&k>0?1+.07*(1-E.out(cl((t-s.t)/.3))):1;
  g=og;g.setTransform(1,0,0,1,0,0);g.globalAlpha=1;g.filter='none';if(punch!=1){g.translate(540,1130);g.scale(punch,punch);g.translate(-540,-1130)}world(t,k);g=cx;cx.setTransform(1,0,0,1,0,0);cx.globalAlpha=1;cx.fillStyle=NAVY;cx.fillRect(0,0,1080,1920);
  if(mode&&v>.012){const M=9;ag.setTransform(1,0,0,1,0,0);ag.fillStyle=NAVY;ag.globalAlpha=1;ag.fillRect(0,0,1080,1920);for(let i=0;i<M;i++){const f=(i/(M-1)-.5)*v;ag.globalAlpha=1/(i+1);if(mode=='zoom'){const z=p>0?1-.42*p*(1+f*.35):1+.75*-p*(1+f*.5);const w=1080*z,h=1920*z;ag.drawImage(off,540-w/2,1130-1130*z,w,h);if(z<1){}}else{const o=dir*(p*1100+f*300);if(mode=='up'){ag.drawImage(off,0,o*1.5)}else ag.drawImage(off,o,0)}}cx.drawImage(acc,0,0)}else cx.drawImage(off,0,0);
  // bloom
  sg.filter='blur(7px)';sg.drawImage(main.canvas,0,0,270,480);sg.filter='none';cx.save();cx.globalCompositeOperation='screen';cx.globalAlpha=s.bloom??.34;cx.drawImage(sm,0,0,1080,1920);cx.restore();
  if(s.tr=='zoom'&&k>0&&t<s.t+.22){cx.save();cx.globalCompositeOperation='screen';cx.globalAlpha=.35*(1-(t-s.t)/.22);cx.fillStyle='#BFE0FF';cx.fillRect(0,0,1080,1920);cx.restore()}
  const vg=g.createRadialGradient(540,1000,500,540,1000,1250);vg.addColorStop(0,'rgba(2,10,20,0)');vg.addColorStop(1,'rgba(2,10,20,.62)');g.fillStyle=vg;g.fillRect(0,0,1080,1920);
  const sh=g.createLinearGradient(0,200,0,820);sh.addColorStop(0,'rgba(4,23,41,0)');sh.addColorStop(.3,'rgba(4,23,41,.55)');sh.addColorStop(.8,'rgba(4,23,41,.42)');sh.addColorStop(1,'rgba(4,23,41,0)');g.fillStyle=sh;g.fillRect(0,200,1080,620);
  const bt=g.createLinearGradient(0,1330,0,1920);bt.addColorStop(0,'rgba(4,23,41,0)');bt.addColorStop(1,'rgba(4,23,41,.88)');g.fillStyle=bt;g.fillRect(0,1330,1080,590);
  if(t<VO)TEXT(t);if(t>VO-.02)recap(t);
  g.font='30px Int';g.letterSpacing='2px';g.textAlign='right';g.fillStyle='rgba(250,250,250,.8)';g.fillText('@EVEN.FORM',950,262);g.letterSpacing='0px';g.textAlign='left';
  g.fillStyle=g.createPattern(nc,'repeat');const j=Math.round(t*24);g.save();g.translate(-(j*37%256),-(j*91%256));g.fillRect(0,0,1400,2300);g.restore()}
function recap(t){const a=seg(t,VO-.02,VO+.3,E.out);g.fillStyle=`rgba(4,23,41,${.97*a})`;g.fillRect(0,0,1080,1920);const b=seg(t,VO+.06,VO+.36,E.out);if(b<=0)return;glow(540,900,700,BL,.12*b);RECAP(t,b);
  const cp=seg(t,CTA+.1,CTA+.4,E.out);if(cp>0){const pp=(.8+.2*E.back(cl((t-CTA-.1)/.35)))*(1+.025*Math.max(0,Math.sin((t-CTA-.6)*5))*(t>CTA+.6?1:0));g.save();g.globalAlpha=b*cp;g.translate(540,1478);g.scale(pp,pp);glow(0,0,330,BL,.3);rr(-410,-62,820,124,62,BL);g.save();g.beginPath();g.roundRect(-410,-62,820,124,62);g.clip();const sx=-700+((t-CTA)%1.8)/1.0*1400;g.rotate(.3);rr(sx,-300,90,600,0,'rgba(255,255,255,.25)');g.restore();g.textAlign='center';g.fillStyle=WH;g.font='58px Osw';g.fillText('COMMENT “RESET”',0,-2);g.font='28px Int';g.letterSpacing='2px';g.fillText('FOR YOUR FREE GUIDE',0,40);g.letterSpacing='0px';g.restore()}txt([['SAVE THIS',WH]],1590,30,t,{f:'Int',ls:7,a:b})}
document.fonts.load('40px Osw').then(()=>document.fonts.load('40px Int')).then(()=>{window.ready=1});
