'use strict';
const fs=require('fs'),crypto=require('crypto'),assert=require('assert/strict');
const {frames,variants}=require('../../docs/verification/map-513/result.json');
const rows=require('../../docs/verification/map-513/baseline.json');
const site=process.argv[2]||'build/m426/site';
const hash=path=>crypto.createHash('sha256').update(fs.readFileSync(path)).digest('hex');
const files=new Set();
function verify(path,expected){
 const target=site+'/'+path.slice('game/'.length);
 assert(!files.has(target));files.add(target);
 assert.equal(hash(path),expected,path);
 assert.equal(hash(target),expected,target);
}
for(const [i,row] of rows.entries()){
 assert.equal(row.id,frames[i].id);
 verify(row.src,frames[i].uhd);verify(row.small,frames[i].standard);
}
for(const {path,sha256} of variants)verify(path,sha256);
for(const key of ['0521','0952','0553','0032'])for(const folder of ['','thumb/']){
 const path='game/assets/court/rulers/imperial/'+folder+'san14-candidate-'+key+'.webp';
 verify(path,hash(path));
}
assert.equal(files.size,429);
console.log(files.size,'web assets match the assembled game and recorded covers');
