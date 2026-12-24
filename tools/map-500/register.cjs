// Fit texture coordinates, never the survey geometry. Estimate the shore offset
// in the painted material by comparing low-frequency water coverage along the
// normal of each surveyed bank. Ignore speckles and keep individual brush marks.
const sharp=require('sharp');
module.exports=async function register(art,guide,sdf,W,H){
 const n=W*H, survey=Buffer.alloc(n),observed=Buffer.alloc(n);
 const clamp=t=>Math.max(0,Math.min(1,t));
 const at=(x,y)=>Math.min(H-1,Math.max(y,0))*W+Math.min(W-1,Math.max(x,0));
 for(let i=0;i<n;i++){
  const q=i*3;
  survey[i]=sdf[i]>0?255:0;
  observed[i]=Math.round(255*clamp((art[q+2]-art[q]-6)/30)*clamp((art[q+2]-art[q+1]+23)/19));
 }
 const blur=(data,sigma)=>sharp(data,{raw:{width:W,height:H,channels:1}}).blur(sigma).greyscale().raw().toBuffer();
 const a=await blur(survey,5),b=await blur(observed,5);
 const u=Buffer.alloc(n,128),v=Buffer.alloc(n,128);
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){
  const i=y*W+x;
  if(Math.abs(sdf[i])>15)continue;
  const dx=a[at(x+4,y)]-a[at(x-4,y)],dy=a[at(x,y+4)]-a[at(x,y-4)];
  const scale=Math.hypot(dx,dy);
  if(scale<24)continue;
  let best=Infinity,offset=0;
  for(let d=-19;d<=19;d++){
   const j=at(Math.round(x+d*dx/scale),Math.round(y+d*dy/scale));
   const score=Math.abs(a[i]-b[j])+Math.abs(d)*1.25;
   if(score<best){best=score;offset=d}
  }
  u[i]=Math.round(128+offset*dx/scale*6);
  v[i]=Math.round(128+offset*dy/scale*6);
 }
 const tx=await blur(u,6),ty=await blur(v,6);
 const material=Buffer.alloc(3*n);
 for(let y=0;y<H;y++)for(let x=0;x<W;x++){
  const i=y*W+x,q=3*i;
  const j=at(x+Math.round((tx[i]-128)/6),y+Math.round((ty[i]-128)/6));
  // A painted tree or shoal may slightly overhang. Outside this narrow
  // transition use the surveyed surface whenever the material disagrees.
  const miss=clamp((Math.abs(a[i]-b[j])-52)/103);
  const correction=miss*clamp((Math.abs(sdf[i])-1)/5);
  for(let c=0;c<3;c++)material[q+c]=Math.round(art[j*3+c]*(1-correction)+guide[q+c]*correction);
 }
 return material;
};
