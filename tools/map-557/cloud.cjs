// Two procedural atmospheric sprites. Density is advected along curved bands.
// Bake noise and self-shadow once. No canvas readback or filtering on the map.
'use strict';
const sharp=require('sharp');
sharp.concurrency(1);
const size=768,clamp=v=>Math.min(1,Math.max(0,v));
const smooth=v=>(v=clamp(v),v*v*(3-2*v));
let seed=557;
const table=Float32Array.from({length:65536},()=>
 (seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
const sample=(x,y)=>table[(x&255)+((y&255)<<8)];
function noise(x,y){
 const a=Math.floor(x),b=Math.floor(y),u=smooth(x-a),v=smooth(y-b);
 return (1-v)*((1-u)*sample(a,b)+u*sample(a+1,b))+v*((1-u)*sample(a,b+1)+u*sample(a+1,b+1));
}
function clouds(x,y){
 let n=0;
 for(let f=1;f<100;f*=2.08)n+=(noise(x*f,y*f)-.5)/f**.77;
 return n;
}
async function paint(high){
 const volume=new Float32Array(size*size),rgba=Buffer.alloc(size*size*4);
 for(let i=0;i<volume.length;i++){
  const x=(i%size+.5)*2/size-1,y=(Math.floor(i/size)+.5)*2/size-1;
  const r=Math.hypot(x,y);
  if(r>=1)continue;
  const cells=clouds(x*14+1,y*14+92);
  const t=Math.atan2(y,x)-6.1*Math.log1p(r*1.85)+.34*cells;
  const u=r*Math.cos(t),v=r*Math.sin(t),outer=clouds(3*u,3*v+8);
  const bands=Math.sin(3*t+outer*3)+.46*Math.cos(7*t+outer*2);
  const core=Math.exp(-4*r),edge=smooth((1-r)*4);
  const eye=smooth((r-.055+.009*cells)*65);
  const local=high?clouds(u*9+21,v*9):cells;
  const plume=.23*bands+outer*.5+local*.54;
  const body=high?.25+.75*core-.62*r+plume*.71:1.17*core+.47-.97*r+plume;
  volume[i]=edge*eye*smooth(body+.06);
 }
 for(let i=size*5;i<volume.length-size*5;i++){
  const v=volume[i],shade=volume[i+3*size+2]-volume[i-3*size-2];
  const light=clamp(.38+v*.6+shade*.56);
  rgba[4*i]=158+97*light;
  rgba[4*i+1]=182+72*light;
  rgba[4*i+2]=198+53*light;
  rgba[4*i+3]=Math.round(255*(high?.74:.96)*v);
 }
 await sharp(rgba,{raw:{width:size,height:size,channels:4}}).webp({quality:90,alphaQuality:86})
  .toFile('game/assets/storm-'+(high?'cirrus':'bands')+'.webp');
}
paint(false).then(()=>paint(true));
