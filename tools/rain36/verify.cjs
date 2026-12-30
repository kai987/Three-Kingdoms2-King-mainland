// Check the shipped bytes and the decoded composite of every new bed with
// the geographical master and all previously completed upstream cuts.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),sharp=require('sharp');
const sha=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const site=process.argv[2]||'build/rain36/site',port=process.env.PORT||8879;
require('../../game/map-gis-data.js');
require('../../game/map-canal-beds.js');
const specs=Object.entries(GameCanalBeds);
const index=([y,m])=>y*12+m;
const date=k=>index(GameGISData.works[k][1]);
async function window(season,x,y,w,h){
 const base='game/assets/map-426/'+(season==='autumn'?'':season+'/');
 const pixels=Buffer.alloc(3*w*h);
 for(let j=Math.floor(y/2400);j*2400<y+h;j++)for(let i=Math.floor(x/2496);i*2496<x+w;i++){
  const ax=Math.max(x,i*2496),ay=Math.max(y,j*2400);
  const width=Math.min(x+w,(i+1)*2496)-ax,height=Math.min(y+h,(j+1)*2400)-ay;
  const region=await sharp(base+'eqc-'+i+'-'+j+'.webp').removeAlpha()
   .extract({left:1+ax-i*2496,top:1+ay-j*2400,width,height}).raw().toBuffer();
  for(let row=0;row<height;row++)
   region.copy(pixels,3*((ay-y+row)*w+ax-x),row*width*3,(row+1)*width*3);
 }
 return pixels;
}
function trace(points,x,y,w,h,image){
 // Use the same pixel classification as tools/map-554/verify.py.
 const wet=new Uint8Array(w*h),visits=new Set();
 for(let i=0;i<wet.length;i++){
  const j=i*3;
  wet[i]=+(image[j+2]>image[j]+21&&image[j+1]>image[j]+16);
 }
 for(let i=1;i<points.length;i++){
  const [a,b]=points[i-1],[c,d]=points[i],n=Math.ceil(Math.hypot(c-a,d-b)*32);
  for(let t=0;t<=n;t++){
   const u=Math.floor((a+(c-a)*t/n)*16)-x,v=Math.floor((b+(d-b)*t/n)*16)-y;
   visits.add(u+w*v);
  }
 }
 const samples=[...visits],stack=[samples[0]];
 while(stack.length){
  const k=stack.pop();
  if(wet[k]!==1)continue;
  wet[k]=2;
  if(k%w)stack.push(k-1);
  if(k%w!==w-1)stack.push(k+1);
  stack.push(k-w,k+w);
 }
 const gaps=samples.filter(k=>wet[k]!==2);
 return [samples.length,gaps.length];
}
async function verify(){
 console.log('canal,season,sampled_pixels,disconnected_or_dry,bytes,sha256');
 for(const [i,season] of ['spring','summer','autumn','winter'].entries()){
  const installed=[];
  for(const [id,{rect,hashes}] of specs){
   const [x,y,w,h]=rect.map(n=>16*n), name=id.slice(17);
   const file='assets/map-waterworks/'+name+'-'+season+'.webp';
   const buf=fs.readFileSync('game/'+file);
   assert.equal(sha(buf),hashes[i]);
   assert.equal(sha(fs.readFileSync(site+'/'+file)),hashes[i]);
   const res=await fetch('http://127.0.0.1:'+port+'/'+file+'?v='+hashes[i]);
   assert.equal(res.status,200);
   assert.equal(sha(Buffer.from(await res.arrayBuffer())),hashes[i]);
   const {data,info}=await sharp(buf).raw().toBuffer({resolveWithObject:true});
   assert.deepEqual([info.width,info.height,info.channels],[w,h,4]);
   installed.push({x,y,w,h,data,id});
   const pixels=await window(season,x,y,w,h);
   for(const r of installed){
    assert(date(r.id)<=date(id));
    for(let v=Math.max(y,r.y);v<Math.min(y+h,r.y+r.h);v++)
     for(let u=Math.max(x,r.x);u<Math.min(x+w,r.x+r.w);u++){
      let k=4*((v-r.y)*r.w+u-r.x),t=3*((v-y)*w+u-x),a=r.data[k+3];
      if(!a)continue;
      assert(u>r.x&&u<r.x+r.w-1&&v>r.y&&v<r.y+r.h-1);
      for(let c=0;c<3;c++)pixels[t+c]=Math.round((r.data[k+c]*a+pixels[t+c]*(255-a))/255);
     }
   }
   const points=GameGISData.paths[GameGISData.works[id][2][0]][1];
   const [n,gaps]=trace(points,x,y,w,h,pixels);
   console.log([name,season,n,gaps,buf.length,hashes[i]].join(','));
   assert.equal(gaps,0);
  }
 }
}
verify().catch(e=>{console.error(e);process.exitCode=1;});
