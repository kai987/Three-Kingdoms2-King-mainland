'use strict';
const assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const root=__dirname+'/../../../game/';
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'map-river-curves','project-map','map-geo-bridges','map-extent','map-administration','map-rim-districts','map-rim-data','map-rim','map-gis-data','map-gis','map-chronology'])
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
const {createHash}=require('node:crypto');
const R=require(process.argv[2]?require('node:path').resolve(process.argv[2]):root+'map-realms.js');
const realms=R.create(GameMapRelief);
const world={projection:'eqc',...GameMapRim.bounds};
function checksum(active,mesh){
 const {grid,zones,paths,edges,outer,provincePath,areas}=mesh;
 const ids=active.map(c=>c.id);
 return createHash('sha256').update(JSON.stringify([ids,grid.width,grid.height,grid.ox,grid.oy,paths,
  edges,outer,provincePath,ids.map(id=>areas.get(id))])).update(grid.costs).update(zones).digest('hex');
}
function misses(active,mesh){
 const {grid,zones}=mesh;
 return active.filter((c,i)=>{
  const [x,y]=mesh.survey?mesh.survey[i].slice(1):GameMapRegistration.position(c);
  const p=Math.floor((y-(grid.oy||0))/grid.step)*grid.width+Math.floor((x-(grid.ox||0))/grid.step);
  return zones[p]!==i+1;
 }).length;
}
console.log('file,common,full,unmatched,pathDiff,areaDiff,colourDiff,coreMiss,fullMiss,coreDunhuang,fullDunhuang,coreJiangxia,fullJiangxia,fullSHA256');
const reference=process.argv[2]?null:require('node:fs').readFileSync(__dirname+'/before.csv','utf8').trim().split('\n').slice(1);
let count=0;
for(const folder of ['campaigns','supplements']){
 for(const file of require(root+'data/'+folder+'/index.json').catalogs){
  const base=require(root+'data/'+file),active=new Set(base.active_cities);
  const core=base.cities.filter(c=>active.has(c.id)),full=core.concat(pack.cities);
  function read(active,expanded){
   GameMapChronology.select(base,expanded);
   const context={active,world,position:GameMapRegistration.position};
   const mesh=realms.districts(context);
   assert.ok(mesh===realms.districts(context));
   return {mesh,miss:misses(active,mesh),colours:R.districtColours(mesh)};
  }
  const a=read(core,false),b=read(full,true),indices=new Map(full.map(({id},i)=>[id,i]));
  let missing=0,paths=0,areas=0,colours=0;
  core.forEach(({id},i)=>{
   const j=indices.get(id);
   if(j==null||!a.mesh.paths[i]||!b.mesh.paths[j])missing++;
   if(a.mesh.paths[i]!==b.mesh.paths[j])paths++;
   if(a.mesh.areas.get(id)!==b.mesh.areas.get(id))areas++;
   if(a.colours[i]!==b.colours[j])colours++;
  });
  const row=[file,core.length,full.length,missing,paths,areas,colours,a.miss,b.miss,
   ...['dunhuang','jiangxia'].flatMap(id=>[a.mesh.areas.get(id),b.mesh.areas.get(id)]),checksum(full,b.mesh)];
  console.log(row.join(','));
  if(reference){
   const old=reference[count].split(',');
   assert.deepEqual(row.slice(0,3).map(String),old.slice(0,3));
   assert.deepEqual(row.slice(3,9),[0,0,0,0,0,0],file);
   assert.equal(row.at(-1),old.at(-1),file);
  }
  count++;
 }
}
assert.equal(count,30);
if(reference)assert.equal(count,reference.length);
