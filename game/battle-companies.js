// Painting and picking deliberately use different extents. One logical tile is 16.
(function(root){
 'use strict';
 const L=root.GameBattleLand;
 const frames=[[3,68,451,354],[463,52,409,369],[873,30,462,414],[1336,7,437,433],
               [3,507,451,360],[463,484,409,378],[873,462,462,424],[1336,456,437,428]];
 const models=['infantry','archer','cavalry','general'];
 const gold='#ffe39a',dark='#241c13',ink='#112d29';
 // Mixed companies display their most numerous squad type using the
 // existing deployment thresholds. The commander's marker remains mounted.
 function type(officer,leader,count,ratios,martial){
  if(leader)return 'general';
  const tier=officer?.tier??[1000,2000,3500,5000,7500,10000,15000].filter(n=>officer?.experience>=n).length;
  const strength=martial??officer?.profile?.martial_strength;
  const index=8*Math.min(7,tier)+(strength>=80?0:strength>=50?2:4);
  if(!ratios||!count||!ratios[index+1])return 'infantry';
  const foot=Math.min(count,ratios[index]-1),horse=Math.max(0,count-ratios[index+1]+1),bow=count-foot-horse;
  return horse>foot&&horse>bow?'cavalry':bow>foot?'archer':'infantry';
 }
 function faction(battle,side){
  const blue=battle.attacker==='wei'||battle.defender!=='wei'&&battle.attacker!=='wu'&&battle.defender==='wu';
  return (side==='attackers')===blue;
 }
 function line(g,a,b,color,width){
  g.beginPath();g.moveTo(...a);g.lineTo(...b);g.lineWidth=width;g.strokeStyle=color;g.stroke();
 }
 function text(g,value,x,y,size,color=gold,align='center',limit=490){
  g.fillStyle=color;g.font='bold '+size+'px "Songti TC","Noto Serif CJK TC",serif';
  g.textAlign=align;g.textBaseline='middle';g.fillText(String(value),x,y,limit);
 }
 // Cloth is a pair of cubic edges on the same moving spine. Only the free edge flutters.
 function standard(g,x,y,h,blue,letter,phase,flip=false){
  const wave=Math.sin(phase),lift=Math.cos(phase*.83)*.044;
  g.save();g.translate(x,y);g.scale(flip?-h:h,h);
  line(g,[0,0],[.58+wave*.06,.16],'#34230f73',.047);
  line(g,[0,0],[0,-1.02],dark,.047);
  line(g,[-.008,0],[-.008,-1.02],gold,.018);
  g.fillStyle='#ffe7a3';g.beginPath();g.moveTo(0,-1.11);g.lineTo(.044,-1.01);
  g.lineTo(0,-.965);g.lineTo(-.044,-1.01);g.closePath();g.fill();g.strokeStyle=dark;g.lineWidth=.015;g.stroke();
  const cloth=g.createLinearGradient(0,0,.64,0);
  (blue?['#13335e','#3982bc','#123766','#3476a7','#102d48']:['#661511','#d74229','#8c1512','#d74826','#56110d']).forEach((v,i)=>cloth.addColorStop(i/4,v));
  const edge=(d,c,w)=>{
   g.beginPath();g.moveTo(.007,-.95+d);
   g.bezierCurveTo(.25,-1.08+d,.43,-.83+lift+d,.65,-.94+lift+d);
   g.lineTo(.61+wave*.04,-.64+lift);g.lineTo(.67,-.33+lift-d);
   g.bezierCurveTo(.46,-.21+lift-d,.28,-.5-d,.007,-.34-d);
   g.closePath();g.strokeStyle=c;g.lineWidth=w;
   if(!d){g.fillStyle=cloth;g.fill();}g.stroke();
  };
  edge(0,dark,.052);edge(.012,'#e8af52',.026);edge(.052,gold,.012);
  for(let i=0;i<3;i++)line(g,[.64,-.83+i*.19+lift],[.79+wave*.045,-.77+i*.19+lift*2],blue?'#183154':'#791610',.05);
  g.translate(.31,-.646+lift*.3);if(flip)g.scale(-1,1);
  text(g,letter,.008,.024,.41,dark);text(g,letter,0,0,.41,'#fff4cb');
  g.restore();
 }
 function halo(g,x,y,w,selected){
  g.beginPath();g.ellipse(x,y,w*.56,w*.24,0,0,Math.PI*2);
  g.fillStyle='#ffdb5344';g.fill();
  for(const [c,s] of [[dark,.106],[selected?'#ffde68':'#fff2cc',.063]]){
   g.strokeStyle=c;g.lineWidth=w*s;g.stroke();
  }
 }
 const silhouettes=new WeakMap();
 function shadow(g,image,r,x,y,w,h,flip,phase,jump){
  let all=silhouettes.get(image);
  if(!all){all=new Map();silhouettes.set(image,all);}
  if(!all.has(r)){
   const layer=L.sheet(108,108,1);
   layer.drawImage(image,...r,0,0,108,108);
   layer.globalCompositeOperation='source-in';layer.fillStyle='#22190d';
   layer.fillRect(0,0,108,108);all.set(r,layer.canvas);
  }
  g.save();g.translate(x+jump*.3,y);
  g.globalAlpha*=.42-Math.min(.28,jump*.08);
  g.transform(flip?-1:1,.04,-.48-.03*Math.sin(phase),-.22,0,0);
  g.drawImage(all.get(r),-w/2,-h,w,h);g.restore();
 }
 function model(g,image,{x,y,w=13,kind,blue,flip,selected,allowed,letter,phase=0,jump=0,ghost=false,flagSize=w}){
  const k=models.indexOf(kind),r=frames[(blue?4:0)+Math.max(0,k)],h=w*r[3]/r[2];
  g.save();g.imageSmoothingEnabled=true;
  if(ghost)g.globalAlpha=.45;
  L.shade(g,x+w*.16+jump*.5,y-w*.05,w*.76,w*.24,.85-jump/w);
  shadow(g,image,r,x,y,w,h,flip,phase,jump);
  if(selected||allowed)halo(g,x,y-w*.04,w,selected);
  if(letter)standard(g,x+(flip?.34:-.34)*w,y-Math.min(y-flagSize*1.12,w*.49),flagSize,blue,letter,phase,flip);
  L.stamp(g,image,r,x,y-jump,w,h,flip);
  if(ghost)line(g,[x-w*.38,y],[x+w*.36,y-h],gold,1);
  g.restore();
 }
 function ribbon(g,y,width,height){
  const gradient=g.createLinearGradient(0,y,0,y+height);
  gradient.addColorStop(0,'#19413a');gradient.addColorStop(1,'#081b1b');
  g.fillStyle=gradient;g.fillRect(0,y,width,height);
  line(g,[0,y],[width,y],gold,1);
  line(g,[width/2,y+5],[width/2,y+height-5],'#cda06188',.6);
 }
 function tactical(g,image,rows,phase,lens){
  const occupied=new Set(rows.map(p=>Math.round(p.x)+':'+Math.round(p.y)));
  // Keep neighbours outside the viewport in the flag-spacing calculation.
  // Include a full halo around the tile for pole, cloth, shadow and selection.
  if(lens?.scale>1){
   const x=lens.x,y=lens.y,right=x+L.W/lens.scale,bottom=y+L.H/lens.scale;
   rows=rows.filter(p=>p.x>=x-24&&p.x<=right+24&&p.y>=y-24&&p.y<=bottom+24);
  }
  for(const p of rows.sort((a,b)=>Number(b.ghost)-Number(a.ghost)||a.y-b.y)){
   const {x,y,commander,blue,ghost}=p,w=commander?14:13;
   const room=y>21&&!occupied.has(x+':'+(y-16));
   const wave=phase+x*.2;
   model(g,image,{...p,w,y:y+5,letter:null,jump:p.moving?Math.abs(Math.sin(phase*2))*1.55:0});
   if(!ghost){
    const color=blue?'#163e6e':'#8d2115';
    g.fillStyle=dark;g.fillRect(x-6.5,y+5,13,2.4);
    g.fillStyle=color;g.fillRect(x-6,y+5.3,12,1.8);
    g.fillStyle=blue?'#86e2ff':'#ff9c58';g.fillRect(x-6,y+5.6,1.2*p.teams,1.12);
    const flip=x>476;
    standard(g,x+(flip?6:-6),y+(room?-2:1.5),room?(commander?17:14):8.3,blue,p.letter,wave,flip);
   }
  }
 }
 function create(redraw){
  let image,pending;
  return {ready(){
   if(!pending)pending=L.asset('companies').then(im=>{image=im;if(im)redraw();});
   return image;
  }};
 }
 root.GameBattleCompanies={create,model,type,faction,tactical,standard,line,text,ribbon,frames,models};
})(window);
