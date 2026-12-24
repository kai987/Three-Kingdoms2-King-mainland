'use strict';
const sharp=require('sharp'),fs=require('fs'),assert=require('assert/strict'),crypto=require('crypto');
const z='build/m513/',d='docs/verification/map-513/';
const root=process.env.COVER_BASE||'';
const records=fs.readFileSync('docs/verification/map-511/cover-source.csv','utf8').trim().split('\n').slice(1);
const data=records.map(x=>{
 const [seq,title,id,,,origin,before]=x.split(',');
 const subdir=['red-fleet','spring-town','river-dusk','winter-beacon'].includes(id)?'':'history/';
 const dir='game/assets/loading/'+subdir;
 return {n:+seq,title,id,src:dir+'4k/'+id+'.webp',small:dir+(subdir?'':'refined/')+id+'.webp',before};
});
assert.equal(data.length,208);
fs.mkdirSync(z+'old',{recursive:true});
sharp.concurrency(1);
(async()=>{
 const cells=[];
 for(const row of data){
 const {n,src,small,id,before}=row;
 const raw=fs.readFileSync(root+src);assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),before);
 fs.writeFileSync(z+'old/'+id+'.webp',raw);
 const {width,height}=await sharp(root+small).metadata();
 row.size=[width,height];
 const p=(n-1)%40;
 cells.push({input:await sharp(root+small).resize(200,112,{fit:'fill'}).png().toBuffer(),left:p%5*202,top:Math.floor(p/5)*114});
 if(p===39||n===208){
  await sharp({create:{width:1010,height:(1+Math.floor(p/5))*114,channels:3,background:'black'}}).composite(cells).jpeg({quality:91}).toFile(z+'sheet'+Math.floor((n-1)/40)+'.jpg');
  cells.length=0;
 }
 }
 const inventory=JSON.stringify(data,null,1)+'\n';
 if(process.env.VERIFY_ART)assert.equal(fs.readFileSync(d+'baseline.json','utf8'),inventory);
 else fs.writeFileSync(d+'baseline.json',inventory);
})().catch(e=>{console.error(e);process.exitCode=1});
