// Export sprites directly from transparent paintings at 16 source pixels/unit.
'use strict';
const sharp=require('sharp'),assert=require('node:assert/strict');
async function sprite(key,side,left,top){
 const post=key==='outpost';
 const image=sharp('art/map-506/'+(post?'outpost':'wards')+'.png');
 const {width,height,hasAlpha}=await image.metadata();
 const source=post?width:width/2;
 assert(hasAlpha&&width===height&&Number.isInteger(source)&&source>=side*16);
 const size=side*16,file='build/m506/sprites/'+key+'.webp';
 const pad=post?0:3,ink=size-2*pad;
 let frame=image.extract({left,top,width:source,height:source}).resize(ink,ink,{withoutEnlargement:true});
 if(pad)frame=frame.extend({top:pad,bottom:pad,left:pad,right:pad,background:'#00000000'});
 await frame.webp({quality:96,alphaQuality:100,effort:5}).toFile(file);
 const {data,info}=await sharp(file).raw().toBuffer({resolveWithObject:true});
 assert.deepEqual([info.width,info.height,info.channels],[size,size,4]);
 let mass=0,moment=0,edge=0;
 for(let i=3;i<data.length;i+=4){
  const x=(i>>2)%size,y=Math.floor((i>>2)/size),a=data[i]/255;
  if(!x||!y||x===size-1||y===size-1)edge=Math.max(edge,a);
  mass+=a;
  moment+=a*(x+.5);
 }
 const centre=moment/mass/size;
 console.log(key,'original',source,'file',size,'side',side,'pixels/unit',size/side,'centre',centre.toFixed(4),'border alpha',edge.toFixed(4));
 assert(Math.abs(centre-.5)<.015&&mass>size*size*.5&&edge<.1);
}
(async()=>{
 await sprite('normal',24,0,0);
 await sprite('large',30,627,0);
 await sprite('giant',36,0,627);
 await sprite('outpost',18,0,0);
})().catch(e=>{console.error(e);process.exitCode=1});
