/* Registered shipping and last-mile approaches. The campaign still owns
 * permissions, discoveries, time, cargo, transfers and canal openings. */
'use strict';
(function(root){
 const baseline=root.GameHarbourData;
 if(!baseline)return;
 const pair=p=>p.join(' ');
 // Every port symbol uses a 100-unit view width, including regional art.
 const portScale=.028;
 // Project once per dated chart. Reverse voyages reuse the exact vertices.
 // No rendered visibility or ownership is stored in this cache.
 function register(base,wide){
  const delta=wide&&base.epoch===20810&&root.GameD22?.enabled?root.GameD22:null;
  const data=delta?delta.register(baseline):baseline;
  const lines=new Map(),roads=new Map();
  const project=wide?p=>p:([x,y])=>root.GameMapExtent.equalArea(72+x/26,50-y/30).map(v=>+v.toFixed(3));
  function road(key){
   const alias=data.roads[key];
   if(typeof alias==='string')key=alias;
   if(roads.has(key))return roads.get(key);
   const rows=data.roads[key];
   if(!rows)return;
   const id=key.split('@')[0],pos=base.position({id});
   const eq=wide?pos:root.GameMapExtent.fromBase(pos);
   const points=rows[eq.join()]??rows[Object.keys(rows).find(k=>{
    const [a,b]=k.split(',').map(Number);
    return Math.hypot(a-eq[0],b-eq[1])<.02;
   })];
   if(!points)return;
   const ps=points.map(project);
   const item={key,id,position:ps.at(-1),start:ps[0],points:ps,d:'M'+ps.map(pair).join('L')};
   roads.set(key,item);
   return item;
  }
  function line(a,b,arriving,to){
   const k=a+':'+b,r=b+':'+a;
   // At Qinghe the legacy city and pier were the same coordinate.
   // Direction must come from the adjoining leg or the preview target.
   if(a===b&&data.approaches[k]){
    const entry=road(data.approaches[k]);
    if(!entry)return;
    if(!lines.has(k))lines.set(k,'M'+entry.points.map(pair).reverse().join('L'));
    return (to?entry.id===to:arriving)?lines.get(k):entry.d;
   }
   if(lines.has(k))return lines.get(k);
   const raw=data.lanes[k]??data.lanes[r];
   const port=data.approaches[k]??data.approaches[r];
   if(!raw&&!port)return;
   const ps=raw?raw.map(project):road(port)?.points;
   if(!ps)return;
   const forward=!!(data.lanes[k]||data.approaches[k]);
   const values=ps.map(pair);
   lines.set(forward?k:r,'M'+values.join('L'));
   lines.set(forward?r:k,'M'+values.reverse().join('L'));
   return lines.get(k);
  }
  function lookup(piece,arriving=false,to){
   const match=/^M([-\d.]+) ([-\d.]+).*[L ]([-\d.]+) ([-\d.]+)$/.exec(piece);
   if(match)return line([+match[1],+match[2]].join(),[+match[3],+match[4]].join(),arriving,to);
  }
  // Leave ordinary road registration together: its fork rules use adjacent
  // strokes. A multimodal itinerary includes its own explicit M for each leg.
  function path(d,to){
   if(!d)return base.path(d,to);
   const parts=d.split(/(?=M)/),found=parts.map((s,i)=>lookup(s,i>0,to));
   if(!found.some(Boolean))return base.path(d,to);
   return parts.map((s,i)=>found[i]??base.path(s,to)).join('');
  }
  return Object.freeze({...base,path,harbourRoad:road,delta,
   seaPath(d,seen){
    const full=lookup(d);
    if(!full)return base.seaPath(d,seen);
    return seen?base.uniqueSegments(full,seen,'coast:'):full;
   },
   wharf(n){
    const entry=road(n.anchor+'@'+n.position);
    return entry?{...n,position:entry.position,berth:entry.position,harbour:entry.key}:base.wharf(n);
   }
  });
 }
 // One stamp per real landing, even when several itineraries use it.
 function scene(chart,paintRoad,camp,court){
  const entries=new Map();
  function approach(route,i){
   const ps=route.draw[i].points;
   const entry=chart.harbourRoad((i?route.to:route.from)+'@'+(i?ps[0]:ps.at(-1)));
   if(!entry)return null;
   if(entries.has(entry.key))return '';
   const mode=route.draw[i?i-1:1].mode;
   entries.set(entry.key,{...entry,mode});
   const d=paintRoad(entry.d);
   if(!d)return '';
   return '<g data-access-road="'+route.from+'-'+route.to+'-'+i+'" data-harbour-road="'+entry.key+'"><path class="road-underlay" d="'+d+'"/><path class="road-line" d="'+d+'"/></g>';
  }
  function icons(){
   return '<g id="harbours" pointer-events="none" aria-hidden="true">'+symbols()+[...entries.values()].map(({key,position,start,mode})=>{
    const [x,y]=position;
    const flip=start[0]<x?1:-1;
    const local=root.RegionalArt?.port(key,mode,camp,court);
    return `<use data-port-kind="${mode}" data-landing="${key}" href="#${local?'port-'+local:'quay-'+mode}" transform="translate(${x} ${y}) scale(${portScale*flip} ${portScale})"/>`;
   }).join('')+'</g>';
  }
  return {approach,icons,entries};
 }
 // Origin is the foot of the jetty, not the top of the roof. Resolve
 // the marine bundle after the deferred landscape module has loaded.
 let atlas;
 function symbols(){
  if(atlas)return atlas;
  const sprite=(kind,h)=>{
   const file='quay-'+kind+'.webp';
   const url=root.GameMapLandscape?.marine(file)??'/assets/map-'+file;
   return `<g id="quay-${kind}"><image x="-50" y="${-h*.69}" width="100" height="${h}" href="${url}"/></g>`;
  };
  return atlas='<defs>'+(root.RegionalArt?.portSymbols()||'')+sprite('river',100*261/288)+sprite('sea',100*232/416)+sprite('ferry',100*186/192)+'</defs>';
 }
 root.GameHarbours=Object.freeze({register,scene,portScale,get symbols(){return symbols();}});
})(globalThis);
