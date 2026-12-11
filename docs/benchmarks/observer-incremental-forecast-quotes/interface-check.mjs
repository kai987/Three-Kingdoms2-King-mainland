import {readFile,writeFile} from 'node:fs/promises';
const [wasm,out]=process.argv.slice(2);
const bytes=await readFile(wasm);
async function engine(){
 const {instance}=await WebAssembly.instantiate(bytes,{perf:{now:()=>performance.now()}});
 const api=instance.exports,encoder=new TextEncoder(),decoder=new TextDecoder();
 return words=>{
   const input=encoder.encode(JSON.stringify(words));
   const ptr=api.input();
   new Uint8Array(api.memory.buffer,ptr,input.length).set(input);
   const n=api.exchange(input.length,0);
   return n<0?null:JSON.parse(decoder.decode(new Uint8Array(api.memory.buffer,api.output(),n)));
 };
}
const init=[1,0,0,3,0,1,0,0,1000,200,60,550,50],payment=[1,1,1,2,1,1,0,0,1100,197,60,450,50];
const one=await engine(),first=one(init),paid=one(payment);
if(!first||!paid||paid[3+1]!==1100||one(payment)!==null)throw Error('Generation or state failure');
if(JSON.stringify(one(init))!==JSON.stringify(first))throw Error('Did not rebuild rejected context');
if(one([1,2,0,0,0])[2]!==0||one(payment)!==null)throw Error('Closed context accepted a continuation');
const replacement=await engine();
if(JSON.stringify(replacement(init))!==JSON.stringify(first))throw Error('Worker-like instance isolation failed');
await writeFile(out,JSON.stringify({init:first,paid,stale_ack_rejected:true,closed_context_rejected:true,replacement_from_primitives:true})+'\n');
