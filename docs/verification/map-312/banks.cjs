// Visit all unit cells intersected by rendered EQC Béziers. Enumerate the
// parameter of each grid boundary, including diagonal corner grazes.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
require('../../../game/map-road-field.js');
const {water}=require('../../../game/map-road-fit.js').survey('eqc');
const base='build/m312/';
function cuts(p,q,r,times){
 const a=p-2*q+r,b=2*(q-p);
 const add=t=>{if(t>0&&t<1)times.push(t)};
 for(let x=Math.ceil(Math.min(p,q,r));x<=Math.floor(Math.max(p,q,r));x++){
  if(Math.abs(a)<1e-9){
   if(Math.abs(b)>1e-9)add((x-p)/b);
  }else{
   const det=b*b-4*a*(p-x);
   if(det<0)continue;
   add((-b+Math.sqrt(det))/(2*a));
   add((-b-Math.sqrt(det))/(2*a));
  }
 }
}
function cells(stroke){
 const seen=new Set();
 let x,y;
 for(const m of stroke.matchAll(/([MLQ])([^MLQ]+)/g)){
  const pts=m[2].split(' ').map(Number),[u,v]=pts.slice(-2);
  if(m[1]!=='M'){
   const [a,b]=m[1]==='Q'?pts:[(u+x)/2,(v+y)/2];
   const times=[0,1];
   cuts(x,a,u,times);cuts(y,b,v,times);
   times.sort((p,q)=>p-q);
   for(let j=1;j<times.length;j++){
    if(times[j]-times[j-1]<1e-9)continue;
    const t=(times[j]+times[j-1])/2,k=1-t;
    const cell=water([x*k*k+2*t*k*a+t*t*u,y*k*k+2*t*k*b+t*t*v]);
    if(cell)seen.add(cell);
   }
  }
  x=u;y=v;
 }
 return seen;
}
const boards=new Set(),miss=new Set();
for(const row of fs.readFileSync(base+'scenes.txt','utf8').trim().split('\n')){
 const [file,id]=row.split(' ');
 if(boards.has(id))continue;
 const {roads}=JSON.parse(fs.readFileSync(base+'after/'+file));
 const {b}=JSON.parse(fs.readFileSync(base+'curves/'+id+'.json'));
 assert.equal(roads.length,b.length);
 let gained=0,entered=0,old=0,current=0;
 for(let i=0;i<b.length;i++){
  const allowed=cells(roads[i]),now=cells(b[i]);
  old+=allowed.size;current+=now.size;
  for(const k of now)if(!allowed.has(k)){miss.add(k);gained++;}
  if(!allowed.size&&now.size)entered++;
 }
 console.log(file,id,{old,current,gained,entered});
 boards.add(id);
}
console.log('unmatched',miss.size,[...miss].slice(0,10));
assert.equal(miss.size,0);
