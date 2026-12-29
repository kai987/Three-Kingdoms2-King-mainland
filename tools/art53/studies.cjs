'use strict';
const fs=require('node:fs'),path=require('node:path'),sharp=require('sharp');
const {createHash}=require('node:crypto'),assert=require('node:assert/strict');
const {items,assets}=require('../../docs/verification/art52/edition.json');
const focus=require('../art52/focus.json');
const raw=process.env.ART52_INPUT||'build/art52/input';
const source=process.env.ART53_INPUT||'build/art53/input';
const work=process.env.ART53_WORK||'build/art53/work';
const hash=b=>createHash('sha256').update(b).digest('hex');
const plans=[[4,1],[4,1],[4,1],[4,1],[3,1],[6,2],[6,2]];
const list=items.map((row,i)=>{
 const {id,cover}=row;
 const sheet=i<19?Math.floor(i/4):5+Math.floor((i-19)/6);
 const index=i<19?i%4:(i-19)%6;
 const [size,cols]=plans[sheet],w=cover?480:860,h=cover?350:420;
 const [u,v,n]=focus[id].region||[];
 const x=cover?Math.max(0,Math.min(1672-w,Math.round(u+n/2-w/2))):110;
 const y=cover?Math.max(0,Math.round(v+n/2-h/2)-(id==='record-068'?60:15)):28;
 return {...row,idx:i,sheet,index,w,h,x,y,W:w*cols,H:h*size/cols,ox:w*(index%cols),oy:h*Math.floor(index/cols),
   file:path.join(raw,(focus[id].source||id)+'.png')};
});
async function original(row) {
 const bytes=fs.readFileSync(row.file);
 assert.equal(hash(bytes),row.source,row.id);
 const im=sharp(bytes).removeAlpha();
 return row.cover?im.resize(1672,941,{fit:'cover'}):im.extract({left:row.left,top:row.top,width:1080,height:1080});
}
async function prepare(){
 fs.mkdirSync(work,{recursive:true});
 for(const [i] of plans.entries()){
   const rows=list.filter(o=>o.sheet===i),{W:width,H:height}=rows[0],images=[];
   for(const o of rows){
     const {x:left,y:top,w,h,ox,oy}=o;
     const base=await (await original(o)).png().toBuffer();
     const input=await sharp(base).extract({left,top,width:w,height:h}).png().toBuffer();
     images.push({input,left:ox,top:oy});
   }
   await sharp({create:{width,height,channels:3,background:'black'}}).composite(images).png().toFile(path.join(work,'ref'+i+'.png'));
 }
}
module.exports={list,assets,original,hash,work,source};
if(require.main===module)prepare().catch(e=>{console.error(e);process.exitCode=1});
