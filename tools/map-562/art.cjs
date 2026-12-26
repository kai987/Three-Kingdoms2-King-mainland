'use strict';
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict');
sharp.concurrency(1);sharp.cache(false);
const src='docs/verification/map-562/envoys.png',base='game/assets/loading/history/';
(async()=>{
 const {width,height}=await sharp(src).metadata();
 assert.deepEqual([width,height],[1672,941]);
 console.log('Original',width,height);
 for(const [path,w,h] of [[base+'record-201.webp',1672,941],[base+'4k/record-201.webp',3840,2160],
                          ['game/assets/event-scenes/historical-arc-xiyu.webp',2172,724]]){
  const image=sharp(src).removeAlpha();
  // Keep both faces and the jade cup within the wide dialogue window.
  if(w===2172)image.extract({left:130,top:93,width:1542,height:514});
  const data=await image.resize(w,h,{fit:'cover'}).webp({quality:94,effort:4,smartSubsample:true}).toBuffer();
  const meta=await sharp(data).metadata();
  assert.deepEqual([meta.width,meta.height],[w,h]);
  if(process.argv.includes('--check'))assert(fs.readFileSync(path).equals(data),path);
  else fs.writeFileSync(path,data);
  console.log(path,w,h,data.length);
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
