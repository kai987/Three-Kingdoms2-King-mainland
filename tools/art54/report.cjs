'use strict';
// All numbers below are derived from actual selected frames and review scores.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {base,docs}=require('./plan.cjs');
const read=k=>JSON.parse(fs.readFileSync(docs+k+'.json'));
const first=read('first'),pages={...first,...read('retakes')};
const all=Object.values(read('sheets')).flatMap(s=>Object.values(s.cells));
const items=Object.values(read('installed')),refs=read('references'),audit=read('audit');
const count=(arr,f)=>arr.reduce((acc,t)=>{const key=f(t);acc[key]=(acc[key]||0)+1;return acc},{});
const limits=f=>[Math.min(...items.map(f)),Math.max(...items.map(f))];
const initial=Object.keys(require('./covers.json')).filter(i=>!refs[i]).map(i=>[Number(i),base[i].name]);
const unique=arr=>new Set(arr).size;
const prior=require('../../docs/verification/art39/report.json').pairs;
const flagged=prior.flatMap(({a,b,kin})=>audit.review.filter(([i,j])=>a===i&&b===j||a===j&&b===i).map(([i,j,score])=>({i,j,kin,score})));
const summary={
 officers:unique(items.map(t=>t.key)),versions:count(items,t=>t.group),
 comparedCovers:unique(Object.values(refs).map(r=>r.path)),referenced:items.filter(t=>t.cover).length,
 referencedPeople:unique(items.filter(t=>t.cover).map(t=>t.key)),unconfirmedCandidates:initial,
 sheets:Object.keys(pages).length,initialSheets:Object.keys(first).length,
 layout:count(Object.values(pages),t=>t.grid),candidates:all.length,
 firstFraming:Object.values(read('first-framing')).reduce((a,t)=>a+Object.keys(t.cells).length,0),
 results:count(all,t=>t.reason||'eligible'),chosen:items.length,
 firstChoice:items.filter(t=>first[t.source.split('-')[0]]).length,
 size:limits(t=>t.side),direction:count(items,t=>t.direction),
 passes:count(items,t=>t.passes),yaw:limits(t=>t.yaw),pitch:limits(t=>t.pitch),
 nearTarget:items.filter(t=>t.gap>=t.side*.05&&t.gap<=t.side*.1).length,
 header:limits(t=>t.gap/t.side),same:limits(t=>t.match),belowThreshold:items.filter(t=>t.match<.55).map(t=>t.id),
 differentPairs:audit.checked,alerts:audit.review.length,samples:audit.review.filter(t=>t[2]>=.9).length,
 agePairs:audit.same.length,previousPairs:prior.length,previousAboveThreshold:flagged
};
assert.equal(summary.differentPairs,items.length*(audit.measured-items.length)+items.length*(items.length-1)/2-summary.agePairs);
const file=docs+'summary.json';
if(process.argv.includes('--record'))fs.writeFileSync(file,JSON.stringify(summary,null,1)+'\n');
else assert.deepEqual(read('summary'),summary);
console.log(summary);
