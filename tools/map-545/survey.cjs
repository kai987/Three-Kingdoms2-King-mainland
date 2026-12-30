// Capture the actual opening meshes. The reference survey reads the frozen chart even after deployment.
'use strict';
const fs=require('node:fs'),{execFileSync}=require('node:child_process'),assert=require('node:assert/strict');
const root=__dirname+'/../../game/',mode=process.argv[2]||'before';
const output='build/m545/'+mode+'/';
fs.mkdirSync(output,{recursive:true});
const frozen='6899ad965601f8a01f399b00d6a9af1eaa698672';
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'map-river-curves','project-map','map-geo-bridges','map-extent','map-administration','map-rim-districts','map-rim-data','map-rim','map-gis-data','map-gis','map-chronology']){
 if(mode==='before'&&['world-chart','map-rim-districts','map-administration'].includes(name)){
  const source=execFileSync('git',['show',frozen+':game/'+name+'.js'],{encoding:'utf8'});
  fs.writeFileSync(output+name+'.cjs',source);
  require(process.cwd()+'/'+output+name+'.cjs');
 }else require(root+name+'.js');
}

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
if(mode==='before')fs.writeFileSync(output+'map-realms.cjs',execFileSync('git',['show',frozen+':game/map-realms.js']));
const R=require(mode==='before'?process.cwd()+'/'+output+'map-realms.cjs':root+'map-realms.js');
const realms=R.create(GameMapRelief);
const world={projection:'eqc',...GameMapRim.bounds},catalog=[];
for(const folder of ['campaigns','supplements']){
 for(const file of require(root+'data/'+folder+'/index.json').catalogs){
  const base=require(root+'data/'+file),active=new Set(base.active_cities);
  const core=base.cities.filter(c=>active.has(c.id)),full=core.concat(pack.cities);
  function read(active,expanded){
   GameMapChronology.select(base,expanded);
   const ctx={active,world,position:GameMapRegistration.position},mesh=realms.districts(ctx);
   assert.equal(mesh,realms.districts(ctx));
   return [mesh,R.districtColours(mesh)];
  }
  const [local,colour]=read(core,false),[mesh,wide]=read(full,true);
  const {grid,zones,paths,areas}=mesh;
  const sites=full.map((c,i)=>{
   const [x,y]=mesh.survey?mesh.survey[i].slice(1):GameMapRegistration.position(c);
   assert.equal(zones[Math.floor((y-grid.oy)/2)*grid.width+Math.floor((x-grid.ox)/2)],i+1,c.id);
   if(i<core.length){
    assert.equal(local.paths[i],paths[i],c.id);
    assert.equal(local.areas.get(c.id),areas.get(c.id),c.id);
    assert.equal(colour[i],wide[i],c.id);
   }
   return {id:c.id,name:c.name,x,y,area:areas.get(c.id)};
  });
  const key=String(catalog.length);
  catalog.push({key,file,epoch:GameMapRegistration.epoch,count:core.length,sites});
  fs.writeFileSync(output+key+'.bin',Buffer.from(zones.buffer));
  if(mode!=='before'){
   const expected=fs.readFileSync('build/m545/gis'+key+'.bin');
   let misses=0;
   for(let p=0;p<zones.length;p++)if(zones[p]!==expected.readUInt16LE(p*2)){
    if(misses++<4)console.log(file,p,sites[expected.readUInt16LE(p*2)-1]?.id,'->',sites[zones[p]-1]?.id);
   }
   assert.equal(misses,0,file);
  }
  fs.writeFileSync(output+key+'.paths.json',JSON.stringify(paths));
  if(file.includes('208-10.')){
   fs.writeFileSync(output+'surface.bin',grid.costs);
  }
 }
}
assert.equal(catalog.length,30);
assert.equal(catalog.reduce((n,c)=>n+c.count,0),4270);
assert.equal(catalog.reduce((n,c)=>n+c.sites.length,0),6310);
fs.writeFileSync(output+'catalog.json',JSON.stringify(catalog));
console.log(mode,'30 openings, 6310 anchors, 4270 identical core paths, areas and colours');
