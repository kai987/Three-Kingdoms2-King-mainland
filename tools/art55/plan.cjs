'use strict';
const fs=require('node:fs'),sharp=require('sharp'),{execFileSync}=require('node:child_process'),{createHash}=require('node:crypto');
const {base,scope}=require('../art46/scope.cjs');
const dir=process.env.ART55_DIR||'build/art55/',docs='docs/verification/art55/';
const rev=require('../../docs/verification/art55/scan.json').rev;
const sha=b=>createHash('sha256').update(b).digest('hex');
const old=(i)=>{
 const path='game/'+base[i].path,copy=dir+'old/'+i+'.webp';
 if(!fs.existsSync(copy))fs.writeFileSync(copy,execFileSync('git',['show',rev+':'+path],{maxBuffer:8<<20}));
 return fs.readFileSync(copy);
};
const {range}=require('./choices.cjs');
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
 const pages=require('../../docs/verification/art55/first.json');if(fs.existsSync(docs+'retakes.json'))Object.assign(pages,JSON.parse(fs.readFileSync(docs+'retakes.json')));
 const images=[{input:await sharp('game/assets/loading/history/record-183.webp').resize(840).png().toBuffer(),left:0,top:0}];
 for(const [j,i] of [1169,1172,1175].entries())images.push({input:await sharp(old(i)).resize(280).png().toBuffer(),left:j*280,top:473});
 await sharp({create:{width:840,height:753,channels:3,background:'black'}}).composite(images).png().toFile(dir+'ref/oil.png');

 for(const [name,page] of Object.entries(pages)){
   if(page.inset)await require("./guides.cjs").guide(name,page);else await make(name,page);
   console.log(name,page.grid,page.ids.length);
 }
}
module.exports={base,dir,docs,rev,sha,old,range,make};
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1});
