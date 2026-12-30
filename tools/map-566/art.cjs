// Run from root with tools/map-502/env.sh. Keep image processing single threaded.
'use strict';
const sharp=require('sharp');
const fs=require('node:fs');
const {createHash}=require('node:crypto');
sharp.concurrency(1);
const cultures=['arsacid','sasan','kangju','sogd','dayuan','khwarazm'];
const base='docs/verification/map-566/';
const atlas=[], hashes=new Set();
async function cell(key,columns,rows,pos,pad=0){
 const src=sharp(base+key+'.png');
 const {width,height}=await src.metadata();
 const w=width/columns,h=height/rows;
 return src.extract({left:Math.round(pos%columns*w)+pad,top:Math.round(Math.floor(pos/columns)*h)+pad,
                     width:Math.floor(w)-2*pad,height:Math.floor(h)-2*pad});
}
async function save(src,key,row,col){
 const file='game/assets/'+key+'.webp';
 const result=await src.webp({quality:94,alphaQuality:100}).toFile(file);
 const sprite=col<6;
 if(result.channels!==(sprite?4:3)||result.width!==result.height)throw Error(file);
 hashes.add(createHash('sha256').update(fs.readFileSync(file)).digest('hex'));
 atlas.push({input:await sharp(file).resize(94).png().toBuffer(),top:row*100+3,left:col*100+3});
}
(async()=>{
 for(const [i,k] of cultures.entries()){
  const page=Math.floor(i/3),index=i%3;
  for(const [j,tier] of ['outpost','normal','large','giant','river','sea'].entries()){
   const sprite=await cell(k,3,2,j);
   await save(sprite,'regional/'+(j<4?'town':'port')+'-'+k+'-'+tier,i,j);
  }
  for(const [j,post] of ['chief','guard'].entries()){
   await save(await cell('leaders'+page,3,2,index+3*j),'officers/world-'+k+'-'+post,i,j+6);
  }
  for(let j=0;j<5;j++){
   const face=await cell('clerks'+page,5,3,index*5+j,3);
   await save(face.resize(224,224),'frontier/local-'+k+'-'+(j+1),i,j+8);
  }
 }
 if(hashes.size!==78)throw Error('Repeated asset');
 await sharp({create:{width:1300,height:600,channels:3,background:'#1b3636'}}).composite(atlas).png().toFile(base+'gallery.png');
})().catch(error=>{console.error(error);process.exitCode=1;});
