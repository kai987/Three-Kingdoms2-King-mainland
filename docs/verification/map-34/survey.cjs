'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),cp=require('node:child_process');
function read(name,old=false){
 const file='game/'+name+'.js';
 const s=old?cp.execFileSync('git',['show','f6de92ef:'+file],{encoding:'utf8'}):fs.readFileSync(file,'utf8');
 return JSON.parse(s.slice(s.indexOf('=')+1).trim().replace(/;$/,''));
}
const before=read('map-geography',true),after=read('map-geography');
for(const k of ['cities','paths','anchors','table'])assert.deepEqual(after[k],before[k],k);
const prev=read('land-chart',true),next=read('land-chart');
const outer={};
for(const k of ['frontier','bridges']){
 const first=prev[k],last=next[k];
 assert.deepEqual(Object.keys(first).sort(),Object.keys(last).sort());
 outer[k]=Object.keys(first).filter(id=>JSON.stringify(first[id])!==JSON.stringify(last[id]));
 for(const id of outer[k]){
  if(k==='frontier')for(const i of [0,-1])assert.deepEqual(first[id].at(i),last[id].at(i));
  else assert.equal(first[id].length,last[id].length);
 }
}
assert.deepEqual(outer,{frontier:['guonei:okjeo:land/0'],bridges:['guonei:okjeo:land']});
const a={...before.paths,...prev.paths},b={...after.paths,...next.paths};
assert.deepEqual(Object.keys(a).sort(),Object.keys(b).sort());
const changed=Object.keys(a).filter(k=>JSON.stringify(a[k])!==JSON.stringify(b[k]));
for(const k of changed)for(const i of [0,-1])assert.deepEqual(a[k].at(i),b[k].at(i),k);
const wet=g=>new Set(g.water.flatMap(([i,n])=>Array.from({length:n},(_,j)=>i+j)));
const one=wet(before),two=wet(after);
const diff=(a,b)=>[...a].filter(i=>!b.has(i)).map(i=>[2*(i%676)+1,2*Math.floor(i/676)+1]);
const removed=diff(one,two),added=diff(two,one);
const spans=old=>Object.values(read('map-geo-bridges',old).bridges);
const lost=(a,b)=>a.filter(p=>!b.some(q=>p.d===q.d)).map(p=>p.center);
const old=spans(true),now=spans(false);
const gone=lost(old,now),built=lost(now,old);
const near=([x,y],cells)=>Math.min(...cells.map(([u,v])=>Math.hypot(x-u,y-v)));
const offset=Math.max(...[...gone,...built].map(p=>near(p,[...removed,...added])));
// Distinguish road resampling from the loss or addition of a crossing.
const outside=[];
for (const [points,others] of [[gone,built],[built,gone]]) {
 for (const p of points) {
  if (near(p,[...removed,...added])<=6) continue;
  const delta=near(p,others);
  assert(delta<.5,'displaced bridge outside changed area '+p);
  outside.push(delta);
 }
}
const cityCount=Object.keys(after.cities).length,paths=Object.keys(after.paths).length;
assert.equal(cityCount,160);assert.equal(paths,615);
assert.equal(old.length,368);assert.equal(now.length,363);
console.log(JSON.stringify({cityCount,paths,changedDryRuns:changed,outer,
 removed:removed.length,added:added.length,
 bridges:{unchanged:old.length-gone.length,gone,built,maxDistanceToChange:offset,outsideMaxOffset:Math.max(0,...outside),outsideCount:outside.length}},null,1));
