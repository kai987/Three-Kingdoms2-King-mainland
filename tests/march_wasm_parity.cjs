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
 const sparse={...forecast.cities[0],receipts:[],late:0,
  ledger:{turns:2,inbound:[[1,8],[2,3],[10,4]],docks:[[1,5],[2,2]]}};
 const dense={...sparse,ledger:null,receipts:[[8,5],[3,2]],late:4};
 const [summary,detail]=call({...forecast,cities:[sparse,dense]});
 assert.deepEqual(summary.slice(0,6),detail);
 assert.equal(summary[6],7); // zero at opening, only dock receipts count
 const shortage={...sparse,grain:1,booked:0,ledger:{turns:2,inbound:[[1,8]],docks:[[1,1],[2,2]]}};
 const [due]=call({...forecast,cities:[shortage]});
 assert.equal(due[0],1);
 assert.equal(due[6],1); // same-day inbound is too late
 const [report]=call({...forecast,report:true,cities:[shortage]});
 assert.deepEqual(report,[...due.slice(0,5),[due[5][0][2],due[5][1][2],0],due[6]]);
 const policies=call({...forecast,cities:[
  {...forecast.cities[0],policy:[0,10,20,30,true,22]},
  {...forecast.cities[1],policy:[30,12,20,10,false,15]}
 ]});
 assert.deepEqual(policies[0][6],[0,0,30,20,30,30,15,0,0,0,0]);
 assert.deepEqual(policies[1][6],[90,145,0,160,18,9,10,7,5,2,7]);
 assert.deepEqual(call({op:'supply_weather',routes:[
  [100000,[[322000,644,125000,50000],[241500,483,110000,20000]]],
  [100000,[[322000,644,125000,50000],[115000,460,110000,20000]]]
 ]}),[[117500,35000,[35000]],[115000,30000,[30000]]]);
 assert.throws(()=>call({op:'supply_weather',routes:[[1,[[1,0,10,20]]]]}),/speed/);
 const grid={op:'survey_paths',board:{width:31,tiles:Array(589).fill(2),points:2,contact:false,camp:1},
  blocked:[0,3],actors:[[0,[1,1,1,1,1,1]],[3,[2,2,2,2,2,2]]],goals:[1,2,3]};
 assert.deepEqual(call(grid),[[[1,1,1],[4,32,2],null],[[4,2,2],[2,2,2],[0,3,0]]]);
 assert.throws(()=>call({...grid,goals:[589]}),/Invalid survey field/);
 assert.deepEqual(call({op:'supply_fronts',cities:{a:'a',b:'b',c:'c',d:'neutral'},
  graph:{a:['b','d'],b:['a'],c:['a'],d:['c'],x:['b']},allies:[['b','a']]}),['c']);
 const excess={...forecast.cities[0],limit:4,grain:20};
 assert.deepEqual(call({...forecast,cities:[excess]}),[[null,10,5,0,null,[[4,8,0,12],[0,6,0,6]]]]);
 assert.throws(()=>call({...forecast,opening:3}),/opening installment/);
 // Equal-cost branches settle by city index. Identical parallel edges retain
 // catalog order. The return direction must have its own directed edge.
 const forest={op:'supply_forest',nodes:4,sources:[0,3],
  edges:[[0,2,1,1,true],[0,1,1,1,true],[1,3,1,1,true],[2,3,1,1,true],[0,1,1,1,true],[3,0,1,1,false]]};
 assert.deepEqual(call(forest),[[[-1,1,0,2],[-1,1,0,2]],[[-1,-1,-1,-1],[5,1,0,-1]]]);
 assert.deepEqual(call({...forest,compact:true}),[[[1,0,2]],[[],[5,1,0]]]);
 assert.throws(()=>call({...forest,sources:[4]}),/origin/);
 // The first offer ties the second but prevents the other urgent shipment.
 const dispatch={op:'dispatch_offer',books:2,reserve:1,efficient:true,rows:[
  [1,4,80,80,80,80,1,1,80,0,2,0,0,[1],0],
  [1,4,80,80,80,80,1,1,80,0,2,0,1,[2],1],
  [2,4,50,50,50,50,1,1,50,0,2,1,0,[1],2],
  [3,5,50,50,50,50,2,1,50,0,2,2,2,[3],3]
 ]};
 assert.equal(call(dispatch),1);
 assert.equal(call({...dispatch,efficient:false}),0);
 assert.equal(call({...dispatch,rows:dispatch.rows.slice(3)}),null);
 const people=[[90,85,81,95,true],[64,71,70,42,false]];
 assert.deepEqual(call({op:'offices',slates:[{civil:true,military:true,people},
  {civil:true,military:false,people}]}),[[1,0],[0,null]]);
 const council={op:'council',powers:[100,100,200],borders:[[1,2],[0,2],[]],allies:[[0,1]],truces:[]};
 assert.deepEqual(call(council),[[[0,1],[1,0]],[[0,1,[2]],[1,0,[2]]]]);
 assert.deepEqual(call({...council,truces:[[2,1]]})[1],[[0,1,[]],[1,0,[]]]);
 const targets={op:'military_targets',minimum:20,ratio:125,shortlist:false,
  garrisons:[[1,2,3,4,5,6,7,8,9,10,11],[17],[],[17]]};
 assert.deepEqual(call(targets)[0],[0,65,82]);
 assert.deepEqual(call({...targets,shortlist:true}),[[2,0,20],[1,17,22],[3,17,22]]);
 const before=instance.exports.memory.buffer.byteLength;
 for(let i=0;i<5000;i++)assert.deepEqual(call({op:'allocate',troops:[1,1,1],numerator:1,denominator:3}),[1,0,0]);
 const after=instance.exports.memory.buffer.byteLength;
 assert.ok(after-before<=2*65536,`ABI buffers leaked across5000 calls: ${after-before}bytes`);
 console.log(`Rust/WASM parity: ${count}Python reference vectors passed; raw ABI buffers reused; no RNG/state access.`);
})().catch(error=>{console.error(error);process.exitCode=1;});
