'use strict';
const sharp=require('sharp'),fs=require('node:fs');
(async()=>{
 for(const [i,file] of ['blossom','frost','monsoon'].entries()){
   const bytes=await sharp('art/map-506/'+file+'.png').resize(1536,1024).removeAlpha().toColourspace('srgb').raw().toBuffer();
   fs.writeFileSync('build/m506/'+(i+22)+'.rgb',bytes);
 }
})().catch(e=>{console.error(e);process.exitCode=1});
