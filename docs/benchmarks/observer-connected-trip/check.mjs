// Diagnostic hooks exist only on an intercepted loopback worker response.
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
const require=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url));
const {chromium}=require('playwright');
const [url,save,mode,out,count='3']=process.argv.slice(2);
if(!out||!['localhost','127.0.0.1'].includes(new URL(url).hostname))throw Error('Expected local export and checkpoint');
const browser=await chromium.launch({channel:'chromium'});
try{
 const page=await browser.newPage(), input=await readFile(save,'utf8');
 await page.route('**/browser-engine-worker.js*',async route=>{
  const response=await route.fetch(),src=await response.text(),marker="booting=false;self.postMessage({type:'ready'";
  if(!src.includes(marker))throw Error('Worker hook missing');
  await route.fulfill({response,body:src.replace(marker,"self.probe=s=>py.runPython(s);self.wasmHeap=()=>py._module.HEAPU8.buffer.byteLength;self.stage=(name,data)=>py.FS.writeFile('/tmp/'+name,new Uint8Array(data));"+marker)});
 });
 await page.goto(url);await page.locator('#game-loading-start').click({timeout:180000});
 await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 let startup=null;
 const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
 const call=s=>worker.evaluate(s=>self.probe(s),s);
 if(['abi','registered','crossing'].includes(mode)){
  const fsDir=new URL('file://'+process.cwd()+'/build/connected-trip/');
  const binary='trip_probe.cpython-314-wasm32-emscripten.so';
  const hash=createHash('sha256').update(await readFile(new URL(binary,fsDir))).digest('hex');
  startup=await worker.evaluate(async ({name,href,hash})=>{
   const heapBefore=self.wasmHeap(),start=performance.now();
   const response=await fetch(href);
   if(!response.ok)throw Error('Native probe unavailable');
   const data=await response.arrayBuffer(),downloaded=performance.now();
   const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('');
   if(digest!==hash)throw Error('Native probe digest mismatch');
   self.stage(name,data);
   const origin=self.probe("import sys;sys.path.insert(0,'/tmp');import trip_probe;trip_probe.__file__");
   if(origin!=='/tmp/'+name)throw Error('Native probe not active');
   return {origin,sha256:digest,bytes:data.byteLength,download_ms:downloaded-start,
    verify_install_import_ms:performance.now()-downloaded,heap_before:heapBefore,heap_after:self.wasmHeap()};
  },{name:binary,href:new URL('/'+binary,url).href,hash});
  const captured=JSON.parse(await readFile(new URL('capture.json',fsDir),'utf8')).samples[0].probe;
  await call("import sys;sys.path.insert(0,'/tmp');oracle_json="+JSON.stringify(JSON.stringify(captured)));
 }
 const hook=await readFile(new URL('probe.py',import.meta.url),'utf8');
 await call('probe_mode='+JSON.stringify(mode)+'\n'+hook);
 const samples=[];
 for(let i=0;i<Number(count);i++){
  if(!await page.evaluate(s=>loadSave(s),input))throw Error('Restore failed');
  await page.locator('#observer-speed').selectOption('instant');
  await call('reset_trip_probe()');
  const receipt=await page.evaluate(async()=>{
   const turn=view.game.turn,start=performance.now();
   if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
   const ms=performance.now()-start;
   const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
    Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
   const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
   return {turn,ms,save:(await request('/api/save')).checksum,view:Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('')};
  });
  samples.push({...receipt,probe:JSON.parse(await call('json.dumps(finish_trip_probe())'))});
 }
 await writeFile(out,JSON.stringify({mode,browser:browser.version(),startup,samples})+'\n');
}finally{await browser.close();}
