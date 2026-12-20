// Test the actual player survey, including projected reverse and composite legs.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const root=__dirname+'/../game/';
const html=fs.readFileSync(root+'index.html','utf8');
let last=-1;
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart',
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
from remake.world_campaign import additions
with open('game/data/campaigns/208-10.json',encoding='utf-8') as f:
    print(json.dumps(additions(json.load(f))))
`],{cwd:root+'..'}));
reg.registerWorld(pack);
GameMapExtent.select(true);
const chart=GameMapRegistration;
const rows=[...data.cities,...pack.cities],byId=new Map(rows.map(c=>[c.id,chart.position(c)]));
for(const r of [...pack.regional_roads,...pack.sea_routes]){
 for(const reverse of [false,true]){
  let p=byId.get(reverse?r.to:r.from);
  for(const part of reverse?r.draw.slice().reverse():r.draw){
   const pts=reverse?part.points.slice().reverse():part.points;
   const d=chart.path('M'+pts.map(p=>p.join(' ')).join('L'));
   const path=d.slice(1).split('L').map(s=>s.split(' ').map(Number));
   assert.deepEqual(p,path[0],r.id);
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
assert.equal(mesh.paths.length,175);
const population=people.prepare(context);
for(const site of pack.cities){
 assert.match(mesh.paths[context.active.indexOf(site)],/^M.+Z$/);
 assert(population.byId.get(site.id).area>0);
}
const base=realms.districts({...context,active:context.active.filter(c=>!c.world_site)});
assert.equal(base.zones,mesh.zones);
assert.equal(base.areas.size,142);
assert.equal(mesh.areas.size,175);
console.log('World campaign: 37 coastal reaches, 84 directional routes, 175 districts');
