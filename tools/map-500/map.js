'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const frame=$('#field'),canvas=$('#terrain'),ctx=canvas.getContext('2d');
const W=canvas.width,H=canvas.height;
const regions={
 jiangling:['江陵 · 江夏','長江、漢水按基準河寬的 1.5 倍逐段展寬，保留湖澤、津渡與入港水道。'],
 mobei:['漠北','以金色山麓草原和裸岩為主。沿用原水系，此範圍無劇本城港或道路。'],
 ganges:['恆河平原','沿用原水系。南岸的華氏城、瞻波由平原道路相連，西側保留兩處過水路段。']
};
const controls=$$('.layers input');
let scene,version=0,compare=false,zoom=1,fit=1,tx=0,ty=0;
const assets=new Map();
function image(key,ext='.webp'){
 if(!assets.has(key)){
  const im=new Image();im.src=key+ext;
  assets.set(key,im.decode().then(()=>im));
 }
 return assets.get(key);
}
async function resource(url,binary=false){
 const response=await fetch(url);
 if(!response.ok)throw Error(url);
 return binary?new Uint8Array(await response.arrayBuffer()):response.json();
}
function path(p,collection=new Path2D()){
 collection.moveTo(...p[0]);
 for(let i=1;i<p.length;i++)collection.lineTo(...p[i]);
 return collection;
}
function stroke(p,col,w,dash=[]){
 ctx.lineWidth=w;ctx.strokeStyle=col;ctx.setLineDash(dash);ctx.stroke(p);ctx.setLineDash([]);
}
function wet(x,y){
 if(x<0||y<0||x>=W||y>=H)return false;
 const i=Math.floor(y)*W+Math.floor(x);
 return !!(scene.mask[i>>3]&(1<<(i%8)));
}
function dock([x,y],[u,v],length,width){
 ctx.save();ctx.translate(x,y);ctx.rotate(Math.atan2(v-y,u-x));
 const h=width/2;
 ctx.fillStyle='#26180d96';ctx.fillRect(0,-h+3,length+2,width+2);
 ctx.fillStyle='#5b3a22';ctx.fillRect(-1,-h-1,length+1,width+2);
 for(let a=0;a<length;a+=3){
  ctx.fillStyle=a%2?'#b48150':'#daa362';
  ctx.fillRect(a,-h,2.5,width);
 }
 for(const sign of [-1,1])for(let a=0;a<length;a+=8){
  ctx.fillStyle='#4a2a15';ctx.fillRect(a,sign*h-2,2.5,4);
  ctx.fillStyle='#efc484';ctx.fillRect(a,sign*h-2,2,1.4);
 }
 ctx.restore();
}
function roads(){
 ctx.drawImage(scene.track,0,0);
 const ferries=new Map();
 for(const road of scene.roads)for(const [water,p] of road.parts)if(water){
  const [x,y]=p[0],[a,b]=p.at(-1);
  const id=[Math.round((x+a)/6),Math.round((y+b)/6)].join();
  ferries.set(id,p);
 }
 ctx.save();ctx.lineJoin=ctx.lineCap='round';
 for(const p of ferries.values()){
  const a=p[0],b=p.at(-1),len=Math.hypot(a[0]-b[0],a[1]-b[1]);
  if(len<27){dock(a,b,len,7);continue}
  stroke(path(p),'#ffecafa3',2.4,[2,8]);
  dock(a,p[1],9,7);dock(b,p.at(-2),9,7);
 }
 ctx.restore();
}
function ports(){
 for(const road of scene.roads)if(road.pier)for(const [water,p] of road.pier)if(water){
  const a=p[0],b=p.at(-1);
  dock(a,b,Math.hypot(a[0]-b[0],a[1]-b[1]),12,true);
  ctx.save();ctx.translate(...b);ctx.rotate(Math.atan2(b[1]-a[1],b[0]-a[0]));
  ctx.fillStyle='#23170890';ctx.fillRect(-6,-14,10,33);
  ctx.fillStyle='#603c20';ctx.fillRect(-6,-16,9,32);
  for(let j=-15;j<16;j+=3){
   ctx.fillStyle=j%2?'#dbaf73':'#bd854a';ctx.fillRect(-5,j,7,2.6);
   if(j%2){ctx.fillStyle='#48270e';ctx.fillRect(-6,j,2,2)}
  }
  ctx.fillStyle='#f0cf92';ctx.fillRect(1,-16,1,32);
  ctx.restore();
  // Keep the roof upright as the jetty rotates to meet each bank.
  ctx.save();ctx.translate(...a);
  const face=(color,...pts)=>{const poly=path(pts);poly.closePath();ctx.fillStyle=color;ctx.fill(poly)};
  ctx.fillStyle='#602f16';ctx.fillRect(-8,-5,16,10);
  ctx.fillStyle='#ecc489';ctx.fillRect(-7,-5,14,9);
  ctx.fillStyle='#492d1b';ctx.fillRect(-3,-3,6,8);
  face('#843e1c',[-13,-4],[0,-13],[13,-4],[3,0],[-9,-1]);
  face('#3d3730',[-14,-6],[-4,-14],[5,-14],[14,-6],[2,-4]);
  face('#8b7555',[-14,-6],[-4,-14],[5,-14],[2,-4]);
  stroke(path([[-14,-6],[1,-4],[14,-6]]),'#dca353',1.3);
  stroke(path([[-7,-15],[-4,-14],[5,-14],[7,-15]]),'#f6d695',1.3);
  ctx.restore();
 }
}
function boats(){
 const occupied=scene.cities.concat(scene.ports).map(v=>v.p);
 for(const route of scene.lanes){
  const candidates=route.p.filter(([x,y])=>x>30&&x<W-30&&y>26&&y<H-26&&wet(x,y));
  candidates.sort((a,b)=>clearance(b)-clearance(a));
  function clearance([x,y]){
   return Math.min(...occupied.map(([u,v])=>Math.hypot(x-u,y-v)),x*2,(W-x)*2,y*2,(H-y)*2);
  }
  const p=candidates.find(([x,y])=>clearance([x,y])>125&&[-19,0,19].every(d=>wet(x+d,y+4)&&wet(x+d,y-4)));
  if(!p)continue;
  occupied.push(p);
  ctx.save();ctx.translate(...p);
  if(occupied.length%2)ctx.scale(-1,1);
  ctx.drawImage(scene.boat,-28,-25,56,36);ctx.restore();
 }
}
function city(v){
 const size=v.width;
 ctx.save();ctx.translate(...v.p);ctx.transform(.97,.095,-.24,.96,0,0);
 ctx.drawImage(scene[v.tier],-size/2,-size*.41,size,size*.71);
 ctx.restore();
}
function plaque(v){
 const [x,y]=v.p,wide=v.name.length*15+17;
 ctx.save();ctx.translate(x,y-(v.width*.43+30));
 ctx.beginPath();
 for(const [a,b] of [[-wide+8,-21],[wide-8,-21],[wide,-13],[wide,13],[wide-8,21],[-wide+8,21],[-wide,13],[-wide,-13]])ctx.lineTo(a,b);
 ctx.closePath();ctx.shadowBlur=6;ctx.shadowColor='#0009';ctx.shadowOffsetY=3;
 ctx.fillStyle='#041e1ef5';ctx.fill();ctx.shadowBlur=0;ctx.strokeStyle='#efcc80';ctx.lineWidth=2.3;ctx.stroke();
 ctx.fillStyle='#ffedc7';ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='30px Yu, Ji, serif';ctx.fillText(v.name,0,2);
 ctx.restore();
}
function render(){
 if(!scene)return;
 ctx.drawImage(compare?scene.old:scene.ground,0,0);
 if(!compare){
  if($('#roads').checked)roads();
  if($('#lanes').checked)for(const lane of scene.lanes)stroke(path(lane.p),'#fff7b8cf',2.5,[10,7]);
  if($('#towns').checked){boats();scene.cities.forEach(city);ports()}
  if($('#names').checked)scene.cities.forEach(plaque);
 }
 $('#prior').hidden=!compare;
 $('#compare span').textContent=compare?'返回新圖':'對照舊圖';
 $('#compare').setAttribute('aria-pressed',String(compare));
 const available=scene.ports.length+scene.cities.length>0;
 for(const c of controls)c.disabled=compare||!(c.id==='lanes'?scene.lanes.length:c.id==='roads'?scene.roads.length:available);
 $('#pin').hidden=true;
 $('#where').textContent=scene.origin.join(' , ')+'　/　'+(compare?'4.26':'5.0');
}
function layout(){
 const w=frame.clientWidth,h=frame.clientHeight;
 fit=Math.min(w/W,h/H);
 const s=fit*zoom;
 const limit=(t,a)=>Math.max(-Math.max(a,0),Math.min(t,Math.max(a,0)));
 tx=limit(tx,(W*s-w)/2);ty=limit(ty,(H*s-h)/2);
 canvas.style.transform='translate('+(tx+(w-W*s)/2)+'px,'+(ty+(h-H*s)/2)+'px) scale('+s+')';
 $('#level').value=Math.round(zoom*100)+'%';
 $('#pin').hidden=true;
}
function reset(){zoom=1;tx=ty=0;layout()}
function scaleTo(f,x=0,y=0){
 const prev=zoom;zoom=Math.min(8,Math.max(1,f));
 tx=x+(tx-x)*zoom/prev;ty=y+(ty-y)*zoom/prev;layout();
}
async function show(key){
 const id=++version;
 frame.removeAttribute('data-loaded');$('#status').hidden=false;
 $('#status').textContent='展卷中…';
 try{
  const [survey,ground,old,mask,boat,normal,large,track]=await Promise.all([
   resource(key+'.json'),image(key),image(key+'-426'),resource(key+'.mask',true),
   image('map-river-boat'),image('normal'),image('large'),image(key+'-roads','.png'),
   document.fonts.load('30px Yu'),document.fonts.load('30px Ji')
  ]);
  if(id!==version)return;
  scene={...survey,ground,old,mask,boat,normal,large,track};
  for(const button of $$('nav button'))button.setAttribute('aria-pressed',String(button.dataset.region===key));
  const [title,desc]=regions[key];
  $('#caption').textContent=title;
  $('#note').textContent=desc;
  $('#status').hidden=true;compare=false;reset();render();frame.dataset.loaded=key;
  history.replaceState(null,'','#'+key);
 }catch(e){$('#status').textContent='載入失敗　'+e.message;console.error(e)}
}
for(const btn of $$('nav button')){
 const key=btn.dataset.region;
 btn.style.backgroundImage='linear-gradient(90deg,#041818e6,#06161722),url('+key+'.webp)';
 btn.onclick=()=>show(key);
}
const pts=new Map();
function pointer(e){
 const r=frame.getBoundingClientRect();
 return [e.clientX-(r.left+r.width/2),e.clientY-(r.top+r.height/2)];
}
function pin(e){
 const rect=canvas.getBoundingClientRect();
 const x=(e.clientX-rect.left)/(fit*zoom),y=(e.clientY-rect.top)/(fit*zoom);
 const node=scene.cities.concat(scene.ports).sort((a,b)=>distance(a)-distance(b)).find(n=>distance(n)<(n.bank?18:44));
 function distance(n){return Math.hypot(x-n.p[0],y-n.p[1])}
 const label=$('#pin');label.hidden=!node||compare;
 if(!label.hidden){
  label.textContent=node.name+'　'+node.xy.map(n=>n.toFixed(3)).join(' , ');
  const [px,py]=pointer(e);
  label.style.left=Math.max(5,Math.min(px+frame.clientWidth/2+14,frame.clientWidth-label.offsetWidth-5))+'px';
  label.style.top=Math.max(4,py+frame.clientHeight/2-62)+'px';
 }
}
frame.onwheel=e=>{e.preventDefault();scaleTo(zoom*Math.exp(-e.deltaY*.0017),...pointer(e))};
frame.onpointerdown=e=>{frame.setPointerCapture(e.pointerId);pts.set(e.pointerId,pointer(e))};
frame.onpointermove=e=>{
 if(!pts.has(e.pointerId)){if(scene&&e.pointerType==='mouse')pin(e);return}
 const old=pts.get(e.pointerId),p=pointer(e);pts.set(e.pointerId,p);
 if(pts.size===1){tx+=p[0]-old[0];ty+=p[1]-old[1];layout()}
 if(pts.size===2){
  const a=[...pts.values()].find(v=>v!==p);
  const d=v=>Math.hypot(v[0]-a[0],v[1]-a[1]);
  scaleTo(zoom*d(p)/Math.max(1,d(old)),(p[0]+a[0])/2,(p[1]+a[1])/2);
 }
};
frame.onpointerup=e=>{pts.delete(e.pointerId);if(scene)pin(e)};
frame.onpointercancel=e=>pts.delete(e.pointerId);
frame.onpointerleave=()=>$('#pin').hidden=true;
frame.ondblclick=e=>zoom>1?reset():scaleTo(2,...pointer(e));
$('#compare').onclick=()=>{compare=!compare;render()};
$('#reset').onclick=reset;
$('#native').onclick=()=>scaleTo(1/fit);
$('#out').onclick=()=>scaleTo(zoom/1.35);
$('#in').onclick=()=>scaleTo(zoom*1.35);
$('#full').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen();
if(!document.fullscreenEnabled)$('#full').hidden=true;
for(const control of controls)control.onchange=render;
$('#save').onclick=e=>{
 if(!scene){e.preventDefault();return}
 e.currentTarget.download=scene.name+(compare?'-426':'-500')+'.png';
 e.currentTarget.href=canvas.toDataURL();
};
const landscape=matchMedia('(max-width:940px) and (orientation:landscape)');
function compact(){
 if(landscape.matches)$('aside').prepend($('#compare'));
 else $('header').insertBefore($('#compare'),$('#full'));
}
compact();landscape.onchange=compact;
new ResizeObserver(layout).observe(frame);
function openHash(){
 const key=location.hash.slice(1);
 show(Object.hasOwn(regions,key)?key:'jiangling');
}
window.addEventListener('hashchange',openHash);
openHash();
