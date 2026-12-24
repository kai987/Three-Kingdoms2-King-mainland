'use strict';
// Small proof index only. This file is not shipped as an illustration.
const fs=require('fs'),sharp=require('sharp');
(async()=>{
 const tiles=[];
 const src='game/assets/loading/history/';
 for(let n=0;n<100;n++){
  const f=src+'record-'+(101+n)+'.webp';
  if(!fs.existsSync(f))continue;
  tiles.push({input:await sharp(f).resize(119,67).png().toBuffer(),left:n%10*120,top:Math.floor(n/10)*68});
 }
 await sharp({create:{width:1200,height:680,channels:3,background:'#0e2225'}}).composite(tiles).png().toFile('build/m510/proofs.png');
})().catch(e=>{console.error(e);process.exitCode=1});
