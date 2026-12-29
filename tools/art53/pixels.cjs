'use strict';
// Independently compare the decoded standard WebP with the control canvas
// before string registration. This detects dropped marks in the shipped
// image. It is NOT a claim that every pixel group reads as a separate pearl.
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
const {list,original,hash}=require('./studies.cjs');
const {restore}=require('./loom.cjs');
const docs='docs/verification/art53/';
const {assets}=require('../../'+docs+'edition.json');
const rows=require('../../'+docs+'rows.json');
async function main(){
 const records=['id,side,complete,unoccludedCentres,changedCentres,minDelta,leastContrastThread,leastContrastBead'];
 for(const r of list){
   const {id,cover}=r;
   const [file,v]=Object.entries(assets).find(([,a])=>a.file==='after/'+id+'.webp');
   const input=fs.readFileSync(process.argv.includes('--installed')?file:'build/art31/local/covers40/oil53/'+v.file);
   assert.equal(hash(input),v.sha);
   const {data:before,info:{width}}=await (await original(r)).raw().toBuffer({resolveWithObject:true});
   await restore(r,before,width);
   const after=await sharp(input).raw().toBuffer();
   const {x,y,visible}=rows[id];
   for(const side of ['front','rear']){
     let count=0,hit=0,min=Infinity,where;
     for(const [j,points] of rows[id][side].entries()){
       for(const [k,[u,v]] of points.slice(1).entries()){
         if(side==='rear'&&visible[j][k]==='0')continue;
         count++;
         const radius=cover?1:3;
         let high=0;
         for(let b=-radius;b<=radius;b++)for(let a=-radius;a<=radius;a++){
           const q=3*((y+Math.round(v)+b)*width+x+Math.round(u)+a);
           for(let c=0;c<3;c++)high=Math.max(high,Math.abs(before[q+c]-after[q+c]));
         }
         if(high<min){min=high;where=[j+1,k+1]}
         if(high>=8)hit++;
       }
     }
     records.push([id,side,144,count,hit,min,...where].join(','));
     if(hit<count)console.warn(id,side,count-hit,min);
   }
 }
 const csv=records.join('\n')+'\n';
 if(process.argv.includes('--record'))fs.writeFileSync(docs+'pixels.csv',csv);
 else assert.equal(csv,fs.readFileSync(docs+'pixels.csv','utf8'));
}
main().catch(e=>{console.error(e);process.exitCode=1});
