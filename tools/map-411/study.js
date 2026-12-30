const study=(()=>{
 const labels={port:'港口',ferry:'渡口',river:'水道',coast:'海岸'};
 let catalog,records,sources,current,view=1,hits=[],lineHits=[],byId;
 const visible=r=>r.group==='port'?$('ports').checked:r.group==='ferry'||$('water').checked;
 const geo=([lon,lat])=>({x:(lon-72)*26,y:(50-lat)*30});
 const pixel=p=>screen(geo(p));
 const query=(id)=>document.querySelectorAll('#'+id+' button');
 function legend(){
  $('key').innerHTML=(view!==2?'<span class="old"><i>◆ ━</i>原址与原线</span>':'')+
    (view!==0?'<span class="new"><i>● ┄</i>建议与推定线</span><span class="hold"><i>◎</i>原位待考</span><span class="ford"><i>△</i>渡口线索</span>':'');
  query('views').forEach((b,i)=>b.setAttribute('aria-pressed',view===i));
 }
 const ls=n=>n.map((x,i)=>x.toFixed(3)+(i?'°N':'°E')).join('　');
 function show(r){
  current=r;
  for(const b of query('tabs'))b.setAttribute('aria-pressed',b.dataset.group===r.group);
  const list=records.filter(t=>r.group===t.group);
  $('study').replaceChildren(...list.map(t=>new Option(t.title,t.id)));$('study').value=r.id;
  $('decision').textContent=r.action+(r.shift?' · 相距 '+r.shift.toFixed(1)+' km':'');
  const grade=g=>'<b class="g'+g+'">'+g+'</b>';
  let info='<div class="grades">史据 '+grade(r.evidence)+' 定位 '+grade(r.location)+' <small>查勘半径 '+r.km+' km</small></div>';
  const row=(name,desc)=>'<div><strong>'+name+'</strong>'+desc+'</div>';
  if('wet' in r){
   info+='<div class="metric">'+row('原泊位',r.original?ls(r.old):'无对应渡点')+
    row(r.shift===0?'暂留原位':'查勘中心',ls(r.next))+
    row('现图核对',r.wet?'落在原水面':'<span class="conflict">落在原陆地 · 先核水道</span>')+'</div>';
  }else{
   info+='<div class="metric">'+row('原图参照',r.old?(r.group==='coast'?'水面轮廓概化':'实机航线'):'仅有水面底图')+
    row('建议范围',r.id==='rizhao'?'沿用原岸宽带':r.next.length+' 个示意控制点')+'</div>';
  }
  $('detail').innerHTML=info+'<p>'+r.reason+'</p><p class="limit">'+r.caveat+'</p>';
  $('related').hidden=!r.parent;
  if(r.parent){
   $('related').textContent='查看关联'+labels[byId.get(r.parent).group]+' →';
   $('related').onclick=()=>choose(byId.get(r.parent),true);
  }
  $('refs').innerHTML=r.refs.map((ref,i)=>{
   const s=sources[ref];
   return '<details'+(i===0?' open':'')+'><summary>'+s.title+' <small>'+s.date+'</small></summary><p>'+s.note+
    ' <a target="_blank" rel="noreferrer" href="'+s.url+'">原文 ↗</a></p></details>';
  }).join('');
  history.replaceState(null,'','#'+r.id);
 }
 function focus(r){
  layout();
  const all=r.zone.concat(r.old?('wet' in r?[r.old]:r.old):[]);
  const x=all.map(p=>(p[0]-114)/6),y=all.map(p=>(40-p[1])/5);
  const low=Math.min(...x),high=Math.max(...x),top=Math.min(...y),bottom=Math.max(...y);
  cx=(low+high)/2;cy=(top+bottom)/2;
  zoom=clamp(.71*Math.min(width/(fit*(high-low)),height*ratio/(fit*(bottom-top))),1,5);
  schedule();
 }
 function choose(r,move=false){
  show(r);
  if(r.group==='port')$('ports').checked=true;
  if(!('wet' in r))$('water').checked=true;
  if(move)focus(r);
  const p=r.next;
  read({...geo('wet' in r?(view===0&&r.old?r.old:p):p[Math.floor(p.length/2)]),study:true});
 }
 function pick(x,y){
  let nearest=13,found;
  for(const [r,a,b] of hits){
   const d=Math.hypot(x-a,y-b);if(d<nearest){nearest=d;found=r}
  }
  if(!found){
   nearest=6;
   for(const [r,pts] of lineHits){
    for(let i=1;i<pts.length;i++){
     const [a,b]=pts[i-1],u=pts[i][0]-a,v=pts[i][1]-b;
     const t=clamp(((x-a)*u+(y-b)*v)/(u*u+v*v||1),0,1);
     const d=Math.hypot(x-a-u*t,y-b-v*t);
     if(d<nearest){found=r;nearest=d}
    }
   }
  }
  if(!found)return false;
  choose(found);
  if(!('wet' in found))read({x:1092+(x-ox)/scale*156,y:300+(y-oy)/scale*156});
  if(document.querySelector('aside').scrollTop)document.querySelector('aside').scrollTop=0;
  return true;
 }
 function path(pts){
  ctx.beginPath();
  pts.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
 }
 function stroke(c,w,dash=[]){
  ctx.strokeStyle=c;ctx.lineWidth=w;ctx.setLineDash(dash);ctx.stroke();ctx.setLineDash([]);
 }
 function paintWater(h){
  if(view===2)return;
  ctx.save();ctx.globalAlpha=view===1?.66:1;ctx.drawImage(sea,0,0,scale,h);ctx.restore();
 }
 function paintLines(){
  lineHits=[];ctx.save();ctx.translate(-ox,-oy);ctx.lineJoin='round';ctx.lineCap='round';
  if(view!==0&&$('band').checked&&visible(current)){
   path(current.zone.map(pixel));ctx.fillStyle='#ffc45f69';ctx.fill();stroke('#965919',1.45,[3,4]);
  }
  const courses=records.filter(r=>!('wet'in r)&&visible(r));
  const active=current.parent||current.id;
  courses.sort((a,b)=>Number(a.id===active)-Number(b.id===active));
  for(const old of [true,false]){
   if(old?view===2:view===0)continue;
   for(const r of courses){
    if(old&&!r.old)continue;
    const focus=r.id===active;
    const pts=(old?r.old:r.next).map(pixel);
    lineHits.push([r,pts]);path(pts);
    const dash=old?[]:[7,5];
    stroke('#fffbe3c4',focus?5:3,dash);
    stroke(old?'#134f66':focus?'#ad3513':'#a8471d',focus?3:1.65,dash);
   }
  }
  if(view===1&&$('ports').checked)for(const r of records.filter(t=>t.shift)){
   path([pixel(r.old),pixel(r.next)]);stroke('#fff6d4',3);stroke('#673c28',1.2,[2,3]);
  }
  ctx.restore();
 }
 function paintPins(){
  hits=[];const markers=[];
  ctx.save();
  for(const r of records.filter(r=>'wet' in r&&visible(r))){
   const held=r.shift===0;
   for(const old of [true,false]){
    if(old?(!r.old||view===2):(view===0))continue;
    const [x,y]=pixel(old?r.old:r.next);
    if(x<0||x>width||y<0||y>height)continue;
    markers.push([x-8,y-8,x+8,y+8]);hits.push([r,x,y]);
    ctx.beginPath();
    let color;
    if(old){
     color='#114d6b';path([[x,y-7],[x+7,y],[x,y+7],[x-7,y]]);ctx.closePath();
    }else if(r.group==='ferry'){
     color='#763579';path([[x,y-7],[x+7,y+6],[x-7,y+6]]);ctx.closePath();
    }else{
     color=held?'#156045':'#b73513';ctx.arc(x,y,held&&view===1?3.6:5.7,0,2*Math.PI);
    }
    stroke('#fffae1',3.2);ctx.fillStyle=color;ctx.fill();
    if(held&&!old){ctx.beginPath();ctx.arc(x,y,1.55,0,7);ctx.fillStyle='#fff9db';ctx.fill()}
   }
  }
  if('wet' in current&&visible(current)&&(view!==0||current.old)){
   const [x,y]=pixel(view===0?current.old:current.next);
   ctx.beginPath();ctx.arc(x,y,11,0,Math.PI*2);stroke('#fff4d2',5);stroke('#6d2712',2);
   const label=current.group==='port'?current.title.split(' · ')[0]+(view===0?'原泊位':current.shift?'候选':'泊位'):current.title;
   ctx.font='bold 14px "Songti SC",serif';ctx.textAlign='center';ctx.textBaseline='middle';
   const len=ctx.measureText(label).width+16,ty=y<45?y+26:y-26;
   if(x>0&&x<width&&y>0&&y<height){
    const tx=clamp(x,len/2+4,width-len/2-4);
    ctx.fillStyle='#823614';ctx.beginPath();ctx.roundRect(tx-len/2,ty-12,len,24,4);ctx.fill();
    ctx.fillStyle='#fff5d6';ctx.fillText(label,tx,ty);
    markers.push([tx-len/2,ty-12,tx+len/2,ty+12]);
   }
  }
  ctx.restore();return markers;
 }
 async function init(){
  const data=await Promise.all(['catalog.json','history.geojson'].map(async name=>{
   const res=await fetch(name);if(!res.ok)throw Error(name);return res.json()
  }));
  [catalog]=data;({records,sources}=catalog);
  byId=new Map(records.map(r=>[r.id,r]));
  for(const feature of data[1].features){
   const r=byId.get(feature.properties.id);
   const role=feature.properties.role;
   r[{original:'old',proposal:'next',search:'zone'}[role]]=role==='search'?feature.geometry.coordinates[0]:feature.geometry.coordinates;
  }
  for(const [g,label] of Object.entries(labels)){
   const button=document.createElement('button'),list=records.filter(r=>r.group===g);
   button.dataset.group=g;button.innerHTML=label+'<b>'+list.length+'</b>';
   button.onclick=()=>{choose(list[0]);reset()};$('tabs').append(button);
  }
  query('views').forEach((button,i)=>button.onclick=()=>{
   view=i;legend();choose(current);
  });
  $('study').onchange=()=>choose(byId.get($('study').value),true);
  for(const [id,d] of [['prev',-1],['next',1]])$(id).onclick=()=>{
   const list=records.filter(t=>t.group===current.group);
   choose(list[(list.indexOf(current)+d+list.length)%list.length],true);
  };
  $('focus').onclick=()=>{focus(current);if(innerWidth<681||matchMedia('(orientation:portrait)').matches)scrollTo(0,0)};
  window.addEventListener('hashchange',()=>{
   const r=byId.get(location.hash.slice(1));
   if(r)choose(r,true);
  });
  legend()
 }
 function start(){
  const r=byId.get(location.hash.slice(1));choose(r||byId.get('p-langya'),!!r);
 }
 return {init,start,paintPins,paintLines,paintWater,pick,byPort:key=>show(records.find(r=>r.original===key)),useMask:()=>view!==2};
})();
