'use strict';
const $=id=>document.getElementById(id),canvas=$('chart'),ctx=canvas.getContext('2d');
const clamp=(x,min,max)=>Math.max(min,Math.min(max,x));
const zones={han:'汉中周边',d22:'燕赵齐鲁'};
const cache=new Map();
let labels=[],data,selected,mode='height',center,zoom,scale,width,height,frame,epoch=0;
const toGrid=p=>[(p[0]-data.origin[0])*8,(p[1]-data.origin[1])*8];
const screen=p=>[(p[0]-center[0])*scale+width/2,(p[1]-center[1])*scale+height/2];

let phase='both',overview=false,wholeReach=false;
const xy=p=>screen(toGrid(p));
const colors={
 height:['#93be90','#c2d39a','#e7db9d','#d7ae73','#ac7451','#92715a','#f8f2d7'],
 grade:['#b8d6a0','#afc577','#ebd485','#e9a35e','#c15e37','#862f28','#512b34']
};
function stops(){
 return mode==='grade'?[0,2,5,10,15,25,40]:data.key==='han'?[0,500,1000,1500,2250,3000,4200]:[0,40,100,250,500,1000,1900];
}
function terrain(){
 const stopsHere=stops(),palette=colors[mode],top=stopsHere.at(-1);
 $('range').textContent=mode==='grade'?'地表坡度 / °':'地表高程 / 米';
 $('ticks').replaceChildren(...[0,2,4,6].map(i=>{const s=document.createElement('span');s.textContent=stopsHere[i];return s}));
 $('ramp').style.background='linear-gradient(to right,'+palette.join(',')+')';
 const key=mode+phase;
 if(data[key])return;
 const water=phase==='old'?data.wet:data.proposed;
 const rgb=palette.map(s=>[1,3,5].map(i=>parseInt(s.slice(i,i+2),16)));
 const lut=Array.from({length:top*10+1},(_,i)=>{
  const j=Math.max(1,stopsHere.findIndex(v=>v>=i/10)),t=(i/10-stopsHere[j-1])/(stopsHere[j]-stopsHere[j-1]);
  return rgb[j].map((v,k)=>v*t+rgb[j-1][k]*(1-t));
 });
 const surface=document.createElement('canvas');
 surface.width=data.width;surface.height=data.heightPx;
 const c=surface.getContext('2d'),img=c.createImageData(surface.width,surface.height);
 for(let i=0;i<data.z.length;i++){
  const z=data.z[i],wet=water[i];
  const shade=(data.shade[i]-128)*(mode==='height'?1:.52);
  const color=lut[clamp(mode==='height'?z*10:data.slope[i],0,lut.length-1)];
  const edge=wet&&(!water[i-1]||!water[i+1]||!water[i-data.width]||!water[i+data.width]);
  for(let k=0;k<3;k++)img.data[4*i+k]=wet?[37,116,151][k]+(edge?33:0):phase==='both'&&data.wet[i]?[151,198,205][k]+shade*.35:color[k]+shade;
  img.data[4*i+3]=255;
 }
 c.putImageData(img,0,0);data[key]=surface;
}
async function load(key){
 const base=async ext=>{
  const r=await fetch(key+'.'+ext);if(!r.ok)throw Error(r.status);
  return ext==='bin'?new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():r.json();
 };
 const [d,b]=await Promise.all([base('json'),base('bin')]);
 const n=d.width*d.height;
 if(b.byteLength!==n*7)throw Error('地形格网大小错误');
 d.heightPx=d.height;delete d.height;
 d.z=new Int16Array(b,0,n);d.slope=new Uint16Array(b,n*2,n);
 d.shade=new Uint8Array(b,n*4,n);d.wet=new Uint8Array(b,n*5,n);
 d.proposed=new Uint8Array(b,n*6,n);
 return d;
}
function line(points,color,w,dash=[]){
 ctx.beginPath();
 for(const p of points)ctx.lineTo(...screen(toGrid(p)));
 ctx.strokeStyle=color;ctx.lineWidth=w;ctx.setLineDash(dash);ctx.stroke();ctx.setLineDash([]);
}
function dot(x,y,r,fill,stroke){
 ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();
 if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1.6;ctx.stroke()}
}
function draw(){
 frame=0;if(!data)return;
 const dpr=window.devicePixelRatio||1;
 width=canvas.clientWidth;height=canvas.clientHeight;
 if(canvas.width!==Math.round(width*dpr)||canvas.height!==Math.round(height*dpr)){
  canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);
 }
 ctx.setTransform(dpr,0,0,dpr,0,0);ctx.lineJoin='round';ctx.lineCap='round';
 scale=zoom*Math.min(width/data.width,height/data.heightPx);
 for(const [i,size] of [data.width,data.heightPx].entries()){
  const m=Math.min(size/2,(i?height:width)/scale/2);
  center[i]=clamp(center[i],m,size-m);
 }
 const [ox,oy]=screen([0,0]);
 ctx.fillStyle='#e5e4d4';ctx.fillRect(0,0,width,height);
 ctx.drawImage(data[mode+phase],ox,oy,data.width*scale,data.heightPx*scale);
 ctx.save();ctx.beginPath();ctx.rect(ox,oy,data.width*scale,data.heightPx*scale);ctx.clip();
 ctx.strokeStyle='#3b533426';ctx.lineWidth=.8;ctx.setLineDash([2,5]);ctx.beginPath();
 for(let i=1;i<6;i++){const x=ox+i*208*scale;ctx.moveTo(x,0);ctx.lineTo(x,height)}
 for(let i=1;i<data.heightPx/240;i++){const y=oy+i*240*scale;ctx.moveTo(0,y);ctx.lineTo(width,y)}
 ctx.stroke();ctx.setLineDash([]);
 if(phase==='old')for(const r of data.roads){line(r,'#66432198',3.1);line(r,'#ffe4a6',1.7)}
 labels=[];
 const taken=[];
 const pins=[];
 const label=(pt,text,color,id,priority=false)=>{
  const [x,y]=xy(pt);
  if(x<0||x>width||y<0||y>height)return;
  ctx.font='600 '+(priority?14:12)+'px system-ui';
  const w=ctx.measureText(text).width+14;
  const v=[[0,-25],[0,26],[w/2+12,0],[-w/2-12,0],[w/2+10,26],[-w/2-10,-26]];
  for(const [dx,dy] of v){
   const u=x+dx,t=y+dy;
   if(u-w/2<2||u+w/2>width-2||t<13||t>height-13)continue;
   if(taken.some(([i,j,k])=>Math.abs(u-i)<(w+k)/2+3&&Math.abs(t-j)<25))continue;
   if(pins.some(p=>Math.abs(u-p[0])<w/2+5&&Math.abs(t-p[1])<17))continue;
   ctx.beginPath();ctx.roundRect(u-w/2,t-11,w,22,4);
   ctx.fillStyle=color;ctx.fill();ctx.strokeStyle='#fff9d7';ctx.lineWidth=1;ctx.stroke();
   ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle='#fff7da';ctx.fillText(text,u,t+.2);
   taken.push([u,t,w]);labels.push([id,u,t,w/2,12]);break;
  }
 };
 for(const el of document.querySelectorAll('.tools,.nav,#bar,#scale,.north')){
  const a=el.getBoundingClientRect(),b=canvas.getBoundingClientRect();
  for(let i=9;i<a.height+10;i+=18)taken.push([a.left-b.left+a.width/2,a.top-b.top+i,a.width]);
 }
 const callouts=[];
 function mark(pt,shape,text,color,id,big){
  const [x,y]=xy(pt),r=big?6:4.5;
  pins.push([x,y]);labels.push([id,x,y,9,9]);
  if(shape==='city')dot(x,y,r,color,'#ffefce');
  else{
   ctx.save();ctx.translate(x,y);if(shape==='port')ctx.rotate(Math.PI/4);
   ctx.fillStyle=color;ctx.fillRect(-r,-r,2*r,2*r);
   ctx.strokeStyle='#fff9e4';ctx.lineWidth=1.5;ctx.strokeRect(-r,-r,2*r,2*r);ctx.restore();
  }
  if(text)callouts.push([pt,text,color,id,big]);
 }
 const ferry=s=>s.kind==='ferry';
 const centre=s=>ferry(s)?s.anchor:s.new.pier.at(-1);
 const ll=centre(selected),[cx,cy]=xy(ll);
 if(phase!=='old'){
  const radius=selected.km*1000;
  ctx.beginPath();ctx.ellipse(cx,cy,radius/535/Math.cos((50-ll[1]/30)*Math.PI/180)*scale,radius/462*scale,0,0,Math.PI*2);
  ctx.fillStyle='#f9cc5320';ctx.fill();ctx.strokeStyle='#674e2dba';ctx.lineWidth=1.5;ctx.setLineDash([5,5]);ctx.stroke();ctx.setLineDash([]);
  if(selected.channel)line(selected.channel,'#e9ffff',2.2,[6,4]);
  if(selected.gap){
   for(const r of selected.water)line(r,'#d2f9fa',2.4,[6,4]);
   line(selected.gap,'#713918',6);line(selected.gap,'#ffc16b',3,[5,5]);
   if(wholeReach)for(const [i,txt] of ['白沟 · 引淇','渤海 · 内河转运'].entries())callouts.push([selected.water[i].at(i?-1:0),txt,'#0d535f',selected.id,true]);
   callouts.push([selected.gap[0],'208 年通航待证','#884316',selected.id,true]);
  }
 }
 const all=[...data.sites.filter(s=>s!==selected),selected];
 for(const site of all){
  const big=site===selected;
  if(ferry(site)){
   line(site.ends,'#203547',big?6:4);line(site.ends,'#fff1bd',big?3:2,[2,5]);
   for(const a of site.ends)dot(...xy(a),4,'#173747','#fff9dd');
   const c=phase==='old'?site.ends[0].map((x,i)=>(x+site.ends[1][i])/2):site.anchor;
   mark(c,'port',site.name,'#6b432a',site.id,big);
   continue;
  }
  for(const which of phase==='both'?['old','new']:[phase]){
   const old=which==='old',r=site[which],color=old?'#55485b':big?'#ac321b':'#126351';
   if(!big&&old&&phase==='both'&&r.road[0][0]===site.new.road[0][0])continue;
   const faded=old&&phase==='both';
   line(r.road,'#fff5d7',big?6:3.6);
   line(r.road,color,big?3.5:2,old?[7,6]:[]);
   line(r.pier,old?'#eed9fd':'#fff8cd',3,[1,5]);
   for(const bridge of r.bridges){line(bridge,'#603b21',6);line(bridge,'#ffe4a6',4,[1,5])}
   const shifted=site.old.road[0][0]!==site.new.road[0][0];
   if(faded&&!shifted)continue;
   const tag=shifted&&phase==='both'?(old?'原·':'拟·'):'';
   mark(r.road[0],'city',big?tag+site.city:'',color,site.id,big);
   if(big&&Math.hypot(...xy(r.pier[0]).map((a,i)=>a-xy(r.pier.at(-1))[i]))>16)
    mark(r.pier[0],'bank','',color,site.id,false);
   mark(r.pier.at(-1),'port',tag+site.name,old?'#55485b':'#005666',site.id,big);
  }
 }
 for(const args of callouts.sort((a,b)=>Number(b[4])-Number(a[4])))label(...args);
 ctx.restore();
 const km=111.32*Math.cos((50-(data.origin[1]+center[1]/8)/30)*Math.PI/180)/208/scale;
 const len=[.2,.5,1,2,5,10,20,50,100,200].filter(i=>i/km<(width<420?54:88)).at(-1)||.1;
 $('scale').style.width=len/km+'px';$('scale').textContent=len+' km';
}
function schedule(){if(!frame)frame=requestAnimationFrame(draw)}
function profile(){
 if(!selected?.new)return;
 const r=phase==='old'?selected.old:selected.new;
 const c=$('profile'),g=c.getContext('2d'),w=c.clientWidth,h=c.clientHeight,dpr=devicePixelRatio||1;
 c.width=w*dpr;c.height=h*dpr;g.scale(dpr,dpr);
 const p=r.profile,max=Math.max(...p),min=Math.min(...p);
 g.beginPath();p.forEach((v,i)=>g.lineTo(i*w/(p.length-1),h-7-(v-min)/(max-min||1)*(h-16)));
 g.lineWidth=1.6;g.strokeStyle='#166052';g.stroke();
 g.lineTo(w,h);g.lineTo(0,h);g.closePath();g.fillStyle='#5f92753d';g.fill();
 $('peak').textContent=(phase==='old'?'原线':'建议线')+' · '+min+' – '+max+' 米';
 $('slope').textContent='平均地表坡度 '+r.mean+'°';
 $('bridges').textContent=r.bridges.length?'沿用原桥位 '+r.bridges.length+' 处':'途中无需过河';
}
function focus(water=false){
 wholeReach=water;
 const s=selected;
 const sets=phase==='both'?[s.old,s.new]:[s[phase]];
 const pts=(water?s.water.flat():s.ends||[...sets.flatMap(r=>[...r.road,...r.pier]),...(s.gap||[])]).map(toGrid);
 const span=[0,1].map(i=>pts.map(p=>p[i]));
 center=span.map(a=>(Math.min(...a)+Math.max(...a))/2);
 const w=canvas.clientWidth,h=canvas.clientHeight;
 const size=span.map(a=>Math.max(...a)-Math.min(...a));
 zoom=clamp(Math.min((w-144)/size[0],(h-156)/size[1])/Math.min(w/data.width,h/data.heightPx),1,48);
 overview=false;schedule();
}
const coord=([x,y])=>(72+x/26).toFixed(3)+'° E '+(50-y/30).toFixed(3)+'° N';
function record(s){
 $('route').value=s.id;$('waterView').hidden=!s.gap;
 for(const b of document.querySelectorAll('[data-site]'))b.setAttribute('aria-pressed',b.dataset.site===s.id);
 for(const id of ['title','action'])$(id).textContent=s[id];
 $('kind').textContent={ferry:'渡口',river:'内河',sea:'海港'}[s.kind];
 $('why').textContent=s.reason;$('limit').textContent=s.caveat;
 for(const id of ['evidence','location']){
  $(id).dataset.score=s[id];$(id).textContent=(id==='location'?'定位':'史据')+' · '+s[id];
 }
 $('radius').textContent='查勘半径 '+s.km+' km';
 const table=$('coords');table.replaceChildren();
 function row(...cols){
  const tr=table.insertRow();for(const item of cols)tr.insertCell().textContent=item;
 }
 $('gradebox').hidden=!!s.ends;
 if(s.ends){
  row('中心',coord(s.ends[0].map((x,i)=>(x+s.ends[1][i])/2)),coord(s.anchor));
  s.ends.forEach((p,i)=>row(i?'北岸':'南岸',coord(p),'保留'));
 }else{
  for(const [title,get] of [['城址',r=>r.road[0]],['岸点',r=>r.pier[0]],['泊位',r=>r.pier.at(-1)]]){
   const a=coord(get(s.old)),b=coord(get(s.new));row(title,a,a===b?'同原位':b);
  }
  row('到岸',s.old.km+' km',s.new.km+' km');
 }
 $('refs').replaceChildren();
 for(const key of s.refs){
  const ref=data.sources[key],link=document.createElement('a'),note=document.createElement('p'),date=document.createElement('span');
  link.href=ref.url;link.textContent=ref.title;link.target='_blank';link.rel='noopener noreferrer';
  note.className='note';note.textContent=ref.note;date.textContent=ref.date;
  $('refs').append(link,date,note);
 }
 profile();document.querySelector('aside').scrollTop=0;
}
function display(){
 if(!data)return;
 for(const k of ['old','both','new','grade','height'])$(k).setAttribute('aria-pressed',k===phase||k===mode);
 terrain();profile();schedule();
}
async function show(zone,id){
 const ticket=++epoch;
 try{
  if(!cache.has(zone)){cache.set(zone,load(zone));$('load').hidden=false}
  const result=await cache.get(zone);if(ticket!==epoch)return;
  data=result;
  const sites=data.sites;
  selected=sites.find(r=>r.id===id)||sites.find(r=>r.id==='qinghe-west')||sites[0];
  $('route').replaceChildren(...sites.map(r=>new Option(r.name+' · '+r.title,r.id)));
  for(const b of document.querySelectorAll('[data-zone]'))b.setAttribute('aria-pressed',zone===b.dataset.zone);
  $('area').textContent=zones[zone];$('count').textContent=zone==='han'?'4 处港口':'15 处港口 · 3 处渡口';
  $('notice').textContent=data.notice;$('export').href=zone+'.geojson';
  record(selected);focus();display();$('load').hidden=true;
  history.replaceState(null,'','#'+selected.id);
 }catch(e){cache.delete(zone);if(ticket!==epoch)return;$('load').hidden=false;$('load').textContent='勘察图载入失败，请刷新';console.error(e)}
}
const jump=id=>show(['han','hanzhong','xicheng','baxi','jiameng'].includes(id)?'han':'d22',id);
for(const b of document.querySelectorAll('[data-zone],[data-site]'))b.onclick=()=>jump(b.dataset.site||b.dataset.zone);
for(const k of ['old','both','new'])$(k).onclick=()=>{phase=k;display()};
for(const k of ['height','grade'])$(k).onclick=()=>{mode=k;display()};
$('route').onchange=e=>jump(e.target.value);
$('waterView').onclick=()=>{phase='both';display();focus(true);canvas.scrollIntoView({block:'nearest'})};
$('focus').onclick=()=>{if(selected){focus();canvas.scrollIntoView({block:'nearest'})}};
$('home').onclick=()=>{if(data){overview=true;wholeReach=false;zoom=1;center=[624,data.heightPx/2];schedule()}};
function pick(x,y){
 const hit=labels.slice().reverse().find(([,u,v,w,h])=>Math.abs(x-u)<=w&&Math.abs(y-v)<=h);
 if(hit)jump(hit[0]);
}
function magnify(k,x=width/2,y=height/2){
 if(!data)return;
 const prev=zoom;zoom=clamp(prev*k,1,60);
 center=center.map((n,i)=>n+((i?y:x)-(i?height:width)/2)*(1-prev/zoom)/scale);schedule();
}
$('plus').onclick=()=>magnify(1.4);$('minus').onclick=()=>magnify(1/1.4);
canvas.onwheel=e=>{e.preventDefault();magnify(Math.exp(-clamp(e.deltaY,-200,200)*.002),e.offsetX,e.offsetY)};
canvas.onkeydown=e=>{
 if(!data)return;
 if(e.key==='Home')$('home').click();
 else if(['=','+','-'].includes(e.key))magnify(e.key==='-'?1/1.3:1.3);
 else if(e.key.startsWith('Arrow')){
  const h=['ArrowLeft','ArrowRight'].includes(e.key);
  center[h?0:1]+=(['ArrowLeft','ArrowUp'].includes(e.key)?-70:70)/scale;schedule();
 }else return;
 e.preventDefault();
};
const pointers=new Map();
let moved=0;
function gesture(){
 const [a,b]=pointers.values();
 return b?[(a[0]+b[0])/2,(a[1]+b[1])/2,Math.hypot(b[0]-a[0],b[1]-a[1])]:[...a,0];
}
canvas.onpointerdown=e=>{
 if(!data||e.button!==0)return;
 canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.offsetX,e.offsetY]);moved=pointers.size>1?100:0;
};
canvas.onpointermove=e=>{
 if(!pointers.has(e.pointerId))return;
 const [u,v,s]=gesture();pointers.set(e.pointerId,[e.offsetX,e.offsetY]);
 const [x,y,t]=gesture();moved+=Math.hypot(x-u,y-v);
 center[0]+=(u-x)/scale;center[1]+=(v-y)/scale;
 if(s&&t)magnify(t/s,x,y);else schedule();
};
canvas.onpointerup=e=>{if(pointers.delete(e.pointerId)&&moved<5)pick(e.offsetX,e.offsetY)};
canvas.onpointercancel=e=>pointers.delete(e.pointerId);
new ResizeObserver(()=>{if(data){profile();if(!overview)focus(wholeReach);else schedule()}}).observe(canvas);
const readHash=()=>jump(location.hash.slice(1)||'han');
window.addEventListener('hashchange',readHash);readHash();
