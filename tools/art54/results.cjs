'use strict';
const fs=require('node:fs'),{dir,docs,range}=require('./plan.cjs');
const load=p=>JSON.parse(fs.readFileSync(p+'.json'));
const first=load(docs+'first');
const framing=load(docs+'first-framing');
const retakes=()=>fs.existsSync(docs+'retakes.json')?load(docs+'retakes'):{};
const hasFace=i=>!!require('./faces.json')[i];
function collect() {
 const rows={},sheets={},pages={...first,...retakes()};
 const decisions=fs.existsSync(docs+'review.json')?load(docs+'review'):{};
 for(const [key,page] of Object.entries(pages)){
  if(!fs.existsSync(dir+'scores/'+key+'.json'))continue;
  const cells=load(dir+'scores/'+key),cut=load(dir+'cuts/'+key);
  sheets[key]={...cut,cells};
  for(const [source,r] of Object.entries(cells)){
    const i=r.id;
    if(!rows[i])rows[i]=[];
    if(framing[key]?.cells[source]?.reason?.includes('angle'))r.reason='angle';
    if(hasFace(i)&&!load(dir+'raw/'+key).refs.some(p=>p.includes('/face-')))r.reason='cover';
    // Inspect narrow margins again after repainting the first candidate.
    if(!r.reason&&first[key]&&r.gap/r.side<.035)r.reason='margin';
    if(decisions[source]) {
      const {reject,note,allowCoverLikeness}=decisions[source];
      if(reject)r.reason=reject;
      if(allowCoverLikeness&&note&&r.reason==='match'&&hasFace(i))delete r.reason;
      if(note)r.note=note;
    }
    rows[i].push({source,...r});
  }
 }
 const selected={},missing=[];
 for(const i of range){
   const choices=(rows[i]||[]).filter(r=>!r.reason);
   const found=choices.find(t=>decisions[t.source]?.prefer)||choices[0];
   if(found)selected[i]=found;
   else if(rows[i])missing.push(i);
 }
 return {selected,missing,sheets,rows};
}
module.exports={first,retakes,hasFace,collect};
if(require.main===module){
 const {selected,missing,sheets,rows}=collect();
 const distribution={};
 for(const i of missing) {
   const key=rows[i].at(-1).reason;
   distribution[key]=(distribution[key]||0)+1;
 }
 console.log({sheets:Object.keys(sheets).length,checked:Object.keys(rows).length,ok:Object.keys(selected).length,rework:missing.length,distribution});
}
