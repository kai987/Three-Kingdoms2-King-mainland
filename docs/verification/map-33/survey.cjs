'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),cp=require('node:child_process');
function read(name,old){
 const file='game/'+name+'.js';
 const s=old?cp.execFileSync('git',['show','500c99fb:'+file],{encoding:'utf8'}):fs.readFileSync(file,'utf8');
 return JSON.parse(s.slice(s.indexOf('=')+1).trim().replace(/;$/,''));
}
const before=read('map-geography',true),after=read('map-geography');
for(const k of ['cities','paths','anchors','divides','table'])assert.deepEqual(after[k],before[k],k);
for(const k of ['paths','frontier','bridges'])assert.deepEqual(read('land-chart')[k],read('land-chart',true)[k],k);
const wet=g=>new Set(g.water.flatMap(([i,n])=>Array.from({length:n},(_,j)=>i+j)));
const one=wet(before),two=wet(after);
const diff=(a,b)=>[...a].filter(i=>!b.has(i)).map(i=>[2*(i%676),2*Math.floor(i/676)]);
const removed=diff(one,two),added=diff(two,one);
for(const [x,y] of [...removed,...added])assert(x>=618&&x<=650&&y>=376&&y<=436,[x,y].join());
const spans=old=>Object.values(read('map-geo-bridges',old).bridges);
const lost=(a,b)=>a.filter(p=>!b.some(q=>p.d===q.d)).map(p=>p.center);
const old=spans(true),now=spans(false);
const gone=lost(old,now),built=lost(now,old);
assert.deepEqual(gone,[[637.09,414.92],[641.64,406.6]]);
assert.deepEqual(built,[[643.9,403.96]]);
console.log(JSON.stringify({cityCount:Object.keys(after.cities).length,paths:Object.keys(after.paths).length,removed,added,bridges:{unchanged:old.length-gone.length,gone,built}},null,1));
