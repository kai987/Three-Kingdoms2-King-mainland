'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),{execFileSync}=require('node:child_process');
const root=__dirname+'/../game/';
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'project-map','map-geo-bridges','map-extent','map-administration','map-rim-districts','map-rim-data','map-rim','map-gis-data','map-gis','map-chronology'])
 require(root+name+'.js');
const pack=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import json,sys
sys.path.insert(0,'source')
from remake.world_campaign import additions
with open('game/data/campaigns/208-10.json') as f:
    print(json.dumps(additions(json.load(f))))
`],{cwd:root+'..'}));
GameMapExtent.select(true);
GameMapRim.prepare(pack);
GameMapRegistration.registerWorld(pack);
const R=require(root+'map-realms.js'),realms=R.create(GameMapRelief);
const world={projection:'eqc',...GameMapRim.bounds};
const district=GameRimDistricts,keys=Object.keys(district.runs);
assert.equal(keys.length,14);
const routes=pack.regional_roads.filter(r=>keys.includes(r.from)||keys.includes(r.to));
assert.equal(routes.length,16);
const at=(grid,x,y)=>Math.floor((y-(grid.oy||0))/2)*grid.width+Math.floor((x-(grid.ox||0))/2);
const geometry={},old=R.create(GameMapRelief),neighbours=['danhan','east_xianbei','taxila'];
let comparisons=0;
let count=0;
for(const folder of ['campaigns','supplements']){
 const {catalogs}=require(root+'data/'+folder+'/index.json');
 for(const file of catalogs){
  const base=require(root+'data/'+file);
  GameMapChronology.select(base,true);
  const chart=GameMapRegistration;
  const active=base.cities.filter(c=>base.active_cities.includes(c.id)).concat(pack.cities);
  const context={active,world,position:chart.position};
  const mesh=realms.districts(context);
  assert.equal(mesh,realms.districts(context));
  assert.equal(mesh.grid.width,1092);
  assert.equal(mesh.paths.length,active.length);
  assert([...mesh.areas.values()].every(a=>a>0));
  const previous=old.districts({...context,active:active.slice(0,-keys.length)});
  for(const [i,c] of active.slice(0,-keys.length).entries()){
   if(!neighbours.includes(c.id))assert.equal(mesh.areas.get(c.id),previous.areas.get(c.id),c.id);
   assert.equal(mesh.paths[i].split('M').length,previous.paths[i].split('M').length,c.id);
   comparisons++;
  }
  const paths={},areas={};
  for(const [i,c] of active.entries()){
   const [x,y]=chart.position(c),id=c.id;
   if(!keys.includes(id)&&!['danhan','east_xianbei','taxila'].includes(id))continue;
   assert.equal(mesh.zones[at(mesh.grid,x,y)],i+1,id);
   if(!keys.includes(id))continue;
   assert.match(mesh.paths[i],/^M[^MZ]*Q[^MZ]+Z$/,id);
   assert(Math.hypot(c.position[0]-2000-x,c.position[1]-y)<.01,id);
   paths[id]=mesh.paths[i];
   areas[id]=mesh.areas.get(id);
  }
  const lines={};
  for(const [key,,ps,bridges] of GameRimData.routes){
   const [a,b]=key.split('-').map(k=>district.keys[k]);
   const road=routes.find(r=>r.from===a&&r.to===b);
   assert.equal(road.bridge_days,bridges.length);
   const ink=chart.gis.journey(road.id,a,b)[0].d;
   assert.equal(ink,GameMapRim.smooth(ps));
   for(const [from,to,points] of [[a,b,road.draw[0].points],[b,a,road.draw[0].points.slice().reverse()]]){
    const line=chart.gis.journey(road.id,from,to)[0].d;
    assert.equal(chart.path('M'+points.map(p=>p.join(' ')).join('L')),line,road.id);
    const nums=line.match(/-?[\d.]+/g).map(Number);
    for(const [id,p] of [[from,nums.slice(0,2)],[to,nums.slice(-2)]]){
     const [x,y]=chart.position({id});
     assert(Math.hypot(x-p[0],y-p[1])<.01,id);
    }
   }
   lines[key]=ink;
  }
  if(!count)Object.assign(geometry,{paths,areas,routes:lines});
  else assert.deepEqual({paths,areas,routes:lines},geometry);
  count++;
 }
}
assert.equal(count,30);
if(process.env.RIM_GIS)fs.writeFileSync(process.env.RIM_GIS,JSON.stringify(geometry)+'\n');
console.log(comparisons,'legacy comparisons');
console.log('30 openings, 420 territory pins, 960 directional march lines');
