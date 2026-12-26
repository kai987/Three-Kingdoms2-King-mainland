'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),{execFileSync}=require('node:child_process');
const root=__dirname+'/../game/';
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'map-river-curves','project-map','map-geo-bridges','map-extent','map-administration','map-rim-districts','map-rim-data','map-rim','map-gis-data','map-gis','map-chronology'])
 require(root+name+'.js');
const pack=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import json,sys
sys.path.insert(0,'source')
# This fixture exercises the pre-survey terrain fallback of version 7.
# Current editions including Jeju are checked by test_remake_map_survey.
from remake.world_campaign import additions, V7_ROUTES, V7_SITES
with open('game/data/campaigns/208-10.json') as f:
    print(json.dumps(additions(json.load(f), V7_ROUTES, V7_SITES)))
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
// A campaign may hide the entire frontier or just a few saved-game
// additions. Every displayed cell must still correspond to the atlas id.
function checkSubset(full,atlas,active,mesh){
 const index=new Map(full.map(({id},i)=>[id,i]));
 const codes=new Uint16Array(full.length+1);
 const colours=R.districtColours(atlas),visible=R.districtColours(mesh);
 assert.equal(mesh.paths.length,active.length);
 assert.equal(mesh.areas.size,active.length);
 for(const [i,c] of active.entries()){
  const j=index.get(c.id);
  codes[j+1]=i+1;
  assert.ok(mesh.paths[i]&&mesh.paths[i]===atlas.paths[j],c.id);
  assert.equal(mesh.areas.get(c.id),atlas.areas.get(c.id),c.id);
  assert.equal(visible[i],colours[j],c.id);
  assert.equal(mesh.zones[at(mesh.grid,...GameMapRegistration.position(c))],i+1,c.id);
 }
 assert.equal(mesh.zones.length,atlas.zones.length);
 for(let p=0;p<atlas.zones.length;p++){
  if(mesh.zones[p]!==codes[atlas.zones[p]])assert.fail('wrong district at '+p);
 }
 const expected=[];
 for(const {a,b,d} of [...atlas.edges,...atlas.outer]){
  const u=codes[a+1],v=codes[b+1];
  if(u&&v)expected.push([u-1,v-1,d]);
  else if(u||v)expected.push([(u||v)-1,active.length,d]);
 }
 const actual=[...mesh.edges,...mesh.outer].map(({a,b,d})=>[a,b,d]);
 assert.deepEqual(actual.sort(),expected.sort());
}
let comparisons=0,common=0;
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
  // Check the actual dated ownership grid, independently of the SVG labels.
  const owner=(lon,lat)=>active[mesh.zones[at(mesh.grid,...GameMapExtent.project(lon,lat))]-1]?.id;
  const epoch=chart.epoch;
  for(const [child,parent,lon,lat] of [
   ['nanxiang','nanyang',111.52,32.88],['guangping','wei',114.72307,36.70103],
   ['leling','pingyuan',117.58,37.52],['leping','shangdang',113.7,37.61],
   ['shian','lingling',110.296,25.276],['dongguan','langya',118.60,35.93],
   ['ruyin','runan',115.814,32.895]
  ]){
   assert.equal(owner(lon,lat),base.active_cities.includes(child)?child:parent,file+' '+child);
  }
  const yi=active.findIndex(c=>c.id==='yilou');
  for(const neighbour of ['buyeo','okjeo']){
   const j=active.findIndex(c=>c.id===neighbour);
   assert.ok(mesh.edges.some(e=>(e.a===yi&&e.b===j)||(e.a===j&&e.b===yi)),epoch+' '+neighbour);
  }
  assert.equal(owner(131.845833,46.603611),'yilou','Fenglin archaeological reference');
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
  const core=active.slice(0,-pack.cities.length);
  GameMapChronology.select(base,false);
  const local={active:core,world,position:GameMapRegistration.position};
  const mainland=realms.districts(local);
  checkSubset(active,mesh,core,mainland);
  assert.ok(mainland.grid===mesh.grid,'one atlas per opening');
  assert.ok(realms.districts(context)===mesh&&realms.districts(local)===mainland);
  common+=core.length;
  if(file==='campaigns/208-10.json'){
   const people=require(root+'map-people.js');
   const game={cities:{dunhuang:{owner:'wei'}}};
   const catalog={city_development:{cities:{dunhuang:{population:267440}}}};
   for(const owner of ['wei','shu']){
    game.cities.dunhuang.owner=owner;
    const report=people.prepare({...local,game,catalog,realms});
    assert.ok(report.mesh===mainland);
    assert.equal(report.byId.get('dunhuang').owner,owner);
    assert.equal(report.byId.get('dunhuang').density,2);
   }
   GameMapExtent.select(false);
   GameMapChronology.select(base,false);
   const projected=realms.districts({...local,world:base.world,position:GameMapRegistration.position});
   assert.ok(projected.zones===mainland.zones&&projected.areas===mainland.areas);
   assert.ok(projected.paths.every((d,i)=>d!==mainland.paths[i]&&!/NaN|Infinity/.test(d)));
   GameMapExtent.select(true);
   GameMapChronology.select(base,true);
   const saved=active.filter(c=>!['wusun','kabul','tuul'].includes(c.id));
   checkSubset(active,mesh,saved,realms.districts({...context,active:saved}));
   const changed=realms.districts({...context,active:core.slice(1)});
   assert.ok(changed.grid!==mesh.grid&&!changed.areas.has(core[0].id));
   assert.ok(realms.districts(context)===mesh);
  }
  count++;
 }
}
assert.equal(count,30);
if(process.env.RIM_GIS)fs.writeFileSync(process.env.RIM_GIS,JSON.stringify(geometry)+'\n');
console.log(comparisons,'legacy comparisons,',common,'shared mainland districts');
console.log('30 openings, 420 territory pins, 960 directional march lines');
