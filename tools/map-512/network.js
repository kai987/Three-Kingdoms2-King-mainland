// Draw the selected opening only. Switching epochs invalidates the batch.
// Path2D stays in atlas units so panning, zooming and layer changes never
// have to scan every journey or allocate all those points a second time.
let selectedRoutes;
function network(date){
 const ink=new Path2D(),wet=new Path2D(),towns=new Path2D(),quays=new Path2D(),ports=new Path2D();
 const chart=networkData.dates[date];
 const cache=new Set(),crossings=new Set(),anchors=new Set();
 const dot=(p,r,path)=>{path.moveTo(p[0]+312+r,p[1]+300);path.arc(p[0]+312,p[1]+300,r,0,Math.PI*2)};
 function plot(path,pts){
  let start=true;
  for(let i=1;i<pts.length;i++){
   const a=pts[i-1],b=pts[i],id=[String(a),String(b)].sort().join('/');
   const store=path===ink?cache:crossings;
   if(store.has(id)||String(a)===String(b)){start=true;continue}
   store.add(id);
   if(start)path.moveTo(a[0]+312,a[1]+300);
   path.lineTo(b[0]+312,b[1]+300);start=false;
  }
 }
 function section([water,p]){
  plot(water?wet:ink,p);
  if(water&&Math.hypot(p[0][0]-p.at(-1)[0],p[0][1]-p.at(-1)[1])>=1.1)
   for(const pt of [p[0],p.at(-1)])dot(pt,.54,quays);
 }
 for(const id of chart.roads){
  const [a,b,parts,pier]=networkData.roads[id];
  parts.forEach(section);
  if(pier.length){plot(ink,pier);anchors.add(b)}
 }
 for(const [,span,links] of networkData.ferries){
  for(const p of links)plot(ink,p);
  section([1,span]);
 }
 for(const p of anchors)dot(networkData.ports[p][0],.98,ports);
 for(const [p,q] of chart.centres){
  dot(q,1.32,towns);plot(ink,[p,q]);
 }
 selectedRoutes={ink,wet,quays,ports,towns,date};
 $('#route-count').textContent=chart.centres.length+' 處城址 · '+chart.roads.length+' 條道路 · '+anchors.size+' 處港址';
 draw();
}
function drawRoads(){
 if(!selectedRoutes||!$('#roads').checked)return;
 const {ink,wet,quays,ports,towns}=selectedRoutes;
 const [ox,oy]=screen([0,0]);
 ctx.save();ctx.translate(ox,oy);ctx.scale(scale,scale);ctx.lineCap='round';ctx.lineJoin='round';
 ctx.lineWidth=Math.max(1.9/scale,.63);ctx.strokeStyle='#391a0da8';ctx.stroke(ink);
 ctx.lineWidth=Math.max(1/scale,.39);ctx.strokeStyle='#ffdf97';ctx.stroke(ink);
 ctx.setLineDash([.5,.58]);ctx.strokeStyle='#fff4da';ctx.lineWidth=Math.max(.9/scale,.2);ctx.stroke(wet);
 ctx.setLineDash([]);
 if(scale>1.4){
  ctx.lineWidth=Math.max(.75/scale,.13);ctx.strokeStyle='#102a28';
  for(const [path,col] of [[towns,'#ffdb8c'],[ports,'#68e5f2'],[quays,'#fff7e5']]){
   ctx.fillStyle=col;ctx.fill(path);ctx.stroke(path);
  }
 }
 ctx.restore();
}
let networkData;
function focusRoad(name){
 const p=name==='huai'?[1101.8,529.8]:[993,458];
 region('all');
 chosen={id:name};
 const title=name==='huai'?'汝南南側 · 淮河上游':'馮翊南側 · 弘農共用岸道';
 const note=name==='huai'?'查看源頭淺灘、草岸和山林之間的過渡，以及汝南城南的港路和津口。':'查看南岸共用路段、沿岸分岔與兩岸津口的位置。';
 const label=new Option(title,name,true,true);
 label.disabled=true;
 $('#place').prepend(label);$('#place').value=name;
 $('#refs').replaceChildren();
 $('#era').closest('.note').hidden=true;
 $('#info').innerHTML='<h2>'+title+'</h2><div class="meta">實機中心 X / Y　'+p.join(' / ')+'</div><p>'+note+'</p>'+
  '<p class="meta">金線為旱路及引橋，白色短虛線為渡段。金點為城址，青點為港址，白點為津口。<br>路網包含待開渠的規劃港路。切換劇本可查看不同時期的線位。</p>';
 centre=[312+p[0],300+p[1]];zoom=24;draw();
 $('#game').href=location.protocol+'//'+location.hostname+':8976/Three-Kingdoms2-King-mainland/?map5='+name+'#red-fleet';
 $('#caption').textContent=title+'　金線為旱路，短虛線為渡段。青點為港址，白點為津口，金點為城址。';
}
function setupNetwork(data){
 networkData=data;
 const selector=$('#opening');
 for(const key of Object.keys(data.dates))selector.add(new Option(+key.slice(0,3)+' 年 '+Number(key.slice(3))+' 月',key));
 selector.value='20810';
 selector.onchange=()=>network(selector.value);
 for(const item of document.querySelectorAll('[data-corridor]'))item.onclick=()=>focusRoad(item.dataset.corridor);
 network(selector.value);
}
