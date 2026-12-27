const path=require('node:path');
const planner=require(path.resolve('tools/browser-tests/case-shards.cjs'));
const ids=[52083135956,52085255147,52092209648,52107404482];
const old=require('./ci13-weights.json');
const data=ids.map(id=>require('./'+id+'/browser.json'));
const serial=new Set(['facilities','command-books','order-confirmation-allocation']);
const normal=r=>r.duration_ms*(r.shard===5&&!serial.has(r.id)?1.25:1);
const median=values=>values.sort((x,y)=>x-y)[1];
for(const project of planner.PROJECTS){
 const runs=data.map(r=>r.cases.filter(c=>c.project===project));
 for(let i=0;i<runs.length;i++){
  const others=runs.filter((_,j)=>j!==i);
  const rows=runs[i],byId=Object.fromEntries(rows.map(r=>[r.id,r]));
  const baseline=structuredClone(old);
  const estimates=Object.fromEntries(rows.map(r=>[r.id,Math.round(median(others.map(t=>normal(t.find(c=>c.id===r.id)))))]));
  const bins=planner.partition(rows,project,{baseline:old});
  baseline.projects[project]=estimates;
  const test=planner.partition(rows,project,{baseline});
  function predict(group){
   return group.map(b=>Math.round(b.cases.reduce((s,c)=>s+normal(byId[c.id])*(b.workers===1&&!serial.has(c.id)?0.8:1),0)/1000/b.workers))
  }
  console.log(project,ids[i],Math.max(...predict(bins)),Math.max(...predict(test)),predict(bins),predict(test));
 }
}
