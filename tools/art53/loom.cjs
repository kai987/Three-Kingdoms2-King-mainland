'use strict';
const fs=require('node:fs'),sharp=require('sharp');
const {data,samples}=require('./fittings.cjs');
const {list,original,source,work}=require('./studies.cjs');
const {smooth,lerp,clamp,uncovered,rows}=require('./paths.cjs');
const cache=new Map();
async function panel(r,clean){
 const key=(clean?'panel':'ref')+r.sheet;
 if(!cache.has(key)){
   const src=(clean?source:work)+'/'+key+'.png';
   cache.set(key,sharp(fs.readFileSync(src)).removeAlpha().resize(r.W,r.H,{fit:'fill'}).raw().toBuffer());
 }
 const bytes=await cache.get(key);
 return (x,y,c)=>bytes[3*((r.oy+y)*r.W+r.ox+x)+c];
}
// Read the existing sitter's own continuous strands at source resolution.
// Sample along the colour ridge to register uneven spacing in the painting.
async function textile(i){
 const at=await panel(list[i],false);
 const [x,y,X,Y,n,d]=samples[i];
 const knots=[];
 for(let j=0;j<n;j++){
   let v=lerp(y,Y,j/(n-1)),u=lerp(x,X,j/(n-1));
   const red=[5,13,14,15,17].includes(i);
   function contrast(b){
     let sum=0;
     for(let l=-2;l<=2;l++){
       const pixel=c=>at(Math.round(u)+l,b,c);
       sum+=red?pixel(0)-pixel(1):pixel(0)+pixel(1);
     }
     return sum;
   }
   let peak=-1; const center=Math.round(v);
   for(let k=center-4;k<=center+4;k++){
     const r=Math.round(d*.49);
     let total=0;
     for(let a=-r;a<=r;a++)total+=contrast(k+a);
     if(total>peak){peak=total;v=k}
   }
   knots.push([u,v+(red?1.9:1)]);
 }

 return function uv(idx,a,b,c) {
   const [u,v]=knots[idx%n];
   const px=u+a*d,py=v+b*d;
   const l=Math.floor(px),t=Math.floor(py);
   return lerp(lerp(at(l,t,c),at(l+1,t,c),px-l),lerp(at(l,t+1,c),at(l+1,t+1,c),px-l),py-t);
 };
}
// Register the restored underpainting inside the two interrupted regions.
// Feather only in clear paint, preserving brows, facial features and cast
// shadows outside the original fringe. Leave the rest of the canvas intact.
const bounds=[
 [175,665,365],[185,659,344],[211,622,404],[156,687,380],[166,670,360],
 [161,679,362],[99,711,352],[54,703,376],[68,722,380],[91,697,372],
 [73,711,387],[126,698,360],[33,771,382],[46,742,413],[56,710,390],
 [28,751,377],[105,724,369],[56,731,389],[100,720,385],
 [141,348,166],[132,325,183],[153,304,212],[158,315,183],[156,295,178],
 [138,333,220],[182,276,181],[170,282,213],[202,357,174],[125,359,161],
 [143,351,201],[78,417,214]
];
async function restore(r,src,width) {
 const {idx:i,h}=r,at=await panel(r,true);
 const [left,right,bottom]=bounds[i], [f,b]=data[i];
 const feather=r.cover?7:17;
 for(let x=left;x<right;x++){
   // Taper the transition towards the back of the hair, beyond the last
   // visible rear bead. A hard step here would leave a seam on the brow.
   const offset=Math.max(b[0]-x,x-b[2],0);
   const back=smooth((34-offset)/34);
   const end=r.cover?bottom:lerp(bottom,419,i>=6?back:0);
   const start=Math.max(0,Math.min(f[1],f[3])-feather-6);
   for(let y=start;y<Math.min(end,h);y++){
     const mix=smooth(Math.min(x-left,right-x,y-start,end-y)/feather);
     const p=3*((y+r.y)*width+x+r.x);
     for(let c=0;c<3;c++)src[p+c]=Math.round(lerp(src[p+c],at(x,y,c),mix));
   }
 }
}
// Remap the oil-painted silk between successive knots. UV derivatives
// follow the strand tangent, including the bent silk at the Luoyang gate.
// Integrate over a pixel footprint before encoding distant figures.
function weave(r,src,width,uv,paths){
 const i=r.idx,small=r.cover;
 const [, ,four]=data[i],rate=small?4:2;
 const light=[.98,.99,.94,1,.98,1,.99,1,.99,.97,1,1,.98,1.05,.98,.98,1,.98,.98,
  1.13,1.12,.99,1.13,1.06,.88,1.08,1.06,1.09,1.07,.92,1.06][i];
 for(const side of [1,0]){
   const spacing=(data[i][side][2]-data[i][side][0])/11;
   const diameter=Math.min(four*(side?.039:.046),spacing*(i===30?.96:side?.69:.73));
   const visible=(x,y)=>side?uncovered(i,x,y):1;
   for(const [j,line] of paths[side].entries()){
     const gain=light*(side?(i===30?1:.71):1)*(.98+.044*Math.cos(i+j*.74)+.033*Math.sin(3.5*j+i));
     for(let k=1;k<=12;k++){
       const [x,y]=line[k],[ax,ay]=line[k-1];
       const len=Math.hypot(x-ax,y-ay),sin=(x-ax)/len,cos=(y-ay)/len;
       const size=diameter*(1+.037*Math.sin(j*7+k*2.3+i));
       const margin=Math.ceil(size*.86);
       const index=j*7+k-1+side*5;
       for(let v=Math.floor(Math.min(ay,y))-margin;v<=Math.max(ay,y)+margin;v++)
       for(let u=Math.floor(Math.min(ax,x))-margin;u<=Math.max(ax,x)+margin;u++){
         const vis=visible(u,v);
         if(!vis)continue;
         const q=3*((r.y+v)*width+r.x+u);
         const rgb=[0,0,0];
         let weight=0;
         for(let a=0;a<rate;a++)for(let b=0;b<rate;b++){
           const dx=u-x+((a+.5)/rate-.5),dy=v-y+((b+.5)/rate-.5);
           const s=(dx*cos-dy*sin)/size,h=(dy*cos+dx*sin)/size;
           if(h< -len/size || h>.75 || Math.abs(s)>.7)continue;
           const dist=Math.hypot(s,h*.91);
           const mask=smooth((.58-dist)/.19);
           const silk=.50;
           const thread=k===1?.002:.5;
           const wire=h<-silk && h>-len/size+thread
             ?smooth((.131+.017*Math.sin(h*12+index)-Math.abs(s))/.114):0;
           const alpha=vis*Math.max(mask,wire)*(side?(i===30?.91:.74):1)/(rate*rate);
           if(!alpha)continue;
           const vertical=mask?clamp(h+.53,1.06)-.53:-.73;
           for(let c=0;c<3;c++){
             const value=uv(index,s*.94,vertical*.9,c);
             rgb[c]+=alpha*(mask?value*gain:gain*(value*.64+[61,39,22][c]));
           }
           weight+=alpha;
         }
         if(weight)for(let c=0;c<3;c++)src[q+c]=Math.min(255,Math.round(src[q+c]*(1-weight)+rgb[c]));
       }
     }
   }
 }
}
async function render(r){
 const {data:src,info}=await (await original(r)).raw().toBuffer({resolveWithObject:true});
 const {width,height}=info;
 const paths=rows(r.idx);
 await restore(r,src,width);
 const uv=await textile(data[r.idx][4]??r.idx);
 weave(r,src,width,uv,paths);
 return {image:sharp(src,{raw:{width,height,channels:3}}),paths};
}
module.exports={render,restore};
if(require.main===module)(async()=>{
 for(const n of process.argv.slice(2).map(Number)){
   const r=list[n],{image}=await render(r);
   await image.extract({left:r.x,top:r.y,width:r.w,height:r.cover?247:460}).png().toFile(work+'/study'+n+'.png');
 }
})().catch(e=>{console.error(e);process.exitCode=1});
