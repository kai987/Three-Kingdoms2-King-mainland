'use strict';
const sharp=require('sharp'), fs=require('node:fs');
const edition=process.argv.includes('--installed-53')?'53':'52';
const out='build/art31/local/covers40/oil'+edition+'/', docs='docs/verification/art'+edition+'/';
const {items}=require('../../'+docs+'edition.json');
async function grid(name,rows,w,h,cols){
  const tiles=[];
  for(const [j,{file,flip}] of rows.entries()){
    const image=sharp(out+file);
    if(flip) image.flop();
    tiles.push({input:await image.resize(w,h,{fit:'contain'}).png().toBuffer(),
      left:j%cols*(w+4),top:Math.floor(j/cols)*(h+4)});
  }
  const create={width:(w+4)*cols-4,height:Math.ceil(rows.length/cols)*(h+4)-4,
    channels:3,background:'#1b1814'};
  await sharp({create}).composite(tiles).jpeg({quality:93,chromaSubsampling:'4:4:4'})
    .toFile(docs+name+'.jpg');
}
async function main(){
  const pairs=items.filter(o=>o.front).flatMap(o=>['before','after'].map(k=>
    ({file:k+'/'+o.id+'.webp',flip:o.mirror})));
  await grid('front',pairs,414,414,4);
  const details=[];
  for(const [j,row] of items.filter(o=>o.front).entries()){
    const input=await sharp(out+'after/'+row.id+'.webp')
      .extract({left:210,top:72,width:660,height:368}).png().toBuffer();
    details.push({input,left:j%2*660,top:Math.floor(j/2)*368});
  }
  await sharp({create:{width:1320,height:1104,channels:3,background:'#1b1814'}})
    .composite(details).jpeg({quality:96,chromaSubsampling:'4:4:4'}).toFile(docs+'details.jpg');
  await grid('profiles',items.filter(o=>!o.front&&!o.cover).map(o=>
    ({file:'after/'+o.id+'.webp',flip:o.mirror})),310,310,4);
  const fringe=[];
  for(const [j,row] of items.filter(o=>!o.cover&&!o.front).entries()){
    // Use the unmirrored file so the evidence follows the source painting.
    const left=[599,1250,1264,1243].includes(+row.id.slice(6))?141:413;
    const input=await sharp(out+'after/'+row.id+'.webp')
      .extract({left,top:80,width:448,height:346}).png().toBuffer();
    fringe.push({input,left:j%4*448,top:Math.floor(j/4)*346});
  }
  await sharp({create:{width:1792,height:1384,channels:3,background:'#1b1814'}})
    .composite(fringe).jpeg({quality:96,chromaSubsampling:'4:4:4'}).toFile(docs+'strands.jpg');
  await grid('courts',items.filter(o=>o.cover).map(o=>({file:'after-detail/'+o.id+'.webp'})),352,352,3);
  await grid('covers',items.filter(o=>o.cover).map(o=>({file:'after/'+o.id+'.webp'})),568,320,2);
  for(const f of ['checked.json','poses.json','review-390.jpg','review-1440.jpg'])fs.copyFileSync(out+f,docs+f);
}
main().catch(e=>{console.error(e);process.exitCode=1});
