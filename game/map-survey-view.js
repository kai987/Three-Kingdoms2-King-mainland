/* The survey stores each interface once in 1/32 world units. Signed arc
 * references orient both adjacent fills. Never fit a faction outline separately. */
'use strict';
(function(root){
 // One additive edition for the survey and runtime. Older campaigns still
 // filter by their own active cities, routes and owners.
 function registerIsland(data,atlas,island){
  if(!island||!data||!atlas||data.ports[island.port])return;
  const {site,port,pier,access,path,trip,arc,area,runs}=island;
  const ring=atlas.arcs.push(arc);
  const shape=atlas.shapes.push([[[ring]],area,runs])-1;
  const road=data.roads.push(access)-1;
  data.ports[port]=pier;
  data.paths[trip.id]=path;
  data.voyages.push(trip);
  for(const [epoch,entry] of Object.entries(data.dates)){
   entry.sites.zhouhu=[...site,{...entry.sites.gaya[3],normal:[0,0,.62]}];
   entry.roads.push(road);
   atlas.dates[epoch].zhouhu=shape;
  }
 }
 function registerRegion(data,atlas,region,anchor){
  if(!region||!data||!atlas||atlas.dates['20810'][anchor]!=null)return;
  if(atlas.arcs.length!==region.base)throw new Error('Incompatible regional survey: '+anchor);
  atlas.arcs.push(...region.arcs);
  if(root.GameBorderCurves)Object.assign(root.GameBorderCurves,region.curves);
  const shapes=Object.entries(region.shapes).map(([id,shape])=>[id,atlas.shapes.push(shape)-1]);
  const roads=region.roads.map(road=>data.roads.push(road)-1);
  for(const [epoch,entry] of Object.entries(data.dates)){
   for(const [id,index] of shapes)atlas.dates[epoch][id]=index;
   Object.assign(entry.sites,region.sites);
   entry.roads.push(...roads);
  }
 }
 registerIsland(root.GameGISData,root.GameMapSurvey,root.GameZhouhu);
 registerRegion(root.GameGISData,root.GameMapSurvey,root.GameIndia,'ujjain');
 registerRegion(root.GameGISData,root.GameMapSurvey,root.GameSilkRoad,'merv');

 // The coastal edition addresses original arc ids and local additions. Append
 // after optional regions so a regional atlas never changes another's offset.
 function registerShores(data,atlas,edition,coast){
  if(!data||!atlas||!edition||atlas.shoreEdition===edition)return;
  const {base,arcs,shapes,service}=edition;
  const offset=atlas.arcs.length-base;
  const id=n=>n>base?n+offset:n;
  for(const [key,points] of Object.entries(arcs)){
   const k=id(+key);
   atlas.arcs[k-1]=points;
   // Never reuse a prior spline, even if its two endpoints are unchanged.
   if(root.GameBorderCurves)delete root.GameBorderCurves[k];
  }
  for(const [index,[rings,area,runs]] of Object.entries(shapes)){
   atlas.shapes[index]=[rings.map(r=>r.map(n=>Math.sign(n)*id(Math.abs(n)))),area,runs];
  }
  atlas.shoreEdition=edition;
  const {port,pier,access,path,trip,shared}=service;
  if(!data.ports[trip.stops[1]]||data.ports[port])return;
  data.ports[port]=pier;
  data.paths[trip.id]=path;
  data.voyages.push(trip);
  const index=data.roads.push(access)-1;
  for(const row of Object.values(data.dates))row.roads.push(index);
  // Both services use the last approach. Preserve a complete independent
  // voyage when either route is hidden, including in pre-v13 saves.
  const other=coast?.refs['gaya:zhouhu:sea'];
  if(other){
   const last=coast.lanes[other.at(-1)-1];
   const trunk=coast.lanes.push(last.slice(-shared));
   coast.lanes[other.at(-1)-1]=last.slice(0,1-shared);
   other.push(trunk);
   coast.refs[trip.id]=[coast.lanes.push(path[1].slice(0,1-shared)),trunk];
  }
 }
 registerShores(root.GameGISData,root.GameMapSurvey,root.GameShores,root.GameCoasts);

 // Opening-specific pins and road indexes. Retain the former station only
 // for saved games, including a reload in the same month as a new game.
 const prior=new Map();
 function station(epoch){
  const table=root.GameXiyu;
  return table&&(epoch<table.cut?table.liuzhong:table.haitou);
 }
 function registerStations(data){
  if(!data||!root.GameXiyu)return;
  const variants=new Map();
  for(const [epoch,entry] of Object.entries(data.dates)){
   const record=station(epoch);
   if(!variants.has(record)){
    variants.set(record,new Map(record.roads.map(row=>[row[0]+':'+row[1],data.roads.push(row)-1])));
   }
   const ids=variants.get(record);
   prior.set(+epoch,entry);
   const roads=entry.roads.map(i=>{
    const [a,b]=data.roads[i];
    return ids.get(a+':'+b)??i;
   });
   data.dates[epoch]={...entry,roads,sites:{...entry.sites,xiyu:record.site}};
  }
 }
 registerStations(root.GameGISData);

 // The signed survey arc is the unit of reuse. Keep the original polyline
 // for input. Only its visible stroke and the two adjoining fills use cubics.
 const pathsByArc=new WeakMap();
 // Vertex intervals use the original direction, independent of which city
 // was visited first. Keep the closed path intact for fills and picking.
 function splitInk(line,runs){
  let cursor=0,land='';
  const water=[];
  const part=(i,j)=>'M'+line.slice(i,j+1).join('L');
  for(const [first,last,keys] of runs){
   if(cursor<first)land+=part(cursor,first);
   water.push({keys,d:part(first,last)});
   cursor=last;
  }
  if(cursor<line.length-1)land+=part(cursor,line.length-1);
  return {land,water};
 }
 function arcPaths(coords,controls,runs){
  const known=pathsByArc.get(coords);
  if(known&&known.controls===controls&&known.runs===runs)return known;
  function pair(v,i,scale){return v[i]/scale+' '+v[i+1]/scale;}
  const line=[];
  for(let i=0;i<coords.length;i+=2)line.push(pair(coords,i,32));
  const knots=[];
  if(controls&&controls.length%6===2&&pair(controls,0,64)===line[0]&&
     pair(controls,controls.length-2,64)===line.at(-1)){
   for(let i=0;i<controls.length;i+=2)knots.push(pair(controls,i,64));
  }
  function side(){
   const hit='L'+line.slice(1).join('L');
   return {start:'M'+line[0],hit,draw:knots.length?'C'+knots.slice(1).join(' '):hit};
  }
  const forward=side(),ink=runs?splitInk(line,runs):null;
  line.reverse();knots.reverse();
  const entry={controls,runs,ink,forward,backward:side()};
  pathsByArc.set(coords,entry);
  return entry;
 }

 function districts(data,epoch,ids,curves=data===root.GameMapSurvey?root.GameBorderCurves:null){
  const edition=data.dates[epoch];
  if(!edition||ids.length!==Object.keys(edition).length||!ids.every(id=>edition[id]!=null))return null;
  const areas=new Map(),paths=[],hitPaths=[],edges=[],outer=[],sides=new Map();
  const grid={ox:-312,oy:-300,width:1092,height:1050,step:2};
  const zones=new Uint16Array(grid.width*grid.height);
  grid.costs=new Uint8Array(zones.length).fill(1);
  for(const [a,b] of data.wet)grid.costs.fill(3,a,b);
  ids.forEach((id,i)=>{
   const [rings,area,runs]=data.shapes[edition[id]];
   let path='',hit='';
   for(const ring of rings){
    for(const [j,ref] of ring.entries()){
     const key=Math.abs(ref);
     let arc=sides.get(key);
     if(!arc){
      arc={a:i,b:ids.length,paths:arcPaths(data.arcs[key-1],curves?.[key],data.shoreEdition?.riverStrokes?.[key])};
      sides.set(key,arc);
     }else arc.b=i;
     const side=ref<0?arc.paths.backward:arc.paths.forward;
     if(!j){path+=side.start;hit+=side.start;}
     path+=side.draw;hit+=side.hit;
    }
    path+='Z';hit+='Z';
   }
   paths.push(path);hitPaths.push(hit);
   areas.set(id,area);
   for(const [a,b] of runs)zones.fill(i+1,a,b);
  });
  for(const {a,b,paths:{forward,ink}} of sides.values()){
   (b===ids.length?outer:edges).push({a,b,d:forward.start+forward.draw,ink});
  }
  return {areas,grid,zones,paths,edges,outer,hitPaths:curves?hitPaths:undefined};
 }

 // Split only the visible stroke. Route access, ice and voyage length are
 // indexed by the unchanged section id, regardless of travel direction.
 function reaches(data,key,mode,points,rev=false){
  const cut=data?.mouths[key];
  let parts;
  if(!cut)parts=[[mode,points]];
  else if(cut.length===1)parts=[['river',points]];
  else{
   const [end,i,x,y]=cut,gate=[x,y];
   parts=[[end?mode:'river',[...points.slice(0,i),gate]],
          [end?'river':mode,[gate,...points.slice(i)]]];
  }
  return rev?parts.reverse().map(([kind,p])=>[kind,p.slice().reverse()]):parts;
 }
 // Each view owns its set of visible signed chains. An unopened route can
 // never reserve the trunk. Join consecutive arcs to keep dash phase and ships.
 function visibleReaches(seen,key,mode,points,rev=false){
  const pieces=reaches(root.GameMapSurvey,key,mode,points,rev);
  const coast=root.GameCoasts,refs=coast?.refs[key];
  if(!refs)return pieces;
  const result=[];
  for(const [medium,path] of pieces){
   if(medium==='river'){result.push([medium,path]);continue;}
   let current;
   for(let i=0;i<refs.length;i++){
    const id=rev?-refs[refs.length-1-i]:refs[i],k=Math.abs(id);
    if(seen.has(k)){current=null;continue;}
    seen.add(k);
    const arc=coast.lanes[k-1];
    if(!current){current=[];result.push([medium,current]);}
    for(let j=+!!current.length;j<arc.length;j++)current.push(arc[id<0?arc.length-1-j:j]);
   }
  }
  return result;
 }
 root.GameSurveyView={station,priorEdition:epoch=>prior.get(+epoch),districts,reaches,visibleReaches};
})(globalThis);
