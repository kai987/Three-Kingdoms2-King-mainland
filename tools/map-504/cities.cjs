'use strict';
// These boxes in the transparent painting include all four watch towers.
// Preserve the old SVG registration, hit target and 16 px/unit texture budget.
const sharp = require('sharp');
const assert = require('node:assert/strict');
const sheet = 'art/map-504/cities.png';
const boxes = [
 ['normal',40,96,944,336,29,19,216],
 ['large',22,517,976,395,36,27,298],
 ['giant',4,980,1016,514,42,31,398],
];
async function render(){
 for(const [name,left,top,width,height,w,h,ink] of boxes){
  const pad=(16*h-ink)/2;
  const file='build/m50w/tiles/'+name+'.webp';
  await sharp(sheet).extract({left,top,width,height})
   .resize(w*16,ink,{fit:'fill'}).extend({top:pad,bottom:pad,left:0,right:0,background:'#00000000'})
   .webp({quality:94,alphaQuality:100,effort:5}).toFile(file);
  const {data,info}=await sharp(file).raw().toBuffer({resolveWithObject:true});
  assert.deepEqual([info.width,info.height,info.channels],[w*16,h*16,4]);
  let mass=0,moment=0;
  for(let i=3;i<data.length;i+=4){
   const x=(i>>2)%info.width,y=Math.floor((i>>2)/info.width),a=data[i]/255;
   if(!x||!y||x===info.width-1||y===info.height-1)assert(a<.1,name+' clipped');
   mass+=a;
   moment+=a*(x+.5);
  }
  const centre=moment/mass/info.width;
  assert(Math.abs(centre-.5)<.015&&mass>info.width*ink*.5);
  console.log(name,info.width,info.height,'alpha centroid',centre.toFixed(4));
 }
}
render().catch(error=>{console.error(error);process.exitCode=1});
