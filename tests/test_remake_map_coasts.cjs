// A displayed trunk can belong to several independently available voyages.
'use strict';
const assert=require('node:assert/strict');
for(const file of ['gis-data','survey','zhouhu','coasts','shores','ice-surfaces','survey-view'])require('../game/map-'+file+'.js');
const {reaches,visibleReaches}=GameSurveyView,{refs,lanes,quiet,islets}=GameCoasts;
const paths=Object.entries(GameGISData.paths);
const length=p=>p.slice(1).reduce((s,[x,y],i)=>s+Math.hypot(x-p[i][0],y-p[i][1]),0);
const sum=ls=>ls.reduce((s,p)=>s+length(p),0);
assert.equal(paths.length,330);
assert.equal(Object.keys(refs).length,219);
assert(quiet.includes(34)&&quiet.includes(35)&&quiet.includes(450));
assert([452,764,768].every(k=>quiet.includes(k)));
assert(islets['dunxun@98.21154,10.45']);
let directions=0;
for(const [key,[mode,ps]] of paths){
 const ref=refs[key];
 if(ref)assert.equal(new Set(ref.map(Math.abs)).size,ref.length,key);
 for(const rev of [false,true]){
  const parts=reaches(GameMapSurvey,key,mode,ps,rev),shown=visibleReaches(new Set(),key,mode,ps,rev);
  assert.equal(parts.length,shown.length,key);
  for(const [i,[kind,p]] of shown.entries()){
   const [expected,q]=parts[i];
   assert.equal(kind,expected,key);
   assert.deepEqual(p[0],q[0],key);
   assert.deepEqual(p.at(-1),q.at(-1),key);
   if(kind!=='sea'&&kind!=='explore')assert.deepEqual(p,q,key);
   else assert(ref?.length,key);
  }
  if(rev)assert.deepEqual(shown,visibleReaches(new Set(),key,mode,ps).reverse().map(([t,p])=>[t,p.slice().reverse()]),key);
  directions++;
 }
}
// Some distinct arc numbers describe exactly the same two-point link.
// Compare the complete edge union independently of the paint-id index.
const edge=(a,b)=>[a.join(','),b.join(',')].sort().join(':');
const edges=p=>p.slice(1).map((b,i)=>edge(p[i],b));
const atlasEdges=new Set(lanes.flatMap(edges));
const uniqueLanes=new Map(lanes.map(p=>[[JSON.stringify(p),JSON.stringify(p.slice().reverse())].sort()[0],p]));
assert.equal(lanes.length-uniqueLanes.size,124);
for(const reverse of [false,true]){
 const seen=new Set(),lines=[];
 for(const [k,[t,p]] of paths.slice().reverse().sort((a,b)=>Number(a[1][0]==='explore')-Number(b[1][0]==='explore'))){
  const segments=visibleReaches(seen,k,t,p,reverse);
  if(GameIceSurfaces[k])assert(segments.length,'missing ice surface '+k);
  for(const [type,q] of segments)if(type==='sea'||type==='explore'){
   assert(q.length>1&&length(q)>0,k);
   lines.push(q);
  }
 }
 assert.equal(seen.size,uniqueLanes.size);
 const drawn=lines.flatMap(edges);
 assert.equal(drawn.length,atlasEdges.size);
 assert.deepEqual(new Set(drawn),atlasEdges);
 assert(Math.abs(sum([...uniqueLanes.values()])-sum(lines))<1e-6);
}
const ids=k=>new Set(refs[k].map(Math.abs));
const north='mokji:zhouhu:sea',east='gaya:zhouhu:sea';
assert.deepEqual([...ids(north)].filter(k=>ids(east).has(k)),[refs[north].at(-1)]);
assert.deepEqual(lanes[refs[north].at(-1)-1],GameGISData.paths[north][1].slice(-3));
for(const key of [north,east]){
 const [mode,ps]=GameGISData.paths[key];
 const [[,drawn]]=visibleReaches(new Set(),key,mode,ps);
 assert.deepEqual(drawn.slice(-3),ps.slice(-3));
}
const x=ids('dunxun:ksetra:sea'),y=ids('anuradhapura:dunxun:sea');
const shared=sum([...x].filter(n=>y.has(n)).map(n=>lanes[n-1]));
assert(shared>150);
console.log('directions',directions,'single-draw chains',uniqueLanes.size,'Myanmar overlap',shared.toFixed(2));
