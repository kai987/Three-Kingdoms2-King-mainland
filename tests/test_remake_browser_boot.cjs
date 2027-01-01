'use strict';
/* Exercise shipped worker boot with real streams, gzip, SHA and bounded fake Pyodide. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const {webcrypto,createHash}=require('node:crypto'),{gzipSync}=require('node:zlib');
const source=fs.readFileSync(path.join(__dirname,'../game/browser-engine-worker.js'),'utf8').replace(/^import [^\n]+;\n/gm,'');
const sha=raw=>createHash('sha256').update(raw).digest('hex');
const flush=()=>new Promise(resolve=>setImmediate(resolve));
async function until(test){
 const deadline=Date.now()+2000;
 while(!test()){
  if(Date.now()>=deadline)throw Error('Worker fixture did not reach the expected checkpoint');
  await new Promise(resolve=>setTimeout(resolve,1));
 }
}
function fixture({gateRuntime=false,failures={},mutateManifest,changeAsset,respond,packed=false,crypto=webcrypto,compressedPreviews=false}={}){
 const bundle=Buffer.from('verified-python-archive'),preview=Buffer.from(packed?JSON.stringify({
  schema:'tk2-scenario-previews-v1',shared:[{field:'world',value:[7]}],
  rows:[{values:{id:'first'},refs:{world:0}}]
 }):'[]'),assets=new Map(),rows=['first','second','third'].map(id=>{
  const raw=Buffer.from(JSON.stringify({id,exact_bytes:'save identity stays unchanged'}));assets.set(`runtime/catalogs/${id}.json.gz`,gzipSync(raw));return{id,url:`runtime/catalogs/${id}.json.gz`,path:`/tk2/game/data/campaigns/${id}.json`,sha256:sha(raw),bytes:raw.length};
 });
 const wasm=fs.readFileSync(path.join(__dirname,'../game/wasm/march_core.wasm'));assets.set('wasm/march_core.wasm',wasm);
 const previewUrl='runtime/scenario-previews.json'+(compressedPreviews?'.gz':'');
 const manifest={schema:'tk2-browser-engine-v1',build_commit:'a'.repeat(40),ai_wasm_sha256:sha(wasm),pyodide_version:'314.0.7',python_bundle:{url:'runtime/python.zip',sha256:sha(bundle)},previews:{url:previewUrl,sha256:sha(preview),...(compressedPreviews?{encoding:'gzip',bytes:preview.length}:{})},catalogs:rows,initial_scenario:'first'};
 mutateManifest?.(manifest);assets.set('runtime/engine-manifest.json',Buffer.from(JSON.stringify(manifest)));assets.set('runtime/python.zip',bundle);assets.set(previewUrl,compressedPreviews?gzipSync(preview):preview);changeAsset?.(assets);
 const messages=[],requests=[],writes=new Map(),removed=[],dispatches=[],compactDispatches=[],timers=[],unpacked=[];let runCount=0,releaseRuntime;
 const result=(revision,compact=false)=>({toJs:()=>({status:200,body:JSON.stringify({revision,game:null,...(compact?{view_cache:{token:'verified-catalog-token'}}:{})})}),destroy(){}});
 const bridge={dispatch_json(...args){dispatches.push(args);return result(dispatches.length);},dispatch_compact_json(...args){compactDispatches.push(args);return result(compactDispatches.length,true);},
 dispatch_compact_bytes(...args){compactDispatches.push(args);const reply=result(compactDispatches.length,true);
  const encoded=new TextEncoder().encode('x'+reply.toJs().body+'y').subarray(1,-1);
  return {toJs:()=>({status:200,body:encoded}),destroy(){}};
 }};
 const globals=new Map();
 const py={FS:{mkdirTree(){},writeFile(name,raw){writes.set(name,Buffer.from(raw));},unlink(name){removed.push(name);writes.delete(name);}},globals,unpackArchive(raw,type,options){unpacked.push({raw:Buffer.from(raw),type,options});},runPython(){runCount++;return bridge;}};
 const loadPyodide=()=>gateRuntime?new Promise(resolve=>{releaseRuntime=()=>resolve(py);}):Promise.resolve(py);
 const self={location:{href:'https://game.example/repo/browser-engine-worker.js'},postMessage:message=>messages.push(message)};
 const fetch=async(address,options)=>{
  const url=new URL(address),name=url.pathname.replace('/repo/','');requests.push({name,url,options});
  const attempt=requests.filter(row=>row.name===name).length;if(respond){const result=respond(name,attempt,options);if(result)return result;}
  if((failures[name]||0)>=attempt)return new Response('temporarily unavailable',{status:503});
  if(!assets.has(name))return new Response('missing',{status:404});return new Response(assets.get(name));
 };
 const context={self,loadPyodide,fetch,TextEncoder,TextDecoder,URL,Response,Blob,DecompressionStream,AbortController,Uint8Array,crypto,console,
  setTimeout(fn,ms){const timer={fn,ms,active:true};timers.push(timer);if(ms<30000)queueMicrotask(()=>{if(timer.active){timer.active=false;fn();}});return timer;},clearTimeout(timer){timer.active=false;}};
 vm.createContext(context);vm.runInContext(fs.readFileSync(path.join(__dirname,'../game/march-abi.js'),'utf8'),context);vm.runInContext(source+'\nglobalThis.workerTest={boot,catalog,loaded,assetUrl,canSplitBatches};',context);
 return{...context.workerTest,self,messages,requests,writes,removed,dispatches,compactDispatches,timers,unpacked,manifest,assets,globals,get runCount(){return runCount;},releaseRuntime:()=>releaseRuntime()};
}
(async()=>{
 const projection=Buffer.from(JSON.stringify({transport:'tk2-view-v1',view:{revision:0,game:null},static_catalog:{}}));
 const state={type:'request',path:'/api/state',method:'GET',body:null,view_cache:'scenarios-v1||',accept_utf8:true,shared_rows:true};
 for(const mode of ['first','packed','load','corrupt']){
  const url='runtime/opening-view.json.gz';
  let hashed=false;
  const crypto={subtle:{async digest(algorithm,data){
   const result=await webcrypto.subtle.digest(algorithm,data);
   if(projection.equals(Buffer.from(data)))hashed=true;
   return result;
  }}};
  const f=fixture({packed:true,compressedPreviews:true,gateRuntime:true,crypto,
   mutateManifest:m=>m.opening_view={url,bytes:projection.length,encoding:'gzip',sha256:mode==='corrupt'?'a'.repeat(64):sha(projection)},
   changeAsset:a=>a.set(url,gzipSync(projection))});
  await until(()=>f.requests.length===6&&hashed);await flush();
  f.releaseRuntime();await f.boot;
  if(mode==='load')f.self.onmessage({data:{...state,id:1,path:'/api/load',method:'POST',body:'{}'}});
  for(const id of [2,3])f.self.onmessage({data:{...state,id,packed_previews:mode==='packed'}});
  await until(()=>f.messages.some(row=>row.id===3));
  const read=id=>JSON.parse(new TextDecoder().decode(f.messages.find(row=>row.id===id).body));
  if(mode==='packed'){
   assert.deepEqual(read(2).packed_scenarios.shared,[{field:'world',value:[7]}]);
   assert.equal(read(2).shared_scenarios,undefined);
   assert.equal(f.compactDispatches.length,1);
  }else if(mode==='first'){
   assert.deepEqual(read(2).shared_scenarios,[{id:'first',world:[7]}]);
   assert.equal(f.compactDispatches.length,1);
  }else assert.equal(read(2).revision,mode==='load'?2:1);
  assert.equal(read(3).revision,f.compactDispatches.length);
 }
 const concurrent=fixture({gateRuntime:true});await until(()=>concurrent.requests.length===5);
 // A device reporting JSPI can still use the non-suspending iOS trampoline.
 const nav={hardwareConcurrency:8,platform:'MacIntel',userAgent:'Macintosh',maxTouchPoints:0};
 const split=concurrent.canSplitBatches;
 assert.equal(split(nav),true);
 assert.equal(split({...nav,maxTouchPoints:5}),false);
 for(const model of ['iPhone','iPad','iPod'])assert.equal(split({...nav,userAgent:'Mozilla/5.0 ('+model+'; CPU OS)'}),false);
 assert.equal(split({...nav,userAgent:'Android',platform:'Linux',maxTouchPoints:5}),true);
 assert.equal(split({...nav,hardwareConcurrency:2}),false);
 assert.equal(split(undefined),false);
 assert.deepEqual(concurrent.requests.map(row=>row.name).sort(),['wasm/march_core.wasm','runtime/engine-manifest.json','runtime/python.zip','runtime/scenario-previews.json','runtime/catalogs/first.json.gz'].sort(),'all verified startup assets download before Pyodide resolves');
 const manifestRequest=concurrent.requests.find(row=>row.name==='runtime/engine-manifest.json');
 assert.equal(manifestRequest.options.cache,'no-store');assert.match(manifestRequest.url.searchParams.get('t'),/^\d+$/,'public manifest URL bypasses a stale CDN key');
 for(const row of [concurrent.manifest.python_bundle,concurrent.manifest.previews,concurrent.manifest.catalogs[0]]){
  const request=concurrent.requests.find(request=>request.name===row.url);
  assert.equal(request.url.searchParams.get('v'),row.sha256,'verified assets use expected SHA as their reusable cache identity');
  assert.notEqual(request.options.cache,'no-store');assert(!request.url.searchParams.has('t'));
 }
 assert.equal(concurrent.runCount,0);assert.equal(concurrent.writes.size,0,'no data is installed before all assets and the runtime are ready');
 assert(!concurrent.requests.some(row=>row.name.includes('second')||row.name.includes('third')),'other scenarios stay lazy');
 concurrent.releaseRuntime();await concurrent.boot;assert.equal(concurrent.runCount,1);assert.equal(concurrent.messages.find(row=>row.type==='ready').build_commit,concurrent.manifest.build_commit);assert.equal(concurrent.unpacked.length,1);
 assert.equal(concurrent.messages.find(row=>row.type==='ready').shared_scenarios,true);
 const aiCall=concurrent.globals.get('_tk2_ai_call');
 const unit={troops:300,martial:70,morale:70,spirit:100,guarded:false,stunned:false};
 const combat=JSON.parse(aiCall(JSON.stringify({op:'tactical_candidates',friends:[unit],enemies:[unit],enemy_rank:[0],damage_percent:32})));
 assert.equal(combat.ok,true);assert(combat.value[0].attacks[0]>0);
 const corruptedCore=fixture({changeAsset:assets=>assets.set('wasm/march_core.wasm',Buffer.from('damaged'))});
 await assert.rejects(corruptedCore.boot,/integrity/);assert.equal(corruptedCore.runCount,0);
 assert(concurrent.messages.some(row=>row.phase==='manifest'));assert(concurrent.messages.some(row=>row.phase==='loading'&&row.receivedBytes>0));assert(concurrent.messages.some(row=>row.phase==='initializing'));assert(!concurrent.messages.some(row=>'percent' in row));
 const downloaded=concurrent.requests.reduce((sum,row)=>sum+concurrent.assets.get(row.name).length,0);assert.equal(concurrent.messages.find(row=>row.phase==='initializing').receivedBytes,downloaded,'reported game-data bytes count actual fetched data and exclude the runtime');
 assert.equal(concurrent.writes.get(concurrent.manifest.catalogs[0].path).length,concurrent.manifest.catalogs[0].bytes);
 const initialCount=concurrent.requests.length;await concurrent.catalog('first');assert.equal(concurrent.requests.length,initialCount,'resident catalog is not downloaded twice');
 await concurrent.catalog('second');await concurrent.catalog('first');await concurrent.catalog('third');
 assert.equal(concurrent.loaded.size,2);assert.deepEqual([...concurrent.loaded],['first','third'],'two-item catalog cache retains least recently used semantics');assert.deepEqual(concurrent.removed,[concurrent.manifest.catalogs[1].path]);
 const raw='{ "kind": "new", "payload": {"scenario":"second"} }';
 concurrent.self.onmessage({data:{type:'request',id:1,path:'/api/command',method:'POST',body:raw}});await until(()=>concurrent.messages.some(row=>row.type==='response'&&row.id===1));
 assert.equal(concurrent.dispatches.at(-1)[2],raw,'mutating request text is passed unchanged');
 concurrent.self.onmessage({data:{type:'request',id:2,path:'/api/state',method:'GET',body:null}});await until(()=>concurrent.messages.some(row=>row.type==='response'&&row.id===2));assert.equal(concurrent.dispatches.at(-1).length,2,'GET still omits JsNull body');
 assert.equal(concurrent.compactDispatches.length,0,'legacy callers never enter the compact Python boundary');
 concurrent.self.onmessage({data:{type:'request',id:3,path:'/api/state',method:'GET',body:null,view_cache:'',accept_utf8:true}});await until(()=>concurrent.messages.some(row=>row.type==='response'&&row.id===3));
 assert.deepEqual(concurrent.compactDispatches.at(-1),['/api/state','GET','',''],'first compact GET uses an empty body instead of JsNull and an empty known token');
 assert.equal(concurrent.dispatches.length,2);assert.equal(JSON.parse(new TextDecoder().decode(concurrent.messages.find(row=>row.id===3).body)).view_cache.token,'verified-catalog-token');
 concurrent.self.onmessage({data:{type:'request',id:4,path:'/api/command',method:'POST',body:raw,view_cache:'verified-catalog-token'}});await until(()=>concurrent.messages.some(row=>row.type==='response'&&row.id===4));
 assert.deepEqual(concurrent.compactDispatches.at(-1),['/api/command','POST',raw,'verified-catalog-token'],'subsequent compact commands retain raw body and pass the known token unchanged');
 assert.equal(concurrent.compactDispatches.length,2);assert.equal(concurrent.dispatches.length,2,'compact dispatch does not replay the same command through the legacy boundary');
 concurrent.self.onmessage({data:{type:'request',id:5,path:'/api/state',method:'GET',body:null,view_cache:42}});await until(()=>concurrent.messages.some(row=>row.type==='response'&&row.id===5));
 assert.equal(concurrent.dispatches.at(-1).length,2);assert.equal(concurrent.compactDispatches.length,2,'non-string cache metadata falls back to the legacy contract');

 const compressed=fixture({compressedPreviews:true});await compressed.boot;assert.equal(compressed.runCount,1);assert(compressed.requests.some(row=>row.name.endsWith('scenario-previews.json.gz')));
 const badPreview=fixture({compressedPreviews:true,mutateManifest:m=>m.previews.bytes++});await assert.rejects(badPreview.boot,/size mismatch/);assert.equal(badPreview.runCount,0);assert.equal(badPreview.writes.size,0);
 const badEncoding=fixture({compressedPreviews:true,mutateManifest:m=>m.previews.encoding='zip'});await assert.rejects(badEncoding.boot,/encoding/);assert.equal(badEncoding.runCount,0);
 // Exercise the real gzip stream and raw-data SHA boundary independently.
 // No corrupt preview may install files or enter the Python campaign.
 for(const [label,make,pattern]of [
  ['invalid gzip',()=>fixture({compressedPreviews:true,changeAsset:a=>a.set('runtime/scenario-previews.json.gz',Buffer.from('not gzip'))}),null],
  ['truncated gzip',()=>fixture({compressedPreviews:true,changeAsset:a=>a.set('runtime/scenario-previews.json.gz',a.get('runtime/scenario-previews.json.gz').subarray(0,-2))}),null],
  ['same-length preview SHA mismatch',()=>fixture({compressedPreviews:true,changeAsset:a=>a.set('runtime/scenario-previews.json.gz',gzipSync(Buffer.from('{}')))}),/integrity/],
  ['gzip expansion beyond8MiB',()=>fixture({compressedPreviews:true,changeAsset:a=>a.set('runtime/scenario-previews.json.gz',gzipSync(Buffer.alloc(9*1024*1024,32)))}),/too large/],
  ['declared preview length beyond8MiB',()=>fixture({compressedPreviews:true,mutateManifest:m=>m.previews.bytes=8*1024*1024+1}),/encoding/]
 ]){
  const broken=make();if(pattern)await assert.rejects(broken.boot,pattern,label);else await assert.rejects(broken.boot,undefined,label);
  assert.equal(broken.runCount,0,label+' must not initialize the campaign');assert.equal(broken.writes.size,0,label+' must not install assets');
 }
 const retried=fixture({failures:{'runtime/python.zip':2}});await retried.boot;assert.equal(retried.requests.filter(row=>row.name==='runtime/python.zip').length,3);assert.equal(retried.runCount,1);assert(retried.messages.some(row=>row.retrying));assert(retried.timers.every(timer=>!timer.active));
 const unavailable=fixture({failures:{'runtime/python.zip':9}});await assert.rejects(unavailable.boot);assert.equal(unavailable.requests.filter(row=>row.name==='runtime/python.zip').length,3,'transient retries stop after three attempts');assert.equal(unavailable.runCount,0);assert(unavailable.messages.some(row=>row.type==='fatal'));
 const missing=fixture({respond:name=>name==='runtime/python.zip'?new Response('missing',{status:404}):undefined});await assert.rejects(missing.boot);assert.equal(missing.requests.filter(row=>row.name==='runtime/python.zip').length,1,'permanent HTTP failures are not retried');
 const wrong=fixture({changeAsset:assets=>assets.set('runtime/python.zip',Buffer.from('tampered'))});await assert.rejects(wrong.boot,/integrity/);assert.equal(wrong.runCount,0);assert.equal(wrong.writes.size,0);assert.equal(wrong.requests.filter(row=>row.name==='runtime/python.zip').length,1,'SHA mismatch requires visible user retry rather than accepting corrupt data');
 const escaped=fixture({mutateManifest:manifest=>{manifest.python_bundle.url='https://outside.example/python.zip';}});await assert.rejects(escaped.boot,/asset/);assert.equal(escaped.requests.length,1,'runtime manifest cannot redirect downloads to an external origin');
 for(const value of ['runtime/../python.zip','runtime/catalogs/../python.zip','runtime//python.zip','runtime/python.zip?v=forged','runtime/python.zip#fragment'])assert.throws(()=>concurrent.assetUrl(value,'b'.repeat(64)),/asset/,'versioning cannot bypass canonical path checks');
 assert.throws(()=>concurrent.assetUrl('runtime/python.zip','forged?redirect=other'),/integrity/);
 const previous=fixture({mutateManifest:manifest=>{delete manifest.build_commit;}});await previous.boot;assert.equal(previous.messages.find(row=>row.type==='ready').build_commit,null,'an older manifest works without inventing a running version');
 const invalidVersion=fixture({mutateManifest:manifest=>{manifest.build_commit='not-a-commit';}});await assert.rejects(invalidVersion.boot,/version/);assert.equal(invalidVersion.runCount,0);
 const badCatalog=fixture({mutateManifest:manifest=>{manifest.catalogs[0].bytes++;}});await assert.rejects(badCatalog.boot,/size mismatch/);assert.equal(badCatalog.runCount,0);assert.equal(badCatalog.writes.size,0);
 let cancelled=false;
 const large=fixture({respond:name=>name==='runtime/python.zip'?new Response(new ReadableStream({start(controller){for(let i=0;i<65;i++)controller.enqueue(new Uint8Array(65536));},cancel(){cancelled=true;}})):undefined});await assert.rejects(large.boot,/too large/);assert(cancelled,'oversize streamed assets are cancelled before concatenation');assert.equal(large.requests.filter(row=>row.name==='runtime/python.zip').length,1);assert.equal(large.runCount,0);
 console.log('Browser worker boot: fresh manifest, reusable SHA URLs, actual running version, canonical boundaries, verified parallel startup, bounded retries/streams/LRU and unchanged dispatch passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
