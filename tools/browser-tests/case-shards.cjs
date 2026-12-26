/* Deterministic duration-weighted partitioning; never removes selected cases.
 * Timing baselines are reviewed repository data, not downloaded executable input. */
'use strict';
const fs=require('node:fs'),path=require('node:path');
const {OPENING_CASES}=require('./scope.cjs');
const PROJECTS=Object.freeze(['desktop-chromium','touch-chromium']),COUNT=4;
const countFor=selection=>selection.full?COUNT:3;
// These full-map command sequences must run alone on their runner.
const serialCases=new Set(['facilities','command-books','order-confirmation-allocation']);
const requiresSerial=row=>serialCases.has(row.id);
// A few long, variable scenarios dominated both slow parallel jobs. Spread
// them across distinct two-worker jobs before filling by expected duration.
const longCases=new Set(['ai-deployment','liu-bei-three-visits','battle-siege']);
const BASELINE=JSON.parse(fs.readFileSync(path.join(__dirname,'case-durations.json'),'utf8'));
// Full bins use measured full-suite costs, including bins where long command
// sequences run serially. Scoped checks and the pilot keep their original model.
const FULL_BASELINE=JSON.parse(fs.readFileSync(path.join(__dirname,'full-case-durations.json'),'utf8'));
const baselineFor=count=>count===COUNT?FULL_BASELINE:BASELINE;
function validateBaseline(value){
 if(value?.schema!=='tk2-browser-duration-baseline-v1'||!value.projects||typeof value.projects!=='object'||Array.isArray(value.projects))throw Error('Unknown browser duration baseline');
 if(!Number.isSafeInteger(value.default_duration_ms)||value.default_duration_ms<1||value.default_duration_ms>3600000)throw Error('Invalid default browser duration');
 if(Object.keys(value.projects).sort().join(',')!==[...PROJECTS].sort().join(','))throw Error('Duration baseline must name both exact devices');
 for(const rows of Object.values(value.projects)){
  if(!rows||typeof rows!=='object'||Array.isArray(rows))throw Error('Invalid browser duration rows');
  for(const[id,ms]of Object.entries(rows))if(!/^[a-z][a-z0-9-]+$/.test(id)||!Number.isSafeInteger(ms)||ms<1||ms>3600000)throw Error('Invalid browser case duration');
 }
 if(value.shard_cost_multipliers!==undefined){
  const rows=value.shard_cost_multipliers;
  if(!rows||typeof rows!=='object'||Array.isArray(rows))throw Error('Invalid browser shard costs');
  for(const[project,costs]of Object.entries(rows))if(!PROJECTS.includes(project)||!Array.isArray(costs)||costs.length!==COUNT||costs.some(cost=>!Number.isSafeInteger(cost)||cost<500||cost>2000))throw Error('Invalid browser shard costs');
 }
 return value;
}
function costMultiplier(baseline,project,index){return baseline.shard_cost_multipliers?.[project]?.[index-1]??1000;}
function partition(cases,project,{count=COUNT,baseline=baselineFor(count)}={}){
 validateBaseline(baseline);
 if(!PROJECTS.includes(project)||!Number.isSafeInteger(count)||count<1||count>16)throw Error('Invalid browser shard device/count');
 if(baseline.shard_cost_multipliers?.[project]&&count!==COUNT)throw Error('Measured browser shard costs require the reviewed shard count');
 if(!Array.isArray(cases)||!cases.length||new Set(cases.map(r=>r.id)).size!==cases.length)throw Error('A shard requires unique selected cases');
 const weights=baseline.projects[project],measured=id=>Object.prototype.hasOwnProperty.call(weights,id),duration=row=>measured(row.id)?weights[row.id]:baseline.default_duration_ms;
 const full=count===COUNT;
 const bins=Array.from({length:count},(_,i)=>({index:i+1,workers:full?2:1,estimated_ms:0,cases:[],unmeasured:[]}));
 // Reserve the serial work first. Otherwise one late placement can halve the
 // capacity of a bin that was already filled assuming two workers.
 const serial=full&&cases.some(requiresSerial)?bins.at(-1):null;
 if(serial)serial.workers=1;
 // Ordinary scenarios sharing a renderer took 1.27–1.31x as long as when
 // running alone. Keep the full cost for serial-only and unmeasured cases.
 const cost=(row,bin)=>{
  const ms=duration(row)*costMultiplier(baseline,project,bin.index)/1000;
  return Math.round(bin===serial&&measured(row.id)&&!requiresSerial(row)?ms*0.8:ms);
 };
 const orderByDuration=(a,b)=>duration(b)-duration(a)||(a.id<b.id?-1:a.id>b.id?1:0);
 const ordered=[...cases].sort(orderByDuration);
 const schedule=serial?[...ordered.filter(requiresSerial),...ordered.filter(row=>!requiresSerial(row))]:ordered;
 for(const row of schedule){
  if(!/^[a-z][a-z0-9-]+$/.test(row.id)||typeof row.title!=='string'||!row.title)throw Error('Invalid selected browser case');
  // Keep the two opening batches independent. Estimated case totals remain
  // comparable with timing reports, only placement uses worker capacity.
  const candidates=full&&longCases.has(row.id)
   ?bins.filter(bin=>bin.workers===2&&!bin.cases.some(test=>longCases.has(test.id)))
   :count>1&&OPENING_CASES.includes(row.id)
   ?bins.filter(bin=>!bin.cases.some(test=>OPENING_CASES.includes(test.id))):bins;
  const finish=bin=>(bin.estimated_ms+cost(row,bin))/bin.workers;
  const next=serial&&requiresSerial(row)?serial:
   [...candidates].sort((a,b)=>finish(a)-finish(b)||a.index-b.index)[0];
  next.cases.push(row);next.estimated_ms+=cost(row,next);if(!measured(row.id))next.unmeasured.push(row.id);
 }
 // Keep discovery/replay order stable inside each bin; scheduling weights do
 // not alter what a test does or its scenario/seed/timeout.
 const order=new Map(cases.map((row,i)=>[row.id,i]));for(const bin of bins)bin.cases.sort((a,b)=>order.get(a.id)-order.get(b.id));
 return bins;
}
function grep(cases){const escape=value=>value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');return cases.length?'(?:'+cases.map(row=>'\\b'+escape(row.title)+'$').join('|')+')':'(?!)';}
function selectedShard(selection,project,index,options={}){
 const count=options.count??countFor(selection);
 if(!Number.isInteger(index)||index<1||index>count)throw Error('Invalid browser shard index');
 return partition(selection.selectedCases,project,{...options,count})[index-1];
}
module.exports={PROJECTS,COUNT,countFor,BASELINE,baselineFor,validateBaseline,costMultiplier,partition,grep,selectedShard};
