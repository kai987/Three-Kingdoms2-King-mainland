'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const f of ['map-geography','map-extent','map-bridge-banks','map-bridge-fit'])require('../../../game/'+f+'.js');
const b='build/m321/',folder=process.argv[2]||'current';
const summary=JSON.parse(fs.readFileSync(b+'accepted-ramps.json'));
const rows=new Map(),stats=[];
for(const [name,changes] of Object.entries(summary)){
 const data=JSON.parse(fs.readFileSync(b+folder+'/'+name+'.json'));
 const wet=GameBridgeFit.banks(data.projection),events=changes.filter(r=>r.kind==='bend');
 for(const row of events){
  const key=JSON.stringify([data.projection,row.start,row.pair]);
  if(!rows.has(key)){
   let min=Infinity;
   for(const {a,c,b} of row.pair){
    const n=Math.ceil(40*(Math.hypot(c[0]-a[0],c[1]-a[1])+Math.hypot(b[0]-c[0],b[1]-c[1])));
    for(let j=0;j<=n;j++){
     const t=j/n;
     const [x,y]=a.map((v,i)=>(1-t)**2*v+2*t*(1-t)*c[i]+t*t*b[i]);
     for(let k=0;k<48;k++){
      const h=k*Math.PI/24,dx=Math.cos(h),dy=Math.sin(h);
      for(let i=0;i<=32&&i/32<min;i++)
       if(wet(x+dx*i/32,y+dy*i/32)){min=i/32;break}
     }
    }
   }
   assert(min>.28,JSON.stringify([name,row.start,min]));
   rows.set(key,[name,row.start.join(),row.pair[0].a.join(),row.pair.at(-1).b.join(),min===Infinity?'>1':min,row.bank?1:0]);
  }
 }
 assert(!data.trails.some(d=>/([MLQ]| )(1150\.062 361\.554|807\.871 199\.842)([MLQ]|$)/.test(d)),name);
 stats.push(events.length);
}
console.log('首次開局\t原折點\t起點\t終點\t首次見水半徑\t調整橋頭');
for(const r of rows.values())console.log(r.join('\t'));
console.error(stats.length,stats.reduce((x,y)=>x+y,0),rows.size);
