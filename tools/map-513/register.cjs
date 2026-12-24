'use strict';
// Register two independently painted crops. Use the hand-painted layer for
// texture, with the old layer defining facial geometry and local illumination.
// The texture cells are NOT independent cover frames.
const sharp=require('sharp');
const clamp=(n,max)=>Math.max(0,Math.min(n,max));
const smooth=x=>(x=clamp(x,1),x*x*(3-2*x));
function sample(p,w,x,y,k=0,stride=1) {
 const u=Math.floor(x),v=Math.floor(y),a=x-u,b=y-v,i=(v*w+u)*stride+k,j=i+w*stride;
 return (1-b)*((1-a)*p[i]+a*p[i+stride])+b*((1-a)*p[j]+a*p[j+stride]);
}
async function field(bytes,m,scale){
 const raw={width:m,height:m,channels:3}, w=Math.round(m/scale);
 const values=await sharp(bytes,{raw}).resize(w,w).greyscale().raw().toBuffer();
 // Local normalisation limits the influence of new rim lights on matching.
 const low=await sharp(values,{raw:{width:w,height:w,channels:1}}).blur(4).greyscale().raw().toBuffer();
 return Float32Array.from(values,(v,i)=>(v-low[i])/Math.sqrt(300+(v-low[i])**2));
}
function fit(a,b,w,previous,range){
 const pitch=6, cols=Math.ceil(w/pitch)+1, flow=new Float32Array(cols*cols*2);
 for(let y=0;y<cols;y++)for(let x=0;x<cols;x++){
  const u=x*pitch,v=y*pitch,at=2*(y*cols+x);
  const dx0=previous?Math.round(previous(u/w,v/w,0)*w):0;
  const dy0=previous?Math.round(previous(u/w,v/w,1)*w):0;
  let best=Infinity,bx=dx0,by=dy0;
  const x0=Math.max(2,u-9,2-dx0+range),x1=Math.min(w-3,u+9,w-3-dx0-range);
  const y0=Math.max(2,v-9,2-dy0+range),y1=Math.min(w-3,v+9,w-3-dy0-range);
  if(x1-x0>=6&&y1-y0>=6)
   for(let dy=dy0-range;dy<=dy0+range;dy++)for(let dx=dx0-range;dx<=dx0+range;dx++){
    let cost=(previous ? .25 : .055)*((dx-dx0)**2+(dy-dy0)**2);
    const offset=w*dy+dx;
    for(let j=y0;j<=y1&&cost<best;j+=2)for(let i=j*w+x0;i<=j*w+x1;i+=2){
     const d=a[i]-b[i+offset];cost+=Math.min(.65,d*d);
    }
    if(cost<best){best=cost;bx=dx;by=dy}
   }
  flow[at]=bx/w;flow[at+1]=by/w;
 }
 // Spatial regularity keeps a single registration across eyes, brows and nose.
 for(let r=0;r<2;r++){
  const last=flow.slice();
  for(let y=1;y<cols-1;y++)for(let x=1;x<cols-1;x++)for(let k=0;k<2;k++){
   const p=2*(y*cols+x)+k;
   flow[p]=(4*last[p]+last[p-2]+last[p+2]+last[p-cols*2]+last[p+cols*2])/8;
  }
 }
 return (x,y,k)=>sample(flow,cols,clamp(x*w/pitch,cols-1.001),clamp(y*w/pitch,cols-1.001),k,2);
}
async function register(original,paint,m){
 let transform;
 for (const scale of [6,3,1]){
  const f=await field(original,m,scale),g=await field(paint,m,scale);
  transform=fit(f,g,Math.round(m/scale),transform,scale===6?6:3);
 }
 const warped=Buffer.alloc(original.length),alpha=new Float32Array(m*m);
 let area=0;
 for(let y=0;y<m;y++)for(let x=0;x<m;x++){
  const i=y*m+x,u=clamp(x+m*transform(x/m,y/m,0),m-1.001),v=clamp(y+m*transform(x/m,y/m,1),m-1.001);
  for(let k=0;k<3;k++)warped[3*i+k]=Math.round(sample(paint,m,u,v,k,3));
  const edge=Math.min(x,y,m-1-x,m-1-y,u,v,m-1-u,m-1-v);
  alpha[i]=smooth((edge-m*.05)/(m*.19));area+=alpha[i];
 }
 const raw={width:m,height:m,channels:3};
 const blur=(x,sigma)=>sharp(x,{raw}).blur(sigma).raw().toBuffer();
 const [before,after]=await Promise.all([blur(original,6),blur(warped,6)]);
 // Attenuate a conflicting contour without throwing away its new microdetail.
 const output=Buffer.alloc(original.length);
 let delta=0,error=0;
 for(let i=0;i<m*m;i++){
  let mismatch=0;
  for(let k=i*3;k<i*3+3;k++)mismatch+=Math.abs(after[k]-before[k])/3;
  const weight=alpha[i]*(.95-.66*smooth((mismatch-12)/39));
  error+=mismatch*alpha[i];
  for(let k=i*3;k<i*3+3;k++){
   const correction=(before[k]-after[k])*.83;
   output[k]=clamp(Math.round(original[k]+(warped[k]+correction-original[k])*weight),255);
   delta+=Math.abs(output[k]-original[k])/3;
  }
 }
 return {output,delta:+(delta/area).toFixed(2),error:+(error/area).toFixed(2)};
}
module.exports={register,smooth};
