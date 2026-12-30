// Validate each scenario using the same registered city sites as the map.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const root=__dirname+'/../../../game/';
require(root+'map-relief.js');
require(root+'map-registration.js');
const R=require(root+'map-realms.js'),get=R.geography(GameMapRelief);
const report={};
for(const file of fs.readdirSync(root+'data/campaigns').filter(f=>/^\d.*\.json$/.test(f))){
 const c=require(root+'data/campaigns/'+file);
 const active=new Set(c.active_cities);
 const sites=c.cities.filter(s=>active.has(s.id)).map(s=>[s.id,...GameMapRegistration.position(s)]);
 const mesh=get(sites,c.world);
 assert.equal(get(structuredClone(sites),c.world).areas,mesh.areas);
 const areas=[...mesh.areas.values()];
 assert.equal(areas.length,active.size);
 assert.ok(areas.every(a=>a>0),file);
 report[file]={cities:areas.length,min:Math.min(...areas),max:Math.max(...areas),total:areas.reduce((a,b)=>a+b,0)};
}
assert.equal(Object.keys(report).length,29);
console.log(JSON.stringify(report,null,2));
