'use strict';
const assert=require('node:assert/strict');
const hash=scene=>require('node:crypto').createHash('sha256').update(JSON.stringify(scene)).digest('hex');
require('../../../game/map-gis-data.js');
require('../../../game/map-gis.js');
globalThis.GameMapExtent={active:true,inverse:p=>p,equalArea:(x,y)=>[x,y]};
globalThis.GameMapGeography={cities:{}};
globalThis.GameHarbours={symbols:'ports'};
const base={layout:()=>({}),sourcePosition:c=>c.position};
const data=GameGISData;
const stamps={};
for(const [date,e] of Object.entries(data.dates)){
 const gis=GameGIS.register(base,date,true).gis, activeIds=new Set(Object.keys(e.sites));
 const live=data.voyages.filter(v=>activeIds.has(v.from)&&activeIds.has(v.to));
 const input={activeIds,riverLines:live.filter(v=>v.group==='river'),seaRoutes:live.filter(v=>v.group!=='river'),discoveredIds:new Set()};
 const ref=gis.scene(input);
 stamps[date]=hash(ref);
 if(date!=='20810')continue;
 const start=performance.now();
 const ns=[];
 for(let round=-1;round<7;round++){
  const t=performance.now();
  for(let n=0;n<25;n++){
   const scene=gis.scene({...input,activeIds:new Set(activeIds),seaRoutes:input.seaRoutes.map(v=>({...v}))});
   assert.equal(scene.lines,ref.lines);
  }
  if(round>=0)ns.push(Math.round((performance.now()-t)*1e6/25));
 }
 const water=input.seaRoutes[0];
 for(const change of [()=>input.discoveredIds.add(water.id),()=>{water.one_way=true;},
  ()=>input.seaRoutes.shift(),()=>activeIds.delete(water.from),()=>{GameHarbours.symbols+='!';}]){
  change();
  const result=gis.scene(input);
  const fresh=GameGIS.register(base,date,true).gis.scene(input);
  assert.deepEqual(result,fresh);
  if(process.argv.includes('--check'))assert.equal(result,gis.scene(input));
 }
 delete water.one_way;
 GameHarbours.symbols='ports';
 console.log(JSON.stringify({ns}));
}
assert.equal(Object.keys(stamps).length,30);
console.log(JSON.stringify(stamps));
