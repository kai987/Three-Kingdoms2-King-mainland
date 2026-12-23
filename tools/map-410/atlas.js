'use strict';
const $=id=>document.getElementById(id);
const canvas=document.querySelector('canvas'),ctx=canvas.getContext('2d');
const W=2160,H=1800,N=W*H, ratio=156/150;
const kinds=['游戏水面','平地','缓坡','丘陵','山地','山脊候选','谷地候选'];
const modes=[
 {names:['≤0','50','200','500','1,000','2,500 m'],stops:[0,50,200,500,1000,2500],
  colors:['#94ba90','#bacc93','#e4d99a','#ddba7d','#b17d54','#fff5dc']},
 {names:['0°','2°','5°','10°','20°','35°'],stops:[0,20,50,100,200,350],
  colors:['#cadbb1','#91ba85','#e6d688','#e7aa5c','#b85b36','#681f32']},
 {names:kinds.slice(1),colors:['#c2d9a8','#e0d99a','#dfb87b','#a17454','#7e3a2c','#397c60']}
];
const surface=document.createElement('canvas'),sea=document.createElement('canvas');
surface.width=W;surface.height=H;sea.width=1248;sea.height=1200;
let z,range,slope,form,shade,wet,points,roads,spans,ready=false;
let width,height,fit,scale,ox,oy,frame,mode=0,zoom=1,cx=.5,cy=.5,selected;
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
const px=t=>[(t.x-1092)/156,(t.y-300)/150];
const rgb=h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
function colorTable({colors,stops}){
 const c=colors.map(rgb);
 if(!stops)return [[219,213,196],...c];
 return Array.from({length:stops.at(-1)+1},(_,v)=>{
  const i=Math.max(1,stops.findIndex(x=>x>=v)),p=(v-stops[i-1])/(stops[i]-stops[i-1]);
  return c[i].map((val,k)=>c[i-1][k]*(1-p)+p*val);
 });
}
function recolor(){
 const m=modes[mode],table=colorTable(m),src=[z,slope,form][mode];
 const c=surface.getContext('2d'),img=c.createImageData(W,H),d=img.data;
 for(let i=0;i<N;i++){
  const col=table[clamp(src[i],0,table.length-1)],v=(shade[i]-128)*(mode?.42:.98);
  d[i*4]=col[0]+v;d[i*4+1]=col[1]+v;d[i*4+2]=col[2]+v;d[i*4+3]=255;
 }
 c.putImageData(img,0,0);
 $('legend').innerHTML=mode===2?'<div class="keys">'+m.names.map((n,i)=>'<span><i style="background:'+m.colors[i]+'"></i>'+n+'</span>').join('')+'</div>':
  '<div class="ramp" style="background:linear-gradient(to right,'+m.colors.join(',')+')"></div><div class="ticks">'+m.names.map(n=>'<span>'+n+'</span>').join('')+'</div>';
}
function waterLayer(){
 const c=sea.getContext('2d'),img=c.createImageData(1248,1200),d=img.data;
 for(let i=0;i<wet.length;i++)if(wet[i]){
  const bank=((i%1248>0&&!wet[i-1])||(i%1248<1247&&!wet[i+1])||
    (i>=1248&&!wet[i-1248])||(i<wet.length-1248&&!wet[i+1248]))?28:0;
  const f=1-i/1280000;
  d[i*4]=41+bank+f*10;d[i*4+1]=117+bank+f*22;d[i*4+2]=141+bank+f*19;d[i*4+3]=255;
 }
 c.putImageData(img,0,0);
}
function read(t){
 selected=t;
 const [u,v]=px(t),i=Math.floor(v*H)*W+Math.floor(u*W);
 const isWet=$('water').checked&&wet[Math.floor((t.y-300)*8)*1248+Math.floor((t.x-1092)*8)];
 $('site').value=t.id||'';
 $('coords').innerHTML=(114+6*u).toFixed(4)+'°E　'+(40-5*v).toFixed(4)+'°N<br>X '+t.x.toFixed(3)+'　Y '+t.y.toFixed(3);
 if(t.display&&$('display').checked){
  const [x,y]=t.display;
  $('coords').innerHTML+='<br>城图 X '+x.toFixed(3)+'　Y '+y.toFixed(3)+(y>=450?'（分区外）':'');
 }
 $('kind').textContent=isWet?'游戏水面':form[i]===0?'水面下未分类':kinds[form[i]];
 const missing=u>=5/6&&v>=.2&&v<.4;
 $('z').textContent=isWet||missing?'—':z[i]+' m';
 $('slope').textContent=isWet||missing?'—':(slope[i]/10).toFixed(1)+'°';
 $('range').textContent=isWet||missing?'—':range[i]+' m';
 schedule();
}
function layout(){
 width=canvas.clientWidth;height=canvas.clientHeight;
 const pad=width<560?8:28;
 fit=Math.min(width-pad*2,(height-pad*2)*ratio);
 scale=fit*zoom;
 const bound=(n,v,size)=>v>=size?.5:clamp(n,v/(2*size),1-v/(2*size));
 cx=bound(cx,width,scale);cy=bound(cy,height,scale/ratio);
 ox=width/2-cx*scale;oy=height/2-cy*scale/ratio;
}
function screen(p){
 const [a,b]=px(p);return [ox+a*scale,oy+b*scale/ratio];
}
function schedule(){if(!frame)frame=requestAnimationFrame(draw)}
function draw(){
 frame=0;if(!ready)return;
 layout();
 const r=Math.min(2,devicePixelRatio);
 if(canvas.width!==Math.round(width*r)||canvas.height!==Math.round(height*r)){
  canvas.width=Math.round(width*r);canvas.height=Math.round(height*r);
 }
 ctx.setTransform(r,0,0,r,0,0);ctx.clearRect(0,0,width,height);
 const h=scale/ratio;
 ctx.save();ctx.translate(ox,oy);
 ctx.fillStyle='#fdf8e5';ctx.shadowColor='#12312340';ctx.shadowBlur=10;ctx.fillRect(-3,-3,scale+6,h+6);ctx.shadowBlur=0;
 ctx.beginPath();ctx.rect(0,0,scale,h);ctx.clip();
 ctx.imageSmoothingEnabled=mode!==2;ctx.imageSmoothingQuality='high';ctx.drawImage(surface,0,0,scale,h);
 if($('water').checked)ctx.drawImage(sea,0,0,scale,h);
 ctx.beginPath();
 for(let j=1;j<6;j++){ctx.moveTo(j*scale/6,0);ctx.lineTo(j*scale/6,h)}
 for(let j=1;j<5;j++){ctx.moveTo(0,j*h/5);ctx.lineTo(scale,j*h/5)}
 ctx.lineWidth=.7;ctx.strokeStyle='#183b383d';ctx.setLineDash([4,5]);ctx.stroke();ctx.setLineDash([]);
 if($('roads').checked){
  ctx.save();ctx.scale(scale/156,scale/156);ctx.translate(-1092,-300);
  ctx.lineJoin='round';ctx.lineCap='round';
  const t=156/scale*clamp(Math.sqrt(scale/670),.78,2.8);
  for(const [path,color,l] of [[roads,'#68402e',3.1],[roads,'#ffe5a1',1.75],[spans,'#4b3526',4.3],[spans,'#e6ac64',2.5]]){
   ctx.lineWidth=t*l;ctx.strokeStyle=color;ctx.stroke(path);
  }
  ctx.restore()
 }
 ctx.restore();
 if(zoom===1&&width>560){
  ctx.fillStyle='#50685e';ctx.font='12px Georgia';ctx.textAlign='center';
  for(let j=1;j<6;j++)ctx.fillText((114+j)+'° E',ox+j*scale/6,oy-10);
  ctx.textAlign='right';
  if(ox>48)for(let j=1;j<5;j++)ctx.fillText((40-j)+'° N',ox-8,oy+j*h/5+4);
 }
 const markers=[];
 if($('display').checked){
  for(const p of points)if(p.display){
   const [x,y]=screen({x:p.display[0],y:p.display[1]});
   if(y>=oy+h)continue;
   markers.push([x-7,y-7,x+7,y+7]);
   if(p===selected){
    ctx.fillStyle='#ffd077';ctx.fillRect(x-7,y-7,14,14);
   }
   ctx.strokeStyle='#fff5cf';ctx.lineWidth=4;ctx.strokeRect(x-5,y-5,10,10);
   ctx.strokeStyle='#7e2925';ctx.lineWidth=2;ctx.strokeRect(x-5,y-5,10,10);
  }
 }
 const size=width<540?12:13,pins=[];
 ctx.font='600 '+size+'px "Songti SC",serif';ctx.textAlign='center';ctx.textBaseline='middle';
 for(const p of points){
  if(!$(p.layer).checked)continue;
  const [x,y]=screen(p);
  if(x<0||y<0||x>width||y>height)continue;
  pins.push([x,y,p]);ctx.save();ctx.translate(x,y);ctx.beginPath();
  if(p.layer==='ports'){
   ctx.rotate(Math.PI/4);ctx.rect(-3.7,-3.7,7.4,7.4);ctx.fillStyle='#07566a';
  }else{ctx.arc(0,0,p.tier==='giant'?6:4.5,0,Math.PI*2);ctx.fillStyle='#793921'}
  ctx.lineWidth=1.65;ctx.strokeStyle='#fff5d8';ctx.fill();ctx.stroke();ctx.restore()
 }
 const occupied=pins.map(([x,y])=>[x-6,y-6,x+6,y+6]);
 occupied.push(...markers,[width-60,height-150,width,height],[0,height-50,115,height],[width-52,0,width,69]);
 const priority=p=>p===selected?3:p.tier==='giant'?2:p.tier==='large'?1:0;
 for(const [x,y,p] of pins.sort((a,b)=>priority(b[2])-priority(a[2]))){
  if(p.layer!=='towns')continue;
  const w=ctx.measureText(p.name).width+10;
  for(const [dx,dy] of [[0,-19],[0,19],[w/2+9,0],[-w/2-9,0]]){
   const a=x+dx-w/2,b=y+dy-10;
   if(a<Math.max(1,ox)||b<Math.max(1,oy)||a+w>=Math.min(width,ox+scale)||b+20>=Math.min(height,oy+h)||occupied.some(([l,t,r,d])=>a<r&&a+w>l&&b<d&&b+20>t))continue;
   ctx.fillStyle=p===selected?'#7e3d1c':'#113d36ed';ctx.beginPath();ctx.roundRect(a,b,w,20,3);ctx.fill();
   ctx.fillStyle='#ffefd0';ctx.fillText(p.name,x+dx,y+dy+1);occupied.push([a-2,b-2,a+w+2,b+22]);break;
  }
 }
 if(selected&&(!selected.layer||$(selected.layer).checked)){
  const [x,y]=screen(selected);
  ctx.beginPath();ctx.arc(x,y,9,0,Math.PI*2);
  for(const [color,l] of [['#fffbdb',4],['#9a321b',2]]){ctx.strokeStyle=color;ctx.lineWidth=l;ctx.stroke()}
 }
 const km=6*111.32*Math.cos((40-5*cy)*Math.PI/180)/scale;
 const len=[1,2,5,10,20,50,100,200].filter(n=>n/km<90).at(-1)||1;
 $('scale').innerHTML=len+' km<i style="width:'+len/km+'px"></i>';
 $('zoom').textContent=Math.round(zoom*100)+'%';
}
function reset(){zoom=1;cx=cy=.5;schedule()}
function magnify(k,a=width/2,b=height/2,x=a,y=b){
 layout();const u=(a-ox)/scale,v=(b-oy)*ratio/scale;
 zoom=clamp(zoom*k,1,10);
 cx=u-(x-width/2)/(fit*zoom);cy=v-(y-height/2)*ratio/(fit*zoom);
 layout();schedule()
}
function selectAt(x,y){
 layout();
 let close=13,t;
 for(const p of points)if($(p.layer).checked){
  const [a,b]=screen(p),d=Math.hypot(a-x,b-y);if(d<close){close=d;t=p}
 }
 const u=(x-ox)/scale,v=(y-oy)*ratio/scale;
 if(t)read(t);
 else if(u>=0&&v>=0&&u<1&&v<1)read({x:1092+156*u,y:300+150*v});
}
function controls(){
 const buttons=[...document.querySelectorAll('#modes button')];
 buttons.forEach((b,i)=>b.onclick=()=>{
  mode=i;buttons.forEach((el,n)=>el.setAttribute('aria-pressed',n===i));recolor();schedule()
 });
 for(const el of document.querySelectorAll('input'))el.onchange=()=>read(selected);
 $('site').onchange=()=>{
  const p=points.find(t=>t.id===$('site').value);
  if(!p){read({x:selected.x,y:selected.y});return}
  $(p.layer).checked=true;[cx,cy]=px(p);zoom=Math.max(zoom,2.4);read(p);
 };
 $('plus').onclick=()=>magnify(1.5);$('minus').onclick=()=>magnify(1/1.5);$('home').onclick=reset;
 canvas.onwheel=e=>{e.preventDefault();magnify(Math.exp(-clamp(e.deltaY,-200,200)*.003),e.offsetX,e.offsetY)};
 canvas.onkeydown=e=>{
  if(e.key==='Home')reset();
  else if(['+','=','-'].includes(e.key))magnify(e.key==='-'?1/1.5:1.5);
  else if(e.key.startsWith('Arrow')){
   cx+=60/scale*((e.key==='ArrowRight')-(e.key==='ArrowLeft'));
   cy+=60*ratio/scale*((e.key==='ArrowDown')-(e.key==='ArrowUp'));schedule()
  }else return;
  e.preventDefault()
 };
 const touch=new Map();let origin;
 const midpoint=()=>{
  const [[a,b],[x,y]=[a,b]]=[...touch.values()];
  return [(x+a)/2,(b+y)/2,Math.max(1,Math.hypot(x-a,y-b))];
 };
 canvas.onpointerdown=e=>{
  canvas.setPointerCapture(e.pointerId);touch.set(e.pointerId,[e.offsetX,e.offsetY]);
  origin=touch.size===1?[e.offsetX,e.offsetY]:null;
 };
 canvas.onpointermove=e=>{
  if(!touch.has(e.pointerId))return;
  const [x,y,d]=midpoint();
  touch.set(e.pointerId,[e.offsetX,e.offsetY]);
  const [a,b,r]=midpoint();
  if(origin&&Math.hypot(origin[0]-a,origin[1]-b)>4)origin=null;
  if(!origin)magnify(r/d,x,y,a,b)
 };
 canvas.onlostpointercapture=canvas.onpointercancel=e=>{touch.delete(e.pointerId);origin=null};
 canvas.onpointerup=e=>{
  if(origin&&touch.has(e.pointerId))selectAt(e.offsetX,e.offsetY);
  touch.delete(e.pointerId);origin=null
 };
 new ResizeObserver(schedule).observe(canvas);
}
async function init(){
 const [geo,data]=await Promise.all(['network.json','layers.bin'].map(async f=>{
  const res=await fetch(f);if(!res.ok)throw Error(f);return f.endsWith('json')?res.json():res.arrayBuffer()
 }));
 if(data.byteLength!==8*N+1248*1200)throw Error('格网长度错误');
 z=new Int16Array(data,0,N);range=new Uint16Array(data,2*N,N);slope=new Uint16Array(data,4*N,N);
 form=new Uint8Array(data,6*N,N);shade=new Uint8Array(data,7*N,N);wet=new Uint8Array(data,8*N);
 roads=new Path2D(geo.roads.map(p=>p.d).join(''));spans=new Path2D(geo.bridges.join(''));
 points=[...geo.towns.map(t=>({...t,display:[t.x,t.y],x:t.a,y:t.b,layer:'towns'})),
         ...geo.ports.map(t=>({...t,x:t.p[0],y:t.p[1],layer:'ports'}))];
 for(const [layer,label] of [['towns','城址'],['ports','港口']]){
  const group=document.createElement('optgroup');group.label=label;
  const seen=new Map();
  for(const p of points.filter(t=>t.layer===layer).sort((a,b)=>a.name.localeCompare(b.name,'zh-CN'))){
   let name=p.name+(layer==='towns'?' · 城址':p.kind==='sea'?' · 海港':' · 河港');
   seen.set(name,(seen.get(name)||0)+1);if(seen.get(name)>1)name+=' '+seen.get(name);
   group.append(new Option(name,p.id))
  }
  $('site').append(group)
 }
 waterLayer();recolor();controls();ready=true;read(points.find(t=>t.id==='taishan'));$('load').hidden=true;
}
init().catch(e=>{$('load').textContent='加载失败，请刷新页面。';console.error(e)});
