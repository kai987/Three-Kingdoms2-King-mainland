// Only the private sprite exporter changed in render_regional_map.cjs.
// Confirm unchanged executable paint, every other input and every output
// before updating provenance of the two callers that import only paint.
'use strict';
const fs=require('fs'),assert=require('assert/strict'),cp=require('child_process');
const base='566376c7276b574b39bd357c162b832aa5921c8b';
const old=f=>cp.execFileSync('git',['show',base+':game/'+f],{maxBuffer:8*1024*1024});
const read=f=>fs.readFileSync('game/'+f);
const hash=b=>require('crypto').createHash('sha256').update(b).digest('hex');
const renderer='render_regional_map.cjs',before=old(renderer),now=read(renderer);
const paint=require('../../../game/render_regional_map.cjs').paint.toString();
assert(before.toString().includes(paint));
assert.equal(before.toString().split('// Crop the transparent sprite sheet')[0],now.toString().split('// Keep the outpost')[0]);
assert.equal(before.toString().slice(before.toString().indexOf('module.exports={paint}')),now.toString().slice(now.toString().indexOf('module.exports={paint}')));
console.log('unchanged paint',hash(paint));
for(const [name,caller] of [['extent','render_extent.cjs'],['canal-render','render_canals.cjs']]){
 const file='map-source/'+name+'.json';
 const original=old(file);
 assert(read(caller).toString().includes("const {paint}=require('./render_regional_map.cjs')"));
 const doc=JSON.parse(original);
 for(const [f,expected] of Object.entries(doc.inputs))assert.equal(hash(f===renderer?before:read(f)),expected,f);
 for(const [f,expected] of Object.entries(doc.outputs))assert.equal(hash(read(f)),expected,f);
 doc.inputs[renderer]=hash(now);
 const updated=Buffer.from(original.toString().replace(hash(before),hash(now)));
 assert.deepEqual(JSON.parse(updated),doc);
 if(process.argv.includes('--write')&&original.equals(read(file)))fs.writeFileSync('game/'+file,updated);
 assert(updated.equals(read(file)));
 console.log(name,Object.keys(doc.inputs).length,'inputs',Object.keys(doc.outputs).length,'unchanged outputs');
}
