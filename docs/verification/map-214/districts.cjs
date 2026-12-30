// Reproduce the preview and compare every city with the live population model.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const game=__dirname+'/../../../game/';
require(game+'map-relief.js');
require(game+'map-registration.js');
const R=require(game+'map-realms.js'),people=require(game+'map-people.js');
const realms=R.create(GameMapRelief),baseline=require('../map-213/areas.json');
const results={};
let seen=0;
for(const file of fs.readdirSync(game+'data/campaigns').filter(f=>/^\d.*\.json$/.test(f)).sort()){
 const data=require(game+'data/campaigns/'+file),ids=new Set(data.active_cities);
 const active=data.cities.filter(c=>ids.has(c.id));
 const ctx={active,world:data.world,position:GameMapRegistration.position,realms};
 const mesh=realms.districts(ctx),colours=R.districtColours(mesh);
 const {byId}=people.prepare({...ctx,game:{cities:{}},catalog:{}});
 assert.equal(realms.districts(ctx),mesh);
 assert.equal(mesh.paths.length,ids.size);
 assert.equal(mesh.areas.size,ids.size);
 for(const {a,b} of mesh.edges)assert.notEqual(colours[a],colours[b],file+' shared border');
 for(const [i,c] of active.entries()){
  assert.match(mesh.paths[i],/^M.+Z$/);
  const [x,y]=ctx.position(c),{width,step}=mesh.grid;
  assert.equal(mesh.zones[Math.floor(y/step)*width+Math.floor(x/step)],i+1,c.id);
  const area=mesh.areas.get(c.id);
  assert.ok(Number.isSafeInteger(area)&&area>0);
  assert.equal(byId.get(c.id).area,area);
  seen++;
 }
 const values=[...mesh.areas.values()];
 const stats={cities:active.length,min:Math.min(...values),max:Math.max(...values),total:values.reduce((a,b)=>a+b,0)};
 assert.deepEqual(stats,baseline[file]);
 results[file]={...stats,sharedBorders:mesh.edges.length};
}
assert.equal(Object.keys(results).length,29);
assert.equal(seen,4053);
console.log(JSON.stringify({seen,results},null,2));
