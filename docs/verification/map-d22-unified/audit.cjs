'use strict';
// Read-only survey. Visual estimates of the center of each entire painted enclosure,
// not the gate or the central tower. Do not estimate clipped enclosures.
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
const plan=require('../../../build/d22/plan.json'),mask=fs.readFileSync('build/d22/banks.raw');
const art='art/map-d22-unified/D2-2.png';
const marks={fanyang:[425,157],qi:[941,730],wei:[78,945],shanyang:[460,1197],bohai:[621,516],beihai:[1024,817],dongjun:[233,1100],yan:[423,74],dai:[147,26],liaoxi:null,changshan:[93,485],zhongshan:[206,360],anping:[352,565],pingyuan:[514,674],jinan:[686,801],jiyin:null,dongping:[493,1002],zhao:[65,782],julu:[135,573],hejian:[419,366],qinghe:[390,726],langya:null,taishan:[722,930],lu:[638,1084],youbeiping:[880,24],lean:[804,713],chengyang:[1147,1001],dongguan:[987,1004]};
(async()=>{
 const {data,info:{width:w,height:h}}=await sharp(art).removeAlpha().raw().toBuffer({resolveWithObject:true});
 assert.deepEqual([w,h],[1279,1230]);assert.equal(plan.towns.length,28);
 console.log('city expected(px) visual(px) distance(px,approx.)');
 const diff=[];
 for(const {id,p:[x,y]} of plan.towns){
  const u=x*w/1248,v=y*h/1200,q=marks[id];
  assert(q!==undefined);
  const d=q?Math.hypot(q[0]-u,q[1]-v):null;
  if(q)diff.push(d);
  console.log(id,[u,v].map(Math.round).join(','),q?q.join(','):'edge',q?d.toFixed(1):'n/a');
 }
 diff.sort((a,b)=>a-b);
 console.log('estimated',diff.length,'median',diff[diff.length>>1].toFixed(1),'max',diff.at(-1).toFixed(1));
 const water=(x,y)=>{
  const i=3*(Math.floor((y+.5)*h/1200)*w+Math.floor((x+.5)*w/1248));
  return data[i+2]>data[i]+23&&data[i+1]>data[i]+16&&data[i+2]>data[i+1]-24;
 };
 // Only a colour diagnostic. Shade, spray and structures can all disagree with the binary shoreline.
 for(const [name,x0,y0,x1,y1] of [['whole',0,0,1248,1200],['north',220,10,700,505],['southwest',0,510,640,1100]]){
  let count=0,blue=0,core=0,coreBlue=0;
  for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){
   const k=y*1248+x;if(!mask[k])continue;
   count++;const ok=water(x,y);blue+=+ok;
   if(x<4||y<4||x>=1244||y>=1196)continue;
   if([4,-4,4992,-4992,3747,-3747,3741,-3741].every(i=>mask[k+i])){
    core++;coreBlue+=+ok;
   }
  }
  console.log(name,'blue / wet',blue,count,'blue / inner wet',coreBlue,core);
 }
})();
