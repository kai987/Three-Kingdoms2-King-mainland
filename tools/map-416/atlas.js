'use strict';
const $=id=>document.getElementById(id),canvas=$('chart'),g=canvas.getContext('2d');
let data,current,base='height',phase='both',W,H,z=1,center=[1155,300],frame=0,pins=[],ready=false;
const index=new Map(),paths=new WeakMap(),layers={},regions={},clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
const city=id=>data.towns[id]?.name||id;
const screen=([x,y])=>[(x-center[0])*z+W/2,(y-center[1])*z+H/2];
const world=(x,y)=>[(x-W/2)/z+center[0],(y-H/2)/z+center[1]];
const coord=([x,y])=>(72+x/26).toFixed(3)+'°E '+(50-y/30).toFixed(3)+'°N';
const groups={all:'全部资料',study:'港津勘察',town:'城池',port:'剧本泊位',land:'城际道路',water:'水上线路',history:'历史地理'};
const switches={city:'城池',port:'港口与渡口',display:'实机城标',trunk:'城际规划',access:'港城道路',bridge:'桥梁与渡线',lane:'剧本航道',river:'古河道',coast:'古海岸',historical:'古港津',area:'查勘范围',bounds:'GIS 图幅',water:'水面',fine:'细网格',legacy:'旧版路桥',oldPorts:'旧版港口',oldLane:'旧版水系',gameRoad:'实机港路',gameBridge:'实机桥位',future:'后期运河',otherLane:'未配对航段',otherRoad:'未配对港路'};
const forms=['水域','平地','缓坡','丘陵','山地','山脊候选','谷地候选'];
const stops={height:[0,200,500,1000,1800,3000,4200],grade:[0,2,5,10,15,25,40],relief:[0,30,90,180,300,500,900],form:forms};
const palettes={height:['98bf92','bdd196','e4dba0','d6ac72','b37b57','895f49','f5ead3'],grade:['a7cd97','c0d576','e6d67d','e9a261','cb6d45','963c2d','622333'],form:['277894','d4dca8','adcc8c','6ea576','a18465','b36847','78c4b1'],relief:['c2d7ad','cad486','ebd08e','cf935a','ae6945','874652','55283c']};
function path(pts){
 if(pts instanceof Path2D)return pts;
 if(!paths.has(pts)){
  const p=new Path2D();for(const [x,y] of pts)p.lineTo(x,y);paths.set(pts,p);
 }
 return paths.get(pts);
}
function line(pts,c,w,dash=[]){
 g.lineWidth=w/z;g.strokeStyle=c;g.setLineDash(dash.map(n=>n/z));g.stroke(path(pts));g.setLineDash([]);
}
function add(id,type,name,obj,pts,extra=''){
 const entry={id,type,name,obj,pts,query:[name,id,extra].join(' ').toLowerCase()};
 index.set(id,entry);return entry;
}
function distantEnds(id){
 return data.trunks.filter(t=>t.laterTown===id).flatMap(t=>t.points);
}
function dateNote(t){
 const date=([y,m])=>y+' 年 '+m+' 月';
 return '剧本设定自 '+date(t.since)+' 启用'+(t.until?'，至 '+date(t.until)+' 撤销':'')+'。图中虚线供后期规划参考。';
}
function catalog(){
 if(data.oldLanes){
  $('edition').textContent='MAP 4.17';
  $('delta').hidden=false;
  switches.ferry='渡口接路';
 }
 if(data.bohai){
  $('edition').textContent='MAP 4.18';
  document.querySelector('[data-id="bohai-sea"]').hidden=false;
  switches.later='后设郡与道路';
  switches.bridge='过水与渡线';
  const btn=document.createElement('button');
  btn.dataset.id='city-leling';btn.textContent='乐陵';
  $('delta').append(btn);
 }
 const refs=new Map(data.studies.map(r=>[r.id,r]));
 const labels={sea:'海路',explore:'探索',canal:'新河',river:'内河'};
 for(const s of data.studies){
  const pts=s.links?s.links.flatMap(l=>l.points):s.ends||[...s.new.road,...s.new.pier,...(s.game||s.old.road),...(s.gap||[])];
  if(s.id==='bohai-sea')pts.push(...data.bohai.river,...data.bohai.south,data.bohai.split);
  add(s.id,'study',s.name,s,pts,s.title+' '+(s.id==='yan'?'蓟 薊':''));
 }
 for(const t of Object.values(data.towns)){
  const pts=t.since?distantEnds(t.id):[t.xy];
  add('city-'+t.id,'town',t.name,t,pts,t.seat);
 }
 for(const p of Object.values(data.ports)){
  const name=refs.get(p.study)?.name||city(p.id)+(p.modes.includes('river')?'河港':'海港');
  add(p.key,'port',name+' · '+coord(p.position),p,p.points);
 }
 for(const t of data.trunks){
  const route=t.id.includes(':lulong:')?' · 卢龙道':t.id==='liaoxi:yuyang:land'?' · 滨海道':'';
  add(t.id,'land',city(t.from)+' — '+city(t.to)+route+(t.since?' · '+t.since[0]+' 年起':''),t,t.points);
 }
 if(data.reviews){
  $('edition').textContent='MAP 4.19';
  groups.ford='过水考证';groups.survey='过水总览';
  switches.review='考证点位';
  switches.shared='公共路段';
  $('review-link').hidden=false;
  add('crossings','survey','津港与过水考证',{},views.d22,'过水考证 48');
  for(const n of data.reviews){
   const refs=n.members.map(m=>index.get(m.road).name+' #'+String(m.number).padStart(2,'0'));
   const pts=[...n.points,...n.members.flatMap(m=>m.original)];
   if(n.port&&n.status==='港侧拟渡')pts.push(...index.get(n.port).obj.new.road);
   add(n.id,'ford',n.name,n,pts,[n.reason,n.action,n.status,...refs].join(' '));
  }
 }
 const x=data.xinhe;
 if(x){
  $('edition').textContent='MAP 4.20';
  $('xinhe-link').hidden=false;
  groups.transfer='河海联运';
  const [west,,east]=x.route;
  index.get('yuyang').pts.push(...data.lanes[west]);
  index.get('youbeiping').pts.push(...data.lanes[east]);
  add('xinhe','transfer','新河联运',x,x.route.flatMap(k=>data.lanes[k]),'渔阳新河港 右北平港 西接 出海');
 }
 const used=new Set();
 data.voyages.forEach((v,i)=>{
  for(const [key] of v.parts)used.add(key);
  const canal=Object.values(data.canals).find(c=>c.opens[0]*100+c.opens[1]<=20810&&c.route===v.from+':'+v.to);
  if(canal)v.canal=canal;
  const name=city(v.from)+' — '+city(v.to)+' · '+(canal?canal.name:labels[v.group]);
  const pts=v.parts.flatMap(([id])=>data.lanes[id]);
  if(x&&v.id==='historical_canal_xin')pts.push(...data.lanes[x.route[0]],...data.lanes[x.route[2]]);
  add('voyage-'+i,'water',name,v,pts,v.id);
 });
 for(const h of data.history){
  h.shapes=data.historyShapes.filter(a=>a.id===h.id);
  const pts=h.shapes.filter(a=>a.role!=='search').flatMap(a=>a.type==='Point'?[a.points]:a.points);
  if(h.id==='mouth'&&data.oldLanes)pts.push(...Object.keys(data.oldLanes).flatMap(k=>data.lanes[k]));
  add('history-'+h.id,'history',h.title,h,pts,h.id==='mouth'?'黄河口航线 济南':'');
 }
 data.activeLanes=[...used].filter(k=>!data.oldLanes?.[k]);
 data.otherLanes=Object.keys(data.lanes).filter(k=>!x?.route.includes(k)&&!used.has(k)&&k!=='941,165:992,184').map(k=>data.lanes[k]);
 const l=data.legacy;
 l.gameBridge=new Path2D(data.bridges.join(''));
 l.roadPath=new Path2D(l.roads.join(''));l.bridgePath=new Path2D(l.bridges.join(''));l.lanes=new Path2D(l.waterways.join(''));
 for(const [k,v] of Object.entries(groups)){
  $('type').add(new Option(v+' '+(k==='all'?index.size:[...index.values()].filter(e=>e.type===k).length),k));
 }
 for(const [k,name] of Object.entries(switches)){
  const label=document.createElement('label'),input=document.createElement('input');
  input.type='checkbox';input.id='layer-'+k;input.checked=['city','port','trunk','access','bridge','lane','bounds','water','fine','ferry','later'].includes(k);
  layers[k]=input.checked;
  input.onchange=()=>{layers[k]=input.checked;schedule()};
  label.append(input,name);$('checks').append(label);
 }
}
async function binary(file){
 const r=await fetch(file);if(!r.ok)throw Error(file);
 return new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
async function raster(k){
 const raw=await binary(k+'.bin'),fine=k==='layers';
 const d=fine?{origin:[1092,300],width:2160,height:1800}:data.sheets[k];
 const n=d.width*d.height;
 const arr=(cls,off,len=n)=>new cls(raw,n*off,len);
 const u=Uint8Array;
 if(raw.byteLength!==(fine?n*8+1248*1200:n*10))throw Error(k);
 regions[k]={...d,k,h:fine?150:d.height/8,heightM:arr(Int16Array,0),slope:arr(Uint16Array,fine?4:2),
  shade:arr(u,fine?7:4),relief:arr(Uint16Array,fine?2:7),form:arr(u,fine?6:9),
  original:fine?arr(u,8,1248*1200):arr(u,5),proposed:fine?null:arr(u,6)};
}
function reviewing(){return current?.type==='ford'||current?.id==='crossings'||Boolean(data.xinhe&&isXinhe(current))}
function waterAt(r,x,y){
 if(r.k==='layers'){
  if(layers.oldLane)return r.original[y*1248+x];
  return waterAt(regions.d22,x,y+240);
 }
 return (phase==='old'&&!reviewing()?r.original:r.proposed)[y*1248+x];
}
let national;
function paint(r){
 const key=[base,national?.xin,phase,phase==='old'&&reviewing(),layers.water,layers.oldLane,layers.delta].join();
 if(r.last===key)return r.surface;
 const c=r.surface??=document.createElement('canvas');c.width=r.width;c.height=r.height;
 const ctx=c.getContext('2d'),im=ctx.createImageData(c.width,c.height),pixels=im.data;
 const limits=stops[base],colors=palettes[base].map(s=>[0,2,4].map(i=>parseInt(s.slice(i,i+2),16)));
 const lut=base==='form'?colors:Array.from({length:limits.at(-1)*10+1},(_,i)=>{
  const j=Math.max(1,limits.findIndex(v=>v>=i/10)),v=(i/10-limits[j-1])/(limits[j]-limits[j-1]);
  return colors[j].map((a,k)=>v*a+(1-v)*colors[j-1][k]);
 });
 const vals={height:r.heightM,grade:r.slope,form:r.form,relief:r.relief}[base];
 for(let y=0,i=0;y<r.height;y++)for(let x=0;x<r.width;x++,i++){
  const a=Math.floor((x+.5)*1248/r.width),b=Math.floor((y+.5)*r.h*8/r.height);
  const wet=layers.water&&(r.national?national.wet(r,i):waterAt(r,a,b));
  const old=r.k==='han'&&phase==='both'&&layers.water&&r.original[i];
  const added=wet&&layers.delta&&r.added&&(r.added[i>>3]&(128>>(i&7)));
  const color=added?[119,214,205]:wet?[44,124,153]:old?[155,198,203]:base==='form'&&!vals[i]?[202,196,166]:lut[clamp(vals[i]*(base==='height'||base==='relief'?10:1),0,lut.length-1)];
  const shade=wet?0:(r.shade[i]-128)*(base==='height'?1:.55);
  for(let j=0;j<3;j++)pixels[4*i+j]=color[j]+shade;
  pixels[i*4+3]=255;
 }
 ctx.putImageData(im,0,0);r.last=key;return c;
}
function legend(){
 const a=$('guide');a.replaceChildren();
 if(base==='game'||!Object.values(regions).some(visible))a.append('208 年游戏底图 · 框内有 GIS 地形');
 else if(base==='form'){
  forms.slice(1).forEach((s,i)=>{const v=document.createElement('i');v.style.background='#'+palettes.form[i+1];a.append(v,s)});
 }else{
  const v=document.createElement('b');v.style.background='linear-gradient(to right,#'+palettes[base].join(',#')+')';
  a.append(({height:'高程',relief:'局部高差',grade:'坡度'})[base]+'  0 — '+stops[base].at(-1)+(base==='grade'?'°':' m'),v);
 }
 const d=document.createElement('div');
 d.textContent='● 城池　◆ 泊位'+(layers.future?'　┄ 后期运河':'');
 if(current?.type==='study'&&current.obj.new&&phase==='both')d.append(document.createElement('br'),'紫虚线 原路　红实线 建议路');
 if(current?.id==='bohai-sea'&&phase!=='old')d.append(document.createElement('br'),'金线 河海联运　方块 接岸点');
 if(data.bohai&&layers.bridge&&visible(regions.d22))d.append(document.createElement('br'),'橙点 待核过水　青虚线 拟渡');
 if(current?.obj.via&&phase==='both')d.append(document.createElement('br'),'灰虚线 原路　彩线 经津港');
 if(data.reviews&&(layers.review||['ford','survey'].includes(current?.type)))d.append(document.createElement('br'),'史据　深绿 高　赭色 中　灰色 低');
 if(layers.shared)d.append(document.createElement('br'),'紫线　公共路段');
 if(current?.type==='ford'&&phase==='old')d.append(document.createElement('br'),'4.18 原线　沿用勘察水面');
 if(current?.type==='ford'&&phase==='both')d.append(document.createElement('br'),'灰虚线 原线　金线 建议');
 if(data.xinhe&&isXinhe(current))d.append(document.createElement('br'),phase==='old'?'4.19 原航线':'金线 拟接航段　青线 原航道');
 if(current?.obj.since)d.append(document.createElement('br'),'紫色虚线　后设郡道路');
 if(current?.obj.links&&current.obj.ends)d.append(document.createElement('br'),phase==='old'?'原图仅标渡线':'方块 渡头　圆点 接路处');
 if(current?.id==='history-mouth'&&data.oldLanes)d.append(document.createElement('br'),phase==='both'?'紫虚线 原航线　金线 新航线':phase==='new'?'金线 新航线':'紫虚线 原航线');
 a.append(d);
}
const visible=r=>{const [x,y]=screen(r.origin);return x<W&&y<H&&x+156*z>0&&y+r.h*z>0};
const images={};
function ground(){
 g.fillStyle='#dfd9c4';g.fillRect(0,0,1872,1800);
 if(base==='game'||!Object.values(regions).some(r=>r.k!=='layers'&&screen(r.origin)[0]<0&&screen(r.origin)[1]<0&&screen([r.origin[0]+156,r.origin[1]+r.h])[0]>W&&screen([r.origin[0]+156,r.origin[1]+r.h])[1]>H)){
  for(const [file,rect] of [['map-wide.webp',[0,0,1872,1800]],['map-d22-412.webp',[1092,300,156,150]]]){
   if(!images[file]){const im=images[file]=new Image();im.onload=schedule;im.src=file}
   if(images[file].naturalWidth)g.drawImage(images[file],...rect);
  }
  if(base!=='game'){g.fillStyle='#ede5cb7d';g.fillRect(0,0,1872,1800)}
 }
 for(const k of ['han','d22','layers']){
  const r=regions[k];if(!visible(r)||k==='layers'&&!layers.fine)continue;
  if(base!=='game')g.drawImage(paint(r),...r.origin,156,r.h);
  if(layers.bounds&&k!=='layers'){
   g.strokeStyle='#f9ebc1';g.lineWidth=3/z;g.strokeRect(...r.origin,156,r.h);
   g.strokeStyle='#325449';g.lineWidth=1.5/z;g.setLineDash([6/z,4/z]);g.strokeRect(...r.origin,156,r.h);g.setLineDash([]);
  }
 }
}
function historyShape(h,active){
 const show=active||layers[h.group==='river'?'river':h.group==='coast'?'coast':'historical'];
 for(const s of h.shapes){
  if(s.role==='search'){
   if(layers.area&&(show||current?.type!=='history')){
    for(const ring of s.points){g.fillStyle=active?'#f2b64b47':'#d4792415';g.fill(path(ring));line(ring,'#80562d',1,[4,4])}
   }
   continue;
  }
  if(!show||phase==='new'&&s.role==='original'||phase==='old'&&s.role==='proposal')continue;
  const color=s.role==='original'?'#66506b':active?'#ac3619':h.group==='coast'?'#9d531a':'#005275';
  if(s.type==='Point')pins.push([s.points,'history-'+h.id,'square',color,active?h.title.split(' · ')[0]:'',active]);
  else{line(s.points,'#fff4cb',active?5:3);line(s.points,color,active?3:1.8,s.role==='original'?[6,4]:[])}
 }
}
function crossing(c){
 if(c.kind==='pending'||c.kind==='proposed'){
  line(c.points,'#256a80',7);
  line(c.points,c.kind==='proposed'?'#8afff2':'#ffc88a',3,c.kind==='proposed'?[5,4]:[.3,5]);
  return;
 }
 line(c.points,'#492e24',5);line(c.points,c.kind==='bridge'?'#f6c67a':'#b3f7ff',3,[1,3]);
}
function outlet(id,active){
 if(phase!=='new'){
  line(data.oldLanes[id],'#f7ecd8',active?4:2,[6,4]);
  line(data.oldLanes[id],'#664469',active?2.5:1.4,[6,4]);
 }
 if(phase!=='old'){
  line(data.lanes[id],'#06405c',active?6:3);
  line(data.lanes[id],'#ffe28c',active?3.5:1.6);
 }
}
function approaches(site,active){
 if(phase==='old'||!layers.ferry)return;
 for(const link of site.links){
  const ps=link.points;
  line(ps,'#fff6d6',active?6:4);line(ps,active?'#ac3e19':'#974519',active?3.5:2.3);
  pins.push([ps[0],site.id,'square','#88401a',active?(link.side?'北岸':'南岸'):'',active]);
  pins.push([ps.at(-1),site.id,'circle','#28553f',active?link.km+' km':'',active]);
 }
}
function lane(key){
 return phase==='old'&&data.bohai?.before[key]||data.lanes[key];
}
function isXinhe(e){
 return e&&['xinhe','yuyang','youbeiping','voyage-266'].includes(e.id);
}
function drawXinhe(e){
 const x=data.xinhe;
 if(!x)return;
 const focus=isXinhe(e);
 if(!focus&&!layers.lane)return;
 const [west,canal,east]=x.route;
 const old=phase==='old';
 if(focus){
  const routes=old?[...Object.values(x.original),data.lanes[x.west[0]],data.lanes[x.west[1]],data.lanes[canal]]:
                    [...x.west,canal,...x.east].map(k=>data.lanes[k]);
  for(const ps of routes){
   line(ps,'#14475e',5);line(ps,'#aff8f3',2.6);
  }
 }
 if(old)return;
 for(const k of [west,east]){
  const ps=data.lanes[k];
  line(ps,'#0a455f',focus?6:4);
  line(ps,'#ffdb78',focus?3.5:2.1,phase==='both'?[8,4]:[]);
 }
 if(focus){
  pins.push([data.lanes[west][0],'xinhe','circle','#10485a','西侧航道汇合点',true]);
  pins.push([data.lanes[east].at(-1),'xinhe','circle','#10485a','外海汇合点',true]);
 }
}
function bohaiTransfer(active){
 const b=data.bohai;
 if(!b)return;
 if(phase!=='old'&&(layers.lane||active)){
  const channel=[...b.river,...b.south.slice(1)];
  if(active){
   const ps=data.lanes['993,155:1017,177'];
   const join=ps.findIndex(p=>p[0]===b.merge[0]&&p[1]===b.merge[1]);
   channel.push(...ps.slice(join+1));
   pins.push([b.merge,'bohai-sea','circle','#14506a','外海汇入点',true]);
   pins.push([b.bank,'bohai-sea','square','#90331c','接岸点',true]);
  }
  line(channel,'#06405c',active?6:3);
  line(channel,'#ffe28c',active?3.4:1.6);
 }
 if(phase==='both'&&active){
  const prev=b.before['992,184:1048,233'];
  line(prev.slice(0,11),'#ffeedd',3,[4,4]);line(prev.slice(0,11),'#675076',1.6,[4,4]);
  pins.push([b.oldPort,'bohai-sea','square','#654967','旧海港',true]);
 }
}
const grades={'高':'#075847','中':'#a75219','低':'#596276'};
function surveys(e){
 if(!data.reviews)return;
 const active=e?.type==='ford'?e.obj:null;
 const overview=e?.id==='crossings';
 if(overview&&z<7){
  for(const pin of pins)if(!pin[5])pin[4]='';
 }
 if(layers.shared&&phase!=='old')for(const seg of data.segments){
  if(seg.roads.filter(id=>layers.later||!index.get(id).obj.since).length>1)line(seg.points,'#7a4379',3);
 }
 for(const node of data.reviews){
  const selected=node===active;
  if(!selected&&!layers.review&&!overview)continue;
  const color=grades[node.evidence];
  const members=node.members.filter(m=>layers.later||!index.get(m.road).obj.since);
  if(!members.length)continue;
  if(selected){
   for(const m of members){
    const road=index.get(m.road).obj;
    if(phase!=='new'&&road.baseline)line(road.baseline,'#51475c',3,[5,5]);
    if(phase!=='old'){
     line(road.points,'#fff2cd',5);line(road.points,'#94442a',2.5);
    }
   }
   if(phase!=='new'){
    line(node.points,'#13465b',7);line(node.points,'#ffdf76',3,[5,3]);
    for(const p of [node.points[0],node.points.at(-1)])pins.push([p,node.id,'square',color,'',true]);
   }
   if(phase!=='new'&&node.port&&node.status==='港侧拟渡'){
    const port=index.get(node.port).obj;
    pins=pins.filter(pin=>pin[1]!==node.port);
    pins.push([port.new.pier.at(-1),node.port,'diamond','#005a67',port.name,true]);
   }
  }
  const ps=phase==='old'?members[0].original:node.points;
  const label=selected&&phase==='old'?'原线':selected&&node.status==='港侧拟渡'?'拟渡':selected||z>7?node.name:node.id.slice(-2);
  pins.push([ps[Math.floor(ps.length/2)],node.id,'circle',color,label,selected]);
 }
}
function vectors(){
 const e=current,r=e?.obj,study=e?.type==='study'&&r;
 const l=data.legacy;
 if(layers.gameBridge){line(l.gameBridge,'#47351d',4);line(l.gameBridge,'#ffcb6b',2,[2,2])}
 if(layers.legacy){line(l.roadPath,'#624338',2);line(l.bridgePath,'#eccb8f',3)}
 if(layers.oldLane)line(l.lanes,'#455887',1.7,[6,4]);
 if(layers.oldPorts)for(const p of l.ports)pins.push([p.p,p.id,'square','#79507d','旧·'+p.name,false]);
 const focusTown=e?.type==='town'&&r.since?r.id:null;
 const showRoad=t=>!t.since||layers.later;
 const roadPoints=t=>phase==='old'&&(t.baseline||(!reviewing()&&t.previous))||t.points;
 if(layers.trunk&&data.segments&&phase!=='old'){
  for(const seg of data.segments){
   if(seg.later){
    if(layers.later){line(seg.points,'#fff5d7',4.2);line(seg.points,'#743452',2.2,[8,4])}
   }else{line(seg.points,'#5c3c27',3.5);line(seg.points,'#ffe1a5',1.9)}
  }
 }
 const oldPlan=t=>phase==='old'&&!reviewing()&&t.previous;
 for(const t of data.trunks){
  if(!showRoad(t)||!layers.trunk)continue;
  if(t.previous&&phase==='both'&&r===t)line(t.previous,'#5f5963',2.5,[4,5]);
  if(t.baseline&&phase==='both'&&r===t)line(t.baseline,'#51475c',2.5,[4,5]);
  if(data.segments&&t.surveySheet==='d22'&&phase!=='old')continue;
  if(t.laterTown===focusTown)continue;
  if(t.since){
   const w=2.2;
   line(roadPoints(t),'#fff5d7',w+2);line(roadPoints(t),'#743452',w,[8,4]);
  }else{line(roadPoints(t),'#5c3c27',3.5);line(roadPoints(t),'#ffe1a5',1.9)}
 }
 if(layers.future)for(const ps of Object.values(data.later))line(ps,'#95344b',2.6,[7,4]);
 if(layers.otherLane)for(const ps of data.otherLanes)line(ps,'#6c476d',2,[2,5]);
 if(layers.otherRoad)for(const p of data.extras)line(p.points,'#a94d26',2,[3,4]);
 if(layers.lane){
  const original=data.xinhe&&phase==='old'?data.xinhe.original:null;
  for(const k of data.activeLanes){
   if(original&&(k===data.xinhe.west[2]||data.xinhe.east.includes(k)))continue;
   line(lane(k),'#d4fbff',1.45,[4,5]);
  }
  if(original)for(const ps of Object.values(original))line(ps,'#d4fbff',1.45,[4,5]);
 }
 if(layers.gameRoad)for(const p of Object.values(data.ports))line(p.key===data.bohai?.outer?data.bohai.oldRoad:p.points,'#71465d',2,[3,4]);
 const marked=new Set();
 function passage(c,t){
  if(c.review){
   if(phase==='old'){
    const original=index.get(c.review).obj.members.find(m=>m.road===t.id).original;
    crossing({kind:'pending',points:original});return;
   }
   if(marked.has(c.review)&&t!==r)return;
   marked.add(c.review);
  }
  crossing(c);
 }
 if(layers.bridge)for(const t of data.trunks)if(showRoad(t)&&!oldPlan(t))for(const c of t.crossings)passage(c,t);
 for(const h of data.history)historyShape(h,e?.type==='history'&&r===h);
 if(data.oldLanes)for(const id of Object.keys(data.oldLanes)){
  const selected=e?.id==='history-mouth';
  if((layers.lane||selected)&&!r?.parts?.some(([k])=>k===id))outlet(id,selected);
  if(selected){
   pins.push([data.lanes[id][0],e.id,'diamond','#14506a','黄河口',true]);
   pins.push([data.lanes[id].at(-1),e.id,'circle','#14506a','外海分岔',true]);
  }
 }
 for(const s of data.studies){
  const a=s===study;
  if(a&&s.game&&phase!=='new'&&!layers.display)pins.push([s.game[0],s.id,'square','#654967','实机城标',true]);
  if(a&&layers.area&&s.km&&phase!=='old'){
   const [x,y]=s.anchor||s.new.pier.at(-1);
   const ring=new Path2D();
   ring.ellipse(x,y,s.km*26/(111.32*Math.cos((50-y/30)*Math.PI/180)),s.km*30/111.32,0,0,Math.PI*2);
   g.fillStyle='#f2b64b37';g.fill(ring);line(ring,'#80562d',1.5,[5,5]);
  }
  if(s.ends){
   if(layers.bridge||a)crossing({points:s.ends});
   if(s.links)approaches(s,a);
   if(layers.port||a)pins.push([s.anchor,s.id,'diamond','#7e4521',s.name,a]);
   continue;
  }
  if(layers.access||a){
   if(phase!=='new'&&(s.id!=='bohai-sea'||phase==='old'||a))line(s.game||[...s.old.road,...s.old.pier.slice(1)],'#654967',a?3:1.9,[5,4]);
   if(phase!=='old'){
    line(s.new.road,'#fff7d8',a?6:3.8);line(s.new.road,a?'#ae341b':'#116556',a?3.5:2.1);
    line(s.new.pier,'#ffebb3',3,[1,4]);
    if(layers.bridge)for(const points of s.new.bridges)crossing({kind:data.bohai&&['jinan','hejian'].includes(s.id)?'pending':'bridge',points});
   }
  }
  if(phase!=='old'&&(a||layers.river)){
   if(s.channel)line(s.channel,'#e8fcff',2,[5,4]);
   if(s.gap){
    if(a)for(const points of s.water)line(points,'#fff9d9',2,[5,4]);
    line(s.gap,'#994325',5);line(s.gap,'#ffcd71',2,[3,4]);
    if(a)pins.push([s.gap[0],s.id,'square','#90451f','通航待证',true]);
   }
  }
  if(phase!=='old'&&s.old&&s.old.road[0][0]!==s.new.road[0][0]){
   if(layers.city||a)pins.push([s.new.road[0],s.id,'circle','#9d3520','拟·'+s.city,a]);
   if(layers.port||a)pins.push([s.new.pier.at(-1),s.id,'diamond','#006066','拟·'+s.name,a]);
  }
  if(a&&phase!=='old'&&s.id!=='bohai-sea')pins.push([s.new.pier[0],s.id,'square','#9c6025','',true]);
 }
 const highlight=new Set(e?.type==='water'?r.stops:e?.type==='port'?[r.key]:study?.registry?[study.registry]:[]);
 if(data.xinhe&&isXinhe(e))for(const k of data.xinhe.ports)highlight.add(k);
 const transfer=data.bohai&&['bohai-sea','bohai','city-bohai',data.bohai.outer,data.bohai.inner].includes(e?.id);
 if(transfer&&phase!=='old'){
  highlight.add(data.bohai.inner);highlight.add(data.bohai.outer);
 }
 bohaiTransfer(transfer);
 if(focusTown&&layers.later)for(const t of data.trunks)if(t.laterTown===focusTown){
  line(roadPoints(t),'#fff5d7',5.5);line(roadPoints(t),'#743452',3.5,[8,4]);
  if(layers.bridge&&!oldPlan(t))for(const c of t.crossings){
   crossing(c);
   if(c.kind==='proposed')pins.push([c.points.at(-1),t.id,'square','#126563','拟议北岸接点',true]);
  }
 }
 const owners=new Set([...highlight].map(k=>data.ports[k].id));
 if(e?.type==='water'){
  for(const [id] of r.parts){if(data.oldLanes?.[id]){outlet(id,true);continue}line(lane(id),'#06405c',5.5);line(lane(id),'#ffeb9a',3,[6,4])}
 }else if(e?.type==='land'&&showRoad(r)){
  line(roadPoints(r),'#fff4d8',6);line(roadPoints(r),r.since?'#743452':'#ad3919',3.4,r.since?[8,4]:[]);owners.add(r.from);owners.add(r.to);
  if(layers.bridge&&!oldPlan(r))for(const c of r.crossings)passage(c,r);
  if(r.via&&!oldPlan(r))for(const c of r.crossings)if(c.site){
   const site=index.get(c.site).obj;
   if(c.kind==='proposed')pins.push([c.points.at(-1),r.id,'square','#126563','拟议北岸接点',true]);
   else pins.push([site.anchor,site.id,'diamond','#7e4521',site.name,true]);
  }
 }else if(e?.type==='port'){
  const ps=phase==='old'&&r.key===data.bohai?.outer?data.bohai.oldRoad:r.points;
  line(ps,'#fff5c6',6);line(ps,'#af321d',3);
 }
 drawXinhe(e);
 for(const p of Object.values(data.ports)){
  const active=highlight.has(p.key);
  if(!layers.port&&!active)continue;
  if(phase==='new'&&['hanzhong','xicheng'].includes(p.study)&&!['water','port'].includes(e?.type))continue;
  const label=p.key===data.bohai?.outer&&phase==='old'?'旧海港':p.study?index.get(p.study).name:city(p.id)+(p.modes.includes('river')?'河港':'海港');
  const pos=p.key===data.bohai?.outer&&phase==='old'?data.bohai.oldPort:p.position;
  pins.push([pos,p.study||p.key,'diamond',active?'#99351b':'#005a67',label,active]);
 }
 if(focusTown&&layers.later)for(const t of data.trunks)if(t.laterTown===focusTown){owners.add(t.from);owners.add(t.to)}
 for(const t of Object.values(data.towns)){
  if(t.since&&!layers.later)continue;
  const a=owners.has(t.id)||e?.type==='town'&&r===t;
  if(layers.display){
   line([t.xy,t.display],'#51362a',1,[2,3]);pins.push([t.display,'city-'+t.id,'square','#635590','',false]);
  }
  if(phase==='new'&&['hanzhong','xicheng'].includes(t.id)&&!['town','port','land','water'].includes(e?.type))continue;
  if(layers.city||a)pins.push([t.xy,'city-'+t.id,'circle',t.since?'#743452':'#183931',t.since?t.name+' · '+t.since[0]:t.name,a]);
 }
}
let hits=[];
function symbols(){
 const busy=[],labels=[];
 hits=[];
 const rect=canvas.getBoundingClientRect();
 for(const el of document.querySelectorAll('.tools,.north,#scale,#guide')){
  const b=el.getBoundingClientRect();busy.push([b.x-rect.x,b.y-rect.y,b.width,b.height]);
 }
 const visiblePins=pins.map(([p,...r])=>[...screen(p),...r]).filter(([x,y])=>x>=0&&y>=0&&x<=W&&y<=H);
 for(const [x,y,id,shape,c,name,a] of visiblePins.sort((u,v)=>Number(u[6])-Number(v[6]))){
  const rad=a?6:z<2?2:4;
  g.save();g.translate(x,y);g.fillStyle=c;g.strokeStyle='#fff7d4';g.lineWidth=a?2:1;
  if(shape==='diamond')g.rotate(Math.PI/4);
  g.beginPath();if(shape==='circle')g.arc(0,0,rad,0,Math.PI*2);else g.rect(-rad,-rad,rad*2,rad*2);
  g.fill();g.stroke();g.restore();
  hits.push([x-8,y-8,16,16,id]);if(a||z>=2)busy.push([x-rad,y-rad,2*rad,2*rad]);
  if(name&&(a||z>1.4))labels.unshift([x,y,id,c,name,a]);
 }
 for(const [x,y,id,c,name,a] of labels){
  g.font=(a?'600 14':'500 12')+'px system-ui';g.textAlign='center';g.textBaseline='middle';
  const w=g.measureText(name).width+13;
  const below=id==='xinhe'&&name==='外海汇合点';
  const anchor=id==='xinhe'&&W<500?clamp(x,1+w/2,W-2-w/2)-x:0;
  for(const [dx,dy] of [[anchor,below?23:-23],[anchor,below?-23:23],[w/2+11,0],[-w/2-11,0],[w/2+9,-22],[-w/2-9,22],[-w/2-10,-23],[w/2+10,23],[0,42],[0,-42]]){
   const u=x+dx-w/2,v=y+dy-11;
   if(u<1||v<1||u+w>W-1||v+22>H-1||busy.some(([i,j,b,h])=>u<i+b+3&&u+w+3>i&&v<j+h+2&&v+24>j))continue;
   g.beginPath();g.roundRect(u,v,w,22,4);g.fillStyle=c;g.fill();g.lineWidth=1;g.strokeStyle='#fff4d7';g.stroke();
   g.fillStyle='#fff6da';g.fillText(name,u+w/2,v+11);
   busy.push([u,v,w,22]);hits.push([u,v,w,22,id]);break;
  }
 }
}
function draw(){
 frame=0;if(!ready)return;
 const dpi=Math.min(devicePixelRatio,2);
 W=canvas.clientWidth;H=canvas.clientHeight;
 if(canvas.width!==Math.round(W*dpi)||canvas.height!==Math.round(H*dpi)){canvas.width=W*dpi;canvas.height=H*dpi}
 g.setTransform(dpi,0,0,dpi,0,0);g.fillStyle='#dfd9c4';g.fillRect(0,0,W,H);
 g.save();g.translate(W/2,H/2);g.scale(z,z);g.translate(-center[0],-center[1]);g.lineCap='round';g.lineJoin='round';
 pins=[];
 if(national)national.render();
 else{ground();vectors();surveys(current)}
 g.restore();
 const km=111.32*Math.cos((50-center[1]/30)*Math.PI/180)/26/z;
 const len=[.5,1,2,5,10,20,50,100,200,500,1000].filter(i=>i/km<(W<500?48:80)).at(-1)||.2;
 $('scale').textContent=len+' km';$('scale').style.width=len/km+'px';
 if(!national)legend();
 symbols();
}
function schedule(){if(!frame)frame=requestAnimationFrame(draw)}
function fit(pts,min=0){
 const xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]);
 const box=[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)];
 center=[(box[0]+box[2])/2,(box[1]+box[3])/2];
 z=clamp(Math.min((W-(W<500?98:185))/Math.max(min,box[2]-box[0]),Math.max(100,H-(W<500?216:266))/Math.max(min,box[3]-box[1])),.12,160);
 schedule();
}
const views={world:[[0,0],[1872,1800]],both:[[832,270],[1248,570]],han:[[832,450],[988,570]],d22:[[1092,270],[1248,450]]};
function markView(key){
 for(const b of document.querySelectorAll('[data-view]'))b.setAttribute('aria-pressed',b.dataset.view===key);
 history.replaceState(null,'','#'+encodeURIComponent(key));
}
function view(key){
 if(national)return national.home();
 markView(key);
 const [a,b]=views[key];center=a.map((p,i)=>(p+b[i])/2);
 z=Math.min((W-24)/(b[0]-a[0]),(H-64)/(b[1]-a[1]));
 schedule();
}
function inspect(x,y){
 if(national)return national.inspect(x,y);
 const hit=hits.slice().reverse().find(([i,j,w,h])=>x>=i&&x<=i+w&&y>=j&&y<=j+h);
 if(hit&&index.has(hit[4])){choose(hit[4]);return}
 const pt=world(x,y);
 let str='无地形格网';
 for(const k of layers.fine?['layers','d22','han']:['d22','han']){
  const r=regions[k],u=pt[0]-r.origin[0],v=pt[1]-r.origin[1];
  if(u<0||u>=156||v<0||v>=r.h)continue;
  const i=Math.floor(v*r.height/r.h)*r.width+Math.floor(u*r.width/156);
  const wet=waterAt(r,Math.floor(u*8),Math.floor(v*8));
  str=pt[0]>=1222&&pt[1]>=330&&pt[1]<360?'原始高程缺幅，按海面处理':
   (wet?'水面':forms[r.form[i]]||'待查')+' · '+r.heightM[i]+' m · 坡度 '+(r.slope[i]/10).toFixed(1)+'° · 高差 '+r.relief[i]+' m';
  break;
 }
 $('reading').textContent=coord(pt)+'　'+str;
}
function info(e){
 const box=$('record'),r=e.obj;box.replaceChildren();
 function el(tag,text,parent=box){const node=document.createElement(tag);node.textContent=text;parent.append(node);return node}
 const row=el('div','');row.className='line';el('h2',e.type==='history'?e.name:e.name.split(' · ')[0],row);el('small',groups[e.type],row);
 const note=el('div','点击地形查看经纬度、高程、坡度和高差');note.id='reading';
 const related=el('div','');related.id='related';
 const jump=(id,title)=>{if(!index.has(id))return;const btn=el('button',title||index.get(id).name,related);btn.onclick=()=>choose(id)};
 function table(rows){
  const t=el('table','');for(const cols of rows){const tr=t.insertRow();for(const col of cols)tr.insertCell().textContent=col}
 }
 function profile(route){
  el('h3','沿途高程 · '+route.km+' km');
  const c=el('canvas','');c.id='profile';c.width=640;c.height=124;
  const h=c.getContext('2d'),ps=route.profile,lo=Math.min(...ps),hi=Math.max(...ps);
  h.beginPath();ps.forEach((v,i)=>h.lineTo(640*i/(ps.length-1),114-105*(v-lo)/(hi-lo||1)));
  h.strokeStyle='#11584b';h.lineWidth=3;h.stroke();h.lineTo(640,124);h.lineTo(0,124);h.fillStyle='#55866340';h.fill();
  el('small',lo+' – '+hi+' m　平均地表坡度 '+route.mean+'°');
 }
 function voyages(p){
  if(p.links.length>4)el('h3','相连航线 · '+p.links.length,related);
  for(const i of p.links)jump('voyage-'+i);
 }
 if(r.since){
  el('strong',dateNote(r));
  if(r.id==='leling'||r.laterTown==='leling')el('p','208 年开局尚未单列乐陵郡。213 年是剧本采用的分界，具体设郡月份待考。两条道路按剧本连城关系和地形规划。');
 }
 if(data.xinhe&&isXinhe(e)&&e.id!=='xinhe')jump('xinhe','查看新河联运全线');
 if(e.id==='xinhe'){
  jump('yuyang','渔阳新河港 · 西接');jump('youbeiping','右北平港 · 出海');
  jump('voyage-84','燕郡至渔阳北港');jump('voyage-107','渤海至辽西');
  el('strong',phase==='old'?'原航线在两港中断':'西接燕郡、渔阳北港，东接渤海至辽西航线');
  el('p','渔阳北港与渔阳新河港是两处泊位。新河西口沿河汊接入原航道，右北平港顺河口出海，在海上主线分向渤海或辽西。');
  table([['航段','图上估算'],...['西侧汇合点至渔阳新河港','新河两港之间','右北平港至外海汇合点'].map((title,i)=>[title,r.km[i]+' km'])]);
  el('small','金线为 GIS 拟议航段，沿用现有水面和泊位。具体线位及水深未获史料确认。游戏航权和开渠机制保持原样。');
 }else if(e.id==='crossings'){
  el('strong','48 次过水记录　32 处原点位　31 处建议点位');
  el('p','先核对两岸，再合并钜鹿东口。序号沿用原记录，共用路段只列一次。点击条目查看原线、依据及相关道路。');
  el('p','史据高表示有对应交通事件，中表示有具名地段或相关设施，低表示仅能参照区域水系。31 处精确落点均为低可信度。');
  const list=el('div','');list.id='review-list';
  for(const n of data.reviews){
   const btn=el('button','',list);
   el('span',n.id.slice(-2)+'　'+n.name,btn);
   el('small',n.status+'　',btn);
   el('b',n.evidence,btn).style.color=grades[n.evidence];
   btn.onclick=()=>choose(n.id);
  }
 }else if(e.type==='ford'){
  jump('crossings','全部 31 处');
  const i=data.reviews.indexOf(r);
  jump(data.reviews[(i+30)%31].id,'上一处');jump(data.reviews[(i+1)%31].id,'下一处');
  el('strong',r.status+'　史据 '+r.evidence+'　定位 '+r.location);
  el('p',r.reason);
  el('p',r.action);
  el('small','史据评估文献线索。两岸坐标为勘察推算，不代表遗址或已证实的桥渡。');
  el('h3','史料出处');
  for(const key of r.refs){
   const src=data.sources[key],a=el('a',src.title+' ↗');a.href=src.url;a.target='_blank';a.rel='noopener noreferrer';
   el('small','　'+src.date);el('br','');
  }
  el('h3','接入道路与原记录');
  const links=el('div','');links.className='review-roads';
  for(const m of r.members){
   const entry=index.get(m.road),road=entry.obj;
   el('button','#'+String(m.number).padStart(2,'0')+'　'+entry.name+'　'+(road.baseline?road.baselineKm+' → ':'')+road.km+' km',links).onclick=()=>choose(m.road);
  }
  if(r.port)el('button','查看'+index.get(r.port).name,links).onclick=()=>choose(r.port);
  table([['建议线一岸',coord(r.points[0])],['建议线对岸',coord(r.points.at(-1))]]);
 }else if(e.type==='town'){
  for(const p of Object.values(data.ports))if(p.id===r.id)jump(p.study||p.key);
  for(const t of data.trunks)if([t.from,t.to].includes(r.id))jump(t.id);
  if(r.id==='leling')el('p','平原方向全程走陆路。济南方向共用济南港接路，北岸接点为拟议位置，港路还有一处过水方式待核。');
  table([['登记城址',coord(r.xy)],['实机图标',coord(r.display)],['EQC',r.xy.join(', ')]]);
  if(r.seat)el('p','治所参考　'+r.seat);
 }else if(e.type==='port'){
  jump('city-'+r.id);if(r.study)jump(r.study,'查看港城勘察');
  voyages(r);table([['泊位',coord(r.position)],['图标起点',coord(r.points[0])]]);
  if(!r.study)el('strong','仅有游戏登记，未单独考证港址。');
  el('p',r.study==='bohai-sea'?'本页为 GIS 修订方案，游戏数据保持原样。':'游戏泊位按水路端点登记。实机接驳从城池图标画至泊位，勘察道路以登记城址为起点。');
 }else if(e.type==='land'){
  jump('city-'+r.from);jump('city-'+r.to);profile(r);
  table([['线位','距离','平均地表坡度'],['直线',r.direct.km+' km',r.direct.mean+'°'],['规划',r.km+' km',r.mean+'°']]);
  if(r.baseline)el('p','4.18 原线 '+r.baselineKm+' km，建议线 '+r.km+' km。');
  if(r.accessSite)jump(r.accessSite,'查看'+index.get(r.accessSite).name);
  if(r.via){
   const site=index.get(r.via);
   jump(r.via,'查看'+site.name);
   el('strong',r.via==='jinan'?'共用济南港接路与拟议北岸接点':'经'+site.name+'及两岸接路');
   el('p','初稿 '+r.priorKm+' km，调整后 '+r.km+' km。'+(r.via==='jinan'?'只登记了南岸港口，北岸位置据水面推算，渡运尚待考证。':'渡头位置采用港津勘察方案。'));
   if(phase==='old')el('small','地图显示初稿。下列过水点及里程按调整方案列出。');
  }
  if(r.surveySheet==='d22'){
   const count=r.crossings.filter(c=>c.kind==='pending').length;
   el('p',r.crossings.length?'过水 '+r.crossings.length+' 处，待核 '+count+' 处。橙点表示过水方式未定。':'全程走陆路，无需过水。');
   for(const [i,c] of r.crossings.entries()){
    if(c.review)jump(c.review,'考证 · '+index.get(c.review).name);
    const label=c.kind==='pending'?'过水待核':c.kind==='proposed'?'拟议渡线':index.get(c.site).name;
    el('button',label+' '+(i+1),related).onclick=()=>{
     if(phase==='old'&&r.via)document.querySelector('[data-phase="new"]').click();
     fit(c.points,8);
    };
   }
  }else el('p','城际规划 · '+r.crossings.filter(c=>c.kind==='bridge').length+' 处桥位，'+r.crossings.filter(c=>c.kind==='ferry').length+' 处候选渡口。');
 }else if(e.type==='water'){
  for(const k of r.stops)jump(data.ports[k].study||k);
  el('p',e.name+'，共 '+r.parts.length+' 个航段。按剧本登记线显示，实际通行受游戏条件限制。');
  if(r.parts.some(([id])=>data.oldLanes?.[id]))jump('history-mouth','查看黄河口改线');
  if(r.canal)el('p','剧本开通时间　'+r.canal.opens.join(' 年 ')+' 月。'+r.canal.history[0]);
  table(r.stops.map(key=>[city(data.ports[key].id),coord(data.ports[key].position)]));
 }else{
  if(data.reviews)for(const node of data.reviews)if(node.port===e.id)jump(node.id,'过水考证 · '+node.name);
  if(r.registry){
   const port=data.ports[r.registry];jump('city-'+port.id,'查看'+r.city+'城址');
   if(port.id==='bohai'&&data.bohai)jump(r.id==='bohai'?'bohai-sea':'bohai');
   if(r.id!=='bohai-sea')voyages(port);
   const entry=data.history.find(t=>t.original===r.registry);
   if(entry)jump('history-'+entry.id,'4.11 比定');
   if(r.water)el('button','白沟至渤海全段',related).onclick=()=>fit(r.water.flat());
  }
  if(data.bohai&&['baima','cangting','jinan'].includes(e.id)){
   if(e.id==='jinan')el('p','接港路有一处过水待核。北岸接点属规划推测，尚不能确认古渡。');
   for(const t of data.trunks)if(t.via===e.id&&!r.links?.some(l=>l.target===t.id))jump(t.id);
  }
  if(e.id==='bohai-sea'){
   el('p','仅修改 GIS 规划。游戏地图和通行规则保持原样。');
   const b=data.bohai;
   el('strong','渤海内河港 → 渤海海港 → 外海航线');
   table([['内河港至海港',b.km.river+' km'],['海港至汇入点',b.km.south+' km'],['旧泊位',coord(b.oldPort)]]);
   const exp=el('details','',related);
   el('summary','关联探索航线 · '+data.ports[b.outer].links.length,exp);
   for(const i of data.ports[b.outer].links){
    const id='voyage-'+i;
    el('button',index.get(id).name,exp).onclick=()=>choose(id);
   }
  }
  if(e.id==='history-mouth'&&data.oldLanes){
   for(const i of data.deltaRoutes)jump('voyage-'+i);
   el('strong','黄河口出海段 · 济南至辽东、东莱共用');
   el('p','沿河口切线出海，向北绕开岸滩，再接回原外海分岔。紫色虚线为旧航线，金线为修订航线。');
  }
  if(r.ends&&r.links){
   el('strong','渡口两岸接路 · 地形规划');
   const linked=new Set();
   table(r.links.map(l=>{
    const id=l.target.replace(/-[01]$/,'');
    const target=index.get(id);
    if(!linked.has(id))jump(id);
    linked.add(id);
    return [l.side?'北岸':'南岸',target.name+(l.target===id?'':'南岸接路'),l.km+' km'];
   }));
   el('p','里程量至接路处。原图只标渡线，对照和建议显示两岸道路。');
  }
  if(e.type==='history'&&r.group==='ferry'&&index.get(r.id)?.obj.links)jump(r.id,'查看两岸接路');
  el('p','史据 '+r.evidence+'　定位 '+r.location+(r.km?'　查勘半径 '+r.km+' km':''));
  el('strong',r.action);el('p',r.reason);el('p',r.caveat);
  if(r.new){
   const cols=[['建议城址',coord(r.new.road[0])],['接岸点',coord(r.new.pier[0])],['建议泊位',coord(r.new.pier.at(-1))]];
   if(r.old)cols.push(['原城址',coord(r.old.road[0])],['原泊位',coord(r.old.pier.at(-1))],['到岸里程',r.old.km+' → '+r.new.km+' km']);
   else cols.push(['图标起点',coord(r.game[0])],['到岸里程',r.new.km+' km']);
   table(cols);
   if(r.id==='bohai-sea')el('small','从实机城标到岸约 '+data.bohai.km.road+' km，勘察里程从登记城址起算。');
   if(!r.old&&phase==='old')el('small','实机接驳无高程剖面，下图显示建议路。');
   profile(phase==='old'&&r.old?r.old:r.new);
  }else if(r.ends)table([['查勘中心',coord(r.anchor)],['南岸',coord(r.ends[0])],['北岸',coord(r.ends[1])]]);
  else{
   const points=r.shapes.filter(s=>s.type==='Point').map(s=>[s.role==='proposal'?'建议位置':'原位置',coord(s.points)]);
   if(r.shift!=null)points.push(['位移',r.shift+' km']);
   if(points.length)table(points);
   const p=data.ports[r.original];if(p)jump(p.study||p.key,'查看当前泊位');
   if(r.parent)jump('history-'+r.parent,'关联水系');
   el('p','4.11 史地勘察 · '+(r.shapes.some(i=>i.role==='original')?'可切换原图、对照和建议线。':'仅有建议几何，未配对原线。'));
  }
  el('h3','史料与依据');
  for(const code of r.refs){
   const ref=data.sources[code],a=el('a',ref.title);a.href=ref.url;a.target='_blank';a.rel='noopener noreferrer';
   el('p',ref.date+' · '+ref.note);
  }
 }
 document.querySelector('aside').scrollTop=0;
}
function options(){
 const type=$('type').value,q=$('search').value.trim().toLowerCase();
 const list=[...index.values()].filter(e=>(type==='all'||e.type===type)&&e.query.includes(q));
 $('item').replaceChildren(...list.map(e=>new Option(e.name,e.id)));
 if(!list.length)$('item').add(new Option('没有匹配项',''));
 if(list.includes(current))$('item').value=current.id;
 $('total').textContent=list.length+' 项 · 208 年'+(data.bohai?'基准':'');
}
function choose(id,reset=true){
 const e=index.get(id);if(!e)return;
 current=e;
 if(e.obj.since&&data.bohai)layers.later=$('layer-later').checked=true;
 if(reset){$('type').value=e.type;$('search').value='';options()}
 $('item').value=id;
 for(const b of document.querySelectorAll('[data-id]'))b.setAttribute('aria-pressed',b.dataset.id===id);
 if(data.reviews){
  const panel=$('layers'),survey=e.type==='ford'||e.id==='crossings'||e.id==='xinhe';
  if(survey&&panel.open){panel.dataset.reopen='yes';panel.open=false}
  if(!survey&&panel.dataset.reopen){panel.open=true;delete panel.dataset.reopen}
  if(survey&&W<=600)canvas.scrollIntoView({block:'start'});
 }
 info(e);fit(e.pts,e.type==='town'?15:e.type==='ford'?11:4);
 if(e.id==='crossings')z=Math.min((W-30)/156,(H-(W<500?120:130))/180);
 markView(id);
}
function update(){
 for(const b of document.querySelectorAll('[data-base],[data-phase]'))b.setAttribute('aria-pressed',b.dataset.base===base||b.dataset.phase===phase);
 schedule();
}
function magnify(f,x=W/2,y=H/2){
 const pt=world(x,y);
 z=clamp(z*f,Math.min(W/1872,H/1800)*.7,180);
 center=[pt[0]-(x-W/2)/z,pt[1]-(y-H/2)/z];schedule();
}
function controls(){
 for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>view(b.dataset.view);
 for(const b of document.querySelectorAll('[data-id]'))b.onclick=()=>choose(b.dataset.id);
 for(const b of document.querySelectorAll('[data-base]'))b.onclick=()=>{base=b.dataset.base;update()};
 for(const b of document.querySelectorAll('[data-phase]'))b.onclick=()=>{phase=b.dataset.phase;info(current);update()};
 $('search').oninput=()=>{$('type').value='all';options()};
 $('search').onkeydown=e=>{if(e.key==='Enter')choose($('item').value,false)};
 $('type').onchange=()=>{$('search').value='';options()};
 $('item').onchange=()=>choose($('item').value,false);
 $('locate').onclick=()=>{choose($('item').value,false);canvas.scrollIntoView({block:'nearest'})};
 $('focus').onclick=()=>choose(current.id);
 cameraControls();
}
function cameraControls(){
 $('plus').onclick=()=>magnify(1.45);$('minus').onclick=()=>magnify(1/1.45);
 canvas.onwheel=e=>{e.preventDefault();magnify(Math.exp(-clamp(e.deltaY,-200,200)*.002),e.offsetX,e.offsetY)};
 canvas.onkeydown=e=>{
  if(e.key==='Home')view('both');
  else if(['=','+','-'].includes(e.key))magnify(e.key==='-'?1/1.3:1.3);
  else if(e.key.startsWith('Arrow')){center[['ArrowLeft','ArrowRight'].includes(e.key)?0:1]+=(['ArrowLeft','ArrowUp'].includes(e.key)?-80:80)/z;schedule()}
  else return;
  e.preventDefault();
 };
 const pointers=new Map();let moved=0;
 function gesture(){
  const [a,b]=pointers.values();
  return b?[(a[0]+b[0])/2,(a[1]+b[1])/2,Math.hypot(b[0]-a[0],b[1]-a[1])]:[...a,0];
 }
 canvas.onpointerdown=e=>{if(e.button!==0)return;canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.offsetX,e.offsetY]);moved=pointers.size>1?100:0};
 canvas.onpointermove=e=>{
  if(!pointers.has(e.pointerId))return;
  const [u,v,s]=gesture();pointers.set(e.pointerId,[e.offsetX,e.offsetY]);const [x,y,t]=gesture();
  moved+=Math.hypot(x-u,y-v);center[0]+=(u-x)/z;center[1]+=(v-y)/z;
  if(s&&t)magnify(t/s,x,y);else schedule();
 };
 canvas.onpointerup=e=>{if(pointers.delete(e.pointerId)&&moved<5)inspect(e.offsetX,e.offsetY)};
 canvas.onpointercancel=e=>pointers.delete(e.pointerId);
 new ResizeObserver(schedule).observe(canvas);
}
function start(){
 if(/^#(national|hydro)(?:\/|$)/.test(location.hash))return location.reload();
 const hash=decodeURIComponent(location.hash.slice(1));
 choose(index.has(hash)?hash:'yan');
 if(views[hash])view(hash);
}
async function load(){
 data=await (await fetch('atlas.json')).json();
 await Promise.all(['han','d22','layers'].map(raster));
 catalog();controls();
 $('notice').textContent=data.sheets.han.notice;
 for(const [file,title] of Object.entries({...(data.xinhe?{'xinhe.geojson':'新河两端与河海联运 · 4.20'}:{}),...(data.reviews?{'survey419.geojson':'津港考证、城际路与公共路段 · 4.19'}:{}),...(data.bohai?{'bohai.geojson':'渤海河海联运 · 4.18','roads.geojson':'燕赵齐鲁城际路与过水点 · 4.18'}:{}),...(data.oldLanes?{'connections.geojson':'三津接路与出海线 · 4.17'}:{}),'additions.geojson':'北扩两港 · 4.16','survey-208.gpkg':'19 港与三津 · 4.15','han.geojson':'汉中港津 · 4.15','d22.geojson':'燕赵齐鲁港津 · 4.15','d22-414.geojson':'燕赵齐鲁接驳 · 4.14','han-414.geojson':'汉中接驳 · 4.14','d22-413.geojson':'燕赵齐鲁城际路 · 4.13','han-413.geojson':'汉中城际路 · 4.13','d22-208.gpkg':'史地考证 · 4.11','history.geojson':'查勘图形 · 4.11','d22-terrain.tif':'高程、坡度与高差','d22-forms.tif':'地貌分类','d22-water.tif':'旧水面','sites.geojson':'原始城港点位','atlas.json':'全图索引及向量数据'})){
  const a=document.createElement('a');a.download=file;a.href=file;a.textContent=title+' ↓ '+file.split('.').at(-1);$('links').append(a);
 }
 ready=true;W=canvas.clientWidth;H=canvas.clientHeight;
 start();update();$('loading').hidden=true;
 window.addEventListener('hashchange',start);
}
async function boot(){
 if(!/^#(national|hydro)(?:\/|$)/.test(location.hash))return load();
 national=await import('./national.js');
 await national.startSurvey();
}
boot().catch(e=>{console.error(e);$('loading').textContent='地图载入失败，请检查数据文件'});
