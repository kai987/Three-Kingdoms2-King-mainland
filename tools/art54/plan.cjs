'use strict';
const fs=require('node:fs'),sharp=require('sharp'),{execFileSync}=require('node:child_process'),{createHash}=require('node:crypto');
const {base,scope}=require('../art46/scope.cjs');
const dir=process.env.ART54_DIR||'build/art54/',docs='docs/verification/art54/';
const rev='5aa5bf725cc50810618ae0a4e794625f2b5e49cb';
const sha=b=>createHash('sha256').update(b).digest('hex');
const old=(i)=>{
 const path='game/'+base[i].path,copy=dir+'old/'+i+'.webp';
 if(!fs.existsSync(copy))fs.writeFileSync(copy,execFileSync('git',['show',rev+':'+path],{maxBuffer:8<<20}));
 return fs.readFileSync(copy);
};
const range=Object.keys(base).map(Number).filter(i=>!scope.includes(i));
function plan(){
 const faces=require('./covers.json');
 const groups=new Map(),pages={};
 for(const i of range) {
   const key=base[i].key,ids=groups.get(key)||[];
   ids.push(i);groups.set(key,ids);
 }
 for(const cover of [false,true])for(const grid of [4,3,2,1]){
   let current=[];
   function close(){
     if(!current.length)return;
     const id=(cover?'c':'p')+String(Object.keys(pages).length+1).padStart(3,'0');
     pages[id]={grid,ids:current};current=[];
   }
   for(const ids of groups.values()){
     const featured=ids.some(i=>faces[i]);
     if(cover!==featured)continue;
     const largest=Math.max(...ids.map(i=>old(i).readUInt16LE(26)&16383));
     const g=largest>620?1:largest>417?2:largest>310||featured?3:4;
     if(g!==grid)continue;
     if(current.length+ids.length>g*g)close();
     for(const i of ids) {
       if(current.length===g*g)close();
       current.push(i);
     }
   }
   close();
 }
 return pages;
}
async function make(name,{grid:g,ids}){
 const n=Math.floor(1254/g),layers=[];
 for(const [j,i] of ids.entries()){
   const input=await sharp(old(i)).resize(n).png().toBuffer();
   layers.push({input,left:j%g*n,top:Math.floor(j/g)*n});
 }
 const image=await sharp({create:{width:g*n,height:g*n,channels:3,background:'#39332b'}}).composite(layers).removeAlpha().png().toBuffer();
 fs.writeFileSync(dir+'ref/'+name+'.png',image);
 await sharp(image).resize(360).jpeg({quality:86}).toFile(dir+'preview/'+name+'.jpg');
}
async function main(){
 for(const d of ['raw','ref','preview','art','old','check','measure'])fs.mkdirSync(dir+d,{recursive:true});
 const pages=plan();
 const images=[{input:await sharp('game/assets/loading/history/record-183.webp').resize(840).png().toBuffer(),left:0,top:0}];
 for(const [j,i] of [1169,1172,1175].entries())images.push({input:await sharp(old(i)).resize(280).png().toBuffer(),left:j*280,top:473});
 await sharp({create:{width:840,height:753,channels:3,background:'black'}}).composite(images).png().toFile(dir+'ref/oil.png');
 require('node:assert/strict').deepEqual(pages,JSON.parse(fs.readFileSync(docs+'first.json')));
 for(const [name,page] of Object.entries(pages)){
   await make(name,page);
   console.log(name,page.grid,page.ids.length);
 }
}
module.exports={base,dir,docs,rev,sha,old,range,make};
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1});
