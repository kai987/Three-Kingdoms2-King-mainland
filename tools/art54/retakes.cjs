'use strict';
// Only regroup candidates, never rotate or mirror a painted head.
const fs=require('node:fs');
const {base,dir,docs,make,old}=require('./plan.cjs');
const {collect,first,retakes,hasFace}=require('./results.cjs');
const faces=require('./faces.cjs');
async function main(){
 const {rows,missing}=collect(),pages=retakes(),pending=new Set(),prefix=process.argv[2];
 if(!prefix||!/^[a-z]$/.test(prefix)||Object.keys({...first,...pages}).some(n=>n.startsWith(prefix)))throw Error('Give an unused letter for this round.');
 for(const [k,p] of Object.entries(pages))if(!fs.existsSync(dir+'scores/'+k+'.json'))p.ids.forEach(i=>pending.add(i));
 const order=missing.filter(i=>!pending.has(i)&&(!process.argv[3]||rows[i][0].source.slice(0,4)<=process.argv[3]));
 const gaps=order.filter(i=>rows[i].at(-1).reason==='edge');
 const pose=order.filter(i=>rows[i].at(-1).reason==='angle');
 const g=i=>{
   const side=old(i).readUInt16LE(26)&16383;
   if(side>620)return 1;
   if(side>417)return 2;
   if(hasFace(i)||side>310||rows[i].length>1||types(i)==='other')return 3;
   return 4;
 };
 const types=i=>hasFace(i)?'face':gaps.includes(i)?'edge':pose.includes(i)?'angle':'other';
 const next={};
 for(const grid of [4,3,2,1]){
   const ids=order.filter(i=>g(i)===grid).sort((a,b)=>types(a).localeCompare(types(b))||a-b);
   while(ids.length){
     const group=ids.splice(0,grid**2),name=prefix+String(Object.keys(next).length+1).padStart(3,'0');
     const page={grid,ids:group};
     next[name]=page;
     await make(name,page);await faces.make(name,page);
   }
 }
 fs.writeFileSync(docs+'retakes.json',JSON.stringify({...pages,...next},null,1)+'\n');
 console.log(JSON.stringify(next));
}
main().catch(e=>{console.error(e);process.exitCode=1});
