'use strict';
const el=s=>document.querySelector(s);
const canvas=el('canvas'),ctx=canvas.getContext('2d');
const seasons=['spring','summer','autumn','winter'],labels=['春','夏','秋','冬'];
const areas={'江夏':[1102.65,575,10],'珠崖':[997.1,905,14],'江陵':[1066,586,12],
 '漠北':[848,42,10],'恒河平原':[353,719,10],'朔方':[912,284,11],'青藏高原':[416,433,8],'右北平':[1213,305,10]};
const area=el('#area');
for(const name in areas)area.add(new Option(name,name));
const params=new URLSearchParams(location.search);
if(Object.hasOwn(areas,params.get('area')))area.value=params.get('area');
let [x,y,scale]=areas[area.value],mode=4,w,h,ratio,scheduled=false,full=false;
const pictures=new Map(),buttons=[...document.querySelectorAll('nav button')];
const panes=()=>mode===4?[0,1,2,3]:[mode];
const layout=()=>mode===4?2:1;
const clamp=(v,a,b)=>Math.min(b,Math.max(a,v));
const zoomFit=()=>Math.min(w/1872,h/1800)/layout();
function queue(){if(!scheduled){scheduled=true;requestAnimationFrame(draw)}}
function load(file){
 const image=pictures.get(file)||new Image();
 if(!pictures.has(file)){
  image.onload=queue;
  image.onerror=()=>{image.failed=true;queue()};
  image.src=file;
 }
 pictures.delete(file);
 pictures.set(file,image);
 return image;
}
function draw(){
 scheduled=false;
 const W=w/layout(),H=h/layout();
 if(full){x=936;y=900;scale=zoomFit()}
 const d=ratio*scale;
 ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle='#091f20';ctx.fillRect(0,0,canvas.width,canvas.height);
 ctx.imageSmoothingQuality='high';
 const nx0=clamp(Math.floor((x-W/scale/2)/156),0,11),ny0=clamp(Math.floor((y-H/scale/2)/150),0,11);
 const nx1=clamp(Math.floor((x+W/scale/2)/156),0,11),ny1=clamp(Math.floor((y+H/scale/2)/150),0,11);
 const detail=d>2.2&&(nx1-nx0+1)*(ny1-ny0+1)*panes().length<=28;
 let waiting=0,failed=0;
 for(const [index,season]of panes().entries()){
  const prefix=seasons[season]+'/';
  const col=index%2,row=index>>1;
  const px=Math.round(col*W*ratio),py=Math.round(row*H*ratio);
  const ox=px+W*ratio/2-x*d,oy=py+H*ratio/2-y*d;
  ctx.save();ctx.beginPath();ctx.rect(px,py,Math.round(W*ratio),Math.round(H*ratio));ctx.clip();
  if(!detail){
   const world=load(prefix+'world.webp');
   if(world.failed)failed++;
   else if(world.naturalWidth)ctx.drawImage(world,ox,oy,1872*d,1800*d);
   else waiting++;
  }else for(let i=nx0;i<=nx1;i++)for(let j=ny0;j<=ny1;j++){
   const tile=load(prefix+'eqc-'+i+'-'+j+'.webp');
   if(tile.failed){failed++;continue}
   if(!tile.naturalWidth){waiting++;continue}
   const u=Math.round(ox+i*156*d),v=Math.round(oy+j*150*d);
   ctx.drawImage(tile,1,1,2496,2400,u,v,Math.round(ox+(i+1)*156*d)-u,Math.round(oy+(j+1)*150*d)-v);
  }
  ctx.restore();
 }
 if(mode===4){
  ctx.fillStyle='#edd090';ctx.fillRect(Math.floor(canvas.width/2),0,1,canvas.height);ctx.fillRect(0,Math.floor(canvas.height/2),canvas.width,1);
 }
 while(pictures.size>Math.max(12,panes().length*(nx1-nx0+1)*(ny1-ny0+1))&&pictures.size>panes().length)pictures.delete(pictures.keys().next().value);
 el('#status').textContent=failed?'圖幅載入失敗':waiting?'載入中…':detail?'原圖 · 16 px / 單位':'縮覽 · 3 px / 單位';
 canvas.dataset.ready=String(!failed&&!waiting);
 el('#zoom').textContent=Math.max(1,Math.round(d*100/16))+'%';
}
function change(n){
 mode=n;
 buttons.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===n)));
 el('#tags').innerHTML=panes().map((s,k)=>'<b style="left:'+(k%2)*50+'%;top:'+(k>>1)*50+'%">'+labels[s]+'</b>').join('');
 canvas.dataset.ready='false';queue();
}
buttons.forEach((b,i)=>b.onclick=()=>change(i));
area.onchange=()=>{[x,y,scale]=areas[area.value];full=false;queue()};
new ResizeObserver(()=>{
 w=canvas.clientWidth;h=canvas.clientHeight;ratio=Math.min(devicePixelRatio,2);
 canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);queue();
}).observe(canvas);
function pan(a,b){
 x=clamp(x-a/scale,0,1872);y=clamp(y-b/scale,0,1800);full=false;queue();
}
function zoom(v,px=0,py=0){
 const next=clamp(scale*v,zoomFit(),32/ratio);
 const delta=next/scale-1;scale=next;pan(-delta*px,-delta*py);
}
canvas.onwheel=e=>{
 e.preventDefault();
 const W=w/layout(),H=h/layout();
 zoom(Math.exp(-e.deltaY*.0015),e.offsetX%W-W/2,e.offsetY%H-H/2);
};
const fingers=new Map();
function distance(){
 const [a,b]=fingers.values();
 return b?Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY):0;
}
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);fingers.set(e.pointerId,e)};
canvas.onpointermove=e=>{
 const prev=fingers.get(e.pointerId);if(!prev)return;
 const old=distance();fingers.set(e.pointerId,e);
 if(old>1)zoom(distance()/old);else pan(e.clientX-prev.clientX,e.clientY-prev.clientY);
};
canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=e=>fingers.delete(e.pointerId);
canvas.onkeydown=e=>{
 const delta={ArrowLeft:[60,0],ArrowRight:[-60,0],ArrowUp:[0,60],ArrowDown:[0,-60]}[e.key];
 if(delta){pan(...delta);e.preventDefault()}
 if(e.key==='+'||e.key==='=')zoom(1.35);if(e.key==='-')zoom(1/1.35);
};
el('#minus').onclick=()=>zoom(1/1.35);
el('#plus').onclick=()=>zoom(1.35);
el('#fit').onclick=()=>{full=true;queue()};
el('#one').onclick=()=>zoom(16/ratio/scale);
el('#play').href=location.protocol+'//'+location.hostname+':8976/Three-Kingdoms2-King-mainland/?map5=zhuya#red-fleet';
el('#cities').onclick=()=>el('#gallery').showModal();
el('#save').onclick=()=>el('#download').showModal();
el('#icons').innerHTML=[['outpost','邊境據點',288],['normal','普通城',384],['large','大城',480],['giant','巨城',576]].map(([key,label,n])=>
 '<figure><a style="border:none;padding:0" target="_blank" href="sprites/'+key+'.webp"><img style="width:'+n/576*100+'%" alt="'+label+'" src="sprites/'+key+'.webp"></a><figcaption>'+label+' · '+n+'²</figcaption></figure>').join('');
el('#shots').innerHTML=['zhuya','outpost','large','giant'].map((key,i)=>'<a target="_blank" href="shots/desktop-'+key+'.jpg"><img width="100%" src="shots/desktop-'+key+'.jpg" alt="'+['珠崖','朔方','大城','巨城'][i]+'實機圖"></a>').join('');
el('#files').innerHTML=seasons.map((name,i)=>'<figure><a download href="'+name+'.jpg">'+labels[i]+' · JPG ↓</a><br><br><a href="'+name+'/world.webp" target="_blank">縮圖 ↗</a></figure>').join('');
const initial=seasons.indexOf(params.get('season'));
change(initial<0?4:initial);
