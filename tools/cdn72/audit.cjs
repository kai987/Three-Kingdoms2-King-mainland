// Download every released image via the public HTTPS route. Check bytes, headers and hashes.
'use strict';
const {readFileSync,writeFileSync}=require('node:fs'),assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const {origin,groups}=require('../../game/config/art-delivery.json');
const [source,out]=process.argv.slice(2),{files}=JSON.parse(readFileSync(source));
const items=Object.entries(files),results={},failures=[],retries=[];
let pos=0,count=0;
async function check(){
 while(pos<items.length&&failures.length<6){
  const [key,expected]=items[pos++];
  const group=Object.keys(groups).find(g=>key.startsWith('assets/'+g+'/'));
  const address=origin+'/v1/'+groups[group]+'/'+key;
  for(let attempt=0;attempt<5;attempt++){
   try{
    const response=await fetch(address,{redirect:'error',signal:AbortSignal.timeout(35000)});
    const body=Buffer.from(await response.arrayBuffer());
    assert.equal(response.status,200);
    assert.equal(body.length,expected.bytes);
    const hash=createHash('sha256').update(body).digest('hex');
    assert.equal(hash,expected.sha256);
    assert.equal(response.headers.get('x-image-sha256'),hash);
    assert.equal(response.headers.get('access-control-allow-origin'),'*');
    assert.match(response.headers.get('cache-control'),/immutable/);
    assert.equal(response.headers.get('content-type'),'image/webp');
    results[key]={sha256:hash,bytes:body.length};
    if(++count%500===0||count===1)console.log(count,new Date().toISOString());
    break;
   }catch(error){
    retries.push([key,attempt,error.cause?.code||error.message.slice(0,100)]);
    if(attempt===4){console.log('failed',retries.at(-1));failures.push(key);}
    else await new Promise(r=>setTimeout(r,(attempt+1)*500));
   }
  }
 }
}
Promise.all(Array.from({length:10},check)).then(()=>{
 writeFileSync(out,JSON.stringify({origin,groups,results,retries,failures})+'\n');
 console.log(count,'verified,',failures.length,'failed,',retries.length,'retries');
 assert.equal(count,items.length);
}).catch(e=>{console.error(e);process.exitCode=1;});
