'use strict';
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const root=process.argv[2]||path.join(__dirname,'final');
const read=name=>JSON.parse(fs.readFileSync(path.join(root,name+'.json')));
const sum=a=>a.reduce((x,y)=>x+y,0);
const fmt=x=>x.toFixed(1);
const sorted=a=>[...a].sort((x,y)=>x-y);
const median=a=>(sorted(a)[(a.length-1)>>1]+sorted(a)[a.length>>1])/2;
const p95=a=>sorted(a)[Math.ceil(a.length*.95)-1];
for(const size of ['desktop','mobile']){
 const {browser,stats,results}=read(size);
 console.log(size,browser,JSON.stringify(stats));
 assert.equal(stats.paints,1);assert.equal(stats.decodes,1);
 for(const kind of ['pan','zoom','edge']){
  const samples=results.filter(s=>s.kind===kind);
  for(const s of samples){
   assert.deepEqual(s.size,samples[0].size);assert.deepEqual(s.camera,samples[0].camera);
   assert.equal(s.cost.length,s.times.length);
   if(s.transforms&&s.version==='new'){
    assert.equal(s.transforms.length,s.times.length);
    assert(s.transforms.every(Boolean));assert(s.commits.every(n=>n<=1));
   }
  }
 }
 for(const version of ['old','new']){
  const rows=results.filter(s=>s.version===version);
  for(const kind of ['pan','zoom','edge']){
   const samples=rows.filter(s=>s.kind===kind);
   assert.equal(samples.length,2);
   const times=samples.flatMap(s=>s.times);
   const settle=samples.map(s=>s.settled).filter(Number.isFinite);
   console.log(version,kind,times.length,'frames',fmt(1000*times.length/sum(times)),'fps, p95',fmt(p95(times)),'ms, end to next frame',settle.map(fmt).join('/')||'n/a');
  }
  for(const id of ['#map-realm-colour','#map-roads']){
   const times=rows.flatMap(s=>s.layers||[]).filter(s=>s.id===id).map(s=>s.ms);
   assert.equal(times.length,12);
   console.log(version,id,'median',fmt(median(times)),'p95',fmt(p95(times)),'ms');
  }
 }
 const file=size==='desktop'?'desktop-qa':'touch-qa';
 if(fs.existsSync(path.join(root,file+'.json'))){
  const {timings}=read(file);
  for(const ver of ['3.26','4.0']){
   const times=timings.filter(s=>s.version===ver).map(s=>s.ms);
   assert.equal(times.length,2);
   console.log(ver,'city click ms',times.map(fmt).join('/'),'median',fmt(median(times)));
  }
 }
}
