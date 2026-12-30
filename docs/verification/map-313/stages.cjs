// Recompute the same bank measurements on the old and new local roads.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const root='build/m313/';
for(const name of ['map-registration','map-geography','map-extent','map-bridge-banks','map-bridge-fit'])require('../../../game/'+name+'.js');
const get=path=>JSON.parse(fs.readFileSync(root+path));
function endpoints(paths){
 return paths.flatMap(line=>line.slice(1).split('M').map(part=>{
  const pts=part.match(/-?[0-9.]+ -?[0-9.]+/g);
  return [pts[0],pts.at(-1)];
 }));
}
const inputs=fs.readdirSync(root+'before').filter(f=>f.endsWith('.json')).sort();
assert.equal(inputs.length,90);
const cache=new Map();
fs.mkdirSync(root+'stages',{recursive:true});
for(const file of inputs){
 const a=get('before/'+file),b=get('current/'+file);
 const {trails,...reference}=a;
 const {atlas,close,trails:final,...now}=b;
 assert.deepEqual(now,reference,file);
 assert.deepEqual(endpoints(trails),endpoints(final),file);
 const key=JSON.stringify([reference.projection,reference.bridges,trails,final]);
 if(!cache.has(key)){
  const water=GameBridgeFit.banks(reference.projection);
  const marked=GameBridgeFit.registered(reference.bridges);
  const fit=lines=>GameBridgeFit.survey(lines,water,marked).map(ps=>'M'+ps.map(p=>p.map(v=>+v.toFixed(3)).join(' ')).join('L')).join('');
  const trimmed=fit(trails);
  assert.equal(fit(final)===close,true,file+' local');
  assert.equal(fit(reference.roads)===atlas,true,file+' atlas');
  cache.set(key,{trimmed,atlas,close});
 }
 const row=cache.get(key);
 assert(row.atlas===atlas&&row.close===close);
 fs.writeFileSync(root+'stages/'+file,JSON.stringify({trimmed:row.trimmed}));
 console.log(file,a.ids.length,atlas.split('M').length-1,row.trimmed.split('M').length-1,close.split('M').length-1);
}
console.log('matched',inputs.length,'distinct scenes',cache.size,'unpaired',0);
