'use strict';
const $=selector=>document.querySelector(selector);
const paper=$('#paper'),terrain=$('#terrain'),map=$('#map'),slider=$('#strength'),date=$('#date');
const current=Number(slider.defaultValue);
const params=new URLSearchParams(location.hash.slice(1));
const clamp=(n,a,b)=>Math.min(b,Math.max(a,n));
function number(key,defaultValue){
 const n=Number(params.get(key));
 return params.get(key)&&Number.isFinite(n)?n:defaultValue;
}
const cameras={luoyang:[1052,487,19],hanzhong:[909,495,20],yongchang:[779,860,20],
               liaodong:[1325,286,13],donglai:[1259,383,17]};
const camera={x:number('x',1052),y:number('y',487),z:number('z',19)};
let scope=params.get('scope')==='full'?'full':'core',layer=params.get('layer')==='district'?'district':'realm';
let strength=clamp(Math.round(number('v',current)),0,100),trace=params.get('raw')==='1',comparing=false;
let drawing,expand,frame=0,loaded=0,notice,geometry;
const svg=(name,attrs,parent)=>{
 const el=document.createElementNS('http://www.w3.org/2000/svg',name);
 for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
 parent.append(el);
 return el;
};
function message(text,duration=0){
 clearTimeout(notice);
 $('#message').textContent=text;
 $('#message').hidden=!text;
 if(duration)notice=setTimeout(()=>message(''),duration);
}
function sync(){
 for(const b of document.querySelectorAll('.tabs button'))b.setAttribute('aria-pressed',b.value===scope||b.value===layer);
 $('#trace').setAttribute('aria-pressed',trace);
 $('main').classList.toggle('district',layer==='district');
 const v=comparing?current:strength;
 $('#value').textContent=v+'%';
 slider.value=v;
 slider.style.setProperty('--fill',v+'%');
 $('#compare').classList.toggle('active',comparing);
 for(const b of document.querySelectorAll('.ticks button'))b.classList.toggle('chosen',+b.value===v);
}
function remember(){
 if(!drawing)return;
 const p=new URLSearchParams({v:strength,date:drawing.id,scope,layer,x:+camera.x.toFixed(3),y:+camera.y.toFixed(3),z:+camera.z.toFixed(3),raw:+trace});
 const hash='#'+p;
 if(hash!==location.hash)history.replaceState(null,'',hash);
}
function update(){
 if(!frame)frame=requestAnimationFrame(()=>{frame=0;if(drawing)paint();});
}
function viewport(){
 const w=paper.clientWidth,h=paper.clientHeight;
 const wide=scope==='full',x0=wide?-312:0,y0=wide?-300:0,dw=1872-x0,dh=1800-y0;
 const base=Math.min(w/dw,h/dh);
 camera.z=clamp(camera.z,1,Math.max(56,24/base));
 const scale=base*camera.z;
 const width=w/scale,height=h/scale;
 camera.x=width>=dw?x0+dw/2:clamp(camera.x,x0+width/2,1872-width/2);
 camera.y=height>=dh?y0+dh/2:clamp(camera.y,y0+height/2,1800-height/2);
 return {w,h,scale,x:camera.x-width/2,y:camera.y-height/2,width,height};
}
function drawNames(g,visible){
 const group=$('#labels'),s=g.scale;
 group.replaceChildren();
 const cities=drawing.cities;
 // The centroids and sizes are taken from the game's collision-checked title sites.
 if(layer==='realm'){
  for(const {i,x,y,size,vertical} of drawing.labels){
   if(!visible([x,y,x,y])||size*s<10||size*s>135)continue;
   const el=svg('text',{x,y,'font-size':Math.min(34/s,size),'stroke-width':3/s,
    'dominant-baseline':'central','writing-mode':vertical?'vertical-rl':'horizontal-tb',opacity:0.88},group);
   el.textContent=cities[i].owner;
  }
 }
 const used=[];
 for(const c of cities){
  const {x,y}=c;
  if(!visible([x,y,x,y]))continue;
  const r=clamp(s*1.5,1.4,5.2);
  svg('circle',{cx:x,cy:y,r:r/s,stroke:'#241d12',fill:'#f5ce78','stroke-width':1.8/s},group);
  if(s<1.5||used.some(n=>Math.abs(n.y-y)*s<20&&Math.abs(n.x-x)*s<78))continue;
  const name=svg('text',{x,y:y-11/s,'font-size':15/s,'stroke-width':3.2/s},group);
  name.textContent=c.name;
  used.push(c);
 }
}
function paint(){
 const g=viewport();
 const {x,y,width,height,scale}=g;
 const box=[x,y,width,height].join(' ');
 const moved=box!==geometry;
 const value=comparing?current:strength;
 const visible=([a,b,c,d])=>c>=x-2&&a<=x+width+2&&d>=y-2&&b<=y+height+2;
 if(moved){
  terrain.setAttribute('viewBox',box);
  map.setAttribute('viewBox',box);
  terrain.dataset.zoom=camera.z;
  GameMapLandscape.detail(terrain,scale);
  $('#zoom').value=Math.round(camera.z*100)+'%';
  $('#out').disabled=camera.z<=1;
  $('#in').disabled=scale>=24&&camera.z>=56;
  drawNames(g,visible);
  geometry=box;
 }
 for(const c of drawing.cities){
  const show=visible(c.box);
  if(show!==c.visible){c.path.style.display=show?'':'none';c.visible=show;}
  if(show&&c.amount!==value){
   c.path.setAttribute('d',expand(c.fill,value));
   c.amount=value;
  }
 }
 let frontier='',district='',water='',baseline='';
 for(const edge of drawing.edges){
  if(!visible(edge.box))continue;
  const d=expand(edge.line,value);
  if(edge.boundary)frontier+=d;else district+=d;
  water+=edge.water;
  if(trace&&(edge.boundary||layer==='district'))baseline+=expand(edge.line,0);
 }
 for(const [id,d] of [['front',frontier],['local',district],['river',water],['ghost',baseline]]){
  const node=$('#'+id);
  if(node.getAttribute('d')!==d)node.setAttribute('d',d);
 }
 map.dataset.amount=value;
 map.dataset.date=drawing.id;
 map.dataset.scope=scope;
}
function recolor(){
 if(!drawing)return;
 for(const c of drawing.cities){
  c.path.setAttribute('fill',c[layer]);
  c.path.setAttribute('fill-opacity',layer==='realm'&&c.side==='neutral' ? .07 : 1);
 }
 geometry=null;
 sync();update();
}
async function fetchFile(url,mode='json'){
 const response=await fetch(url);
 if(!response.ok)throw Error(url);
 return response[mode]();
}
async function select(){
 const ticket=++loaded;
 const id=date.value;
 message('正在切换地图…');
 $('#tip').hidden=true;
 try{
  const data=await fetchFile('dates/'+id+'-'+scope+'.json');
  if(ticket!==loaded)return;
  drawing=data;
  const wide=data.wide;
  if(wide)terrain.dataset.rim='510';else delete terrain.dataset.rim;
  terrain.dataset.mapMonth=data.month;
  const dir=GameMapLandscape.gisDirectory(data.month);
  const base=$('#base');
  const file='assets/map-426/'+dir+(wide?'expanded':'world')+'.webp';
  const values=wide?[-312,-300,2184,2100]:[0,0,1872,1800];
  ['x','y','width','height'].forEach((k,i)=>base.setAttribute(k,values[i]));
  if(base.getAttribute('href')!==file)base.setAttribute('href',file);
  const fills=$('#colors');
  fills.replaceChildren();
  for(const c of data.cities)c.path=svg('path',{'data-city':c.id},fills);
  const places=$('#place');
  places.querySelector('optgroup')?.remove();
  const group=document.createElement('optgroup');
  group.label='按城池定位';
  for(const c of [...data.cities].sort((a,b)=>a.name.localeCompare(b.name,'zh-Hans'))){
   group.append(new Option(c.name+(c.name===c.seat?'':' · '+c.seat),'city-'+c.id));
  }
  places.append(group);
  places.value='';
  recolor();message('');remember();
 }catch(error){
  if(ticket!==loaded)return;
  message('地图未能打开，请刷新重试');
  console.error(error);
 }
}
function focus(x,y,z){
 Object.assign(camera,{x,y,z});
 $('#tip').hidden=true;
 viewport();update();remember();
}
function local(x,y,g){
 const r=paper.getBoundingClientRect();
 return [g.x+(x-r.left)/g.scale,g.y+(y-r.top)/g.scale];
}
function zoomBy(ratio,cx,cy,oldX=cx,oldY=cy){
 const g=viewport(),before=local(oldX,oldY,g);
 camera.z*=ratio;
 const after=local(cx,cy,viewport());
 camera.x+=before[0]-after[0];camera.y+=before[1]-after[1];
 $('#tip').hidden=true;
 update();
}
function centerZoom(factor){
 const r=paper.getBoundingClientRect();
 zoomBy(factor,r.left+r.width/2,r.top+r.height/2);
 viewport();remember();
}
const picker=document.createElement('canvas').getContext('2d');
function inspect(e){
 if(!drawing)return;
 const g=viewport(),[x,y]=local(e.clientX,e.clientY,g);
 const hit=drawing.cities.find(c=>{
  const [a,b,f,h]=c.box;
  if(x<a||x>f||y<b||y>h)return false;
  // Pick using untouched survey lines, regardless of the visible interpolation.
  c.hit??=new Path2D(expand(c.fill,0));
  return picker.isPointInPath(c.hit,x,y,'evenodd');
 });
 const tip=$('#tip');
 tip.hidden=!hit;
 if(hit){
  tip.textContent=[hit.name,hit.seat,hit.owner].filter((v,i,a)=>v&&a.indexOf(v)===i).join(' · ');
  const r=paper.getBoundingClientRect();
  tip.style.left=clamp(e.clientX-r.left+10,8,g.w-tip.offsetWidth-8)+'px';
  tip.style.top=clamp(e.clientY-r.top-50,6,g.h-50)+'px';
 }
}
const pointers=new Map();
let start,dragged=false,wheelTimer;
function gesture(){
 const [[x,y],[u,v]=[x,y]]=[...pointers.values()];
 return [(x+u)/2,(y+v)/2,Math.max(1,Math.hypot(x-u,y-v))];
}
paper.onpointerdown=e=>{
 if(e.button!==0)return;
 paper.setPointerCapture(e.pointerId);
 pointers.set(e.pointerId,[e.clientX,e.clientY]);
 start=[e.clientX,e.clientY];
 dragged=pointers.size>1;
};
paper.onpointermove=e=>{
 if(!pointers.has(e.pointerId))return;
 const [a,b,d]=gesture();
 pointers.set(e.pointerId,[e.clientX,e.clientY]);
 const [x,y,len]=gesture();
 if(Math.hypot(start[0]-e.clientX,start[1]-e.clientY)>3)dragged=true;
 if(dragged)zoomBy(len/d,x,y,a,b);
};
paper.onpointerup=e=>{
 if(!dragged)inspect(e);
 pointers.delete(e.pointerId);
 if(!pointers.size){viewport();remember();}
};
paper.onlostpointercapture=paper.onpointercancel=e=>pointers.delete(e.pointerId);
paper.onwheel=e=>{
 e.preventDefault();
 zoomBy(Math.exp(-clamp(e.deltaY,-180,180)*.0025),e.clientX,e.clientY);
 clearTimeout(wheelTimer);wheelTimer=setTimeout(remember,180);
};
paper.onkeydown=e=>{
 if(['+','=','-'].includes(e.key))centerZoom(e.key==='-' ? .8 : 1.25);
 else if(e.key.startsWith('Arrow')){
  const d=70/viewport().scale;
  focus(camera.x+({ArrowRight:d,ArrowLeft:-d}[e.key]||0),camera.y+({ArrowDown:d,ArrowUp:-d}[e.key]||0),camera.z);
 }else return;
 e.preventDefault();
};
$('#in').onclick=()=>centerZoom(1.4);
$('#out').onclick=()=>centerZoom(1/1.4);
$('#home').onclick=()=>focus(...cameras.luoyang);
$('#place').onchange=e=>{
 const key=e.target.value;
 const c=drawing.cities.find(c=>'city-'+c.id===key);
 if(c)focus(c.x,c.y,16);
 else if(key==='bend'){
  // Zoom to the same two-sided mountain boundary at comparable screen density.
  const g=viewport();
  focus(839,833,22*camera.z/g.scale);
 }else if(key==='all')focus(900,600,1);
 else focus(...cameras[key]);
 e.target.value='';
};
for(const b of document.querySelectorAll('#layer button'))b.onclick=()=>{layer=b.value;recolor();remember();};
for(const b of document.querySelectorAll('#extent button'))b.onclick=()=>{
 if(scope!==b.value){scope=b.value;sync();select();}
};
$('#trace').onclick=()=>{trace=!trace;sync();update();remember();};
function choose(value){
 strength=Number(value);
 comparing=false;
 sync();update();
}
slider.oninput=()=>choose(slider.value);
slider.onchange=remember;
for(const b of document.querySelectorAll('.ticks button'))b.onclick=()=>{choose(b.value);remember();};
$('#restore').onclick=()=>{choose(current);remember();};
const compare=$('#compare');
function hold(on){
 if(comparing===on)return;
 comparing=on;sync();update();
}
compare.onpointerdown=e=>{compare.setPointerCapture(e.pointerId);hold(true);};
compare.onlostpointercapture=compare.onpointercancel=compare.onpointerup=compare.onblur=()=>hold(false);
compare.onkeydown=e=>{if([' ','Enter'].includes(e.key)){e.preventDefault();hold(true);}};
compare.onkeyup=()=>hold(false);
compare.oncontextmenu=e=>e.preventDefault();
window.addEventListener('blur',()=>hold(false));
$('#share').onclick=async()=>{
 remember();
 try{
  await navigator.clipboard.writeText(location.href);
  message('已复制当前视角 · 柔化 '+strength+'%',1800);
 }catch{
  $('#link').value=location.href;
  $('dialog').showModal();$('#link').select();
 }
};
date.onchange=select;
new ResizeObserver(()=>{geometry=null;update();}).observe(paper);
async function boot(){
 sync();
 const [options,index,buffer]=await Promise.all([fetchFile('menu.json'),fetchFile('arcs.json'),fetchFile('samples.bin','arrayBuffer')]);
 expand=BorderCurves.engine(index,new Float64Array(buffer));
 date.replaceChildren(...options.map(r=>new Option(r.title,r.id)));
 date.value=options.find(r=>r.id===params.get('date'))?.id||options[0].id;
 date.disabled=false;
 await select();
}
boot().catch(e=>{message('地图数据读取失败，请刷新重试');console.error(e);});
