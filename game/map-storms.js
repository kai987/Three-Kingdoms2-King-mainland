/* Distances are geographic, not screen pixels. The weather engine owns the
 * lifecycle. Panning, changing layers and loading a save never move a storm. */
'use strict';
(function(root){
 const SVG='http://www.w3.org/2000/svg';
 let last=new Map();
 function geometry(storm,eqc){
  const [lon,lat]=storm.center;
  const [x,y]=eqc?root.GameMapExtent.project(lon,lat):root.GameMapExtent.equalArea(lon,lat);
  const radius=storm.diameter_km/2;
  const unit=radius/111.195;
  if(eqc)return {x,y,rx:unit*26/Math.cos(lat*Math.PI/180),ry:unit*30};
  const [u,v]=root.GameMapExtent.equalArea(lon,lat+unit);
  const r=Math.hypot(u-x,v-y);
  return {x,y,rx:r,ry:r};
 }
 function node(parent,name,attrs){
  const el=parent.ownerDocument.createElementNS(SVG,name);
  for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
  parent.append(el);
  return el;
 }
 function draw(svg,storms=[]){
  const layer=svg?.querySelector('#map-storms');
  if(!layer)return;
  const eqc=svg.dataset.projection==='eqc',next=new Map();
  const motion=!root.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  const signature=JSON.stringify([eqc,storms,motion]);
  if(signature===layer.dataset.weather)return;
  layer.dataset.weather=signature;
  layer.replaceChildren();
  for(const storm of storms){
   if(!storm.affected)continue;
   const {x,y,rx,ry}=geometry(storm,eqc);
   const old=last.get(storm.id),stage=storm.stage;
   next.set(storm.id,{eqc,x,y,rx,ry,stage,opacity:storm.opacity});
   const group=node(layer,'g',{'data-storm':storm.id,'data-phase':stage,'data-km':storm.diameter_km,
    transform:`translate(${x} ${y})`,opacity:storm.opacity});
   const cloud=node(group,'g',{transform:`scale(${rx} ${ry})`});
   if(motion&&old?.eqc===eqc&&old.stage+1===stage){
    const timing={begin:(svg.getCurrentTime?.()||0)+'s',dur:'1.6s',fill:'freeze'};
    node(group,'animateTransform',{...timing,attributeName:'transform',type:'translate',from:`${old.x} ${old.y}`,to:`${x} ${y}`});
    node(cloud,'animateTransform',{...timing,attributeName:'transform',type:'scale',from:`${old.rx} ${old.ry}`,to:`${rx} ${ry}`});
    node(group,'animate',{...timing,attributeName:'opacity',from:old.opacity,to:storm.opacity});
   }
   for(const [part,duration] of [['bands',51],['cirrus',82]]){
    const path='/assets/storm-'+part+'.webp';
    const image=node(cloud,'image',{href:root.GamePaths?.asset(path)||path,x:-1,y:-1,width:2,height:2,
     opacity:part==='bands'?[.54,.9,1,.74,.38][stage]:1});
    if(motion)node(image,'animateTransform',{attributeName:'transform',type:'rotate',from:0,to:-360,
     dur:duration+'s',repeatCount:'indefinite'});
   }
  }
  last=next;
 }
 root.GameMapStorms={geometry,draw};
})(globalThis);
