// Registered terrain sampler. All lengths in 1/8 world units unless noted.
'use strict';
const fs=require('fs'),sharp=require('sharp'),assert=require('assert/strict');
require('../../../game/map-bridge-banks.js');
require('../../../game/map-bridge-fit.js');
const water=GameBridgeFit.banks('eqc'),b='build/d22/',W=1248,H=1200,S=3;
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(x,b));
function ease(x){x=clamp(x);return x*x*(3-2*x)}
const blue=(c,i)=>c[i+2]-c[i]>23&&c[i+1]-c[i]>16&&c[i+2]>c[i+1]-24;
const raw=async(f,w,h)=>sharp(f).removeAlpha().resize(w,h,{fit:'fill'}).raw().toBuffer();
function signed(m,w,h){
 const a=Float32Array.from(m,()=>60);
 for(let i=0;i<m.length;i++){
  if(i%w&&m[i]!==m[i-1])a[i-1]=a[i]=.5;
  if(i>=w&&m[i-w]!==m[i])a[i-w]=a[i]=.5;
 }
 for(const f of [1,-1])for(let j=0;j<a.length;j++){
  const i=f===1?j:a.length-1-j,x=i%w,k=i-f*w;
  if(x&&x<w-1)a[i]=Math.min(a[i],a[i-f]+1);
  if(k>=0&&k<a.length&&x&&x<w-1)a[i]=Math.min(a[i],a[k]+1,a[k+1]+1.414,a[k-1]+1.414);
 }
 for(let i=0;i<m.length;i++)a[i]*=m[i]?1:-1;
 return a;
}
function field(a,w,h,x,y){
 x=clamp(x,0,w-1.01);y=clamp(y,0,h-1.01);
 const i=(y|0)*w+(x|0),u=x%1,v=y%1;
 return (a[i]*(1-u)+a[i+1]*u)*(1-v)+(a[i+w]*(1-u)+a[i+w+1]*u)*v;
}
function register(c,ox,oy,ref){
 const w=683,h=658;
 const ink=Uint8Array.from({length:w*h},(_,i)=>+blue(c,3*i));
 const mask=new Uint8Array(w*h);
 for(let i=0;i<w*h;i++){
  let count=0;
  for(let u=-2;u<3;u++)for(let v=-2;v<3;v++)count+=ink[clamp(i+u*w+v,0,w*h-1)];
  mask[i]=+(count>=11);
 }
 // Reject isolated blue-grey roof tiles and shaded rocks.
 const seen=new Set();
 for(let i=0;i<mask.length;i++)if(mask[i]&&!seen.has(i)){
  const q=[i];seen.add(i);
  for(let n of q)for(let k of [n-w,n+w,n-1,n+1])if(mask[k]&&!seen.has(k)){q.push(k);seen.add(k)}
  if(q.length<110)for(let n of q)mask[n]=0;
 }
 const a=signed(mask,w,h);
 const dx=new Float32Array(a.length),dy=dx.slice();
 // Fit only the normal component near shore. Let the interior keep its relief.
 for(const step of [12,7,4,2,1]){
  const gx=dx.slice(),gy=dy.slice();
  for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){
   const i=y*w+x,u=x+dx[i],v=y+dy[i];
   const r=ref[(oy+y)*W+ox+x],d=field(a,w,h,u,v);
   if(Math.abs(r)>step*1.3+3||Math.abs(d)>step*1.5+5)continue;
   const l=Math.max(1,step*.4);
   let X=(field(a,w,h,u+l,v)-field(a,w,h,u-l,v))/(2*l),Y=(field(a,w,h,u,v+l)-field(a,w,h,u,v-l))/(2*l);
   const shift=clamp((r-d)/(.06+X*X+Y*Y),-step,step);
   gx[i]+=shift*X*.84;gy[i]+=shift*Y*.84;
  }
  for(let j=0;j<2;j++){
   const k=j?dy:dx,g=j?gy:gx;
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    let sum=0,n=0;
    for(let t=-step;t<=step;t++)if(x+t>=0&&x+t<w){sum+=g[y*w+x+t];n++}
    k[y*w+x]=sum/n;
   }
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    let sum=0,n=0;
    for(let t=-step;t<=step;t++)if(y+t>=0&&y+t<h){sum+=k[(y+t)*w+x];n++}
    g[y*w+x]=sum/n;
   }
   k.set(g);
  }
 }
 return {dx,dy,ox,oy,w,h,shore:a};
}
(async()=>{
 const orig=await raw(b+'terrain.png',W,H);
 const canal=await sharp("game/assets/map-canals/xin-eqc.webp").resize(496,208).ensureAlpha().raw().toBuffer();
 const m=Uint8Array.from({length:W*H},(_,i)=>{
  const x=i%W,y=i/W|0;
  return +(water(1092+(x+.5)/8,300+(y+.5)/8)||(y<160&&x>=552&&x<1048&&canal[4*((y+48)*496+x-552)+3]>128&&blue(orig,3*i)));
 });
 const ref=signed(m,W,H);
 fs.writeFileSync(b+'banks.raw',m);
 const w=W*S,h=H*S,art=[],out=Buffer.alloc(w*h*3),base=await raw(b+'terrain.png',w,h);
 for(let j=0;j<4;j++){
  const f='art/map-d22/q'+j+'.png';
  const z=register(await raw(f,683,658),j%2?565:0,j>=2?542:0,ref);
  z.tex=await raw(f,z.w*S,z.h*S);
  art.push(z);
 }
 let hits=0,corrected=0,locked=0;
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const X=(x+.5)/S-.5,Y=(y+.5)/S-.5,i=3*(y*w+x);
  const r=field(ref,W,H,X,Y),wet=r>0;
  const edge=Math.min(x,w-1-x,y,h-1-y);
  const alpha=ease((edge-4)/68);
  const seamX=ease((X-604-9*Math.sin(Y*.056)-5*Math.cos(Y*.17))/36);
  const seamY=ease((Y-583-8*Math.sin(X*.065)-3*Math.sin(X*.22))/34);
  let R=0,G=0,B=0,n=0;
  for(let j=0;j<4;j++){
   let a=(j%2?seamX:1-seamX)*(j>=2?seamY:1-seamY);
   if(!a)continue;
   const {dx,dy,ox,oy,w:tw,h:th,tex,shore}=art[j],u=X-ox,v=Y-oy;
   const atten=ease((32-Math.abs(r))/21);
   const tx=clamp(x-S*ox+S*atten*field(dx,tw,th,u,v),0,S*tw-1.01);
   const ty=clamp(y-S*oy+S*atten*field(dy,tw,th,u,v),0,S*th-1.01);
   const xx=Math.round(tx),yy=Math.round(ty);
   let k=3*(yy*tw*S+xx);
   const bank=field(shore,tw,th,(tx-1)/S,(ty-1)/S);
   // Use registered bank or water texture on the correct side of the survey.
   if(blue(tex,k)!==wet&&Math.abs(r)<16&&(Math.abs(bank)<1.2||(bank>0)!==wet)){
    let best=1e9,pk=k;
    for(let t=1;t<=25&&best>t*t;t++)for(let q=0;q<16;q++){
     const e=Math.round(Math.cos(q*Math.PI/8)*t),f=Math.round(Math.sin(q*Math.PI/8)*t);
     if(xx+e<0||yy+f<0||xx+e>=tw*S||yy+f>=th*S)continue;
     const p=k+3*(e+f*tw*S);
     if(blue(tex,p)===wet&&e*e+f*f<best){best=e*e+f*f;pk=p}
    }
    if(best>400)a=0;else{
     // Reflect small displacements toward matching material to avoid stretching a single pebble.
     const reflected=pk+(pk-k);
     k=reflected>=0&&reflected<tex.length&&blue(tex,reflected)===wet?reflected:pk;
    }
    corrected++;
    R+=a*tex[k];G+=a*tex[k+1];B+=a*tex[k+2];
   }else{
    const p=3*((ty|0)*tw*S+(tx|0)),q=p+3*tw*S,U=tx%1,V=ty%1;
    for(let m=0;m<3;m++){
     const value=((tex[p+m]*(1-U)+tex[p+m+3]*U)*(1-V)+(tex[q+m]*(1-U)+tex[q+m+3]*U)*V)*a;
     if(m===0)R+=value;else if(m===1)G+=value;else B+=value;
    }
   }
   n+=a;
  }
  if(!n)hits++;
  for(let c=0;c<3;c++)out[i+c]=Math.round((1-alpha*n)*base[i+c]+alpha*(c===0?R:c===1?G:B));
  if(edge<4){
   for(let c=0;c<3;c++)assert.equal(out[i+c],base[i+c]);
   locked++;
  }
 }
 console.log({w,h,corrected,fallback:hits,locked});
 await sharp(out,{raw:{width:w,height:h,channels:3}}).png().toFile(b+'surface.png');
 await sharp(b+'surface.png').resize(W).png().toFile(b+'check.png');
})();
