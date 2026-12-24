// The game codec keeps the 4.26 tile names. The build stamps the whole atlas.
'use strict';
const fs=require('node:fs'), sharp=require('sharp'), assert=require('node:assert/strict');
const b='build/m50w/';
const raw={width:2498,height:2402,channels:3};
const palette=['jiangling','mobei','ganges','water','crags','desert','fields','forest','snow','karst'];
async function prepare(){
 for(const [i,key] of [...palette,...palette.slice(0,3),'meadow','steppe','delta','bajada','willow','plateau','grove','glade','sal'].entries()){
  const path=i>=20?'art/map-504/'+key+'.png':i>=14?'art/map-501/'+key+'.png':i>=10&&i<13?'build/m500/site/'+key+'.webp':'art/map-500'+(i<4?'':'-world')+'/'+key+'.png';
  const {data,info}=await sharp(path).removeAlpha().toColourspace('srgb').raw().toBuffer({resolveWithObject:true});
  assert.deepEqual([info.width,info.height,info.channels],[1536,1024,3],path);
  fs.writeFileSync(b+i+'.rgb',data);
 }
}
async function encode(b="build/m50w/"){
 const out=b+"tiles/";
 const panels=[];
 let n=0;
 sharp.concurrency(2);
 async function worker(){
  while(n<144){
   const id=n++,x=id%12,y=Math.floor(id/12),name='eqc-'+x+'-'+y;
   const img=sharp(fs.readFileSync(b+'raw/'+name+'.rgb'),{raw});
   const input=await img.clone().extract({left:1,top:1,width:2496,height:2400}).resize(468,450).png().toBuffer();
   panels[id]={left:x*468,top:y*450,input};
   await img.webp({quality:86,effort:3,smartSubsample:true}).toFile(out+name+'.webp');
  }
 }
 await Promise.all(Array.from({length:4},worker));
 await sharp({create:{width:5616,height:5400,channels:3,background:'#173837'}})
   .composite(panels).webp({quality:89,effort:4}).toFile(out+'world.webp');
}
module.exports={encode};
if(require.main===module)(process.argv[2]==='prepare'?prepare():encode()).catch(e=>{console.error(e);process.exitCode=1});
