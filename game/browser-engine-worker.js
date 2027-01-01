/* Fixed game operations only. No user code evaluation or cross-player state. */
import {loadPyodide} from './vendor/pyodide/pyodide.mjs';
import './march-abi.js';
const base=new URL('.',self.location.href),decoder=new TextDecoder('utf-8',{fatal:true});
let py,bridge,manifest,booting=true,stage='manifest',receivedBytes=0,runtimeReady=false;const loaded=new Set();
// The campaign queue is serial. Only one stateless suffix can be in flight.
// Clone the verified module, never the game's memory, credentials or RNG.
function canSplitBatches(nav){
 // Match the bundled Pyodide 314.0.7 getPyEMTrampolinePtr guard. On
 // iOS it calls Python through JS frames, which cannot suspend even
 // when JSPI exists and can_run_sync() returns true. Stay in this Worker.
 return nav?.hardwareConcurrency>=4&&!/iPad|iPhone|iPod/.test(nav.userAgent)
  &&!(nav.platform==='MacIntel'&&nav.maxTouchPoints>1);
}
const parallel=typeof Worker==='function'&&typeof WebAssembly.Suspending==='function'
 &&canSplitBatches(self.navigator);
function batchHelper(module){
 let worker=null,serial=0,failed=false;
 return raw=>{
  if(failed)return null;
  return new Promise(resolve=>{
   const id=++serial;
   const done=value=>{
    clearTimeout(timer);
    if(!value){
     failed=true;worker?.terminate();worker=null;
    }else worker.onmessage=worker.onerror=worker.onmessageerror=null;
    resolve(value||'');
   };
   const timer=setTimeout(()=>done(''),2000);
   try{
    const fresh=!worker;
    worker??=new Worker(new URL('march-worker.js?v='+manifest.ai_wasm_sha256,base),{name:'campaign-quotes'});
    worker.onerror=e=>{e.preventDefault();done('');};
    worker.onmessageerror=()=>done('');
    worker.onmessage=e=>done(e.data?.id===id&&typeof e.data.raw==='string'?e.data.raw:'');
    worker.postMessage({id,raw,module:fresh?module:null});
   }catch{done('');}
  });
 };
}
function progress(extra={}){if(booting)self.postMessage({type:'progress',phase:stage,receivedBytes,runtimeReady,...extra});}
function assetUrl(value,expected=null){
 if(value==='wasm/march_core.wasm' && /^[a-f0-9]{64}$/.test(expected||'')){
  const url=new URL(value,base);url.searchParams.set('v',expected);return url;
 }
 if(typeof value!=='string'||!/^runtime\/[A-Za-z0-9_./-]+$/.test(value))throw Error('Invalid runtime asset');
 if(value.split('/').some(part=>!part||part==='.'||part==='..'))throw Error('Invalid runtime asset');
 const url=new URL(value,base);if(url.origin!==base.origin||!url.pathname.startsWith(base.pathname+'runtime/'))throw Error('Invalid runtime asset');
 if(expected!==null){if(!/^[a-f0-9]{64}$/.test(expected))throw Error('Invalid runtime integrity');url.searchParams.set('v',expected);}return url;
}
async function boundedBytes(response,limit,count=false,expectedSize=0){
 const size=Number(response.headers?.get('content-length'));if(size>limit)throw Error('Runtime asset too large');
 if(!response.body?.getReader){const raw=new Uint8Array(await response.arrayBuffer());if(raw.length>limit)throw Error('Runtime asset too large');if(count){receivedBytes+=raw.length;progress();}return raw;}
 // For a size-checked gzip manifest write directly into the destination.
 // Never trust Content-Length to allocate space or to relax the absolute cap.
 const output=expectedSize?new Uint8Array(Math.min(limit,expectedSize)):null;
 const reader=response.body.getReader(),chunks=[];let length=0,lastProgress=0;
 try{while(true){const {done,value}=await reader.read();if(done)break;length+=value.byteLength;if(length>limit||output&&length>output.length){await reader.cancel();throw Error('Runtime asset too large');}
  if(output)output.set(value,length-value.byteLength);else chunks.push(value);
  if(count){receivedBytes+=value.byteLength;if(receivedBytes-lastProgress>=65536){lastProgress=receivedBytes;progress();}}}}
 finally{reader.releaseLock();}
 if(output)return output.subarray(0,length);
 const raw=new Uint8Array(length);let offset=0;for(const chunk of chunks){raw.set(chunk,offset);offset+=chunk.byteLength;}if(count)progress();return raw;
}
async function bytes(url,limit,expected=null,fresh=false){
 const address=assetUrl(url,expected);
 // Only the public manifest bypasses CDN/browser freshness. Verified bundles
 // remain reusable under URLs keyed by their expected content identity.
 if(fresh)address.searchParams.set('t',String(Date.now()));
 for(let attempt=0;attempt<3;attempt++){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),30000);
  try{
   const response=await fetch(address,{signal:controller.signal,...(fresh?{cache:'no-store'}:{})});
   if(!response.ok){const error=Error('Runtime asset unavailable');error.retryable=response.status===408||response.status===429||response.status>=500;throw error;}
   return await boundedBytes(response,limit,true);
  }catch(error){
   controller.abort();clearTimeout(timer);
   if(attempt===2||error.retryable===false||error.message==='Runtime asset too large')throw error;
   progress({retrying:true});await new Promise(resolve=>setTimeout(resolve,500*(attempt+1)));
  }finally{clearTimeout(timer);}
 }
}
async function verified(data,expected){
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('');
 if(!/^[a-f0-9]{64}$/.test(expected||'')||digest!==expected)throw Error('Runtime integrity mismatch');return data;
}
function filePath(value){return typeof value==='string'&&/^\/tk2\/game\/data\/(?:campaigns|supplements)\/[A-Za-z0-9_-]+\.json$/.test(value);}
async function catalogData(row){
 const zipped=await bytes(row.url,4*1024*1024,row.sha256);
 const stream=new Blob([zipped]).stream().pipeThrough(new DecompressionStream('gzip'));
 const raw=await boundedBytes(new Response(stream),16*1024*1024,false,row.bytes);
 if(raw.length!==row.bytes)throw Error('Catalog size mismatch');await verified(raw,row.sha256);return raw;
}
async function previewData(row){
 const zipped=await bytes(row.url,8*1024*1024,row.sha256);
 let raw=zipped;
 if(row.encoding!==undefined){
  if(row.encoding!=='gzip'||!Number.isSafeInteger(row.bytes)||row.bytes<1||row.bytes>8*1024*1024)throw Error('Invalid preview encoding');
  const stream=new Blob([zipped]).stream().pipeThrough(new DecompressionStream('gzip'));
  raw=await boundedBytes(new Response(stream),8*1024*1024,false,row.bytes);
  if(raw.length!==row.bytes)throw Error('Preview size mismatch');
 }
 return verified(raw,row.sha256);
}
function installCatalog(row,raw){
 py.FS.mkdirTree(row.path.slice(0,row.path.lastIndexOf('/')));py.FS.writeFile(row.path,raw);loaded.add(row.id);
 while(loaded.size>2){
  const oldest=loaded.values().next().value;loaded.delete(oldest);
  const retired=manifest.catalogs.find(row=>row.id===oldest);if(retired&&filePath(retired.path))py.FS.unlink(retired.path);
 }
}
async function catalog(id){
 if(loaded.has(id)){loaded.delete(id);loaded.add(id);return;}
 const row=manifest.catalogs.find(row=>row.id===id);if(!row||!filePath(row.path))return;
 installCatalog(row,await catalogData(row));
}
function requestedScenario(path,body){
 const url=new URL(path,'https://game.invalid');
 if(['/api/city-preview','/api/march-config'].includes(url.pathname))return url.searchParams.get('scenario');
 try{const value=typeof body==='string'?JSON.parse(body):body;
  if(url.pathname==='/api/command'&&value?.kind==='new')return value.payload?.scenario;
  if(url.pathname==='/api/load')return value?.save?.scenario;
 }catch{/* Invalid JSON is rejected by the Python request boundary. */}
 return null;
}
// Optional, one-shot projection for the very first empty view. It must
// never mask a load, a command or a later refresh, even on a failed POST.
let opening;
function openingResponse(raw,previews,compact){
 const value=JSON.parse(decoder.decode(raw));
 if(value.transport!=='tk2-view-v1'||value.view?.revision!==0||value.view.game!==null||!value.static_catalog)return;
 // BrowserRuntime has already validated all row indices, IDs and size limits.
 // Send each shared route table just once. Both inputs are verified,
 // compact JSON objects. Older clients still receive expanded rows.
 if(compact&&raw[raw.length-1]===125){
  const field=new TextEncoder().encode(',"packed_scenarios":');
  const out=new Uint8Array(raw.length+field.length+previews.length);
  out.set(raw.subarray(0,-1));out.set(field,raw.length-1);
  out.set(previews,raw.length-1+field.length);out[out.length-1]=125;
  return out.buffer;
 }
 const packed=JSON.parse(decoder.decode(previews));
 if(packed.schema!=='tk2-scenario-previews-v1')return;
 value.shared_scenarios=packed.rows.map(({values,refs})=>{
  for(const [field,index] of Object.entries(refs))values[field]=packed.shared[index].value;
  return values;
 });
 return new TextEncoder().encode(JSON.stringify(value)).buffer;
}
const boot=(async()=>{
 progress();manifest=JSON.parse(decoder.decode(await bytes('runtime/engine-manifest.json',1024*1024,null,true)));
 if(manifest.schema!=='tk2-browser-engine-v1'||manifest.pyodide_version!=='314.0.7'||!Array.isArray(manifest.catalogs)||!manifest.catalogs.length||manifest.catalogs.length>64)throw Error('Invalid runtime manifest');
 if(manifest.build_commit!==undefined&&!/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/.test(manifest.build_commit))throw Error('Invalid runtime version');
 const identities=new Set();for(const row of manifest.catalogs){
  if(!row||typeof row.id!=='string'||!/^[A-Za-z0-9_-]+$/.test(row.id)||identities.has(row.id)||!filePath(row.path)||!Number.isSafeInteger(row.bytes)||row.bytes<1||row.bytes>16*1024*1024||!/^[a-f0-9]{64}$/.test(row.sha256||''))throw Error('Invalid catalog manifest');
  identities.add(row.id);assetUrl(row.url,row.sha256);
 }
 const initial=manifest.catalogs.find(row=>row.id===manifest.initial_scenario);if(!initial)throw Error('Invalid initial scenario');
 assetUrl(manifest.python_bundle?.url,manifest.python_bundle?.sha256);assetUrl(manifest.previews?.url,manifest.previews?.sha256);
 stage='loading';progress();
 // Only verified game assets run in parallel with Pyodide. No campaign or RNG
 // exists until every asset has passed its size and SHA checks.
 // This optional acceleration does not gate startup on another download.
 let snapshot;
 if(manifest.opening_view)previewData(manifest.opening_view).then(data=>{snapshot=data;},()=>{});
 const [runtime,bundle,previews,initialData,aiCore]=await Promise.all([
  loadPyodide({indexURL:new URL('vendor/pyodide/',base).href}).then(value=>{runtimeReady=true;progress();return value;}),
  bytes(manifest.python_bundle.url,4*1024*1024,manifest.python_bundle.sha256).then(data=>verified(data,manifest.python_bundle.sha256)),
  previewData(manifest.previews),
  catalogData(initial),
  bytes('wasm/march_core.wasm',4*1024*1024,manifest.ai_wasm_sha256)
   .then(data=>verified(data,manifest.ai_wasm_sha256)).then(data=>WebAssembly.instantiate(data,{}))
   .then(({instance,module})=>({call:globalThis.Tk2MarchABI.createRawClient(instance),module}))
 ]);
 py=runtime;stage='initializing';progress();py.unpackArchive(bundle,'zip',{extractDir:'/tk2'});installCatalog(initial,initialData);
 py.globals.set('_tk2_ai_call',aiCore.call);
 py.globals.set('_tk2_ai_batch',parallel?batchHelper(aiCore.module):false);
 py.globals.set('_tk2_paths',JSON.stringify(Object.fromEntries(manifest.catalogs.map(row=>[row.id,row.path]))));
 py.globals.set('_tk2_previews',decoder.decode(previews));py.globals.set('_tk2_initial',manifest.initial_scenario);
 bridge=py.runPython(`import sys, json, os
sys.path.insert(0, '/tk2/source')
os.environ['MARCH_CORE_BACKEND'] = 'python'
from remake.ai_core import install_web
install_web(_tk2_ai_call, _tk2_ai_batch)
from remake.browser_runtime import BrowserRuntime
from remake.session import configure_game_process
configure_game_process()
BrowserRuntime(json.loads(_tk2_paths), json.loads(_tk2_previews), _tk2_initial)`);
 // The Python runtime owns its validated objects now.
 py.globals.delete?.('_tk2_previews');
 if(snapshot)opening=compact=>openingResponse(snapshot,previews,compact);
 booting=false;self.postMessage({type:'ready',build_commit:manifest.build_commit||null,shared_scenarios:true});
})();
boot.catch(()=>{booting=false;self.postMessage({type:'fatal'});});
let queue=Promise.resolve();
self.onmessage=event=>{
 const message=event.data||{};
 if(message.type!=='request'||!Number.isSafeInteger(message.id)||typeof message.path!=='string'||message.path.length>1024||!['GET','POST'].includes(message.method)||message.body!==null&&typeof message.body!=='string')return;
 queue=queue.then(async()=>{
  try{
   await boot;
   const first=opening;opening=null;
   if(first&&message.method==='GET'&&message.path==='/api/state'&&message.body===null&&
      message.view_cache==='scenarios-v1||'&&message.accept_utf8===true&&message.shared_rows===true){
    try{
     const buffer=first(message.packed_previews===true);
     if(buffer){self.postMessage({type:'response',id:message.id,status:200,body:buffer},[buffer]);return;}
    }catch{ /* A missing projection falls back to the live engine. */ }
   }
   if(message.body!==null&&new TextEncoder().encode(message.body).length>2*1024*1024){self.postMessage({type:'response',id:message.id,status:413,body:'{"error":"Request too large"}'});return;}
   const scenario=requestedScenario(message.path,message.body);if(scenario)await catalog(scenario);
   // Pyodide314 preserves JS null as JsNull; omit the optional Python body
   // argument for GET rather than accidentally submitting a nonempty body.
   let result;
   if(typeof message.view_cache==='string'){
    const bytes=message.accept_utf8===true&&typeof bridge.dispatch_compact_bytes==='function';
    const dispatch=bytes?(message.shared_rows===true&&typeof bridge.dispatch_shared_bytes==='function'
     ?bridge.dispatch_shared_bytes:bridge.dispatch_compact_bytes):bridge.dispatch_compact_json;
    const args=[message.path,message.method,message.body??'',message.view_cache];
    // No command is retried. The optional switch lets Python wait for its
    // read-only sibling while the normal Worker event loop receives replies.
    result=parallel&&message.path==='/api/command'&&typeof dispatch.callPromising==='function'
     ?await dispatch.callPromising(...args):dispatch.apply(bridge,args);
   }else result=message.body===null?bridge.dispatch_json(message.path,message.method):bridge.dispatch_json(message.path,message.method,message.body);
   try{
    const value=result.toJs({dict_converter:Object.fromEntries});
    if(ArrayBuffer.isView(value.body)){
     // Pyodide converted Python bytes to a JS-owned typed array. Only transfer the reply's own bytes.
     const bytes=value.body;
     const buffer=bytes.byteOffset===0&&bytes.byteLength===bytes.buffer.byteLength
      ?bytes.buffer:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
     self.postMessage({type:'response',id:message.id,status:value.status,body:buffer},[buffer]);
    }else{
     self.postMessage({type:'response',id:message.id,status:value.status,body:value.body});
    }
   }finally{result.destroy();}
  }catch{self.postMessage({type:'response',id:message.id,status:503,body:'{"error":"遊戲資料載入失敗。／ゲームデータを読み込めません。"}'});}
 });
};
