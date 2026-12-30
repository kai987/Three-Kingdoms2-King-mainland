'use strict';
const {createJsonClient}=require('../../game/march-worker.js');
const assert=require('node:assert/strict'),fs=require('node:fs'),readline=require('node:readline');
(async()=>{
 const {instance}=await WebAssembly.instantiate(fs.readFileSync('game/wasm/march_core.wasm'),{});
 const call=createJsonClient(instance);
 let data,count=0;
 const input=fs.createReadStream('build/route-art/vectors.jsonl');
 for await(const str of readline.createInterface({input,crlfDelay:Infinity})){
  if(!data){data=JSON.parse(str);continue;}
  const [route,source,target,month,expected]=JSON.parse(str);
  const actual=call({op:'evaluate_leg',data,route,source,target,month});
  assert.deepEqual(actual,expected,route.id+' '+source+' '+month);
  count++;
 }
 assert(count>4000);
 console.log('browser WASM vs Python',count);
})().catch(e=>{console.error(e);process.exitCode=1;});
