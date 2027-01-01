'use strict';
// Exercise the actual worker with a 72 MiB budget. Its padded terrain
// framebuffer leaves room for two of the four 12 px tiles at a time.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const decoded=[],drawn=[],live=new Set(),messages=[];
let bound,peak=0,fetches=0;
const gl=new Proxy({
 NO_ERROR:0,getError:()=>0,isContextLost:()=>false,getParameter:()=>8192,
 getShaderParameter:()=>true,getProgramParameter:()=>true,
 createTexture:()=>({}),bindTexture:(_,tex)=>{bound=tex},
 deleteTexture:tex=>live.delete(tex),
 texImage2D(...args){
  bound.url=args.at(-1).url;
  live.add(bound);peak=Math.max(peak,live.size);
 },
 drawArrays:()=>drawn.push(bound.url),
 drawArraysInstanced:(_mode,_start,_vertices,count)=>drawn.push([bound.url,count])
},{get:(target,key)=>target[key]??(()=>{})});
class OffscreenCanvas{
 addEventListener(){}
 getContext(kind){return kind==='webgl2'?gl:{};}
 transferToImageBitmap(){return {};}
}
const worker={OffscreenCanvas,postMessage:result=>messages.push(result),
 fetch:async (url,opts)=>{
  assert.equal(opts.referrerPolicy,'no-referrer');
  assert.equal(opts.credentials,'omit');
  fetches++;
  return {ok:true,blob:async()=>({url,size:1024*1024})};
 },
 createImageBitmap:async ({url})=>{
  decoded.push(url);return {url,width:1874,height:1802,close(){}};
 }};
vm.runInNewContext(fs.readFileSync(__dirname+'/../game/map-layers.js','utf8'),worker);
async function pass(id,season){
 const urls=[0,1,2,3].map(i=>'/assets/map-426/d12/'+season+'/eqc-'+i+'-0.webp');
 const items=urls.map((url,i)=>({url,x:156*i,y:1,width:156,height:150,alpha:1}));
 decoded.length=drawn.length=0;
 await worker.onmessage({data:{id,rect:{x:id,y:0,width:800,height:1600},scale:1,dpr:3,
  layers:[{name:'terrain',items}]}});
 assert.equal(messages.at(-1).id,id,messages.at(-1).error);
 assert.deepEqual(drawn,urls,'preserve original seam and draw order');
 return decoded.length;
}
(async()=>{
 assert.equal(await pass(1,'winter'),4);
 assert.equal(await pass(2,'winter'),3,'do not evict all upcoming hits during zoom');
 assert.equal(fetches,4,'evicted textures reuse the original compressed payload');
 assert.equal(await pass(3,'spring'),4,'no stale winter images');
 assert.equal(fetches,8);
 assert.equal(peak,2);
 drawn.length=0;
 const items=Array.from({length:69},(_,i)=>({url:i===67?'b':'a',x:i,y:0,width:1,height:1,alpha:i===66?.5:1}));
 await worker.onmessage({data:{id:4,rect:{x:0,y:0,width:800,height:1600},scale:1,dpr:3,
  layers:[{name:'ports',items}]}});
 assert.deepEqual(drawn,[['a',64],['a',2],['a',1],['b',1],['a',1]],'stable alpha and icon order across batches');
 console.log('Terrain textures: bounded decoded set, next tile reused, order and season preserved');
})().catch(e=>{console.error(e);process.exitCode=1});
