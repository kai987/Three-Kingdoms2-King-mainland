import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,savePath,wasmPath,format,out,supplement]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1'||!['json','binary'].includes(format))throw Error('Bad input');
const bytes=await readFile(wasmPath),save=await readFile(savePath,'utf8');
const browser=await chromium.launch({channel:'chromium'});
try{
 const page=await browser.newPage();
 await page.route('**/browser-engine-worker.js*',async route=>{
   const res=await route.fetch(),s=await res.text(),marker="booting=false;self.postMessage({type:'ready'";
   if(!s.includes(marker))throw Error('Worker boundary changed');
   await route.fulfill({response:res,body:s.replace(marker,'self.probe=s=>py.runPython(s);'+marker)});
 });
 await page.goto(url);await page.locator('#game-loading-start').click({timeout:180000});
 await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 const w=page.workers().at(-1);
 const init=await w.evaluate(async({bytes,format})=>{
   self.probeFormat=format;
   const start=performance.now();
   const {instance}=await WebAssembly.instantiate(new Uint8Array(bytes),{perf:{now:()=>performance.now()}});
   const elapsed=performance.now()-start,exports=instance.exports;
   const encoder=new TextEncoder(),decoder=new TextDecoder();
   self.probeExchange=payload=>{
     const t=performance.now();
     const borrowed=format==='binary'?payload.getBuffer('u8'):null;
     let n;
     try{
       const data=borrowed?borrowed.data:encoder.encode(payload);
       n=data.byteLength;if(n>524288)throw Error('Probe input limit');
       const ptr=exports.input();new Uint8Array(exports.memory.buffer,ptr,n).set(data);
     } finally {borrowed?.release();}
     const sent=performance.now();
     const size=exports.exchange(n,format==='binary'?1:0);
     if(size<0)throw Error('Stale, invalid or unbounded frame');
     const processed=performance.now(),ptr=exports.output(),raw=new Uint8Array(exports.memory.buffer,ptr,size);
     const result=format==='binary'?new Uint8Array(raw):decoder.decode(raw);
     const received=performance.now();
     self.metrics.push({bytes_in:n,bytes_out:size,input_copy_ms:sent-t,core_ms:processed-sent,
       response_copy_ms:received-processed,parse_ms:exports.metric(0),refresh_ms:exports.metric(1),
       construct_ms:exports.metric(2),response_encode_ms:exports.metric(3),memory:exports.memory.buffer.byteLength});
     return result;
   };
   return elapsed;
 },{bytes:[...bytes],format});
 const code=await readFile(new URL('interface.py',import.meta.url),'utf8')+(supplement?'\n'+await readFile(new URL('complete_interface.py',import.meta.url),'utf8'):'');
 await w.evaluate(s=>self.probe(s+'\nprof=RecoveryProfile()'),code);
 const samples=[];
 for(let i=0;i<3;i++){
   if(!await page.evaluate(s=>loadSave(s),save))throw Error('restore failed');
   await w.evaluate(()=>{self.metrics=[];self.probe('prof.reset()');});
   if(!await page.evaluate(()=>command('observe_turn')))throw Error('command failed');
   const {phases,wire}=await w.evaluate(()=>({phases:JSON.parse(self.probe('json.dumps(prof.finish())')).phases,wire:self.metrics}));
   const result=await page.evaluate(async()=>{const s=await request('/api/save');return {save:s.checksum,rng:s.state.rng}});
   samples.push({...result,phases,wire});
 }
 await writeFile(out,JSON.stringify({format,browser:browser.version(),input:createHash('sha256').update(save).digest('hex'),
   wasm_sha256:createHash('sha256').update(bytes).digest('hex'),wasm_bytes:bytes.length,init_ms:init,samples})+'\n');
}finally{await browser.close();}
