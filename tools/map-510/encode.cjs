'use strict';
const sharp=require('sharp'),fs=require('fs'),assert=require('node:assert/strict');
const base='build/m510/',out='game/assets/map-426/',raw={width:2498,height:2402,channels:3};
sharp.concurrency(2);
let next=0;
const panels=[];
async function worker(){
 while(next<196){
  const n=next++,x=n%14-2,y=Math.floor(n/14)-2,key='eqc-'+x+'-'+y;
  const file=out+key+'.webp';
  if(x<0||y<0){
   const path=base+key+'.rgb',pixels=fs.readFileSync(path);
   assert.equal(pixels.length,raw.width*raw.height*3);
   await sharp(pixels,{raw}).webp({quality:86,effort:3,smartSubsample:true}).toFile(file);
  }
  const input=await sharp(file).extract({left:1,top:1,width:2496,height:2400}).resize(468,450).png().toBuffer();
  panels[n]={input,left:(x+2)*468,top:(y+2)*450};
 }
}
(async()=>{
 await Promise.all([worker(),worker(),worker(),worker()]);
 await sharp({create:{width:6552,height:6300,channels:3,background:'#173837'}}).composite(panels).webp({quality:89,effort:4}).toFile(out+'expanded.webp');
 console.log('196 panels, 6552 × 6300 overview');
})().catch(e=>{console.error(e);process.exitCode=1});
