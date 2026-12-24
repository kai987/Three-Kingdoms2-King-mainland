'use strict';
const $=s=>document.querySelector(s);
const canvas=$('canvas'),ctx=canvas.getContext('2d'),image=new Image();
const bbox={all:[60,-10,144,60],north:[70,38,125,57.5],west:[60,24,89,41]};
const captions={
 north:'<strong>北延至 60°N</strong>　湖畔、河谷與草原留給季節轉場。先拆分漠南鮮卑三部。丁令採低可信度活動區，堅昆兩說互斥。漠北無確證歸屬的牧地保持開放。',
 west:'<strong>西延至 60°E</strong>　從印度河越過開伯爾山口，經喀布爾河谷翻越興都庫什山，到巴克特里亞與阿姆河。木鹿、赫拉特、撒馬爾罕只供比較。',
 all:'<strong>原圖向西增兩列、向北增兩行</strong>　60°E 至 144°E，10°S 至 60°N。14 × 14 塊，近景 34,944 × 33,600 像素。舊座標在新畫布上平移 312、300 單位。實機未擴圖。'
};
const period={
 north:['建安中步度根、軻比能與東部諸首領已見記載。三部是開局模型，並無證據把整個北部草原分完。','素利去世，由弟成律歸代攝。步度根所部已向并州收縮，原活動區不能一直沿用。','步度根此前已遇害。軻比能在 235 年被刺，其弟繼立，需按劇本月份判斷。','可依後出記載在盛樂一帶表現拓跋力微。更北不提前放入柔然或後世蒙古政權。'],
 west:['把白沙瓦、秣菟羅當作雙中心方案。巴克特里亞列為北方重心。恆河下游保留劇本推定。','薩珊東進處於年代有爭議的轉折期。北部重鎮宜設爭奪條件，不作整片換色。','錢幣分期提示三世紀前期起北方控制權改變。可設貴霜沙阿過渡事件，觸發年為設計參數。','巴克特里亞優先按薩珊影響或貴霜沙阿處理。南麓和印度方面另判，不能照搬鼎盛期範圍。']
};
const readings={north:'https://zh.wikisource.org/zh-hant/三國志/卷30',west:'https://www.iranicaonline.org/articles/kushanshahs-01/'};
let sites=[],zones=[],mode='north',chosen,zoom=1,centre,ratio,w,h,scale,visible=[];
const origin=([lon,lat])=>[(lon-60)*26,(60-lat)*30];
const screen=([x,y])=>[w/2+(x-centre[0])*scale,h/2+(y-centre[1])*scale];
function fit(){
 const [a,b,c,d]=bbox[mode];centre=origin([(a+c)/2,(b+d)/2]);zoom=1;draw();
}
function resize(){
 w=canvas.clientWidth;h=canvas.clientHeight;ratio=Math.min(2,window.devicePixelRatio||1);
 canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);draw();
}
function region(key){
 mode=key;
 document.querySelectorAll('[data-map]').forEach(n=>n.setAttribute('aria-pressed',String(n.dataset.map===key)));
 $('#caption').innerHTML=captions[mode];
 const rows=sites.filter(v=>mode==='all'||v.area===mode);
 $('#count').textContent=rows.length+' 處勘察點';
 $('#place').replaceChildren(...rows.map(v=>new Option(v.name,v.id)));
 choose(rows.find(v=>v.id===({north:'selenga',west:'569531631',all:'budu'}[mode])),false);fit();
}
function chron(){
 const k=$('#era').selectedIndex;
 const url=k===3&&chosen.area==='north'?'https://zh.wikisource.org/wiki/魏書/卷1':readings[chosen.area];
 $('#chron').innerHTML=period[chosen.area][k]+' <a href="'+url+'" target="_blank" rel="noopener">史料 ↗</a>';
}
function choose(p,focus){
 chosen=p;$('#place').value=p.id;
 $('#info').innerHTML='<h2>'+p.name+'</h2><div class="meta">'+p.role+' · '+p.loc+' · '+(p.old?'原圖內':'擴展區')+'</div>'+
 '<div class="coords"><div><small>東經</small>'+p.ll[0].toFixed(4)+'°</div><div><small>北緯</small>'+p.ll[1].toFixed(4)+'°</div><div><small>新圖 X / Y</small>'+p.x.toFixed(1)+' / '+p.y.toFixed(1)+'</div><div><small>地形高程概估</small>'+p.height+' m</div></div>'+
 (p.km2?'<strong>建議牧區約 '+(p.km2/10000).toFixed(1)+' 萬 km²</strong>':'')+'<p>'+p.note+'</p>';
 $('#refs').replaceChildren(...Object.entries(p.refs).map(([name,href])=>Object.assign(document.createElement('a'),{textContent:name+' ↗',target:'_blank',rel:'noopener',href})));
 chron();
 if(focus){centre=[p.x,p.y];zoom=Math.max(zoom,mode==='all'?5:2.1)}
 if(centre)draw();
}
function draw(){
 if(!centre||!w)return;
 const [a,b,c,d]=bbox[mode];
 scale=.96*zoom*Math.min(w/(26*(c-a)),h/(30*(d-b)));
 ctx.setTransform(ratio,0,0,ratio,0,0);
 ctx.fillStyle='#15363c';ctx.fillRect(0,0,w,h);
 const [ox,oy]=screen([0,0]);
 ctx.drawImage(image,ox,oy,2184*scale,2100*scale);
 ctx.fillStyle='rgba(5,31,32,.17)';ctx.fillRect(0,0,w,h);
 ctx.save();ctx.beginPath();ctx.rect(ox,oy,2184*scale,2100*scale);ctx.clip();
 ctx.font='12px system-ui';ctx.fillStyle='#fffce1';
 const interval=scale>2?2:scale>.55?5:10;
 ctx.lineWidth=.65;ctx.strokeStyle='#fffcdf38';
 for(let lon=60;lon<=144;lon+=interval){
  const x=screen(origin([lon,60]))[0];
  ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke();
  ctx.fillText(lon+'°E',x+4,Math.max(15,oy+15));
 }
 for(let lat=60;lat>=-10;lat-=interval){
  const y=screen(origin([60,lat]))[1];
  ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.stroke();
  ctx.fillText(Math.abs(lat)+'°'+(lat<0?'S':'N'),Math.max(6,ox+5),y-5);
 }
 if($('#pasture').checked)for(const z of zones){
  const active=chosen.id===z.properties.id;
  const rings=z.geometry.type==='Polygon'?[z.geometry.coordinates]:z.geometry.coordinates;
  ctx.beginPath();
  for(const poly of rings)for(const ring of poly){
   for(const [i,pt]of ring.entries()){
    const [x,y]=screen(origin(pt));
    if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
   }
   ctx.closePath();
  }
  const shared=['tuul','orkhon','kerulen','khovd'].includes(z.properties.id);
  ctx.fillStyle=active?'#f5ce6480':shared?'#1b524554':'#257d8b85';ctx.fill('evenodd');
  ctx.strokeStyle=active?'#ffe897':shared?'#d1e3aa':'#a8eee3';ctx.lineWidth=active?2:1;
  if(shared)ctx.setLineDash([3,4]);ctx.stroke();ctx.setLineDash([]);
 }
 ctx.strokeStyle='#ffe4a6';ctx.setLineDash([7,5]);ctx.lineWidth=2;
 ctx.strokeRect(...screen([312,300]),1872*scale,1800*scale);ctx.restore();
 ctx.font='bold 14px system-ui';ctx.textBaseline='middle';
 const list=sites.filter(p=>mode==='all'||p.area===mode);
 const priority=p=>p===chosen?0:p.role.includes('建議')||p.role.includes('現有')?1:p.km2?2:3;
 list.sort((a,b)=>priority(a)-priority(b));
 const used=[];visible=[];
 for(const p of list){
  const [x,y]=screen([p.x,p.y]);
  if(x<0||x>w||y<0||y>h)continue;
  visible.push({p,x,y});used.push([x-8,y-8,16,16]);
 }
 for(const {p,x,y} of visible){
  if(mode==='all'&&zoom<1.5&&p!==chosen&&!['selenga','569531631','961873','jiankun','campa'].includes(p.id))continue;
  const label=p.name.startsWith('堅昆')?p.name.replace(' · ','・'):p.name.split(' · ')[0],width=ctx.measureText(label).width+14;
  for(const [l,t] of [[x+9,y-12],[x-9-width,y-12],[x-width/2,y-35],[x-width/2,y+11],[x+8,y-31],[x+8,y+10]]){
   if(l<1||l+width>w-1||t<1||t+24>h-1)continue;
   if(used.some(([a,b,c,d])=>l<a+c+1&&l+width+1>a&&t<b+d+1&&t+25>b))continue;
   used.push([l,t,width,24]);
   ctx.fillStyle=p===chosen?'#f7d899':'#0b292be8';ctx.fillRect(l,t,width,24);
   ctx.fillStyle=p===chosen?'#1b332e':'#fff3ce';ctx.fillText(label,l+7,t+12);
   visible.find(v=>v.p===p).rect=[l,t,width,24];break;
  }
 }
 for(const {p,x,y} of [...visible].reverse()){
  const city=p.role.startsWith('建議城')||p.role==='建議主城';
  const orig=p.role.startsWith('原圖')||p.role==='現有營地';
  const camp=p.area==='north'&&!orig;
  ctx.beginPath();
  if(orig)ctx.arc(x,y,5,0,2*Math.PI);
  else if(city)ctx.rect(x-5,y-5,10,10);
  else if(camp){ctx.moveTo(x,y-7);ctx.lineTo(x+6,y+5);ctx.lineTo(x-6,y+5)}
  else{ctx.moveTo(x,y-6);ctx.lineTo(x+5,y);ctx.lineTo(x,y+6);ctx.lineTo(x-5,y)}
  ctx.closePath();ctx.fillStyle=orig?'#fff':city?'#fff0ae':camp?'#9de7cd':'#a9d7f6';ctx.fill();
  ctx.strokeStyle='#153234';ctx.lineWidth=2;ctx.stroke();
  if(p===chosen){ctx.beginPath();ctx.arc(x,y,10,0,2*Math.PI);ctx.strokeStyle='#ffd276';ctx.stroke()}
 }
}
function magnify(amount,x=w/2,y=h/2){
 const old=zoom;zoom=Math.min(28,Math.max(.82,zoom*amount));
 centre[0]+=(x-w/2)*(1-old/zoom)/scale;centre[1]+=(y-h/2)*(1-old/zoom)/scale;draw();
}
let drag;
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.offsetX,e.offsetY,...centre]};
canvas.onpointermove=e=>{
 if(!drag)return;
 centre=[drag[2]-(e.offsetX-drag[0])/scale,drag[3]-(e.offsetY-drag[1])/scale];draw();
};
canvas.onpointerup=e=>{
 if(drag&&Math.hypot(e.offsetX-drag[0],e.offsetY-drag[1])<6){
  const target=visible.find(({x,y,rect:r})=>Math.hypot(x-e.offsetX,y-e.offsetY)<10||
   (r&&e.offsetX>=r[0]&&e.offsetX<r[0]+r[2]&&e.offsetY>=r[1]&&e.offsetY<r[1]+r[3]));
  if(target)choose(target.p,false);
 }
 drag=null;
};
canvas.onpointercancel=()=>drag=null;
canvas.onwheel=e=>{e.preventDefault();magnify(Math.exp(-e.deltaY*.0015),e.offsetX,e.offsetY)};
async function init(){
 image.src='relief.webp';
 const [points,ranges,results]=await Promise.all(['places.geojson','ranges.geojson','results.json'].map(async path=>(await fetch(path)).json()));
 await image.decode();
 sites=points.features.map(p=>({...p.properties,ll:p.geometry.coordinates}));zones=ranges.features;
 $('tbody').innerHTML=results.map(([date,title,captain,fantasy,fixed])=>'<tr><td>'+date+'</td><td>'+(fantasy?'假想 · ':'')+title+'</td><td>'+captain+'</td><td>'+(fixed?'已修正':'通過')+'</td></tr>').join('');
 $('#chapters').onclick=()=>$('#list').showModal();
 $('#pasture').onchange=draw;
 $('#place').onchange=e=>choose(sites.find(p=>p.id===e.target.value),true);
 $('#era').onchange=chron;
 $('#plus').onclick=()=>magnify(1.5);$('#minus').onclick=()=>magnify(1/1.5);$('#fit').onclick=fit;
 $('#game').href=location.protocol+'//'+location.hostname+':8976/Three-Kingdoms2-King-mainland/#red-fleet';
 document.querySelectorAll('[data-map]').forEach(n=>n.onclick=()=>region(n.dataset.map));
 new ResizeObserver(resize).observe(canvas);resize();
 function openLink(){
  const target=location.hash.slice(1);
  if(target==='check'){
   if(!chosen)region('north');
   if(!$('#list').open)$('#list').showModal();
  }else{
   if($('#list').open)$('#list').close();
   region(Object.hasOwn(bbox,target)?target:'north');
  }
 }
 window.addEventListener('hashchange',openLink);
 openLink();
}
init().catch(e=>{$('#caption').textContent='圖層載入失敗，請重新整理。';console.error(e)});
