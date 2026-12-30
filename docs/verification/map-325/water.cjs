// Independent readback of the final packed art against the actual in-game
// bank lookup. This includes the entire projected footprint, not a sample.
'use strict';
const assert=require('node:assert/strict');
for(const file of ['map-registration','map-geography','project-map','map-extent','map-bridge-banks','map-bridge-fit','map-estuaries'])
 require('../../../game/'+file+'.js');
const meta=GameEstuaries;
(async()=>{
 const {data,info}=await require('sharp')('game/assets/map-estuaries.webp').raw().toBuffer({resolveWithObject:true});
 assert.equal(info.channels,4);
 assert.equal(info.width,meta.width);
 assert.equal(info.height,meta.height);
 for(const projection of ['eqc','laea']){
  const water=GameBridgeFit.banks(projection);
  let covered=0,dry=0,mismatch=0;
  const patches=[];
  const pixel=(x,y)=>4*(y*meta.width+x);
  for(const [l,t,w,h,x,y] of meta[projection]){
   let area=0;
   for(let j=0;j<h;j++)for(let i=0;i<w;i++){
    const k=pixel(x+i,y+j);
    if(!data[k+3])continue;
    const u=(l+i+.5)/meta.scale,v=(t+j+.5)/meta.scale;
    if(!water(u,v))dry++;
    if(projection==='laea'){
     const [a,b]=GameMapExtent.fromBase([u,v]).map(n=>Math.floor(n*meta.scale));
     const source=meta.eqc.find(([p,q,m,n])=>a>=p&&a<p+m&&b>=q&&b<q+n);
     assert(source);
     if(data.readUInt32LE(k)!==data.readUInt32LE(pixel(source[4]+a-source[0],source[5]+b-source[1])))mismatch++;
    }
    area++;
   }
   patches.push([l,t,area]);covered+=area;
  }
  console.log(JSON.stringify({projection,covered,dry,mismatch,patches}));
  assert.equal(dry,0);assert.equal(mismatch,0);assert(covered>0);
 }
})().catch(e=>{console.error(e);process.exitCode=1});
