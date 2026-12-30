// Test the actual player survey, including projected reverse and composite legs.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const root=__dirname+'/../game/';
const html=fs.readFileSync(root+'index.html','utf8');
let last=-1;
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
                    'project-map','map-geo-bridges','map-extent','map-administration']){
 const index=html.indexOf('/'+name+'.js');
 assert(index>last,name+' load order');last=index;
 require(root+name+'.js');
}
const reg=GameMapRegistration,coasts=GameWorldChart.coast;
const lines=Object.values(coasts).map(ps=>'M'+ps.map(p=>p.join(' ')).join('L'));
const seen=new Set(),physical=[];
for(const v of Buffer.from(GameMapGeography.land,'base64'))
 for(let i=0;i<=(v&63);i++)physical.push(v>>6);
for(const [tag,row] of Object.entries(require(root+'config/route-geometry.json').routes)){
 let now=GameMapGeography.cities[row.from];
 for(const part of row.parts){
  const d=reg.path(part.d,row.to);
  if(part.mode==='sea')assert.equal(reg.seaPath(part.d),d);
  for(const piece of d.split(/(?=M)/)){
   const pts=piece.slice(1).split('L').map(s=>s.split(' ').map(Number));
   assert.deepEqual(pts[0],now,tag);
   now=pts.at(-1);
   if(part.mode!=='sea')continue;
   for(const line of [piece,'M'+pts.slice().reverse().map(p=>p.join(' ')).join('L')]){
    if(lines.includes(line))seen.add(line);
   }
   for(let i=1;i<pts.length;i++){
    const [x,y]=pts[i-1],dx=pts[i][0]-x,dy=pts[i][1]-y,n=Math.max(1,Math.ceil(Math.hypot(dx,dy)*5));
    for(let j=0;j<=n;j++)assert.equal(physical[Math.floor((y+j*dy/n)/2)*676+Math.floor((x+j*dx/n)/2)],0,tag);
   }
  }
 }
 assert.deepEqual(now,GameMapGeography.cities[row.to],tag);
}
assert.equal(lines.length,37);
assert.equal(seen.size,37,'every updated reach appears in a shipped route');
const data=require(root+'data/campaigns/208-10.json');
const pack=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import json,sys
sys.path.insert(0,'source')
# This raster covers the original atlas only. The 5.14 tests check the
# expanded mesh, including the negative coordinates beyond this raster.
from remake.world_campaign import additions, ORIGINAL_SITES, V6_ROUTES
with open('game/data/campaigns/208-10.json',encoding='utf-8') as f:
    print(json.dumps(additions(json.load(f), V6_ROUTES, ORIGINAL_SITES)))
