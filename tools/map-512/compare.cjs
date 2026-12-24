// Both captures are from the same 208-10 preview and camera, at native screen scale.
'use strict';
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict');
const z='build/m512/',out='build/m503/public/map512/';
(async()=>{
 const width=976,height=420;
 const layers=[];
 for(const [j,label] of ['before','after'].entries()){
  const source=z+label+'/desktop-huai.jpg';
  const file=sharp(source),meta=await file.metadata();
  assert.deepEqual([meta.width,meta.height],[1440,900]);
  const input=await file.extract({left:202,top:136,width,height}).png().toBuffer();
  layers.push({input,left:0,top:j*(height+5)});
 }
 await sharp({create:{width,height:height*2+5,channels:3,background:'#102927'}})
  .composite(layers).jpeg({quality:97,chromaSubsampling:'4:4:4'}).toFile(out+'huai.jpg');
 for(const label of ['before','after']){
  fs.copyFileSync(z+label+'/desktop-huai.jpg',out+label+'.jpg');
 }
})().catch(e=>{console.error(e);process.exitCode=1});
