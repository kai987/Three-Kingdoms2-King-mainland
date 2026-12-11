// Isolated, equal-input ABI diagnostic. Persist only digests and aggregate times in evidence.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,savePath,directory]=process.argv.slice(2);
if(!directory||new URL(url).hostname!=='127.0.0.1')throw Error('Expected loopback export and scratch directory');
const browser=await chromium.launch({channel:'chromium'}), save=await readFile(savePath,'utf8');
const sha=s=>createHash('sha256').update(s).digest('hex');
try{
 const page=await browser.newPage();
 await page.route('**/march-abi.js*',async route=>{
  const res=await route.fetch(),src=await res.text();
  const tag='return decoder.decode(new Uint8Array(api.memory.buffer,output,length));';
  if(!src.includes(tag))throw Error('ABI boundary changed');
  await route.fulfill({response:res,body:src.replace(tag,'const response=decoder.decode(new Uint8Array(api.memory.buffer,output,length));(self.requestTrace??=[]).push([request,response,Boolean(self.inJuly)]);return response;')});
 });
 await page.goto(url);await page.locator('#game-loading-start').click({timeout:180000});
 await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 if(!await page.evaluate(s=>loadSave(s),save))throw Error('Restore failed');
 const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
 await worker.evaluate(()=>self.inJuly=true);
 if(!await page.evaluate(()=>command('observe_turn')))throw Error('Command failed');
 await worker.evaluate(()=>self.inJuly=false);
 const trace=await worker.evaluate(()=>self.requestTrace);
 if(trace.filter(r=>r[2]).length!==73)throw Error('Unexpected July request count');
 await writeFile(directory+'/trace-private.json',JSON.stringify(trace));
 const record={browser:browser.version(),save:await page.evaluate(async()=>(await request('/api/save')).checksum),
  stream:trace.map(([q,r,measured])=>({op:JSON.parse(q).op,measured,request_sha:sha(q),reply_sha:sha(r),input_bytes:Buffer.byteLength(q),output_bytes:Buffer.byteLength(r)})),samples:[]};
 // A fresh instance for every sequential replay; replay the actual setup prefix before starting its July clock.
 for(let trial=0;trial<3;trial++)record.samples.push(await worker.evaluate(async trace=>{
  const api=(await WebAssembly.instantiate(await (await fetch('wasm/march_core.wasm')).arrayBuffer(),{})).instance.exports;
  const enc=new TextEncoder(),dec=new TextDecoder(),ops={};
  for(const [request,expected,active] of trace){
   const name=JSON.parse(request).op,t=performance.now(),bytes=enc.encode(request),i=api.march_alloc(bytes.length);
   let o=0,n=0,one,k,reply;
   try{
    new Uint8Array(api.memory.buffer,i,bytes.length).set(bytes);
    one=performance.now();o=api.march_call(i,bytes.length);k=performance.now()-one;n=api.march_result_len();
    reply=dec.decode(new Uint8Array(api.memory.buffer,o,n));
   }finally{if(o&&n)api.march_free(o,n);api.march_free(i,bytes.length);}
   const total=performance.now()-t;
   if(expected!==reply)throw Error('WASM replay disagrees on '+name);
   if(active){const row=ops[name]??=[0,0,0];row[0]++;row[1]+=k;row[2]+=total;}
  }
  return ops;
 },trace));
 await writeFile(directory+'/matched-wasm.json',JSON.stringify(record)+'\n');
}finally{await browser.close();}
