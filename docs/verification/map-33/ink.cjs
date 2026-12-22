// Check the actual encoded colours in a transect across the spurious river.
// Geometry and port validation are separate from this visual diagnostic.
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),cp=require('node:child_process'),assert=require('node:assert/strict');
require('../../../game/map-geography.js');
require('../../../game/map-extent.js');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  for(const [file,wide,z,left,top] of [['map-wide',true,3,0,0],['map-regions',false,4,0,0],
   ['map-detail/eqc-3-1',true,8,936,300],['map-detail/laea-1-1',false,8,338,256]]){
   const points=(lo,hi,x0,x1)=>{
    const pixels=[];
    for(let y=lo;y<hi;y+=.25)for(let x=x0;x<x1;x+=.25){
     const [u,v]=wide?GameMapExtent.fromBase([x,y]):[x,y];
     pixels.push([Math.floor((u-left)*z)+(z===8?1:0),Math.floor((v-top)*z)+(z===8?1:0)]);
    }
    return pixels;
   };
   const samples=[points(418,427,618,653),points(375,380,642,654),points(432,435,620,640)];
   const path='game/assets/'+file+'.webp',rows=[];
   for(const data of [cp.execFileSync('git',['show','500c99fb:'+path],{maxBuffer:20*1024*1024}),fs.readFileSync(path)]){
    const src='data:image/webp;base64,'+data.toString('base64');
    rows.push(await page.evaluate(async({src,samples})=>{
     const im=new Image();im.src=src;await im.decode();
     const c=document.createElement('canvas');c.width=im.width;c.height=im.height;
     const ctx=c.getContext('2d');ctx.drawImage(im,0,0);
     const pixels=ctx.getImageData(0,0,c.width,c.height).data;
     const counts=samples.map(group=>group.map(([x,y])=>{
      if(x<0||x>=c.width||y<0||y>=c.height)throw Error('sample outside tile');
      const i=(y*c.width+x)*4;
      if(!(pixels[i+2]>pixels[i]+17 && pixels[i+2]>=pixels[i+1]-6))return 0;
      return pixels[i+1]>=60?2:1;
     }));
     return {blue:counts.map(group=>group.filter(Boolean).length),
       surface:counts.map(group=>group.filter(v=>v===2).length)};
    },{src,samples}));
   }
   const [before,after]=rows;
   console.log(JSON.stringify({file,samples:samples.map(s=>s.length),before,after}));
   assert(before.surface[0]>100&&after.surface[0]<before.surface[0]*.1);
   assert(after.surface[1]>100&&after.surface[2]>100);
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
