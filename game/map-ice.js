/* Map 5.55. Water geometry is fixed by the survey. The saved daily
 * navigation state controls the ice field independently of the legend. */
'use strict';
(function(root){
 const surfaces=root.GameIceSurfaces;
 const coastal=new Map();
 // Frozen water is sampled in the source atlas, just like the shipping tracks.
 const projected=new Map();
 function surfacePath(shape,svg){
  if(!shape||svg.dataset?.projection!=='laea')return shape;
  if(!projected.has(shape)){
   const extent=root.GameMapExtent;
   projected.set(shape,shape.replace(/([\d.]+) ([\d.]+)/g,(_,x,y)=>
    extent.equalArea(...extent.inverse([+x,+y])).map(n=>+n.toFixed(3)).join(' ')));
  }
  return projected.get(shape);
 }
 for(const v of root.GameGISData.voyages){
  if(v.group!=='sea')continue;
  for(const [city,parts] of [[v.from,v.parts],[v.to,v.parts.slice().reverse()]]){
   if(!coastal.has(city))coastal.set(city,new Set());
   for(const [id] of parts){
    const key=surfaces[id]?.[0];
    if(!key)break;
    if(key.startsWith('coast:')){coastal.get(city).add(key);break;}
   }
  }
 }
 // Fractures and fragments in world coordinates. Adjacent tiles share the
 // same pattern origin. No per-frame random numbers or moving ship anchors.
 const texture=(()=>{
  const defs=[];
  for(let grade=1;grade<=3;grade++){
   const p=[];
   let seed=7129;
   function rand(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;}
   const palette=['#b3d9dc','#d5ebed','#9cc8d3','#cbdee3','#f0f5ef'];
   if(grade===3)p.push('<rect width="36" height="30" fill="#95bdc9" opacity="0.92"/>');
   for(let i=0;i<(grade===3?205:325);i++){
    const x=rand()*36,y=rand()*30,r=.15+rand()**2*(grade===1?1.22:2.18);
    const band=1.1+Math.cos(2*Math.PI*(x/36+y/30*2));
    const thickness=grade===1?.22:grade===2?.52:.48;
    const tint=palette[Math.floor(rand()*palette.length)];
    const points=[];
    for(let j=0;j<6;j++){
     const a=j*Math.PI/3+rand()*.41,h=(.52+rand()*.5)*r;
     points.push([(Math.cos(a)*h).toFixed(2),(Math.sin(a)*h*.62).toFixed(2)].join(','));
    }
    if(grade===1&&i%3===2)continue;
    const shape='<path d="M'+points.join('L')+'Z" fill="'+tint+'" fill-opacity="'+
      Math.min(.94,thickness+band*.20).toFixed(2)+'" stroke="#f1faff" stroke-width=".08"/>';
    for(const dx of [0,...(x<r?[36]:x+r>36?[-36]:[])])
     for(const dy of [0,...(y<r?[30]:y+r>30?[-30]:[])])
      p.push('<g transform="translate('+(x+dx).toFixed(2)+' '+(y+dy).toFixed(2)+')">'+shape+'</g>');
   }
   if(grade===3)p.push('<path d="M3 6l2 -.4 1.3 1.2 2.3 -.9 2 1.1M6.3 6.8l.6 1.1-.9 1.3M18 21l4-2 2 1 1-3 3-1M24 20l2 2 2-1" fill="none" stroke="#54889d" stroke-width=".16"/>');
   defs.push('<pattern id="water-ice-'+grade+'" width="36" height="30" patternUnits="userSpaceOnUse" patternTransform="rotate(-13)">'+p.join('')+'</pattern>');
  }
  return defs;
 })();
 const painted=new WeakMap();
 function draw(svg,weather){
  const group=svg.querySelector('#map-ice-field');
  if(!group)return;
  const grades=Object.entries(weather.ice).filter(([,r])=>r.state);
  const signature=grades.map(([k,r])=>k+'='+r.state).join('|');
  const prior=painted.get(group);
  if(prior?.signature===signature)return;
  const closed=grades.filter(([,r])=>r.state===3).map(([k])=>k).join('|');
  painted.set(group,{signature,closed});
  if(!signature&&!prior)return;
  const active=new Set(),fields=[],drawn=new Set();
  for(const lane of svg.querySelectorAll('[data-water-section],[data-river-reach]')){
   const [key,current,legacy]=surfaces[lane.dataset.waterSection]||[lane.dataset.riverReach,null];
   const replay=key==='coast:liao'?lane.dataset.priorOutlets:lane.dataset.priorSouth;
   const shape=replay&&legacy?legacy:current;
   const grade=weather.ice[key]?.state;
   if(!grade){delete lane.dataset.iceState;continue;}
   lane.dataset.iceState=String(grade);
   if(shape&&drawn.has(lane.dataset.waterSection))continue;
   if(shape)drawn.add(lane.dataset.waterSection);
   active.add(grade);
   const style=shape?'fill-rule="evenodd" fill="url(#water-ice-'+grade+')"':
    'fill="none" stroke="url(#water-ice-'+grade+')" stroke-width="1.8" stroke-linecap="round"';
   fields.push('<path data-ice-reach="'+key+'" data-grade="'+grade+'" '+style+' d="'+
      (surfacePath(shape,svg)||lane.getAttribute('d'))+'"/>');
  }
  group.innerHTML=fields.length?'<defs>'+[...active].map(i=>texture[i-1]).join('')+'</defs>'+fields.join(''):'';
  const ships=svg.querySelector('#merchant-shipping');
  if(ships?.firstChild&&closed!==(prior?.closed||''))root.GameMapLandscape.paintShipping(svg,ships);
 }
 root.GameMapIce=Object.freeze({draw,coastal});
})(globalThis);
