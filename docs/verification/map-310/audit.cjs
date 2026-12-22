// Independently run the identical measurement code on two sets of game modules.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const b='build/m310/';
const run=dir=>JSON.parse(execFileSync(process.execPath,['-e',
 "const {survey}=require('./tests/test_remake_map_surface.cjs');console.log(JSON.stringify(survey(process.argv[1])))",path.resolve(dir)]));
const prior=run(b+'prior/game'),current=run('game');
fs.writeFileSync(b+'prior.json',JSON.stringify(prior)+'\n');
fs.writeFileSync(b+'current.json',JSON.stringify(current)+'\n');
assert.equal(prior.length,current.length);
const points=new Map(),pairs=[];
for(const [i,{cells,areaDiff,...measured}] of current.entries()){
 const {cells:before,areaDiff:diff,...original}=prior[i];
 assert.deepEqual(measured,original);
 assert.equal(cells.length,0);
 assert.equal(areaDiff.length,0);
 for(const [p,,expected] of before){
  if(points.has(p))assert.equal(expected,points.get(p));
  points.set(p,expected);
 }
 pairs.push({...measured,priorErrors:before.length,changedAreas:diff.length,remaining:cells.length});
}
const sample=prior.find(s=>s.id==='208-10/full');
assert.equal(points.size,sample.cells.length);
const repairs=sample.areaDiff.map(([id,before,after])=>{
 const group=sample.cells.filter(([,key])=>key===id);
 return {id,before,after,type:group[0][2],cells:group.map(r=>r[0])};
});
assert.equal(points.size,44);
console.log(JSON.stringify({pairs,repairs},null,2));