`],{cwd:root+'..'}));
assert.deepEqual(pack.archived_roads.map(r=>r.id),['mathura:tamralipti:land']);
assert.equal(pack.regional_roads.length+pack.sea_routes.length,76);
reg.registerWorld(pack);
const pathOf=ps=>'M'+ps.map(p=>p.join(' ')).join('L');
const forks=require('../docs/verification/peninsula-atlas/forks.json');
assert.equal(forks.length,14);
function edges(d){
 const result=[];
 for(const part of d.split(/(?=M)/)){
  const pts=part.slice(1).split('L');
  for(let i=1;i<pts.length;i++)result.push([pts[i-1],pts[i]].sort().join(':'));
 }
 return result;
}
for(const wide of [false,true]){
 GameMapExtent.select(wide);
 const map=GameMapRegistration;
 const seats=[...data.cities.filter(c=>data.active_cities.includes(c.id)),...pack.cities];
 const survey=seats.map(map.position).map(p=>p.slice()),layout=map.markers(seats,map.position,data.city_profiles);
 assert.equal(new Set(seats.map(c=>map.iconScale(c.id))).size,1);
 assert.deepEqual(seats.map(map.position),survey);
 const ids=new Set(seats.map(c=>c.id));
 const footprints=seats.map(c=>({point:layout.point(c),width:({giant:42,large:36}[data.city_profiles[c.id]?.tier]||29)*map.iconScale(c.id)}));
 for(const [i,{point:[x,y],width}] of footprints.entries()){
  assert(Number.isFinite(x)&&Number.isFinite(y));
  const poly=layout.hitPolygon(seats[i].id,ids);
  if(poly)assert(!/NaN|Infinity/.test(poly));
  for(const {point:[u,v],width:w} of footprints.slice(0,i)){
   const gap=(width+w)/2;
   assert(Math.abs(x-u)>=gap||Math.abs(y-v)>=gap*.65,'crowded marker '+seats[i].id);
  }
 }
 for(const [a,b,parts] of GameCanalLines){
  let point=map.position({id:a});
  for(const ps of parts){
   const line=map.path(pathOf(ps)).slice(1).split('L');
   assert.deepEqual(line[0].split(' ').map(Number),point);
   assert.deepEqual(map.path(pathOf([...ps].reverse())).slice(1).split('L').reverse(),line);
   point=line.at(-1).split(' ').map(Number);
  }
  assert.deepEqual(point,map.position({id:b}));
 }
 for(const [a,b] of forks){
  const path=k=>{
   const p=GameLandChart.paths[k]||GameLandChart.frontier[k]||GameMapGeography.paths[k];
   return wide?GameMapExtent.convert(pathOf(p)):pathOf(p);
  };
  const ink=new Set(),both=path(a)+path(b),painted=map.uniqueSegments(both,ink);
  assert(edges(painted).length<edges(both).length,a);
  assert.deepEqual(edges(painted).sort(),[...new Set(edges(both))].sort(),a);
  for(const k of [a,b])assert.equal(map.uniqueSegments('M'+path(k).slice(1).split('L').reverse().join('L'),ink),'');
 }
 const ink=new Set();
 map.uniqueSegments('M3 1L2 1',ink);
 assert.equal(map.uniqueSegments('M1 1L2 1L3 1L4 1',ink),'M1 1L2 1M3 1L4 1');
}
const relief=require('node:zlib').inflateSync(fs.readFileSync(root+'map-source/road-relief.zlib'));
assert.equal(relief.length,936*900);

GameMapExtent.select(true);
const chart=GameMapRegistration;
const rows=[...data.cities,...pack.cities],byId=new Map(rows.map(c=>[c.id,chart.position(c)]));
for(const r of [...pack.regional_roads,...pack.sea_routes,...pack.archived_roads]){
 for(const reverse of [false,true]){
  let p=byId.get(reverse?r.to:r.from);
  for(const part of reverse?r.draw.slice().reverse():r.draw){
   const pts=reverse?part.points.slice().reverse():part.points;
   const d=chart.path('M'+pts.map(p=>p.join(' ')).join('L'));
   const path=d.slice(1).split('L').map(s=>s.split(' ').map(Number));
   assert.deepEqual(p,path[0],r.id);
   if(r.id.includes(':land'))for(let i=1;i<path.length;i++){
    const [x,y]=path[i-1],dx=path[i][0]-x,dy=path[i][1]-y,n=Math.ceil(Math.hypot(dx,dy)*5);
    for(let j=0;j<=n;j++)assert(relief[Math.floor((y+j*dy/n)/2)*936+Math.floor((x+j*dx/n)/2)],r.id);
   }
   p=path.at(-1);
  }
  assert.deepEqual(p,byId.get(reverse?r.from:r.to),r.id);
 }
}
const realms=require(root+'map-realms.js').create(GameMapRelief),people=require(root+'map-people.js');
const context={world:GameMapExtent.world(data.world),position:chart.position,realms,
 active:rows.filter(c=>c.world_site||data.active_cities.includes(c.id)),game:{cities:{}},catalog:{}};
const mesh=realms.districts(context);
assert.equal(mesh,realms.districts(context));
assert.equal(mesh.paths.length,196);
const population=people.prepare(context);
for(const site of pack.cities){
 assert.match(mesh.paths[context.active.indexOf(site)],/^M.+Z$/);
 assert(population.byId.get(site.id).area>0);
}
const base=realms.districts({...context,active:context.active.filter(c=>!c.world_site)});
assert.notEqual(base.zones,mesh.zones);
for(const [i,c] of context.active.entries()){
 const [x,y]=context.position(c);
 assert.equal(mesh.zones[Math.floor(y/2)*936+Math.floor(x/2)],i+1,c.id);
}
const painted=new Uint8Array(mesh.zones.length);
let wet=0;
for(const [key,runs] of Object.entries(GameWorldChart.districts)){
 const zone=context.active.findIndex(c=>c.id===key)+1;
 assert(zone>0);
 for(let i=0;i<runs.length;i+=2)for(let j=runs[i];j<runs[i+1];j++){
  assert.equal(painted[j]++,0,key);
  assert.equal(mesh.zones[j],zone,key);
  assert(relief[j]>0,'open sea '+key);
  assert.equal(mesh.grid.costs[j]===3,relief[j]>=128,key);
  if(relief[j]>=128)wet++;
 }
}
assert(wet>3000,'river and lake cells need a district, but must not add farmland');
const area=new Float64Array(context.active.length);
for(const [p,zone] of mesh.zones.entries()){
 if(!zone||mesh.grid.costs[p]===3)continue;
 const lat=50-(2*Math.floor(p/936)+1)/30;
 area[zone-1]+=111.195**2*4/(26*30)*Math.cos(lat*Math.PI/180);
}
for(const [i,{id}] of context.active.entries()){
 assert.equal(population.byId.get(id).area,Math.round(area[i]),id);
}
for(const id of ['xiping','liangshao','huangzhong','east_xianbei','yuyang','shanggu','xiyu','dunhuang','mathura']){
 assert.match(mesh.paths[context.active.findIndex(c=>c.id===id)],/^M[^MZ]+Z$/,id);
}
assert.equal(context.active[mesh.zones[115*936+576]-1]?.id,'east_xianbei','gap north of Yuyang');
for(const r of [...pack.regional_roads,...pack.sea_routes,...pack.archived_roads]){
 assert.equal(r.bridge_days,GameLandChart.bridges[r.id]?.length||0,r.id);
}
assert(GameLandChart.bridges['saro:gaya:land']?.length);
assert(GameLandChart.bridges['dunxun:ksetra:sea']?.length);
assert([...mesh.areas.values()].every(a=>a>0));
assert.equal(base.areas.size,142);
assert.equal(mesh.areas.size,196);
console.log('World campaign: 37 coastal reaches, 152 directional routes, 196 districts');
