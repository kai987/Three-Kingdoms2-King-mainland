'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const f of ['map-geography','map-extent','map-bridge-banks','map-bridge-fit'])require('../../../game/'+f+'.js');
const folder=process.argv[2]||'build/m321/confirmed';
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const angle=(v,w)=>Math.atan2(w[1]-v[1],w[0]-v[0])*180/Math.PI;
const rows=[];
for(const file of fs.readdirSync(folder).filter(n=>n.endsWith('.json')).sort()){
 const d=JSON.parse(fs.readFileSync(folder+'/'+file)),wet=GameBridgeFit.banks(d.projection),g=new Map();
 for(const [i,line] of d.trails.entries()){
  let a;
  for(const [,op,s] of line.matchAll(/([MLQ])([^MLQ]+)/g)){
   const v=s.split(' ').map(Number),b=v.slice(-2),c=op==='Q'?v.slice(0,2):null;
   if(op!=='M')for(const [p,q] of [[a,b],[b,a]]){
    if(!g.has(p.join()))g.set(p.join(),[]);
    g.get(p.join()).push({p,q,c,i});
   }
   a=b;
  }
 }
 const goals=Object.entries(d.markers);
 for(const arms of g.values()){
  if(arms.length!==2)continue;
  const [a,b]=arms,p=a.p,delta=Math.abs((angle(p,a.c||a.q)-angle(p,b.c||b.q)+540)%360-180);
  if(delta>135)continue;
  const [k,goal]=goals.reduce((x,y)=>distance(x[1].p,p)<distance(y[1].p,p)?x:y);
  let radius=Infinity;
  for(let j=0;j<=20&&!Number.isFinite(radius);j++)for(let s=0;s<24;s++){
   if(wet(p[0]+j*.05*Math.cos(Math.PI*s/12),p[1]+j*.05*Math.sin(Math.PI*s/12))){radius=j*.05;break}
  }
  rows.push([file.slice(0,-5),p.join(),k,delta.toFixed(2),radius.toFixed(2),distance(goal.p,p).toFixed(2),arms.map(e=>e.i).join(','),arms.map(e=>e.q.join()).join('/')]);
 }
}
console.log('開局\t轉折\t近城\t夾角\t岸距\t城距\t筆畫\t相鄰座標');
for(const r of rows)console.log(r.join('\t'));
const unique=t=>new Set(t.map(r=>r[1])).size;
for(const list of [rows,rows.filter(r=>r[0]==='mainland208-10-1')]){
 const free=list.filter(r=>+r[5]>1.51),coast=free.filter(r=>+r[4]<=.5);
 console.error(list.length,unique(list),'outside',free.length,unique(free),'shore',coast.length,unique(coast));
}
