// Replay full, successful runs. Historical data is read as JSON only.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {gunzipSync} = require('node:zlib');
const {createHash} = require('node:crypto');
const {PROJECTS,partition} = require('../../../tools/browser-tests/case-shards.cjs');
const file = 'tools/browser-tests/full-case-durations.json';
const previous = JSON.parse(execFileSync('git',['show','00cf16640e0a187a266b17171dc8f02b94ef8b95:'+file]));
const inputs = [51447276865,51452493706,51594034849,51666623143,51687030460];
const runs = inputs.map(id=>{
 const raw=gunzipSync(fs.readFileSync(__dirname+'/'+id+'.json.gz'),{maxOutputLength:1024*1024});
 assert.equal(createHash('sha256').update(raw).digest('hex'),require('./receipts.json')[id]);
 const run=JSON.parse(raw);
 assert.equal(run.shards.length,8);
 assert.equal(run.coverage,'every selected case exactly once per device');
 assert.equal(run.cases.length,run.selected_cases*2);
 assert(run.cases.every(c=>c.attempts.length===1 && c.attempts[0].status==='passed' && c.duration_ms>0));
 return run;
});
const next=structuredClone(previous);
const oldPeak=runs.map(()=>0),newPeak=runs.map(()=>0);
for(const project of PROJECTS){
 const rows=runs.map(run=>run.cases.filter(c=>c.project===project));
 const weights=next.projects[project];
 for(const cases of rows.slice(0,3))assert.deepEqual(cases.map(c=>c.id).sort(),Object.keys(weights).sort());
 for(const id of Object.keys(weights)){
  weights[id]=rows.slice(0,3).map(cases=>cases.find(c=>c.id===id).duration_ms).sort((a,b)=>a-b)[1];
 }
 next.source[project]={run_ids:inputs.slice(0,3),commits:runs.slice(0,3).map(run=>run.commit),
  basis:'Per-case median from three complete two-worker runs with no retries.'};
 for(const [i,cases] of rows.entries()){
  assert.equal(cases.length,runs[i].selected_cases);
  const score=baseline=>{
   const bins=partition(cases,project,{baseline});
   assert.deepEqual(bins.flatMap(b=>b.cases.map(c=>c.id)).sort(),cases.map(c=>c.id).sort());
   return Math.max(...bins.map(b=>b.cases.reduce((ms,c)=>ms+c.duration_ms,0)));
  };
  const a=score(previous),b=score(next);
  console.log(inputs[i],project,cases.length,a,b,cases.filter(c=>!weights[c.id]).map(c=>c.id).join(',')||'-');
  oldPeak[i]=Math.max(oldPeak[i],a);
  newPeak[i]=Math.max(newPeak[i],b);
 }
}
const average=arr=>(arr[3]+arr[4])/2;
console.log('Held-out peak case sums, mean ms:',average(oldPeak),average(newPeak));
if(average(newPeak)<average(oldPeak)&&process.argv[2]==='--apply')fs.writeFileSync(file,JSON.stringify(next,null,2)+'\n');
