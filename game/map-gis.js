/* The dated survey drives map lines and compiled march distances. Availability and discovery
 * still come from the current campaign. Rebuild the indexes on opening or
 * projection changes, never on a camera movement or an ownership change. */
'use strict';
(function(root){
 const data=root.GameGISData;
 const query=new URLSearchParams(root.location?.search);
 const mode=query.get('map4');
 if(!data||mode&&mode!=='426')return;
 // Optional entry cameras for the Map 5.0 landscapes.
 // A subsequent pan, scenario selection or load uses the normal map camera.
 // The local game server reserves URL queries for authentication. A fragment
 // selects the same read-only camera without sending a parameter to the server.
 const landmark=query.get('map5')||root.location?.hash?.match(/^#map5=([a-z]+)$/)?.[1];
 const focus=new Map([
  ...Object.entries(root.GameMapRim?.cameras||{}),
  ['xiapi',{x:1180,y:481,zoom:21}],
  ['yiyang',{x:1111,y:531,zoom:24}],
  ['yanjin',{x:1096,y:443,zoom:23}],
  ['huai',{x:1101.8,y:529.8,zoom:24}],
  ['runan',{x:1097.5,y:494.3,zoom:24}],
  ['fengyi',{x:993,y:458,zoom:24}],
  ['jiangling',{x:1066,y:586,zoom:24}],
  ['mobei',{x:848,y:42,zoom:24}],
  ['ganges',{x:353,y:719,zoom:24}],
  ['steppe',{x:791,y:76,zoom:24}],
  ['plain',{x:255,y:718,zoom:24}],
  ['han',{x:937,y:517,zoom:24}],
  ['passes',{x:416,y:433,zoom:24}],
  ['campa',{x:395,y:737,zoom:24}],
  ['zhuya',{x:997.1,y:901,zoom:24}],
  ['jiangxia',{x:1102.658,y:575,zoom:24}],
  ['donglai',{x:1303.51,y:370.41,zoom:24}],
  ['yiling',{x:945.7,y:580.31,zoom:24}],
  ['luan',{x:1213,y:305,zoom:24}],
  ['ziwu',{x:932,y:497,zoom:24}]
 ]).get(landmark)||(mode==='426'?{x:1044.815,y:588.003,zoom:18}:null);
 const line=points=>points.length?'M'+points.map(p=>p.join(' ')).join('L'):'';
 const reverse=points=>points.slice().reverse();
 const voyageIndex=new Map(data.voyages.map(v=>[v.id,v]));
 for(const v of data.voyages)if(v.group==='canal')
  voyageIndex.set([v.from,v.to,v.id.slice('historical_canal_'.length),'river'].join(':'),v);
 const byPair=new Map();
 for(const v of data.voyages){
  if(v.group==='canal')continue;
  const type=v.group==='river'?'river':'sea';
  for(const key of [v.from+':'+v.to,v.to+':'+v.from]){
   if(!byPair.has(key+':'+type))byPair.set(key+':'+type,v);
  }
 }
 function register(base,date,expanded){
  const e=data.dates[date],extent=root.GameMapExtent;
  if(!extent.active||!e)return;
  const positions={},regional={...root.GameMapGeography.cities},legacy=new Map(),arcs=new Map(),ports=new Map();
  for(const [id,[xy,,old]] of Object.entries(e.sites)){
   positions[id]=xy;
   regional[id]=extent.equalArea(...extent.inverse(xy));
   legacy.set(String(old),id);
   legacy.set(String(base.sourcePosition({id,position:old})),id);
  }
  const rim=expanded&&root.GameRimDistricts;
  if(rim)for(const [key,,x,y] of root.GameRimData.markers){
   const id=rim.keys[key];
   positions[id]=[x,y];
   legacy.set(String([+(x+2000).toFixed(3),+y.toFixed(3)]),id);
  }
  const layout=base.layout(positions);
  const add=(a,b,ps)=>{
   if(!arcs.has(a+':'+b)){
    arcs.set(a+':'+b,ps);
    arcs.set(b+':'+a,reverse(ps));
   }
  };
  const trails=new Map();
  if(rim)for(const [key,,ps] of root.GameRimData.routes){
   const [a,b]=key.split('-').map(k=>rim.keys[k]);
   add(a,b,ps);
   // Reverse the very same quadratic controls, including the half segment
   // at the terminal. March highlights must coincide with the painted road.
   trails.set(ps,root.GameMapRim.smooth(ps));
   const back=arcs.get(b+':'+a),[x,y]=back[0],[u,v]=back[1];
   trails.set(back,'M'+x+' '+y+'L'+(x+u)/2+' '+(y+v)/2+
    back.slice(1,-1).map(([p,q],i)=>{
     const [s,t]=back[i+2],last=i===back.length-3;
     return 'Q'+p+' '+q+' '+(last?s:(p+s)/2)+' '+(last?t:(q+t)/2);
    }).join(''));
  }
  const trail=ps=>trails.get(ps)??line(ps);
  const roads=e.roads.map(i=>{
   const [a,b,parts,pier]=data.roads[i],points=parts.flatMap(p=>p[1]);
   if(pier.length){
    points.push(...pier);
    const node=b.split('@')[1];
    ports.set(b,{id:a,key:b,position:data.ports[b][0],points,d:line(points)});
    add(a,node,points);
   }else add(a,b,points);
   return {a,b,pier,parts};
  });
  for(const [id,chain] of Object.entries(e.routes)){
   if(chain.length<=2)continue;
   const segments=chain.slice(1).map((b,i)=>arcs.get(chain[i]+':'+b));
   if(segments.every(Boolean))add(chain[0],chain.at(-1),segments.flat());
  }
  for(const [key,[,points]] of Object.entries(data.paths)){
   const [a,b,...rest]=key.split(':');
   if(!rest.length)add(a,b,points);
  }
  const track=v=>v.parts.flatMap(([key,rev])=>rev?reverse(data.paths[key][1]):data.paths[key][1]);
  for(const v of data.voyages){
   const [a,b]=v.stops.map(k=>k.split('@')[1]);
   add(a,b,track(v));
  }
  const resolve=k=>data.aliases[k]||k;
  const harbourRoad=k=>{
   const [a,b]=k.split('@');
   return ports.get(k)||ports.get(a+'@'+resolve(b));
  };
  // A single quoted water leg may consist of many shared coastal
  // pieces. Rebuild its two access roads and its directed wet track once.
  function journey(id,from,to){
   const v=voyageIndex.get(id);
   if(!v){
    const ps=arcs.get(from+':'+to);
    if(ps)return [{mode:'land',d:trail(ps)}];
    // A transit variant can cover a strict subset of a longer road.
    const chain=e.routes[id.split('@')[0]];
    if(!chain)return;
    const a=chain.indexOf(from),b=chain.indexOf(to);
    if(a<0||b<0||a===b)return;
    const step=Math.sign(b-a),parts=[];
    for(let j=a;j!==b;j+=step){
     const segment=arcs.get(chain[j]+':'+chain[j+step]);
     if(!segment)return;
     parts.push(...segment);
    }
    return [{mode:'land',d:line(parts)}];
   }
   const [a,b]=v.stops.map(key=>ports.get(key));
   if(!a||!b)return;
   const mode=v.group==='river'||v.group==='canal'?'river':'sea';
   const parts=[['land',a.points],[mode,track(v)],['land',reverse(b.points)]];
   return (from===v.from?parts:reverse(parts).map(([m,p])=>[m,reverse(p)])).map(([mode,p])=>({mode,d:line(p)}));
  }
  function segments(rows){
   const seen=new Set(),result=[];
   const arrows=new Map(rows.filter(r=>r.one_way).map(r=>[r.route_id,r.mode]));
   for(const row of rows){
    const key=[row.route_id,row.from,row.to].join('/');
    if(seen.has(key))continue;
    const parts=row.route_id&&journey(row.route_id,row.from,row.to);
    if(!parts){result.push(row);continue}
    seen.add(key);
    const arrow=arrows.get(row.route_id);
    for(const part of parts)result.push({...row,...part,surveyed:true,one_way:part.mode===arrow});
   }
   return result;
  }
  function path(d,to){
   if(!d)return '';
   if(d.indexOf('M',1)>0)return d.split(/(?=M)/).map(part=>path(part,to)).join('');
   const nums=d.match(/-?\d+(?:\.\d+)?/g)?.map(Number);
   if(!nums?.length)return '';
   const a=String(nums.slice(0,2)),b=String(nums.slice(-2));
   const start=legacy.get(a),end=legacy.get(b);
   const ps=arcs.get((start||resolve(a))+':'+(end||resolve(b)))||
    arcs.get(resolve(a)+':'+resolve(b))||arcs.get(start+':'+resolve(b))||arcs.get(resolve(a)+':'+end);
   return ps?trail(ps):base.path(d,to);
  }
  // One immutable transport layer per registered opening/projection. The
  // survey geometry is fixed, but route order determines which shared lane
  // supplies the arrow, discovery class and tooltip. Never key by date alone.
  let lastKey,lastLayer,lastSymbols;
  function scene({activeIds,centres,seaRoutes,riverLines,discoveredIds}){
   const routes=[...riverLines,...seaRoutes];
   const symbols=root.GameHarbours.symbols;
   const key=JSON.stringify([[...activeIds],[...discoveredIds],centres?[...centres]:null,
    routes.map(r=>[r.id,r.from,r.to,r.canal,r.mode,!!r.one_way])]);
   if(key===lastKey&&symbols===lastSymbols)return lastLayer;
   const layer=buildLayer(activeIds,routes,discoveredIds,symbols,centres);
   lastKey=key;
   lastSymbols=symbols;
   return lastLayer=Object.freeze(layer);
  }
  function buildLayer(activeIds,routes,discoveredIds,symbols,centres){
   const land=[],spans=new Map(),landings=new Map(),piers=[],lanes=new Map(),used=new Set();
   for(const r of routes){
    if(!activeIds.has(r.from)||!activeIds.has(r.to))continue;
    const v=voyageIndex.get(r.id)||voyageIndex.get('historical_canal_'+r.canal)||
     byPair.get(r.from+':'+r.to+':'+(r.mode==='river'?'river':'sea'));
    if(!v)continue;
    for(const k of v.stops)used.add(k);
    for(const [key,rev] of v.parts){
     if(lanes.has(key))continue;
     const [kind,ps]=data.paths[key],sea=kind==='sea'||kind==='explore';
     const found=discoveredIds.has(r.id||[r.from,r.to].sort().join(':'));
     const attr=sea?'data-coastal-route="'+r.from+'-'+r.to+'" data-sea-route="'+v.id+'"':'data-river-reach="'+key+'" data-river-route="'+v.id+'"';
     lanes.set(key,'<path class="'+(sea?'coastal':'river')+'-lane'+(found?' discovered-lane':'')+'" '+attr+
      (found?' data-discovered-route="'+v.id+'"':'')+(r.one_way?' marker-end="url(#oneway-river-arrow)"':'')+' d="'+line(rev?reverse(ps):ps)+'"/>');
    }
   }
   function crossing(ps){
    const a=ps[0],b=ps.at(-1),key=[a,b].map(p=>p.map(v=>v.toFixed(5)).join(',')).sort().join(':');
    if(spans.has(key))return;
    const distance=Math.hypot(a[0]-b[0],a[1]-b[1]);
    if(distance<1.1){
     spans.set(key,'<path data-short-crossing="" stroke="#957049" stroke-width=".76" d="'+line(ps)+'"/>');
     return;
    }
    spans.set(key,'<path data-ferry="" stroke="#f0d49a" stroke-dasharray=".4 .58" stroke-width=".26" d="'+line(ps)+'"/>');
    // Keep the dashed water span at its exact GIS endpoints. Set the pier's
    // timber deck just inside the land side, facing the opposite bank.
    for(const [bank,other] of [[a,b],[b,a]]){
     const dx=(bank[0]-other[0])/distance,dy=(bank[1]-other[1])/distance;
     const x=bank[0]+dx*.48,y=bank[1]+dy*.48;
     const token=bank.join(',');
     if(!landings.has(token))landings.set(token,
      `<use data-ferry-bank="${token}" href="#quay-ferry" transform="translate(${x} ${y}) scale(${dx<0?-.017:.017} .017)"/>`);
    }
   }
   // Build the ink for the active layer once. Travellers still have the
   // complete directed geometry of every route, including shared trunks.
   const strokes=new Set();
   function roadLine(ps){
    let start=0,previous=ps[0].join(' ');
    for(let i=1;i<ps.length;i++){
     const next=ps[i].join(' ');
     const token=previous<next?previous+'L'+next:next+'L'+previous;
     if(previous===next||strokes.has(token)){
      if(i-start>1)land.push(line(ps.slice(start,i)));
      start=i;
     }else strokes.add(token);
     previous=next;
    }
    if(ps.length-start>1)land.push(line(ps.slice(start)));
   }
   // Only the terminal dry pieces run under the walls. Reuse the inland
   // point of the displayed tier, leaving the survey and journeys unchanged.
   const approaches=new Map();
   function approach(id){
    if(!centres||approaches.has(id))return;
    const p=centres.get(id),q=positions[id];
    if(p&&q&&(p[0]!==q[0]||p[1]!==q[1]))approaches.set(id,line([q,p]));
   }
   for(const {a,b,parts,pier} of roads){
    if(!activeIds.has(a)||!(pier.length?used.has(b):activeIds.has(b)))continue;
    for(const [wet,ps] of parts)if(wet)crossing(ps);else roadLine(ps);
    approach(a);
    if(pier.length)piers.push(line(pier));
    else approach(b);
   }
   land.push(...approaches.values());
   for(const [,span,links] of data.ferries){
    links.forEach(roadLine);crossing(span);
   }
   const icons=[];
   for(const k of used){
    const [bank,berth,modes]=data.ports[k],sea=modes.includes('sea')||modes.includes('explore'),kind=sea?'sea':'river';
    const id=k.split('@')[0],xy=positions[id],offset=e.sites[id]?.[3]?.normal||[0,0];
    const centre=centres?.get(id)||[xy[0]+offset[0],xy[1]+offset[1]];
    const distance=p=>Math.hypot(p[0]-centre[0],p[1]-centre[1]);
    const [x,y]=distance(bank)<6&&distance(berth)>distance(bank)?berth:bank;
    const scale=sea ? .076 : .028,local=globalThis.RegionalArt?.port(k);
    icons.push('<use data-landing="'+k+'" data-port-kind="'+kind+'" href="#'+(local?'port-'+local:'quay-'+kind)+'" transform="translate('+x+' '+y+') scale('+(berth[0]>bank[0]?-scale:scale)+' '+scale+')"/>');
   }
   const lines='<g data-road-tier="trunk" pointer-events="none" fill="none" stroke-linejoin="round" stroke-linecap="round">'+
    '<defs><path id="gis-roads" vector-effect="non-scaling-stroke" d="'+land.join('')+'"/></defs><use class="road-verge" href="#gis-roads"/><use class="road-underlay" href="#gis-roads"/><use class="road-line" href="#gis-roads"/></g>'+
    '<g fill="none" pointer-events="none">'+[...lanes.values()].join('')+'</g>';
   return {lines,spans:'<g fill="none">'+[...spans.values()].join('')+'<path d="'+piers.join('')+'" stroke="#ab7a41" stroke-width=".56"/></g>',
    icons:'<g id="harbours" pointer-events="none">'+symbols+[...landings.values()].join('')+icons.join('')+'</g>'};
  }
  // The old inland offsets put Ito and Fumi on top of Na. Adjust only
  // these two normal fort paintings and their short dry approaches.
  function inland(id,tier){
   const site=e.sites[id];
   if(site&&tier==='normal'){
    const [x,y]=site[0];
    if(id==='ito'&&x===1513.98&&y===493.8)return [0,4];
    if(id==='fumi'&&x===1521.26&&y===492.9)return [4.5,4];
   }
   return site?.[3]?.[tier];
  }
  const gis={scene,expanded,segments,journey,inland,focus,
   channel:id=>data.works[id]?.[2].map(k=>line(data.paths[k][1])).join('')};
  return Object.freeze({...base,...layout,regional,epoch:date,gis,path,harbourRoad,
   // All square paintings use the same projection scale. Keep the original
   // diamond for an unbuilt site. Inland offsets are positions only.
   iconScale:tier=>tier==='site'?layout.iconScale():.375,
   markers:(active,point,profiles)=>base.markers(active,point,profiles,{positions,hitPolygon:layout.hitPolygon}),
   position:c=>positions[c.id]??base.position(c),seat:id=>e.sites[id]?.[1]||'',
   point:p=>positions[legacy.get(String(p))]??base.point(p),
   wharf(n){
    const entry=harbourRoad(n.anchor+'@'+n.position);
    return entry?{...n,position:entry.position,berth:entry.points.at(-1),harbour:entry.key}:base.wharf(n);
   }
  });
 }
 root.GameGIS={register,sample:focus?'mainland208-10':null};
})(globalThis);
