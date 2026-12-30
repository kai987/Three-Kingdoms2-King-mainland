'use strict';
// Read back the shipped art, never the pilot render or a colour-graded copy.
const fs = require('node:fs');
const sharp = require('sharp');
sharp.concurrency(1);
sharp.cache(false);
const places = [
 ['江陵 · 江汉平原',1066,586],['漠北 · 鄂尔浑',802,76],['恒河 · 华氏城',342,732],
 ['喀布尔 · 山谷',-74,464],['辽东 · 山林',1313,253],['古吉拉特 · 半岛',-28,832],
 ['扶南 · 湄公河',858,1170],['叶调 · 爪哇',914,1683],['伊犁 · 天山',248,185]
];
const out = process.argv[2] || 'build/m553/preview';
const W = 2496, H = 2400, width = 1280, height = 768;
const names = ['spring','summer','autumn','winter'];
async function excerpt(x,y,name) {
 const left = Math.round(x*16)-width/2, top = Math.round(y*16)-height/2;
 const src = 'game/assets/map-426/'+(name==='autumn'?'':name+'/');
 const parts = [];
 for(let j=Math.floor(top/H);j*H<top+height;j++) {
  for(let i=Math.floor(left/W);i*W<left+width;i++) {
   const l=Math.max(i*W,left),t=Math.max(j*H,top);
   const crop={left:l-i*W+1,top:t-j*H+1,width:Math.min(left+width,(i+1)*W)-l,height:Math.min(top+height,(j+1)*H)-t};
   const input=await sharp(src+'eqc-'+i+'-'+j+'.webp').extract(crop).raw().toBuffer();
   parts.push({left:l-left,top:t-top,input,raw:{width:crop.width,height:crop.height,channels:3}});
  }
 }
 return sharp({create:{width,height,channels:3,background:'#173837'}}).composite(parts).removeAlpha().png().toBuffer();
}
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const sheet=[];
 for(const [idx,[label,x,y]] of places.entries()){
  for(const [k,name] of names.entries()){
   const img=await excerpt(x,y,name);
   const filename=out+'/'+idx+'-'+name+'.webp';
   await sharp(img).webp({lossless:true,effort:2}).toFile(filename);
   const input=await sharp(img).resize(285,171).toBuffer();
   sheet.push({left:287*k,top:173*idx,input});
  }
  console.log(label,x,y);
 }
 await sharp({create:{width:1146,height:173*places.length-2,channels:3,background:'#173837'}})
     .composite(sheet).jpeg({quality:91}).toFile(out+'/contact.jpg');
 fs.copyFileSync('build/m553/monthly.tsv',out+'/monthly.tsv');
 fs.writeFileSync(out+'/index.html',fs.readFileSync('tools/map-553/index.html','utf8')
     .replace('/*SITES*/',JSON.stringify(places)));
})().catch(e=>{console.error(e);process.exitCode=1});
