// Compile actual road entries, including river crossings and the 5.10 rim.
'use strict';
for(const name of ['map-gis-data','map-rim-districts','map-rim-data'])require('../../game/'+name+'.js');
// Older saves address road boards by index. Preserve the original six
// approaches from dae82476 that later strategic reroutes would change.
const legacy=require('./legacy-approaches.json');
for(const name of ['map-india','map-silk-road','map-zhouhu'])require('../../game/'+name+'.js');
const locations={},openings={};
const extra={zhouhu:GameZhouhu.site,...GameIndia.sites,...GameSilkRoad.sites};
const approachesToNewRegions=[GameZhouhu.access,...GameIndia.roads,...GameSilkRoad.roads];
const regionalPaths=new Set(approachesToNewRegions.map(r=>r[2]));

for(const [epoch,record] of Object.entries(GameGISData.dates)){
 const cities=Object.fromEntries(Object.entries({...record.sites,...extra}).map(([id,[xy]])=>[id,xy]));
 for(const [key,,x,y] of GameRimData.markers)cities[GameRimDistricts.keys[key]]=[x,y];
 const approaches={},roads={};
 for(const id of Object.keys(cities)){approaches[id]={};roads[id]=new Set();}
 const lines=record.roads.map(i=>legacy[i]||GameGISData.roads[i].slice(0,3));
 lines.push(...approachesToNewRegions);
 for(const [pair,,ps] of GameRimData.routes)lines.push([...pair.split('-').map(k=>GameRimDistricts.keys[k]),[[0,ps]]]);
 for(const [a,b,parts] of lines){
  const path=parts.flatMap(([,ps])=>ps);
  for(const [id,other] of [[a,b],[b,a]]){
   if(!cities[id]||regionalPaths.has(parts)&&!extra[id])continue;
   const [cx,cy]=cities[id];
   let last=null;
   for(const [u,v] of (id===a?path:path.slice().reverse())){
    const x=(u-cx)/1.5,y=(v-cy)/1.5;
    if(Math.abs(x)>15.49||Math.abs(y)>9.49)break;
    const n=last?Math.ceil(Math.hypot(x-last[0],y-last[1])*2):1;
    for(let i=0;i<n;i++){
     const col=Math.round(x+(last?last[0]-x:0)*i/n)+15,row=Math.round(y+(last?last[1]-y:0)*i/n)+9;
     roads[id].add(row*31+col);
    }
    last=[x,y];
   }
   if(last&&Math.hypot(...last)>3)approaches[id][other]=last.map(n=>Math.round(n*10)/10);
  }
 }
 openings[epoch]={};
 for(const [id,xy] of Object.entries(cities)){
  const key=xy.join(',');
  locations[key]??={id,xy};
  openings[epoch][id]=[key,[...roads[id]].sort((a,b)=>a-b),approaches[id]];
 }
}
console.log(JSON.stringify({locations,openings,extra:Object.keys(extra)}));
