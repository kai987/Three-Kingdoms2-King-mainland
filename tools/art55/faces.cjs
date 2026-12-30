'use strict';
const fs=require('node:fs'),sharp=require('sharp');
const {dir,docs,sha,base}=require('./plan.cjs');
const refs=require('../art54/faces.json');
const cover=key=>'game/assets/loading/history/'+(/^\d{3}$/.test(key)?'record-'+key:key)+'.webp';
async function make(name,{grid:g,ids}){
 const width=250,layers=[];
 for(const [j,i] of ids.entries()){
   if(!refs[i])continue;
   const [key,x,y,w]=refs[i],source=fs.readFileSync(cover(key)),pic=sharp(source),m=await pic.metadata();
   const k=m.width/280,side=Math.round(w*k),left=Math.max(0,Math.min(m.width-side,Math.round(x*k-side/2)));
   const top=Math.max(0,Math.min(m.height-side,Math.round(y*k-side/2)));
   const tile=await pic.extract({left,top,width:side,height:side}).png().toBuffer();
   fs.writeFileSync(dir+'ref/cover-'+i+'.png',tile);
   layers.push({input:await sharp(tile).resize(width).png().toBuffer(),left:j%g*width,top:Math.floor(j/g)*width});
 }
 if(layers.length){
  const path=dir+'ref/face-'+name+'.png';
  await sharp({create:{width:width*g,height:width*g,channels:3,background:'#39332b'}}).composite(layers).png().toFile(path);
  console.log(name,layers.length);
 }
}
async function main(){
 const pages=JSON.parse(fs.readFileSync(docs+'first.json'));
 if(fs.existsSync(docs+'retakes.json'))Object.assign(pages,JSON.parse(fs.readFileSync(docs+'retakes.json')));
 for(const [name,row] of Object.entries(pages))await make(name,row);
 const references=Object.fromEntries(Object.entries(refs).map(([i,[key,x,y,w]])=>{
   const path=cover(key);
   return [i,{name:base[i].name,path,sha:sha(fs.readFileSync(path)),x,y,w}];
 }));
 require('node:assert/strict').deepEqual(references,JSON.parse(fs.readFileSync('docs/verification/art54/references.json')));
}
module.exports={make};
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1})
