'use strict';
const $=id=>document.getElementById(id),canvas=$('chart'),ctx=canvas.getContext('2d');
const clamp=(x,min,max)=>Math.max(min,Math.min(max,x));
const zones={han:'汉中周边',d22:'燕赵齐鲁'};
const cache=new Map();
let labels=[],data,selected,filter,mode='height',center,zoom,scale,width,height,frame,epoch=0,cursor;
const toGrid=p=>[(p[0]-data.origin[0])*8,(p[1]-data.origin[1])*8];
const screen=p=>[(p[0]-center[0])*scale+width/2,(p[1]-center[1])*scale+height/2];
const grid=(x,y)=>[(x-width/2)/scale+center[0],(y-height/2)/scale+center[1]];
const name=k=>data.towns[k]?.name??data.byPort.get(k)?.name;
let portMode=false;
const options=()=>portMode?data.ports:data.routes;
function routeTitle(r){
 return r.access?name(r.from)+' → '+r.name+(r.kind==='sea'?' · 海港':' · 内河'):name(r.from)+' → '+name(r.to);
}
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
 if(data[mode])return;
 const rgb=palette.map(s=>[1,3,5].map(i=>parseInt(s.slice(i,i+2),16)));
 const lut=Array.from({length:top*10+1},(_,i)=>{
  const j=Math.max(1,stopsHere.findIndex(v=>v>=i/10)),t=(i/10-stopsHere[j-1])/(stopsHere[j]-stopsHere[j-1]);
  return rgb[j].map((v,k)=>v*t+rgb[j-1][k]*(1-t));
 });
 const surface=document.createElement('canvas');
 surface.width=data.width;surface.height=data.heightPx;
 const c=surface.getContext('2d'),img=c.createImageData(surface.width,surface.height);
 for(let i=0;i<data.z.length;i++){
  const z=data.z[i],wet=data.wet[i];
  const shade=(data.shade[i]-128)*(mode==='height'?1:.52);
  const color=lut[clamp(mode==='height'?z*10:data.slope[i],0,lut.length-1)];
  const edge=wet&&(!data.wet[i-1]||!data.wet[i+1]||!data.wet[i-data.width]||!data.wet[i+data.width]);
  for(let k=0;k<3;k++)img.data[4*i+k]=wet?[37,116,151][k]+(edge?33:0):color[k]+shade;
  img.data[4*i+3]=255;
 }
 c.putImageData(img,0,0);data[mode]=surface;
}
async function load(key){
 const base=async ext=>{
  const r=await fetch(key+'.'+ext);if(!r.ok)throw Error(r.status);
  return ext==='bin'?new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():r.json();
 };
 const [d,b]=await Promise.all([base('json'),base('bin')]);
 const n=d.width*d.height;
 if(b.byteLength!==n*6)throw Error('地形格网大小错误');
 d.heightPx=d.height;delete d.height;
 d.z=new Int16Array(b,0,n);d.slope=new Uint16Array(b,n*2,n);
 d.shade=new Uint8Array(b,n*4,n);d.wet=new Uint8Array(b,n*5,n);
 d.access=!!d.ports[0]?.access;
 d.byPort=new Map(d.ports.map(p=>[p.id,p]));
 for(const r of d.access?[...d.routes,...d.ports]:d.routes){
  let total=0;
  r.land=r.access?r.points.slice(0,r.points.length-r.pier.length+1):r.points;
  r.lengths=r.land.map(([x,y],i)=>{
   if(i)total+=Math.hypot((x-r.points[i-1][0])*111.32*Math.cos((50-y/30)*Math.PI/180)/26,(y-r.points[i-1][1])*110.97/30);
   return total;
  });
 }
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
function road(r,active){
 const size=clamp(scale**.45, .84,1.8);
 if(r.access){
  const {pier,land}=r;
  line(land,'#fffbe9',size*(active?6:4.8));
  line(land,active?'#bc331e':'#006775',size*(active?3.6:2.7));
  line(pier,'#41311e',size*4);
  ctx.save();ctx.lineCap='butt';
  line(pier,'#fff3bc',size*2.6,[4*size,3*size]);
  ctx.restore();
  const a=screen(toGrid(r.landing)),b=screen(toGrid(pier.at(-1)));
  if(Math.hypot(a[0]-b[0],a[1]-b[1])>17)dot(...a,4,'#fff3bc','#49381c');
  return;
 }
 line(r.points,active?'#fff6d9':'#58371f',size*(active?6:4.7));
 line(r.points,active?'#bc331e':'#ffe5a0',size*(active?3.6:2.6));
}
function crossing(c){
 if(c.kind==='ferry'){
  line(c.points,'#075572',6);line(c.points,'#fff6cc',2.6,[1,4]);
 }else{
  line(c.points,'#482817',7);line(c.points,'#f6ce88',4.9);line(c.points,'#774724',4.7,[.6,3.3]);
 }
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
 ctx.drawImage(data[mode],ox,oy,data.width*scale,data.heightPx*scale);
 ctx.save();ctx.beginPath();ctx.rect(ox,oy,data.width*scale,data.heightPx*scale);ctx.clip();
 ctx.strokeStyle='#3b533426';ctx.lineWidth=.8;ctx.setLineDash([2,5]);ctx.beginPath();
 for(let i=1;i<6;i++){const x=ox+i*208*scale;ctx.moveTo(x,0);ctx.lineTo(x,height)}
 for(let i=1;i<data.heightPx/240;i++){const y=oy+i*240*scale;ctx.moveTo(0,y);ctx.lineTo(width,y)}
 ctx.stroke();ctx.setLineDash([]);
 const routes=$('roads').checked?data.routes.filter(r=>r!==selected&&(!filter||[r.from,r.to].includes(filter))):[];
 const portLayer=$('ports').checked;
 if(portLayer){
  for(const pair of Object.values(data.holds))crossing({kind:'ferry',points:pair});
  for(const p of data.ports){
   if(data.access){
    if(p!==selected&&(!filter||p.from===filter))routes.push(p);
   }else{
    line(p.path,'#4c402b',3.5);line(p.path,'#fff4cb',2,[4,3]);
    dot(...screen(toGrid(p.path.at(-1))),5,'#3d92a4','#fff5ce');
   }
  }
 }
 for(const r of routes)road(r,false);
 road(selected,true);
 if($('compare').checked)line([selected.land[0],selected.land.at(-1)],'#382749',2,[5,5]);
 if($('cross').checked)for(const r of [...routes,selected])for(const c of r.crossings)crossing(c);
 ctx.restore();
 const pins=Object.values(data.towns).map(t=>({t,p:screen(toGrid(t.xy)),active:[selected.from,selected.to].includes(t.id)}));
 if(data.access)for(const p of data.ports){
  if((portLayer&&(!filter||filter===p.from))||p===selected){
   pins.push({t:p,p:screen(toGrid(p.points.at(-1))),active:p===selected});
  }
 }
 labels=[];
 const occupied=pins.map(({p:[x,y]})=>[x-6,y-6,x+6,y+6]);
 const rect=canvas.getBoundingClientRect();
 for(const el of document.querySelectorAll('.tools,.nav,.north,#scale,#bar')){
  const r=el.getBoundingClientRect();occupied.push([r.left-rect.left,r.top-rect.top,r.right-rect.left,r.bottom-rect.top]);
 }
 const font=data.key==='han'?15:(width<520?11:13);
 ctx.font='600 '+font+'px system-ui';ctx.textAlign='center';ctx.textBaseline='middle';
 for(const {t,p:[x,y],active} of pins.sort((a,b)=>b.active-a.active||Number(!!b.t.access)-Number(!!a.t.access))){
  if(x<0||x>width||y<0||y>height)continue;
  if(t.access){
   const sea=t.kind==='sea',n=sea?6:4,r=sea?9:7;
   ctx.beginPath();
   for(let i=0;i<n;i++)ctx.lineTo(x+Math.sin(2*Math.PI*i/n)*r,y-Math.cos(2*Math.PI*i/n)*r);
   ctx.closePath();ctx.fillStyle=sea?'#364575':'#006675';ctx.fill();
   ctx.strokeStyle='#fff9d5';ctx.lineWidth=1.6;ctx.stroke();
   dot(x,y,2,active?'#ffd276':'#fffce0');
  }else dot(x,y,active?6.4:4.6,active?'#ab321c':'#133934','#fff4c7');
  const w=ctx.measureText(t.name).width/2+(width<520?4:7),h=font/2+(width<520?2:4);
  const offsets=[[0,-h-10],[0,h+10],[w+10,0],[-w-10,0],[w+5,h+7],[-w-5,-h-7]];
  let label;
  for(const [dx,dy] of offsets){
   const u=x+dx,v=y+dy;
   if(u<w||u>width-w||v<h||v>height-h)continue;
   if(occupied.some(([a,b,c,d])=>u+w+1>a&&u-w-1<c&&v+h+1>b&&v-h-1<d))continue;
   label=[u,v];break;
  }
  if(!label)continue;
  const [u,v]=label;occupied.push([u-w,v-h,u+w,v+h]);labels.push([t.id,u,v,w,h]);
  ctx.fillStyle=active?'#842719':t.access?(t.kind==='sea'?'#364575':'#005b6c'):'#103833ed';ctx.strokeStyle='#f8e9bb';ctx.lineWidth=1;
  ctx.beginPath();ctx.roundRect(u-w,v-h,2*w,2*h,4);ctx.fill();ctx.stroke();
  ctx.fillStyle='#fff5d4';ctx.fillText(t.name,u,v+.5);
 }
 if($('ports').checked){
  for(const [id,pair] of Object.entries(data.holds)){
   const a=screen(toGrid(pair[0])),b=screen(toGrid(pair[1]));
   const text={yanjin:'延津',baima:'白马',cangting:'仓亭'}[id];
   ctx.strokeStyle='#eff5d9';ctx.lineWidth=3;ctx.fillStyle='#063d58';
   ctx.strokeText(text,(a[0]+b[0])/2,(a[1]+b[1])/2-12);
   ctx.fillText(text,(a[0]+b[0])/2,(a[1]+b[1])/2-12);
  }
 }
 if(cursor)dot(...screen(toGrid(cursor)),5,'white','#ac2d12');
 const km=111.32*Math.cos((50-(data.origin[1]+center[1]/8)/30)*Math.PI/180)/208/scale;
 const len=[1,2,5,10,20,50,100,200].filter(i=>i/km<88).at(-1)||1;
 $('scale').style.width=len/km+'px';$('scale').textContent=len+' km';
}
function schedule(){if(!frame)frame=requestAnimationFrame(draw)}
function profile(t){
 const c=$('profile'),g=c.getContext('2d'),w=c.clientWidth,h=c.clientHeight,dpr=devicePixelRatio||1;
 c.width=w*dpr;c.height=h*dpr;g.scale(dpr,dpr);
 const p=selected.profile,max=Math.max(...p),min=Math.min(...p);
 const py=z=>h-7-(z-min)/(max-min||1)*(h-18);
 g.strokeStyle='#dbd8c7';g.lineWidth=1;
 for(const y of [12,h/2,h-7]){g.beginPath();g.moveTo(0,y);g.lineTo(w,y);g.stroke()}
 g.beginPath();p.forEach((v,i)=>g.lineTo(i*w/(p.length-1),py(v)));
 g.lineWidth=1.8;g.strokeStyle='#166052';g.stroke();
 g.lineTo(w,h-7);g.lineTo(0,h-7);g.closePath();g.fillStyle='#5f92753d';g.fill();
 $('peak').textContent=min+' – '+max+' 米';
 if(t!=null){
  const z=p[Math.round(t*(p.length-1))];
  g.fillStyle='#b33a1e';g.fillRect(t*w-1,4,2,h-11);
  g.beginPath();g.arc(t*w,py(z),4,0,Math.PI*2);g.fill();
  $('track').textContent=(t*selected.km).toFixed(1)+' km · '+z+' 米';
 }else $('track').textContent='移动查看海拔';
}
function choose(r){
 selected=r;cursor=null;$('route').value=r.id;
 $('start').textContent=name(r.from);$('end').textContent=name(r.to)+(r.access?'岸边':'');
 $('distanceLabel').textContent=r.access?'到岸里程':'估算里程';
 $('km').textContent=r.km+' km';$('slope').textContent=r.mean+'°';$('count').textContent=r.crossings.length+' 处';
 const delta=+(r.km-r.direct.km).toFixed(1);
 const bridges=r.crossings.filter(c=>c.kind==='bridge').length;
 $('explain').textContent='直线距离 '+r.direct.km+' km，沿途平均地表坡度 '+r.direct.mean+'°。规划线'+(delta>0?'多走 '+delta+' km':'与直线等长')+'，'+(r.crossings.length?'建议 '+bridges+' 处桥位、'+(r.crossings.length-bridges)+' 处渡口。':'无需过水。');
 if(r.access){
  $('explain').textContent=(r.sharedKm?'出城后有 '+r.sharedKm+' km 与城际路共线。':'独立接入城址。')+
   (r.crossings.length?'途中沿用城际桥位。':'途中无需过河。')+'虚线连接岸边和泊位，不计入道路里程。';
 }
 profile();schedule();
}
function list(id){
 if(data.access){
  if(id&&!options().some(r=>[r.from,r.to].includes(id)))portMode=!portMode;
  $('quays').setAttribute('aria-pressed',portMode);
  $('intercity').setAttribute('aria-pressed',!portMode);
  $('routeTitle').textContent=portMode?'查看港城接驳':'查看城际路段';
  if(portMode)$('ports').checked=true;
  else $('roads').checked=true;
 }
 filter=id;
 const rs=options().filter(r=>!id||[r.from,r.to].includes(id));
 $('route').replaceChildren(...rs.map(r=>new Option(routeTitle(r),r.id)));
 if(id)$('route').add(new Option('显示全部路段','all'));
 $('read').textContent=id?name(id)+' · '+rs.length+' 条相连陆路。再次点击该城或复位可返回全图。':'点击城市筛选相连道路，点击路线查看剖面。';
 if(portMode&&!id)$('read').textContent='点港口可放大接驳路。切换城际道路可查看主路和过河位置。';
 choose(rs[0]);
}
function reset(){
 center=[624,data.heightPx/2];zoom=1;
 if(data.key==='han'){
  center=[622,545];zoom=Math.min(1.24,Math.max(1,canvas.clientWidth/canvas.clientHeight*1.15));
 }
 schedule();
}
async function switchTo(key){
 const ticket=++epoch;
 $('load').hidden=false;
 try{
  if(!cache.has(key))cache.set(key,load(key));
  const result=await cache.get(key);
  if(ticket!==epoch)return;
  data=result;$('sheet').dataset.key=key;
  document.querySelectorAll('nav button').forEach(n=>n.setAttribute('aria-pressed',n.dataset.zone===key));
  $('area').textContent=zones[key];$('total').textContent=Object.keys(data.towns).length+' 城 · '+data.routes.length+' 条陆路';
  portMode=data.access;
  $('portlabel').hidden=!data.access&&key!=='d22';
  $('connections').hidden=$('terminalHelp').hidden=$('accessKey').hidden=!data.access;
  if(data.access){
   document.title='山川道里 · 港城道路勘察';
   document.querySelector('h1 small').textContent='港城道路勘察';
   $('focus').hidden=false;
   $('roadsText').textContent='城际道路';
   $('sheet').setAttribute('data-extra','');
   $('total').textContent=data.ports.length+' 港 · '+data.routes.length+' 条城际路';
   $('porttext').textContent=key==='han'?'港口接驳':'港路与旧津';
   document.querySelector('.edition small').textContent='MAP 4.14';
   $('export').textContent='下载道路、港口与桥渡 · GeoJSON ↓';
  }
  $('export').href=key+'.geojson';$('notice').textContent=data.notice;
  terrain();reset();list(null);
  if(portMode)choose(data.ports.find(p=>p.from===(key==='han'?'hanzhong':'qinghe')));
  else choose(data.routes.find(r=>r.id===(key==='han'?'jiameng:hanzhong:land':'dongjun:wei:land')));
  $('load').hidden=true;history.replaceState(null,'','#'+key);
 }catch(e){$('load').textContent='地形载入失败，请刷新页面';console.error(e)}
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>switchTo(b.dataset.zone));
for(const id of ['height','grade'])$(id).onclick=()=>{
 if(!data)return;
 mode=id;for(const k of ['height','grade'])$(k).setAttribute('aria-pressed',k===id);
 terrain();schedule();
};
for(const id of ['roads','cross','ports','compare'])$(id).onchange=schedule;
$('quays').onclick=()=>{portMode=true;list(null);reset()};
$('intercity').onclick=()=>{portMode=false;list(null);reset()};
$('ports').onchange=()=>{
 if(portMode&&!$('ports').checked){portMode=false;list(null)}
 schedule();
};
$('route').onchange=e=>{
 if(e.target.value==='all'){list(null);reset();return}
 focusRoute(options().find(r=>r.id===e.target.value));
};
$('focus').onclick=()=>{focusRoute(selected);canvas.scrollIntoView({block:'nearest'})};
function focusRoute(r){
 choose(r);
 const ps=r.points.map(toGrid),x=ps.map(p=>p[0]),y=ps.map(p=>p[1]);
 center=[(Math.min(...x)+Math.max(...x))/2,(Math.min(...y)+Math.max(...y))/2];
 zoom=clamp(Math.min((width-150)/(Math.max(...x)-Math.min(...x)),(height-165)/(Math.max(...y)-Math.min(...y)))/Math.min(width/data.width,height/data.heightPx),1,r.access?30:5);
 schedule();
};
$('profile').onpointermove=e=>{
 if(!selected)return;
 const t=clamp(e.offsetX/e.target.clientWidth,0,1),d=t*selected.lengths.at(-1);
 cursor=selected.points[selected.lengths.findIndex(l=>l>=d)];profile(t);schedule();
};
$('profile').onpointerleave=()=>{if(data){cursor=null;profile();schedule()}};
function pick(x,y){
 const label=labels.find(([,u,v,w,h])=>Math.abs(u-x)<=w&&Math.abs(v-y)<=h);
 if(label){
  const port=data.byPort.get(label[0]);
  if(port?.access){portMode=true;list(null);focusRoute(port)}
  else list(filter===label[0]?null:label[0]);
  return;
 }
 const p=grid(x,y),dist=q=>{const g=toGrid(q);return Math.hypot(g[0]-p[0],g[1]-p[1])*scale};
 const near=Object.values(data.towns).sort((a,b)=>dist(a.xy)-dist(b.xy))[0];
 if(data.access&&$('ports').checked){
  const ports=data.ports.filter(p=>!filter||p.from===filter);
  const port=ports.find(p=>dist(p.points.at(-1))<Math.min(12,dist(near.xy)+.01));
  if(port){portMode=true;list(null);focusRoute(port);return}
 }
 if(dist(near.xy)<13){list(filter===near.id?null:near.id);return}
 let best=11,route;
 for(const r of data.access?[...data.routes,...data.ports]:data.routes){
  if(filter&&![r.from,r.to].includes(filter)||!$(r.access?'ports':'roads').checked&&r!==selected)continue;
  for(const q of r.points){
   const s=dist(q);
   if(s<best){route=r;best=s}
  }
 }
 if(route){
  if(portMode!==!!route.access){portMode=!!route.access;list(null)}
  choose(route);return;
 }
 const [u,v]=p.map(Math.floor);
 if(u<0||v<0||u>=data.width||v>=data.heightPx)return;
 const i=v*data.width+u;
 $('read').textContent=((data.origin[0]+p[0]/8)/26+72).toFixed(3)+'°E · '+(50-(data.origin[1]+p[1]/8)/30).toFixed(3)+'°N　'+(data.wet[i]?'游戏水面':'地表 '+data.z[i]+' 米 · '+data.slope[i]/10+'°');
}
function magnify(k,x=width/2,y=height/2){
 if(!data)return;
 const prev=zoom;zoom=clamp(prev*k,1,data.access?36:10);
 center=center.map((n,i)=>n+((i?y:x)-(i?height:width)/2)*(1-prev/zoom)/scale);schedule();
}
$('home').onclick=()=>{if(data){if(filter)list(null);reset()}};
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
new ResizeObserver(()=>{if(data){profile();schedule()}}).observe(canvas);
switchTo(location.hash==='#d22'?'d22':'han');
window.addEventListener('hashchange',()=>switchTo(location.hash==='#d22'?'d22':'han'));
