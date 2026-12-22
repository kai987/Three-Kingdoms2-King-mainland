'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const digest=bytes=>require('node:crypto').createHash('sha256').update(bytes).digest('hex');
const receipt=JSON.parse(fs.readFileSync('game/map-source/extent.json'));
const tiles=Object.keys(receipt.outputs).filter(k=>k.startsWith('assets/map-detail/'));
assert.equal(tiles.length,52);
const changed=[],same=[];
for(const path of tiles){
 const old=digest(fs.readFileSync('build/m37/base/'+path));
 const current=digest(fs.readFileSync('game/'+path));
 assert.equal(current,receipt.outputs[path]);
 (old===current?same:changed).push(path.split('/').pop());
}
for(const projection of ['laea','eqc']){
 assert(changed.some(id=>id.startsWith(projection)));
 assert(same.some(id=>id.startsWith(projection)));
}
console.log(JSON.stringify({count:tiles.length,changed,same},null,2));
