'use strict';
// Optional offline lineage check. Keep the native originals outside the game branch.
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
const {execFileSync}=require('node:child_process'),{createHash}=require('node:crypto');
const {scenes}=require('../../docs/verification/event-oils/manifest.json');
const original='c59b973af2e3fcbd71336ef672717dbcafeef453:game/assets/event-scenes/';
const dir=process.argv[2]||'build/event-oils/raw';
const git=(...args)=>execFileSync('git',args,{maxBuffer:8*1024**2});
const hash=b=>createHash('sha256').update(b).digest('hex');
const small=b=>sharp(b).resize(42,14,{fit:'fill'}).removeAlpha().raw().toBuffer();
(async()=>{
 const rows=fs.readFileSync('docs/verification/event-oils/provenance.tsv','utf8').trimEnd().split('\n').slice(1).map(line=>line.split('\t'));
 assert.deepEqual(rows.map(row=>row[0]),Object.keys(scenes).sort());
 const counts={};let max=0;
 for(const [id,method,before,score,blob] of rows){
  const file=dir+'/'+id+'.png',png=fs.readFileSync(file);
  assert.equal(hash(png),scenes[id].source,id);
  assert.equal(git('hash-object',file).toString().trim(),blob,id);
  counts[method]=(counts[method]||0)+1;
  if(method==='new'){assert(!before&&!score);continue}
  const old=git('cat-file','blob',original+id+'.webp');
  assert.equal(hash(old),before,id);
  if(method!=='native')continue;
  const a=await small(png),b=await small(old);
  const value=a.reduce((sum,p,i)=>sum+Math.abs(p-b[i]),0)/a.length;
  assert(value<12&&+value.toFixed(3)===Number(score),id+' '+value);
  max=Math.max(max,value);
 }
 console.log(counts,'max retained MAE',max.toFixed(3));
})().catch(error=>{console.error(error);process.exitCode=1});
