'use strict';
const fs=require('node:fs'),sharp=require('sharp'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const dest='build/m548/',docs='docs/verification/map-548/',tiles=dest+'tiles/';
const W=2496,H=2400,raw={width:W+2,height:H+2,channels:3};
const name=n=>'eqc-'+(n%14-2)+'-'+(Math.floor(n/14)-2);
const core=i=>i%14>=2&&i>=28;
const hash=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const rows=['panel\tsha256'],edges=[],values=[],chips=[];
const wait=()=>new Promise(r=>setTimeout(r,1000));
sharp.cache(false);
sharp.concurrency(1);
function borders(buf){
 function line(x,y,dx,dy,n){
  const out=Buffer.alloc(n*3);
  for(let i=0;i<n;i++){
   const k=((y+dy*i)*(W+2)+x+dx*i)*3;
   for(let c=0;c<3;c++)out[i*3+c]=buf[k+c];
  }
  return out;
 }
 return [line(1,0,1,0,W),line(1,1,1,0,W),line(1,H,1,0,W),line(1,H+1,1,0,W),
         line(0,1,0,1,H),line(1,1,0,1,H),line(W,1,0,1,H),line(W+1,1,0,1,H)];
}
async function panel(n){
 const key=name(n),src=dest+'raw/'+key+'.rgb',file=tiles+key+'.webp';
 for(let i=0;!fs.existsSync(src)&&i<900;i++)await wait();
 const bytes=fs.readFileSync(src);
 assert.equal(bytes.length,raw.width*raw.height*3);
 const info=await sharp(bytes,{raw}).webp({quality:86,effort:3,smartSubsample:true}).toFile(file);
 assert.equal(info.width,2498);assert.equal(info.height,2402);
 const data=await sharp(file).raw().toBuffer();
 edges[n]=[borders(bytes),borders(data)];
 const input=await sharp(data,{raw}).extract({left:1,top:1,width:W,height:H}).resize(468,450).raw().toBuffer();
 chips[n]={input,raw:{width:468,height:450,channels:3},left:n%14*468,top:Math.floor(n/14)*450};
 rows.push(key+'\t'+hash(file));
 if(n%14===13)console.log('encoded',n+1);
}
function seam(a,b,offset){
 const [u,x]=edges[a],[v,y]=edges[b];
 assert(u[offset+2].equals(v[offset])&&u[offset+3].equals(v[offset+1]),name(a)+' / '+name(b));
 const i=x[offset+2],j=y[offset+1];
 let mae=0;
 for(let k=0;k<i.length;k++)mae+=Math.abs(i[k]-j[k]);
 const group=core(a)!==core(b)?'join':core(a)?'core':'rim';
 values.push([name(a),name(b),group,(mae/i.length).toFixed(4)]);
}
async function overview(full){
 const file=full?'expanded.webp':'world.webp';
 const cols=full?14:12;
 const panels=full?chips:chips.filter((_,i)=>core(i)).map(p=>({...p,left:p.left-936,top:p.top-900}));
 await sharp({create:{width:cols*468,height:cols*450,channels:3,background:'#173837'}})
  .composite(panels).webp({quality:89,effort:4}).toFile(tiles+file);
 rows.push(file+'\t'+hash(tiles+file));
}
(async()=>{
 for(let n=0;n<196;n++)await panel(n);
 for(let n=0;n<196;n++){
  if(n%14<13)seam(n,n+1,4);
  if(n<182)seam(n,n+14,0);
 }
 assert.equal(values.length,364);
 for(const group of ['core','join','rim']){
  const v=values.filter(a=>a[2]===group).map(a=>+a[3]);
  console.log(group,v.length,'pixel-identical raw overlap, mean RGB step',v.reduce((s,n)=>s+n,0)/v.length,'max',Math.max(...v));
  if(group==='join')assert.equal(v.length,24);
 }
 fs.writeFileSync(docs+'seams.tsv','first\tsecond\ttype\tmean_RGB_step\n'+values.map(r=>r.join('\t')).join('\n')+'\n');
 await overview(true);await overview(false);
 fs.writeFileSync(docs+'panels.tsv',rows.join('\n')+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
