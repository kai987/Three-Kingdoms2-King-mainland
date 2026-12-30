// Render the dated water grid at the 8x world detail resolution. Keep
// the original land palette and swells away from the revised shore.
'use strict';
const sharp=require('sharp'),fs=require('node:fs');
const width=1248,height=1200,N=width*height;
const fields=new Float32Array(fs.readFileSync('build/m412/fields.raw').buffer);
const [bank,sea,depth,dry,old]=Array.from({length:5},(_,i)=>fields.subarray(i*N,(i+1)*N));
const clamp=x=>Math.max(0,Math.min(1,x)),mix=(x,y,a)=>x+(y-x)*a;
const lerp=(a,b,t)=>a.map((v,k)=>mix(v,b[k],clamp(t)));
const shade=(a,t)=>a.map(v=>v+t);
const smooth=t=>t*t*(3-2*t);
function random(x,y){
 let v=Math.imul(x,1664525)^Math.imul(y,1013904223);
 v=Math.imul(v^(v>>>16),0x45d9f3b);
 v=Math.imul(v^(v>>>16),0x45d9f3b);
 return ((v^(v>>>16))>>>0)/4294967296;
}
function noise(x,y){
 const i=Math.floor(x),j=Math.floor(y),a=smooth(x-i),b=smooth(y-j);
 return mix(mix(random(i,j),random(i+1,j),a),mix(random(i,j+1),random(i+1,j+1),a),b)-.5;
}
async function render(){
 const src=await sharp('game/assets/map-detail/eqc-3-1.webp')
  .extract({left:1249,top:1,width,height}).removeAlpha().raw().toBuffer();
 const rgb=i=>[src[3*i],src[3*i+1],src[3*i+2]];
 const dst=Buffer.from(src);
 // Overlapping pieces of the nearest intact ground. A shared offset across
 // each patch preserves the scale of terraces, ridges and tree canopies.
 const cache=new Map(),step=20;
 function patch(i,j){
  const key=i+100*j;
  if(cache.has(key))return cache.get(key);
  const x=i*step,y=j*step;
  for(let r=0;r<360;r+=7){
   for(let n=0;n<24;n++){
    const angle=(n/24+random(i,j))*Math.PI*2;
    const u=Math.round(x+r*Math.cos(angle)),v=Math.round(y+r*Math.sin(angle));
    if(u<22||v<22||u>=width-22||v>=height-22||dry[u+v*width]<33)continue;
    const offset=(v-y)*width+u-x;
    cache.set(key,offset);return offset;
   }
  }
  throw Error('No dry source at '+key);
 }
 function fill(x,y,i){
  const u=Math.floor(x/step),v=Math.floor(y/step);
  const a=smooth(clamp((x/step-u-.5)*2+.5)),b=smooth(clamp((y/step-v-.5)*2+.5));
  const get=(j,k)=>rgb(i+patch(u+j,v+k));
  return lerp(lerp(get(0,0),get(1,0),a),lerp(get(0,1),get(1,1),a),b);
 }
 for(let i=0;i<N;i++){
  const x=i%width,y=Math.floor(i/width),base=rgb(i);
  if(x>1050&&y>911||bank[i]<-9&&dry[i]>12||depth[i]>30&&old[i]>30)continue;
  const grain=random(x,y)-.5,stone=noise(x/3,y/3),silt=noise(x/13,y/7);
  const d=bank[i]+stone*.85+silt*1.1+grain*.58;
  const saline=smooth(clamp(.5+(depth[i]-sea[i])/48));
  let col=base;
  if(d<.7){
   if(dry[i]<12)col=lerp(fill(x,y,i),base,smooth(clamp((dry[i]-4)/8)));
   const rock=shade([128,110,77],grain*45+stone*91+silt*55+noise(x/2,y/1.5)*60);
   const sand=shade([205,180,115],grain*20+silt*42+stone*20);
   const rim=lerp(rock,sand,saline);
   col=lerp(col,rim,clamp(1+d/(4+saline*6+silt*4))*.86);
   col=shade(col,(-34+saline*35)*Math.exp(-Math.abs(d+1.4)));
  }
  if(d>-.7){
   const wave=y+noise(x/34,y/21)*6+noise(x/8,y/5)*1.35;
   const crest=noise(x/8,wave/1.6)+.55*noise(x/3,wave);
   const light=grain*9+crest*34+noise(x/20,wave/4)*23+Math.max(0,crest-.29)*126;
   const shoal=Math.exp(-Math.max(d,0)/(3+saline*9));
   const channel=lerp([27,91,111],[78,159,172],shoal);
   const gulf=lerp([4,75,82],[86,189,178],shoal);
   const foam=Math.max(0,1-Math.abs(d-1))*(35+70*stone+50*silt);
   let water=shade(lerp(channel,gulf,saline),light+foam+silt*12);
   water=lerp(water,base,smooth(clamp((Math.min(depth[i],old[i])-11)/19)));
   col=lerp(col,water,clamp(d+.5));
  }
  const edge=Math.min(x,y,width-1-x,height-1-y);
  const weight=clamp(edge/(wetMatch()?14:3));
  function wetMatch(){return (bank[i]>0)===(old[i]>0)}
  col.forEach((v,k)=>dst[3*i+k]=Math.round(Math.max(0,Math.min(255,mix(base[k],v,weight)))));
 }
 await sharp(dst,{raw:{width,height,channels:3}}).webp({quality:96,smartSubsample:true})
  .toFile('game/assets/map-d22-412.webp');
}
render().catch(e=>{console.error(e);process.exitCode=1});
