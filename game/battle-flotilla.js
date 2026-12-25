// The log supplies stage deltas and tactical orders, not individual ship coordinates.
// A representative formation is used for each fleet. Playback is purely visual.
(function(root){
 'use strict';
 const L=root.GameBattleLand,C=root.GameBattleCompanies,E=root.GameBattleEncounter;
 const hulls=[[15,8,513,468],[552,14,514,455],[1090,174,438,268],[8,480,584,493],[594,653,422,274],[1098,606,409,339]];
 const sizes=[62,52,36,64,43,36];
 function flames(g,x,y,t,wind,amount){
  g.save();g.translate(x,y);g.scale(amount,amount);
  const rnd=L.rng(841);
  const glow=g.createRadialGradient(0,-4,0,0,-4,26);
  glow.addColorStop(0,'#ffe07fce');glow.addColorStop(1,'#ff721800');
  g.fillStyle=glow;g.fillRect(-26,-30,52,52);
  for(let i=0;i<24;i++){
   const u=(rnd()-.5)*22,a=(rnd()+t*.003)%1,h=(9+rnd()*21)*a;
   g.globalAlpha=1-a;
   g.fillStyle=a>.69?'#4a382c':a>.36?'#ed3613':'#ffb11b';
   g.beginPath();g.ellipse(u+wind*h*.32,-h,2+3*a,4+a*4,.4*wind,0,7);g.fill();
  }
  for(let j=0;j<12;j++){
   const u=rnd()*18-9;g.globalAlpha=.73;
   g.beginPath();g.moveTo(u-1.9,0);
   g.quadraticCurveTo(u-2,-6,u+wind*5,-8-rnd()*7+Math.sin(t*.012+j)*3);
   g.quadraticCurveTo(u+2,-4,u+1.3,0);g.fillStyle='#fff398';g.fill();
   C.line(g,[u,4+rnd()*6],[u+rnd()*7,5+rnd()*6],'#ff9c2d',.95);
  }
  g.restore();
 }
 // Hull-dependent spray and river seeds are fixed. Keep the same stroke
 // order and alpha blending, only recompute positions as the water moves.
 const wakes=[];
 function wake(k){
  if(wakes[k])return wakes[k];
  const rnd=L.rng(k+1),bands=[];
  for(const side of [1,-1])for(let j=0;j<3;j++){
   const points=[];
   for(let m=0;m<18;m++)points.push({
    offset:m/18,jitter:rnd()*.09,lift:rnd()*1.4,length:.8+rnd()*3,
    slope:side*rnd()*.7,width:.3+rnd()*.5
   });
   bands.push({side,j,points});
  }
  return wakes[k]=bands;
 }
 function segment(g,x,y,u,v){
  g.beginPath();g.moveTo(x,y);g.lineTo(u,v);g.stroke();
 }
 let surface;
 function waterParticles(){
  if(surface)return surface;
  const rnd=L.rng(1023);
  const ripples=Array.from({length:128},()=>({x:rnd()*432,y:76+rnd()*181,len:rnd()*6}));
  const rain=Array.from({length:300},()=>({x:rnd()*496,y:rnd()*304}));
  return surface={ripples,rain};
 }
 function ship(g,image,p,t,weather){
  const {x,y,k,flip,blue,letter,fire}=p,w=sizes[k],h=w*hulls[k][3]/hulls[k][2];
  const roll=Math.sin(t*.004+x*.3)*(1+weather.storm*.5),v=y+roll;
  g.save();g.translate(x,v);
  L.shade(g,4,-1,w*.65,w*.15,.77);
  const dir=flip?1:-1;
  // Broken foam lines drift away from the hull at different speeds.
  for(const {side,j,points} of wake(k)){
   g.strokeStyle=j?'#b4eedc47':'#dffff596';
   for(const q of points){
    const f=(q.offset+t*.00054+q.jitter)%1;
    const u=dir*(.47-f*1.1)*w,v=-5+side*(1+j+8*f)+roll*f+q.lift;
    g.lineWidth=q.width;
    segment(g,u,v,u-dir*q.length,v+q.slope);
   }
  }
  if(letter)C.standard(g,-dir*w*.26,-h*.64,21,blue,letter,t*.006,flip);
  L.stamp(g,image,hulls[k],0,1,w,h,flip);
  if(fire)flames(g,0,-4,t,weather.wind,fire);
  g.restore();
 }
 function paint(g,art,record,progress,leaders={}){
  const {formation,order,weather}=record;
  const t=progress*5200,phase=Math.min(2,Math.floor(progress*3));
  const stage=progress*3-phase,delta=record.stages?.[phase]||0;
  const approach=Math.min(1,progress*2),push=phase>0?Math.max(-12,Math.min(12,delta*2)):0;
  g.save();g.imageSmoothingEnabled=true;
  g.drawImage(art.river,0,0,496,304);
  const movement=weather.flow*t*.012;
  const {ripples,rain}=waterParticles();
  g.strokeStyle='#bce7db6e';g.lineWidth=.4;
  for(let i=0;i<ripples.length;i++){
   const q=ripples[i],x=(q.x+movement+432)%432+32;
   segment(g,x,q.y,x+q.len,q.y+Math.cos(t*.002+i)*.61);
  }
  const fleet=[];
  const blue=C.faction({attacker:record.owner,defender:record.enemy},'attackers');
  const hostile=record.dealt!==0&&!record.draft;
  const lit=order==='fire'&&weather.wind>0&&!weather.storm;
  for(const left of [true,false]){
   if(!left&&!hostile)continue;
   const navy=left?blue:!blue;
   const form=left?formation:'line',line=[];
   for(let i=-2;i<=2;i++){
    const v=Math.abs(i),offset=form==='wedge'?34-v*24:form==='linked'?0:i*7;
    const y=(left?182:156)+i*(form==='linked'?25:34);
    let x=(left?108+approach*71+offset:383-approach*65-offset)+push;
    if(!left&&i<0)x=Math.min(x,i===-2?239:268);
    if(left&&i>0)x=Math.max(x,i===2?198:152);
    const flagship=i===0;
    const k=flagship?(navy?0:3):navy?v===2?2:1:4;
    const letter=flagship?(left?leaders.attackers:leaders.defenders):'';
    fleet.push({x,y,k,blue:navy,flip:left,letter,fire:!left&&lit&&i===1&&progress>.52?.9:0});
    line.push([x,y-5]);
   }
   if(form==='linked')for(let i=1;i<line.length;i++)C.line(g,line[i-1],line[i],'#725130',1.2);
  }
  if(order==='fire'&&progress<.57)for(let i=0;i<2;i++){
   const p=Math.min(1,progress*1.84);
   fleet.push({x:198+p*(lit?109:60)-i*9,y:135+i*71-p*6,k:5,flip:true,fire:weather.storm?.25:1});
  }
  for(const p of fleet.sort((a,b)=>a.y-b.y))ship(g,art.fleet,p,t,weather);
  if(!phase&&!record.draft)for(let i=-2;i<=2;i++){
   E.flight(g,[139,179+i*18],[365,110+i*19],(stage*2+i*.08+1)%1,false);
  }
  if(weather.storm){
   g.fillStyle='#24384955';g.fillRect(0,0,496,304);
   g.strokeStyle='#d8f5fb88';g.lineWidth=.37;
   const count=Math.min(rain.length,100*weather.storm);
   for(let i=0;i<count;i++){
    const x=rain[i].x,y=(rain[i].y+t*.21)%304;
    segment(g,x,y,x+weather.wind*3,y+7);
   }
  }
  g.restore();
  return {phase,delta};
 }
 function mount(host,{report,owner,formation,order,t}){
  const canvas=host.querySelector('[data-flotilla]');if(!canvas)return;
  const g=canvas.getContext('2d'),button=host.querySelector('[data-fleet-play]'),label=host.querySelector('[data-fleet-label]');
  const reduced=root.matchMedia('(prefers-reduced-motion: reduce)');
  const phases=[t('遠射','射撃'),t('接舷','接舷'),t('搶灘','上陸')];
  let frame,art;
  const read=(key,fallback)=>host.querySelector('[name='+key+']')?.value||fallback;
  const preview=()=>({owner,draft:true,formation:read('formation',formation),order:read('order',order),weather:{wind:0,storm:0,flow:0}});
  function show(p,log){
   const record=log||preview(),{phase,delta}=paint(g,art,record,p);
   const value=log?'#'+log.turn+' · '+phases[phase]+' '+(delta>0?'+':'')+delta:t('陣形示意','陣形見本');
   if(label.textContent!==value)label.textContent=value;
  }
  function play(log){
   root.cancelAnimationFrame(frame);
   let start=null;
   function tick(now){
    if(!canvas.isConnected||document.hidden||canvas.closest('dialog:not([open])'))return;
    if(start===null)start=now;
    const p=reduced.matches?1:Math.min(1,(now-start)/5200);
    show(p,log);
    if(p<1)frame=root.requestAnimationFrame(tick);
   }
   frame=root.requestAnimationFrame(tick);
  }
  L.load(['river','fleet']).then(images=>{
   if(!canvas.isConnected)return;
   if(!images){canvas.parentElement.hidden=true;return;}
   art=images;canvas.width=root.innerWidth<600?992:1488;canvas.height=canvas.width*304/496;
   g.scale(canvas.width/496,canvas.width/496);
   show(.12,report);
   button.disabled=false;button.onclick=()=>play(report);
   for(const input of host.querySelectorAll('[name=formation],[name=order]')){
    input.addEventListener('change',()=>{root.cancelAnimationFrame(frame);show(.14,null);});
   }
  });
 }
 root.GameBattleFlotilla={paint,mount,hulls};
})(window);
