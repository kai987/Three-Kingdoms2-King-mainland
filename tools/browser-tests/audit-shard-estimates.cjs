// Fit on the first three passing full runs; report later runs out of sample.
'use strict';
const fs=require('node:fs'), zlib=require('node:zlib'), {execFileSync}=require('node:child_process');
const assert=require('node:assert/strict');
const {partition, PROJECTS}=require('./case-shards.cjs');
const [mode,controlSha,...files]=process.argv.slice(2);
if(!['fit-touch','assess'].includes(mode)||files.length<3)throw Error('Expected mode, control SHA and three training receipts, optionally followed by evaluation receipts');
const old=JSON.parse(execFileSync('git',['show',controlSha+':tools/browser-tests/case-durations.json']));
const data=files.map(f=>JSON.parse(zlib.gunzipSync(fs.readFileSync(f))));
const baseline=structuredClone(old), trained=data.slice(0,3);
const median3=a=>a.sort((x,y)=>x-y)[1];
const analysis=[];
for(const project of PROJECTS){
  const rows=data.map(run=>run.browser.cases.filter(c=>c.project===project));
  const expected=Object.keys(old.projects[project]).sort();
  const estimates=Object.fromEntries(expected.map(id=>[id,median3(rows.slice(0,3).map(r=>r.find(c=>c.id===id).duration_ms))]));
  for(const [i,cases] of rows.entries()){
    assert.deepEqual(cases.map(c=>c.id).sort(),expected);
    assert(cases.every(c=>c.duration_ms>0));
    const score=byId=>{
      const bins=partition(cases,project,{baseline:{...old, projects:{...old.projects,[project]:byId}}});
      return {mae_ms:cases.reduce((n,c)=>n+Math.abs(c.duration_ms-byId[c.id]),0)/cases.length,
        max_assigned_case_ms:Math.max(...bins.map(b=>b.cases.reduce((n,c)=>n+c.duration_ms,0)))};
    };
    analysis.push({run:data[i].run_id,project,old:score(old.projects[project]),refit:score(estimates)});
  }
  if(project==='touch-chromium')baseline.projects[project]=estimates;
}
baseline.source={'desktop-chromium':old.source,'touch-chromium':{run_ids:trained.map(r=>r.run_id),
  commits:trained.map(r=>r.workflow.sha),basis:'Per-case median on the touch Chromium project in three passing full runs.'}};
console.log(JSON.stringify(mode==='fit-touch'?baseline:analysis,null,2));
