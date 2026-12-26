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
 registerIsland(root.GameGISData,root.GameMapSurvey,root.GameZhouhu);

 function districts(data,epoch,ids){
  const edition=data.dates[epoch];
  if(!edition||ids.length!==Object.keys(edition).length||!ids.every(id=>edition[id]!=null))return null;
  const areas=new Map(),paths=[],edges=[],outer=[],sides=new Map();
  const grid={ox:-312,oy:-300,width:1092,height:1050,step:2};
  const zones=new Uint16Array(grid.width*grid.height);
  grid.costs=new Uint8Array(zones.length).fill(1);
  for(const [a,b] of data.wet)grid.costs.fill(3,a,b);
  function chain(ref,owner,first){
   const id=Math.abs(ref);
   let arc=sides.get(id);
   if(!arc){
    const coords=data.arcs[id-1],points=[];
    for(let i=0;i<coords.length;i+=2)points.push(coords[i]/32+' '+coords[i+1]/32);
    arc={a:owner,b:ids.length,d:'M'+points.join('L'),points};
    sides.set(id,arc);
   }else arc.b=owner;
   const ordered=ref<0?arc.points.slice().reverse():arc.points;
   return first?'M'+ordered.join('L'):'L'+ordered.slice(1).join('L');
  }
  ids.forEach((id,i)=>{
   const [rings,area,runs]=data.shapes[edition[id]];
   paths.push(rings.map(r=>r.map((ref,j)=>chain(ref,i,j===0)).join('')+'Z').join(''));
   areas.set(id,area);
   for(const [a,b] of runs)zones.fill(i+1,a,b);
  });
  for(const {a,b,d} of sides.values())(b===ids.length?outer:edges).push({a,b,d});
  return {areas,grid,zones,paths,edges,outer};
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
 root.GameSurveyView={districts,reaches};
})(globalThis);
