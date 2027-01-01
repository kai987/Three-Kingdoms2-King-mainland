'use strict';
// A 50 Mbps shared link in front of each local static origin. No artificial
// delay or HTTP cache. The real, independent CDN path remains unmodified.
const http=require('node:http');
const {spawn}=require('node:child_process');
const assert=require('node:assert/strict');
const [output,...ports]=process.argv.slice(2);
assert.equal(ports.length,2);
function proxy(port){
 assert.match(port,/^\d+$/);
 const queue=new Map();
 let timer=null;
 function tick(){
  timer=null;
  let budget=62500;
  for(const [res,pending] of Array.from(queue)){
   if(res.destroyed){queue.delete(res);continue;}
   const size=Math.min(budget,Math.ceil(62500/queue.size));
   if(pending.length<=size){
    res.end(pending);budget-=pending.length;queue.delete(res);
   }else{
    res.write(pending.subarray(0,size));
    queue.set(res,pending.subarray(size));budget-=size;
   }
   if(budget<=0)break;
  }
  if(queue.size)timer=setTimeout(tick,10);
 }
 const server=http.createServer((req,res)=>{
  http.get({host:'127.0.0.1',port,path:req.url,headers:req.headers},source=>{
   const data=[];
   source.on('data',chunk=>data.push(chunk));
   source.on('end',()=>{
    res.writeHead(source.statusCode,source.headers);
    queue.set(res,Buffer.concat(data));
    if(!timer)timer=setTimeout(tick,10);
   });
  }).on('error',err=>res.destroy(err));
 });
 return new Promise(resolve=>server.listen(0,'127.0.0.1',()=>resolve(server)));
}
(async()=>{
 const servers=await Promise.all(ports.map(proxy));
 const args=[__dirname+'/cold.cjs',output,...servers.map(s=>String(s.address().port))];
 const child=spawn(process.execPath,args,{stdio:'inherit'});
 child.on('exit',code=>{
  process.exitCode=code??1;
  for(const server of servers){server.close();server.closeAllConnections();}
 });
})().catch(e=>{console.error(e);process.exitCode=1});
