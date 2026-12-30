// Resolve the October 208 chart once, before indexing the landing sites.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-d22-412-data',
 'map-d22-412','map-harbours','map-chronology'])require('../../game/'+name+'.js');
GameMapExtent.select(true);
GameMapChronology.select({id:'mainland208-10'});
const map=GameMapRegistration, chart=GameD22.register(GameHarbourData);
const scenario=require('../../game/data/campaigns/208-10.json');
// Use the same dated lookup as live voyages, including aliases and both
// directions. Never infer open waterways from proximity to the tile edge.
const towns={},ports={},lanes={},voyages=[];
for(const c of scenario.cities){
 const xy=map.position(c),fit=GameFortSites[c.id+':'+xy.join()];
 towns[c.id]={id:c.id,name:c.name,xy,display:fit?fit.slice(0,2):xy,seat:map.seat(c.id)};
}
const later={};
for(const [id,c] of Object.entries(GameCanalData)){
 if(c.opens[0]*100+c.opens[1]<=20810)continue;
 const key=c.course[0]+':'+c.course.at(-1);
 assert(chart.lanes[key],id);
 later[id]=chart.lanes[key];
}
const future=new Set(Object.values(later));
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
for(const [group,rows] of [['river',scenario.river_routes],['sea',scenario.sea_routes],['explore',scenario.exploration_routes]]){
 for(const route of rows){
  const parts=[],stops=[];
  let last;
  for(const [i,p] of route.draw.entries()){
   const a=p.points[0],b=p.points.at(-1);
   let line;
   if(p.mode==='land'){
    const alias=(i?route.to:route.from)+'@'+(i?a:b);
    const road=map.harbourRoad(alias);
    assert(road,alias);
    const {key,id,position,points}=road;
    const entry=ports[key]??={key,id,position,points,links:[],modes:[]};
    entry.links.push(voyages.length);
    if(!entry.modes.includes(group))entry.modes.push(group);
    stops.push(key);
    line=i?points.slice().reverse():points;
   }else{
    const forward=a+':'+b,reverse=b+':'+a,rev=!chart.lanes[forward];
    const k=rev?reverse:forward;
    assert(chart.lanes[k]&&!future.has(chart.lanes[k]),k);
    lanes[k]??=chart.lanes[k];
    parts.push([k,rev]);
    line=rev?lanes[k].slice().reverse():lanes[k];
   }
   if(last)assert(distance(last,line[0])<.002,route.id);
   last=line.at(-1);
  }
  voyages.push({id:route.id,from:route.from,to:route.to,group,parts,stops});
 }
}
for(const [k,ps] of Object.entries(chart.lanes))if(!future.has(ps))lanes[k]=ps;
// Xin is opened by the chronology independently of the scenario's voyages.
const xin=GameCanalData.historical_canal_xin;
assert(xin.opens[0]*100+xin.opens[1]<=20810);
const canalStops=['yuyang@117.2,39.87','youbeiping@118.72,39.7'];
const canalKey='117.2,39.87:118.72,39.7';
for(const key of canalStops){
 const {id,position,points}=map.harbourRoad(key);
 ports[key]={key,id,position,points,links:[voyages.length],modes:['canal']};
}
voyages.push({id:'historical_canal_xin',from:'yuyang',to:'youbeiping',group:'canal',
 parts:[[canalKey,false]],stops:canalStops});
const bridges=Object.values(GameMapGeoBridges.bridges).map(b=>b.d);
const extras=[];
for(const k of Object.keys(chart.roads)){
 const p=map.harbourRoad(k);
 if(p&&!ports[p.key]&&!extras.some(e=>e.key===p.key))extras.push({key:p.key,id:p.id,position:p.position,points:p.points});
}
console.log('cities',Object.keys(towns).length,'voyages',voyages.length,'berths',Object.keys(ports).length,'lanes',Object.keys(lanes).length,'unlinked',extras.length);
for(const p of Object.values(ports))if(p.id==='yan'||p.id==='yuyang')console.log(p.key,p.position,p.links.map(i=>voyages[i].id));
fs.writeFileSync('build/m416/registry.json',JSON.stringify({towns,ports,lanes,voyages,bridges,extras,later,canals:GameCanalData}));
