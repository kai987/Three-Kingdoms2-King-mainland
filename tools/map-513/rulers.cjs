'use strict';
const sharp=require('sharp'),fs=require('fs'),assert=require('node:assert/strict');
const base='game/assets/court/rulers/imperial/';
fs.mkdirSync(base+'thumb',{recursive:true});
(async()=>{
 // Keep the crown board, the two curtains of beads and the face in each head crop.
 for(const [id,left,top,side] of [['0521',190,0,935],['0952',133,0,935],['0553',102,0,935],['0032',159,0,935]]){
  const name='san14-candidate-'+id+'.webp';
  const src='docs/verification/map-513/'+id+'.png';
  const {width,height}=await sharp(src).metadata();
  assert.deepEqual([width,height],[1254,1254]);
  const portrait=await sharp(src).webp({quality:95,smartSubsample:true}).toBuffer();
  const face=await sharp(src).extract({left,top,width:side,height:side}).resize(176,176)
    .webp({quality:94,smartSubsample:true}).toBuffer();
  for(const [file,bytes] of [[base+name,portrait],[base+'thumb/'+name,face]]){
   if(process.env.VERIFY_ART)assert(bytes.equals(fs.readFileSync(file)),file);
   else fs.writeFileSync(file,bytes);
  }
 }
})().catch(e=>{console.error(e);process.exitCode=1});
