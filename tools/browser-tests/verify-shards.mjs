/* Ask the pinned Playwright runner to prove that all CI shards together
 * retain every selected acceptance case exactly once for this device. */
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import scopes from './scope.cjs';
import weighted from './case-shards.cjs';

const [project,requested,...extra]=process.argv.slice(2);
assert(['desktop-chromium','touch-chromium'].includes(project),'An explicit CI device is required');
const root=fileURLToPath(new URL('../../',import.meta.url));
const runner=fileURLToPath(new URL('./run-shard.mjs',import.meta.url));
const selection=scopes.loadBrowserScope();
const count=weighted.countFor(selection);
assert(!extra.length,'usage: verify-shards.mjs device [shard]');
if(requested!==undefined){
 const index=Number(requested);
 assert(Number.isInteger(index)&&String(index)===requested&&index>=1&&index<=count,'Invalid shard number');
}
const bins=weighted.partition(selection.selectedCases,project,{count});
const expected=selection.selectedCases.map(row=>row.title).sort();
const planned=bins.flatMap(bin=>bin.cases.map(row=>row.title)).sort();
assert.deepEqual(planned,expected,'CI shards omitted or duplicated selected browser cases');
assert.equal(new Set(planned).size,planned.length,'A browser case appeared in two shards');
const collect=suites=>suites.flatMap(suite=>[
 ...(suite.specs||[]).flatMap(spec=>(spec.tests||[]).map(test=>{
  assert.equal(test.projectName,project,'A different device entered this shard');
  return spec.title;
 })),...collect(suite.suites||[])
]);
const shards=[];
// The matrix runs discovery on each job's own shard. The final gate checks
// actual executions across the entire matrix. Local audits still list all bins.
for(const bin of bins){
 if(requested!==undefined&&String(bin.index)!==requested)continue;
 const index=bin.index;
 if(!bin.cases.length){shards.push({index,titles:[],estimated_ms:0,unmeasured:[]});continue;}
 const result=spawnSync(process.execPath,[runner,project,String(index),'--list'],
  {cwd:root,env:process.env,encoding:'utf8',maxBuffer:8*1024*1024});
 assert.equal(result.status,0,result.stderr||'Playwright discovery failed');
 const report=JSON.parse(result.stdout);
 assert.equal(report.config.workers,process.env.GITHUB_ACTIONS==='true'?bin.workers:1,'Runner concurrency differs from the shard plan');
 assert.deepEqual(report.errors,[],'Playwright discovery errors cannot be ignored');
 const titles=collect(report.suites);
 assert.deepEqual([...titles].sort(),bin.cases.map(row=>row.title).sort(),'The actual runner must discover exactly its weighted bin');
 shards.push({index,titles,estimated_ms:bin.estimated_ms,unmeasured:bin.unmeasured});
}
const actual=shards.flatMap(shard=>shard.titles).sort();
assert.equal(shards.length,requested===undefined?count:1,'Invalid shard number');
if(requested===undefined)assert.deepEqual(actual,expected,'CI shards omitted or duplicated selected browser cases');
assert.equal(new Set(actual).size,actual.length,'A browser case appeared in two shards');
console.log(JSON.stringify({project,selected:expected.length,shards:shards.map(shard=>({index:shard.index,count:shard.titles.length,estimated_ms:shard.estimated_ms,unmeasured:shard.unmeasured})),discovered:actual.length,coverage:requested===undefined?'every selected case exactly once':'assigned shard only'}));
