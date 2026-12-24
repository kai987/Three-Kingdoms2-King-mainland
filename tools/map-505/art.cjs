'use strict';
const sharp=require('sharp'),assert=require('node:assert/strict');
// Each rectangle contains only one hand-painted silhouette. The entire
// padded canvas is used by the corresponding SVG definition.
const atlas=[
 ['ships','river-boat',26,130,578,394,384],
 ['ships','river-guard',638,76,609,487,400],
 ['ships','sea-junk',33,667,575,515,416],
 ['ships','sea-tower',620,647,620,545,448],
 ['ports','quay-ferry',300,36,416,402,192],
 ['ports','quay-river',236,481,556,503,288],
 ['ports','quay-sea',28,995,963,536,416]
];
(async()=>{
 for(const [sheet,key,left,top,width,height,w] of atlas){
  const file='game/assets/map-'+key+'.webp';
  const image=sharp('art/map-505/'+sheet+'.png').extract({left,top,width,height}).resize(w);
  await image.webp({quality:95,alphaQuality:100,smartSubsample:true,effort:5}).toFile(file);
  const {data,info}=await sharp(file).raw().toBuffer({resolveWithObject:true});
  assert.equal(info.channels,4);
  let rim=0,opaque=0;
  for(let y=0;y<info.height;y++)for(let x=0;x<w;x++){
   const alpha=data[(y*w+x)*4+3];
   if(x===0||y===0||x===w-1||y===info.height-1)rim=Math.max(rim,alpha);
   if(alpha>220)opaque++;
  }
  console.log(key,w,info.height,rim,Math.round(100*opaque/(w*info.height)));
  assert(rim<40&&opaque>.14*w*info.height,key);
 }
})().catch(e=>{console.error(e);process.exitCode=1});
