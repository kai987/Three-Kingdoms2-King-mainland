'use strict';
const fs=require('fs'),{execFileSync}=require('node:child_process');
const rev='6ffe4503f12257cdf9292ffb95d1bcb2cbac4f34';
const original=f=>execFileSync('git',['show',rev+':'+f],{maxBuffer:12<<20});
const hash=d=>require('node:crypto').createHash('sha256').update(d).digest('hex');
const base=require('../../docs/verification/art37/base.json');
const prior=require('../../docs/verification/art45/installed.json');
require('../../game/court-rulers.js');require('../../game/officer-paintings.js');
const scope=Object.entries(base).filter(([i,r])=>CourtRulers[r.key]||CourtCostumes[r.key]||r.key.endsWith('-chief')).map(([i,r])=>+i);
const ids=scope.filter(i=>!prior['/'+base[i].path]);
const root='build/art46/';
async function prepare(){
 const sharp=require('sharp');
 fs.mkdirSync(root+'ref',{recursive:true});
 const rows={};
 for(const i of [...ids,1169,1172,1175]){
   const r=base[i],data=original('game/'+r.path),old=hash(data);
   const input=sharp(data);
   const {width}=await input.metadata();
   await input.resize({width:248,withoutEnlargement:true}).png().toFile(root+'ref/'+i+'.png');
   rows[i]={i,name:r.name,group:r.group,look:r.look,key:r.key,path:r.path,mirror:r.mirror,old,width};
 }
 const parts=[1169,1172,1175].map((i,j)=>({input:root+'ref/'+i+'.png',left:j*248,top:0}));
 await sharp({create:{width:744,height:248,channels:3,background:'#000'}}).composite(parts).png().toFile(root+'ref/style.png');
 await sharp(original('game/assets/loading/history/record-183.webp')).resize(736).png().toFile(root+'ref/xincheng.png');
 fs.writeFileSync(root+'roster.json',JSON.stringify(rows,null,2)+'\n');
 console.log(scope.length,ids.length,new Set(scope.map(i=>base[i].key)).size,ids.filter(i=>base[i].group.toLowerCase().includes('royal')));
}
if(require.main===module)prepare().catch(e=>{console.error(e);process.exitCode=1});
module.exports={root,rev,hash,original,base,scope,ids};
