/* Run Python reference vectors through the exact Worker JSON/WASM transport. */
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {spawn}=require('node:child_process');
const readline=require('node:readline');
const {createJsonClient}=require('../game/march-worker.js');

(async()=>{
 const root=path.resolve(__dirname,'..');
 const bytes=fs.readFileSync(path.resolve(root,process.env.MARCH_WASM_PATH||'game/wasm/march_core.wasm'));
 const {instance}=await WebAssembly.instantiate(bytes,{}),call=createJsonClient(instance);
 assert.equal(instance.exports.march_version(),1);
 const process_=spawn(process.env.PYTHON||'python3',['-B','tests/test_remake_march_core.py','--wasm-vectors'],
  {cwd:root,stdio:['ignore','pipe','pipe'],env:{...process.env,MARCH_CORE_BACKEND:'python'}});
 let errors='';process_.stderr.on('data',chunk=>errors+=chunk);
 const completion=new Promise((resolve,reject)=>{process_.once('error',reject);process_.once('close',code=>code===0?resolve():reject(new Error(`Python vectors exited${code}: ${errors}`)));});
 let contexts=null,count=0,spellingOnly=0;
 try{
  for await(const line of readline.createInterface({input:process_.stdout,crlfDelay:Infinity})){
   const row=JSON.parse(line);
   if(row.configs){contexts=row.configs.map(data=>call({op:'register',data}));continue;}
   assert.ok(contexts,'Reference configuration header missing');
   const request={...row.request};
   if(request.config!==undefined){request.context=contexts[request.config];delete request.config;}
   // The browser's JSON.stringify intentionally normalizes1.0 to1. Native
   // tests separately cover preservation/rejection of Python numeric spelling.
   if(row.label==='invalid-float-spelling'){spellingOnly++;continue;}
   let actual;
   try{actual={ok:true,value:call(request)};}catch(error){actual={ok:false,error:error.message};}
   try{assert.deepEqual(actual,row.expected);}catch(error){throw new Error(`${row.label}: ${error.message}`,{cause:error});}
   count++;
  }
  await completion;
 }catch(error){process_.kill();await completion.catch(()=>{});throw error;}
 assert.ok(count>10000,`Expected full route/month matrix, got${count}`);
 assert.equal(spellingOnly,1);
 for(const context of contexts){assert.equal(call({op:'unregister',context}),true);assert.equal(call({op:'unregister',context}),false);}
 assert.throws(()=>call({op:'batch',context:contexts[0],cities:[],month:7,discovered:[],player:'none'}),/Unknown march context/);
 assert.throws(()=>call({op:'not-an-operation'}),/Unknown march operation/);
 // Two cities share one request. A wharf can fund today's meal; an ordinary
 // convoy unloads afterward. The second city has no installments in its quote.
 const forecast={op:'city_grain_forecasts',opening:2,limit:100,cities:[
  {grain:0,booked:0,fixed:12,safety:12,rations:10,wages:2,late:1,months:[[4,18,3]],receipts:[[9,3],[0,0]]},
  {grain:20,booked:3,fixed:10,safety:12,rations:10,wages:0,late:0,months:[],receipts:[]}
 ]};
 assert.deepEqual(call(forecast),[
  [0,10,8,100,[1,3],[[4,8,1,0],[0,6,0,3]]], [null,0,0,83,null,[]]
 ]);
 assert.throws(()=>call({...forecast,opening:3}),/opening installment/);
 // Equal-cost branches settle by city index. Identical parallel edges retain
 // catalog order. The return direction must have its own directed edge.
 const forest={op:'supply_forest',nodes:4,sources:[0,3],
  edges:[[0,2,1,1,true],[0,1,1,1,true],[1,3,1,1,true],[2,3,1,1,true],[0,1,1,1,true],[3,0,1,1,false]]};
 assert.deepEqual(call(forest),[[[-1,1,0,2],[-1,1,0,2]],[[-1,-1,-1,-1],[5,1,0,-1]]]);
 assert.throws(()=>call({...forest,sources:[4]}),/origin/);
 const open={op:'supply_forest',nodes:forest.nodes,edges:forest.edges,pairs:[[0,3],[3,0]]};
 const [ticket,paths]=call(open);
 assert.deepEqual(paths,[2,[[1,2],[1,2],[],[5]]]);
 const query={op:'supply_paths',ticket,pairs:[[0,1],[3,2],[1,3]]};
 assert.throws(()=>call({...query,pairs:[[1,3],[0,4]]}),/Invalid supply pair/);
 assert.deepEqual(call(query),[1,[[1],[1],[],[5,0],[2],[2]]]);
 assert.deepEqual(call(query),[0,[[1],[1],[],[5,0],[2],[2]]]);
 assert.equal(call({op:'supply_close',ticket}),true);
 assert.equal(call({op:'supply_close',ticket}),false);
 assert.throws(()=>call(query),/Unknown supply planner/);
 const [second]=call(open);
 assert.notEqual(second,ticket);
 assert.equal(call({op:'supply_close',ticket:second}),true);
 const before=instance.exports.memory.buffer.byteLength;
 for(let i=0;i<5000;i++)assert.deepEqual(call({op:'allocate',troops:[1,1,1],numerator:1,denominator:3}),[1,0,0]);
 const after=instance.exports.memory.buffer.byteLength;
 assert.ok(after-before<=2*65536,`ABI buffers leaked across5000 calls: ${after-before}bytes`);
 console.log(`Rust/WASM parity: ${count}Python reference vectors passed; raw ABI buffers reused; no RNG/state access.`);
})().catch(error=>{console.error(error);process.exitCode=1;});
