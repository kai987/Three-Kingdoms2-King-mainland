// Offline colour pass over the same master and bank mask as the bridges.
// No change to the signed relief, classification, routes or campaign data.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
const hash=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
require('./map-registration.js');
require('./map-geography.js');
require('./project-map.js');
require('./map-extent.js');
require('./map-bridge-banks.js');
require('./map-bridge-fit.js');
const wet=GameBridgeFit.banks('eqc'),scale=8,W=1872*scale,H=1800*scale;
const rgb=Buffer.alloc(W*H*3),kind=new Uint8Array(W*H);
async function survey(){
 for(let j=0;j<6;j++)for(let i=0;i<6;i++){
  const width=W/6,height=H/6;
  const tile=await sharp(__dirname+'/assets/map-detail/eqc-'+i+'-'+j+'.webp')
   .extract({left:1,top:1,width,height}).removeAlpha().raw().toBuffer();
  for(let y=0;y<height;y++)tile.copy(rgb,3*((j*height+y)*W+i*width),3*y*width,3*(y+1)*width);
 }
 // Blue channels and turquoise shelves have distinct blue-minus-green
 // values. Require both pigments away from the compressed edge.
 for(let p=0;p<W*H;p++){
  const r=rgb[3*p],g=rgb[3*p+1],b=rgb[3*p+2];
  if(b-r>31&&g-r>15)kind[p]=b-g>=13?1:2;
 }
}
function seams(){
 const hits=new Map();
 for(let p=W*12;p<W*(H-12);p++){
  if(kind[p]!==1)continue;
  for(const d of [1,-1,W,-W]){
   if(kind[p+d]!==2||kind[p-3*d]!==1||kind[p+4*d]!==2)continue;
   const a=(p-3*d)*3,b=(p+4*d)*3;
   if(rgb[a+2]-rgb[a+1]<16||rgb[b+2]-rgb[b+1]>0||rgb[b+1]<120)continue;
   let blue=0,green=0;
   for(let i=-4;i<=4;i++)for(let j=-4;j<=4;j++){
    const k=p+i+j*W;
    if(kind[k]===1)blue++;
    if(kind[k]===2&&rgb[3*k+2]<=rgb[3*k+1])green++;
   }
   if(blue>=17&&green>=12&&blue+green>=46)hits.set(p,p+d);
  }
 }
 const groups=[];
 while(hits.size){
  const start=hits.keys().next().value,group=[[start,hits.get(start)]];
  hits.delete(start);
  for(const [p] of group)for(let j=-6;j<=6;j++)for(let i=-6;i<=6;i++){
   const k=p+i+j*W;
   if(hits.has(k)){group.push([k,hits.get(k)]);hits.delete(k)}
  }
  if(group.length>=3&&coastal(group))groups.push(group);
 }
 return groups;
}
// Reject glints on inland rivers and pale patches on the open sea.
function coastal(group){
 const p=group[0][0];
 let shelf=0,river=0;
 for(let j=-40;j<=40;j++)for(let i=-40;i<=40;i++){
  const k=p+j*W+i;
  if(kind[k]===2&&rgb[3*k+2]<rgb[3*k+1])shelf++;
  if(kind[k]===1&&rgb[3*k+2]-rgb[3*k+1]>=16)river++;
 }
 return shelf>=140&&river>=170;
}
const radius=88;
function regions(groups){
 const list=[];
 for(const group of groups){
  const xs=group.map(([p])=>p%W),ys=group.map(([p])=>Math.floor(p/W));
  let left=Math.min(...xs)-radius,top=Math.min(...ys)-radius;
  let right=Math.max(...xs)+radius,bottom=Math.max(...ys)+radius;
  const pairs=group.slice();
  for(let i=list.length-1;i>=0;i--){
   const r=list[i];
   if(r.left>right||r.right<left||r.top>bottom||r.bottom<top)continue;
   left=Math.min(left,r.left);top=Math.min(top,r.top);
   right=Math.max(right,r.right);bottom=Math.max(bottom,r.bottom);
   list.splice(i,1);pairs.push(...r.pairs);
   i=list.length;
  }
  list.push({left,top,right,bottom,pairs});
 }
 return list;
}
// A wet-only distance field keeps the blend from leaking across headlands.
// The two chamfer sweeps use the same 8-neighbour metric on both shores.
function paint({left,top,right,bottom,pairs}){
 const w=right-left+1,h=bottom-top+1,rgba=Buffer.alloc(w*h*4);
 const index=p=>p%W-left+(Math.floor(p/W)-top)*w;
 const source=i=>left+i%w+(top+Math.floor(i/w))*W;
 const dist=new Float32Array(w*h).fill(Infinity);
 for(let i=0;i<w*h;i++){
  const p=source(i);
  if(kind[p]&&wet((p%W+.5)/scale,(Math.floor(p/W)+.5)/scale))dist[i]=radius;
 }
 for(const p of pairs.flat())if(isFinite(dist[index(p)]))dist[index(p)]=0;
 for(const step of [1,-1]){
  for(let t=w+1;t<w*(h-1)-1;t++){
   const i=step>0?t:w*h-1-t;
   if(!isFinite(dist[i])||i%w===0||i%w===w-1)continue;
   const above=i-w*step;
   dist[i]=Math.min(dist[i],1+Math.min(dist[above],dist[i-step]),
                    Math.SQRT2+Math.min(dist[above-1],dist[above+1]));
  }
 }
 for(let i=0;i<w*h;i++){
  const t=dist[i]/radius;
  if(t>=1)continue;
  const p=source(i),side=kind[p];
  // Retain wave detail, subtracting the local mean of the SAME pigment
  // only. Never sample sand or the bright foam on the other side.
  let sum=0,count=0;
  for(let y=-4;y<=4;y++)for(let x=-5;x<=5;x++){
   const q=p+y*W+x;
   if(kind[q]===side){sum+=rgb[3*q+1];count++}
  }
  const wave=Math.max(-22,Math.min(42,rgb[3*p+1]-sum/count));
  // An isolated patch of shelf inside a broad river must retain the
  // deeper channel colour. Estimate the sea fraction across the mouth.
  let sea=0,water=0;
  for(let y=-32;y<=32;y+=4)for(let x=-32;x<=32;x+=4){
   const q=kind[p+y*W+x];
   if(q)water++;
   if(q===2)sea++;
  }
  const tide=(side===1?-1:1)*t+(1-t)*(sea/water-.5)*1.68;
  rgba[4*i]=Math.round(30+wave*.84+10*tide);
  rgba[4*i+1]=Math.round(112+wave+23*tide);
  rgba[4*i+2]=Math.round(122+wave+8*tide);
  rgba[4*i+3]=Math.round(255*(1-t*t*(3-2*t)));
 }
 // Compression leaves a narrow bright rim where the two pigments met.
 // Feather only that rim, keeping the incoming and offshore waves sharp.
 // Use the same water painting to carry uninterrupted ripples through
 // shelf fragments. Only the high-frequency residual is transferred.
 const raw=Buffer.from(rgba);
 for(let i=0;i<w*h;i++){
  if(dist[i]>=12)continue;
  const f=1-dist[i]/12;
  const sums=[0,0,0];
  let n=0;
  for(let j=-2;j<=2;j++)for(let k=-3;k<=3;k++){
   const q=4*(i+j*w+k);
   if(!raw[q+3])continue;
   for(let c=0;c<3;c++)sums[c]+=raw[q+c];
   n++;
  }
  const x=i%w,y=Math.floor(i/w);
  const sample=(500*scale+y)*W+1320*scale+x;
  let light=0;
  for(let a=-4;a<=4;a++)light+=rgb[3*(sample+a*W)+1];
  const ripple=Math.max(-20,Math.min(30,rgb[3*sample+1]-light/9));
  for(let c=0;c<3;c++)rgba[4*i+c]=Math.round(f*(sums[c]/n+ripple*.74)+(1-f)*raw[4*i+c]);
 }
 const colour=(p,c)=>{const k=index(p)*4;return rgb[3*p+c]+(rgba[k+c]-rgb[3*p+c])*rgba[k+3]/255};
 const mean=fn=>pairs.reduce((v,[p,q])=>v+Math.hypot(...[0,1,2].map(c=>fn(p,c)-fn(q,c))),0)/pairs.length;
 const before=mean((p,c)=>rgb[3*p+c]),after=mean(colour);
 assert(after<before);
 console.log('seam',left/8,top/8,pairs.length,before.toFixed(2),after.toFixed(2));
 return {left,top,w,h,rgba};
}
// Project pixel centres through the campaign's inverse transform. Sampling
// the master at the nearest texel preserves the exact binary land cutout.
function campaign({left,top,w,h,rgba}){
 const corners=[];
 for(const x of [left,left+w])for(const y of [top,top+h])
  corners.push(GameMapExtent.equalArea(72+x/208,50-y/240).map(n=>n*scale));
 const bounds=(axis,limit)=>{
  const values=corners.map(p=>p[axis]);
  return [Math.max(0,Math.floor(Math.min(...values))-2),Math.min(limit*scale,Math.ceil(Math.max(...values))+2)];
 };
 const [x0,x1]=bounds(0,1352),[y0,y1]=bounds(1,1024);
 if(x0>=x1||y0>=y1)return;
 const out=Buffer.alloc((x1-x0)*(y1-y0)*4);
 for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){
  const [u,v]=GameMapExtent.fromBase([(x+.5)/scale,(y+.5)/scale]);
  const i=Math.floor(u*scale)-left,j=Math.floor(v*scale)-top;
  if(i<0||j<0||i>=w||j>=h)continue;
  const k=4*(j*w+i);
  out.writeUInt32LE(rgba.readUInt32LE(k),4*((y-y0)*(x1-x0)+x-x0));
 }
 return {left:x0,top:y0,w:x1-x0,h:y1-y0,rgba:out};
}
async function main(){
 await survey();
 const groups=seams(),areas=regions(groups);
 const width=2048,frames={eqc:[],laea:[]},tiles=[];
 let x=1,y=1,row=0;
 function add(projection,tile){
  if(!tile)return;
  const {left,top,w,h,rgba}=tile;
  if(x+w>=width){x=1;y+=row+2;row=0}
  frames[projection].push([left,top,w,h,x,y]);
  tiles.push({input:rgba,raw:{width:w,height:h,channels:4},left:x,top:y});
  row=Math.max(row,h);x+=w+2;
 }
 for(const area of areas){
  const patch=paint(area);
  add('eqc',patch);add('laea',campaign(patch));
 }
 const height=y+row+1;
 const art=await sharp({create:{width,height,channels:4,background:'#00000000'}})
  .composite(tiles).webp({lossless:true}).toBuffer();
 const meta={width,height,scale,hash:hash(art),...frames};
 const write=(file,body)=>fs.writeFileSync(__dirname+'/'+file,body);
 write('assets/map-estuaries.webp',art);
 write('map-estuaries.js','// Generated by render_estuaries.cjs\nglobalThis.GameEstuaries='+JSON.stringify(meta)+';\n');
 const hashes=names=>Object.fromEntries(names.map(n=>[n,hash(fs.readFileSync(__dirname+'/'+n))]));
 const inputs=hashes(['render_estuaries.cjs','map-source/extent.json','map-bridge-banks.js','map-bridge-fit.js','project-map.js']);
 const outputs=hashes(['map-estuaries.js','assets/map-estuaries.webp']);
 write('map-source/estuary-render.json',JSON.stringify({inputs,outputs},null,2)+'\n');
 console.log('groups',groups.length,'frames',frames.eqc.length,frames.laea.length,'bytes',art.length);
}
main().catch(e=>{console.error(e);process.exitCode=1});
