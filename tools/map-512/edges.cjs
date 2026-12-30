// A visual check of the three largest contrasts on the original survey.
const sharp=require('sharp');
const fs=require('node:fs');
const root='build/m512/';
(async()=>{
 const peaks=fs.readFileSync(root+'seams.tsv','utf8').trim().split('\n').slice(1)
  .map(s=>s.split('\t')).sort((a,b)=>b[3]-a[3]).slice(0,3);
 const layers=[];
 for(const [j,[a,b]] of peaks.entries()){
  for(const [i,k] of [a,b].entries()){
   const input=await sharp(root+'tiles/'+k+'.webp')
    .extract({left:1,top:i?1:2185,width:2496,height:216}).resize(832,72).png().toBuffer();
   layers.push({input,left:0,top:j*150+i*72});
  }
 }
 await sharp({create:{width:832,height:444,channels:3,background:'#14281d'}})
  .composite(layers).jpeg({quality:95}).toFile(root+'edges.jpg');
})().catch(e=>{console.error(e);process.exitCode=1});
