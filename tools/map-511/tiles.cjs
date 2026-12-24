'use strict';
const fs=require('fs'),sharp=require('sharp');
const work='build/m511/',base='game/assets/map-426/',raw={width:2498,height:2402,channels:3};
const changed=new Set(JSON.parse(fs.readFileSync(work+'panels.json')));
const items=[];
let n=0;
sharp.concurrency(2);
async function render(){
 while(n<196){
  const num=n++,i=num%14-2,j=Math.floor(num/14)-2,tile='eqc-'+i+'-'+j;
  const file=base+tile+'.webp';
  if(i>=0&&j>=0&&changed.has(j*12+i)){
   await sharp(fs.readFileSync(work+'autumn-'+tile+'.rgb'),{raw}).webp({quality:86,effort:3,smartSubsample:true}).toFile(work+'after/'+tile+'.webp');
  }
  const source=i>=0&&j>=0&&changed.has(j*12+i)?work+'after/'+tile+'.webp':file;
  const input=await sharp(source).extract({left:1,top:1,width:2496,height:2400}).resize(468,450).png().toBuffer();
  items[num]={input,left:(i+2)*468,top:(j+2)*450};
 }
}
(async()=>{
 await Promise.all([render(),render(),render()]);
 await sharp({create:{width:6552,height:6300,channels:3,background:'#173837'}}).composite(items).webp({quality:89,effort:4}).toFile(work+'after/expanded.webp');
})().catch(e=>{console.error(e);process.exitCode=1});
