// Paired game texture captures. Same world rectangles and downsampling on both sides.
'use strict';
const sharp=require('sharp');
const base='build/m501/';
const sets=['game/assets/map-426','../m50w/tiles'];
async function sample(dir,x,y,width,height){
 const panels=[];
 for(let v=Math.floor(y/2400);v<Math.ceil((y+height)/2400);v++){
  for(let u=Math.floor(x/2496);u<Math.ceil((x+width)/2496);u++){
   const l=u*2496-x,t=v*2400-y,left=Math.max(0,l),top=Math.max(0,t);
   const input=await sharp(base+dir+'/eqc-'+u+'-'+v+'.webp').extract({
    left:1+left-l,top:1+top-t,width:Math.min(width,l+2496)-left,height:Math.min(height,t+2400)-top
   }).png().toBuffer();
   panels.push({left,top,input});
  }
 }
 return sharp({create:{width,height,channels:3,background:'#112b28'}}).composite(panels).png().toBuffer();
}
async function sheet(file,list,w,h,scale){
 const panels=[];
 for(const [row,[x,y]] of list.entries()){
  for(const [col,dir] of sets.entries()){
   const raw=await sample(dir,Math.round(16*x-w/2),Math.round(16*y-h/2),w,h);
   const input=await sharp(raw).resize(w/scale,h/scale).png().toBuffer();
   panels.push({left:col*(w/scale+4),top:row*(h/scale+4),input});
  }
 }
 await sharp({create:{width:2*w/scale+4,height:list.length*(h/scale+4)-4,channels:3,background:'#112b28'}})
  .composite(panels).jpeg({quality:94,chromaSubsampling:'4:4:4'}).toFile(base+file+'.jpg');
}
(async()=>{
 await sheet('terrain',[[697,211],[791,76],[255,718],[416,433]],1992,1152,3);
 await sheet('banks',[[237,666],[937,517],[810,64]],656,362,1);
})().catch(e=>{console.error(e);process.exitCode=1});
