/* Map 2.17. One campaign survey, two view projections. Do not write display
 * coordinates back to orders, districts, route costs or game snapshots. */
'use strict';
(function(root){
 const atlas=root.GameMapGeography,base=root.GameMapRegistration,bridges=root.GameMapGeoBridges;
 const {origin,lon,lat,radius,units}=atlas.projection;
 const rad=Math.PI/180,s=Math.sin(lat*rad),c=Math.cos(lat*rad),r=radius*units;
 const width=1872,height=1800;
 const project=(east,north)=>[(east-72)*26,(50-north)*30];
 const inverse=([x,y])=>[72+x/26,50-y/30];
 function fromBase([u,v]){
  const x=(u-origin[0])/r,y=(origin[1]-v)/r,t=x*x+y*y;
  const a=1-t/2,b=Math.sqrt(1-t/4);
  return project(lon+Math.atan2(x*b,a*c-y*b*s)/rad,Math.asin(a*s+y*b*c)/rad)
   .map(n=>Math.round(1000*n)/1000);
 }
 // Absolute M/L/Q on surveyed paths. H and V on district coasts must become
 // oblique segments. Keep the old pen position until both axes are known.
 function convert(path){
  let x,y;
  return path.replace(/([HV])(-?[\d.]+)|(-?[\d.]+) (-?[\d.]+)/g,(_,axis,n,u,v)=>{
   if(axis==='H')x=+n;
   else if(axis==='V')y=+n;
   else{x=+u;y=+v;}
   return (axis?'L':'')+fromBase([x,y]).join(' ');
  });
 }
 const transform=(rows,fn)=>Object.fromEntries(Object.entries(rows).map(([key,value])=>[key,fn(value)]));
 function registration(){
  const cities=transform(atlas.cities,fromBase),cache=new Map();
  function route(d){
   if(!d)return d;
   if(!cache.has(d)){
    if(cache.size>=4096)cache.clear();
    cache.set(d,convert(d));
   }
   return cache.get(d);
  }
  return Object.freeze({...base,...base.layout(cities),project,units:30/(radius*rad),
   position:city=>cities[city.id]??fromBase(base.position(city)),
   point:pair=>fromBase(base.point(pair)),
   wharf(node){
    const {position,berth}=base.wharf(node);
    return {...node,position:fromBase(position),berth:fromBase(berth)};
   },
   path:(d,to)=>route(base.path(d,to)),bed:d=>route(base.bed(d)),
   seaPath:(d,seen)=>route(base.seaPath(d,seen)),
   labelCost:([l,t,r,b])=>{
    const [x,y]=base.project(...inverse([(l+r)/2,(t+b)/2]));
    return base.labelCost([x-(r-l)/2,y-(b-t)/2,x+(r-l)/2,y+(b-t)/2]);
   }
  });
 }
 function crossings(){
  return {...bridges,bridges:transform(bridges.bridges,b=>({...b,center:fromBase(b.center),d:convert(b.d)})),
   by_path:Object.fromEntries(Object.entries(bridges.by_path).map(([d,ids])=>[convert(d),ids]))};
 }
 const version=root.document?.currentScript?.getAttribute('data-extent');
 const suffix=/^[a-f0-9]{64}$/.test(version||'')?'?v='+version:'';
 function asset(file=''){
  const path='/assets/map-wide'+(file?'-'+file:'.webp');
  return (root.GamePaths?.asset(path)??path)+suffix;
 }
 let wide,wideBridges,active=false;
 function select(enable){
  if(enable){
   wide??=registration();
   wideBridges??=crossings();
  }
  root.GameMapRegistration=enable?wide:base;
  root.GameMapGeoBridges=enable?wideBridges:bridges;
  active=enable;
 }
 const points=[
  ['yueban','悅般國（約）','悦般国（推定）',76.8,45.5],
  ['shule','疏勒國','疏勒国',75.99,39.47],
  ['java','爪哇島','ジャワ島',110.4,-7.45]
 ];
 function marks(t){
  if(!active)return '';
  return '<g class="extent-marks" pointer-events="none">'+points.map(([id,zh,ja,east,north])=>{
   const [x,y]=project(east,north),island=id==='java',name=t(zh,ja);
   return `<g data-landmark="${id}" transform="translate(${x} ${y})">
    <title>${name} · ${east}°E ${Math.abs(north)}°${north<0?'S':'N'}</title>
    <path d="M0 -9L7 0 0 9 -7 0Z" fill="#ffdc84" stroke="#302110" stroke-width="3"/>
    <text x="${island?0:17}" y="${island?-35:9}" text-anchor="${island?'middle':'start'}">${name}</text></g>`;
  }).join('')+'</g>';
 }
 function controls(t){
  const heading=t('廣域圖 · 等距圓柱投影','広域図 · 正距円筒図法');
  const home=t('蘭伯特方位等積投影','ランベルト正積方位図法');
  const name=active?t('蘭伯特等積','ランベルト'):t('等距圓柱','正距円筒');
  const options=points.map(([id,zh,ja])=>`<option value="${id}">${t(zh,ja)}</option>`).join('');
  return `<div class="projection-tools">
   <button type="button" id="map-projection" aria-controls="world-map" title="${active?home:heading}">
    <svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.35" aria-hidden="true"><circle cx="10" cy="10" r="8"/><ellipse cx="10" cy="10" rx="4" ry="8"/><path d="M2 10H18M4 5H16M4 15H16"/></svg>${name}</button>
   <button type="button" id="map-canals" aria-haspopup="dialog">${t('漕渠','運河')}</button>
   <button type="button" id="map-history" aria-haspopup="dialog">${t('史圖','史図')}</button>
   ${active?`<select id="map-landmark" aria-label="${heading}" title="${heading}">
    <option value="">${t('定位','移動')}</option><option value="all">${t('全圖','全図')}</option>${options}</select>`:''}</div>`;
 }
 // Relabel in place so a locale change preserves the camera and orders.
 function language(stage,locale){
  const t=(zh,ja)=>locale==='ja'?ja:zh;
  const button=stage.querySelector('#map-projection'),menu=stage.querySelector('#map-landmark');
  if(!button)return;
  const template=root.document.createElement('template');
  template.innerHTML=controls(t);
  const next=template.content.querySelector('button');
  button.innerHTML=next.innerHTML;
  button.title=next.title;
  stage.querySelector('#map-canals').textContent=t('漕渠','運河');
  stage.querySelector('#map-history').textContent=t('史圖','史図');
  if(!menu)return;
  const options=template.content.querySelector('select');
  menu.innerHTML=options.innerHTML;
  menu.title=options.title;
  menu.setAttribute('aria-label',options.title);
  stage.querySelector('.extent-marks').outerHTML=marks(t);
 }
 function bind(stage,t,redraw,focus,reset,locked,date){
  const button=stage.querySelector('#map-projection'),menu=stage.querySelector('#map-landmark');
  if(!button)return;
  const history=stage.querySelector('#map-history');
  stage.querySelector('#map-canals').onclick=()=>{if(!locked())root.GameCanals.open(t,date);};
  history.onclick=()=>{
   if(locked())return;
   const district=stage.querySelector('#world-map[data-districts]')&&stage.querySelector('#city-jump')?.value;
   root.GameMapHistory.open(t,district);
  };
  button.onclick=async()=>{
   if(locked())return;
   if(!active){
    button.disabled=true;
    button.setAttribute('aria-busy','true');
    const img=new Image();
    img.src=asset();
    try{await img.decode();}
    catch{
     button.disabled=false;
     button.removeAttribute('aria-busy');
     button.textContent=t('重試廣域圖','広域図を再読込');
     return;
    }
    if(!button.isConnected)return;
    button.disabled=false;
    button.removeAttribute('aria-busy');
    if(locked())return;
   }
   select(!active);
   redraw();
   stage.querySelector('#map-projection')?.focus({preventScroll:true});
  };
  if(menu)menu.onchange=()=>{
   const point=points.find(p=>p[0]===menu.value);
   if(point)focus(...project(point[3],point[4]));
   else if(menu.value==='all')reset();
   menu.value='';
  };
 }
 // Select before any map consumer captures positions or initializes a camera.
 if(root.document&&base&&bridges)select(true);
 // The two bays meet after rounding the narrow Jinzhou isthmus to the
 // survey grid. Restore the neck only, without touching the shipping lanes.
 const isthmus=Object.freeze([[472,76],[473,76],[473,77],[474,77],[473,78]].map(([i,j])=>j*676+i));
 root.GameMapExtent=Object.freeze({isthmus,equalArea:base?.project,get active(){return active;},width,height,fromBase,convert,asset,
  world:baseWorld=>active?{...baseWorld,x:0,y:0,width,height,projection:'eqc'}:baseWorld,
  select,controls,marks,bind,project,inverse,language});
})(globalThis);
