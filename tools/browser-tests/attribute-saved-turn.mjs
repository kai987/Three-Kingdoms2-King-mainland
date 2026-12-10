import {chromium} from 'playwright';
import {heapReader} from './observer-heap-reader.mjs';
import {readFile} from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';

const exec=promisify(execFile);
async function browserRss(browserSession){
  if(process.platform==='win32') return null;
  const {processInfo}=await browserSession.send('SystemInfo.getProcessInfo');
  const ids=processInfo.map(process=>process.id).filter(pid=>pid>0);
  const {stdout}=await exec('ps',['-o','rss=','-p',ids.join(',')]);
  return stdout.trim().split(/\s+/).reduce((sum,kib)=>sum+Number(kib)*1024,0);
}
const [url, file, detail] = process.argv.slice(2);
if (!file || !['localhost','127.0.0.1'].includes(new URL(url).hostname)) throw Error('Expected local game URL and save');
const browser=await chromium.launch({channel:'chromium'});
try {
  const page=await browser.newPage();
  let hooks=await readFile(new URL('./observer-runtime-hooks.py',import.meta.url),'utf8');
  if(detail==='physical' || detail==='physical-functions') hooks+='\n_trace_prep_lines='+
    (detail==='physical'?'True':'False')+'\n'+await readFile(new URL('./physical-profile-hooks.py',import.meta.url),'utf8');
  const strategic=detail==='strategic-owners';
  const cargo=strategic || ['cargo-turn','cargo-search'].includes(detail);
  if(cargo) hooks='_cargo_detail='+(detail==='cargo-search'?'True':'False')+'\n'+
    await readFile(new URL('./cargo-turn-hooks.py',import.meta.url),'utf8');
  if(strategic) hooks+='\n'+await readFile(new URL('./strategic-owner-hooks.py',import.meta.url),'utf8');
  const coherent=['coherent-quotes','coherent-quotes-size'].includes(detail);
  if(coherent) hooks='_quote_size='+
    (detail.endsWith('-size')?'True':'False')+'\n'+await readFile(new URL('./coherent-quote-hooks.py',import.meta.url),'utf8');
  if(detail==='faction-planning') hooks=await readFile(new URL('./faction-planning-hooks.py',import.meta.url),'utf8');
  if(detail==='physical-wire') hooks=await readFile(new URL('./physical-wire-hooks.py',import.meta.url),'utf8');
  let component = '';
  if(detail?.startsWith('supply-boundary')) {
    component='self.supplyComponentTimes={acquire:0,compute:0,write:0,release:0,calls:0};\n'+await readFile(new URL('./supply-price-batch.js',import.meta.url),'utf8');
    hooks='_boundary_mode='+JSON.stringify(detail)+'\n'+await readFile(new URL('./supply-boundary-hooks.py',import.meta.url),'utf8');
  }
  if(!cargo && detail!=='physical-wire' && detail!=='faction-planning' && !detail?.startsWith('supply-boundary')) await page.route('**/march-abi.js*',async route=>{
    const response=await route.fetch();
    let source=await response.text();
    for(const [marker,replacement] of [
      ['const bytes=encoder.encode(request)', 'const t0=performance.now();const bytes=encoder.encode(request)'],
      ['output=api.march_call(input,bytes.length);','const t1=performance.now();output=api.march_call(input,bytes.length);const t2=performance.now();'],
      ['return decoder.decode(new Uint8Array(api.memory.buffer,output,length));',
       'const reply=decoder.decode(new Uint8Array(api.memory.buffer,output,length));const t3=performance.now();if(self.abiSamples) self.abiSamples.push([JSON.parse(request).op,bytes.length,length,t1-t0,t2-t1,t3-t2'+(coherent?',Boolean(self.insideSupplyPage),Boolean(self.insideRouteQuery)':'')+']);return reply;']
    ]){
      if(!source.includes(marker))throw Error('WASM profiling boundary changed');
      source=source.replace(marker,replacement);
    }
    await route.fulfill({response,body:source});
  });
  await page.route('**/browser-engine-worker.js*', async route=>{
    const response=await route.fetch(), text=await response.text();
    const marker="booting=false;self.postMessage({type:'ready'";
    if(!text.includes(marker)) throw Error('Worker startup boundary changed');
    const edges=text.replace("const result=typeof message.view_cache", "self.dispatchStart=performance.now();const result=typeof message.view_cache")
      .replace('const value=result.toJs({dict_converter:Object.fromEntries});',
        'self.dispatchEnd=performance.now();const value=result.toJs({dict_converter:Object.fromEntries});self.convertEnd=performance.now();self.replySize=value.body.length;self.payloadUnit=typeof value.body==="string"?"UTF-16 code units":"bytes";');
    await route.fulfill({response,body:edges.replace(marker,component+'\nself.workerReadyMs=performance.now();self.memory=()=>py._module.HEAPU8.buffer.byteLength;self.startProfile=()=>py.runPython('+JSON.stringify(hooks)+');self.profile=()=>py.runPython("json.dumps(_read())");'+marker)});
  });
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  if(!await page.evaluate(s=>loadSave(s),await readFile(file,'utf8'))) throw Error('Restore failed');
  await page.locator('#observer-speed').selectOption('instant');
  const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
  const browserSession=await browser.newBrowserCDPSession();
  const readHeap=detail?.endsWith('-size')?await heapReader(page,browserSession,worker):null;
  const heapBefore=readHeap?await readHeap():null;
  const rssBefore=await browserRss(browserSession);
  const workerReady=await worker.evaluate(()=>self.workerReadyMs);
  const memoryBefore=await worker.evaluate(()=>self.memory());
  await worker.evaluate(()=>{ self.abiSamples=[]; self.startProfile(); });
  const measured=await page.evaluate(async()=>{
    const times={};
    function wrap(fn,name) {
      return function(...args){
        const start=performance.now();
        const record=()=>{times[name]=(times[name]||0)+performance.now()-start;};
        const v=fn.apply(this,args);
        if(v instanceof Promise) return v.finally(record);
        record();return v;
      };
    }
    Response.prototype.json=wrap(Response.prototype.json,'response_json');
    if(viewCache) viewCache.hydrate=wrap(viewCache.hydrate,'hydrate');
    window.fetch=wrap(window.fetch,'fetch');
    request=wrap(request,'request');render=wrap(render,'render');renderMap=wrap(renderMap,'map');
    const turn=view.game.turn,start=performance.now(),ok=await command('observe_turn');
    if(!ok||view.game.turn!==turn+1)throw Error('Turn failed');
    return {turn,total_ms:performance.now()-start,...times};
  });
  const bridge=await worker.evaluate(()=>({wasm_calls:self.abiSamples,supply_component:self.supplyComponentTimes,dispatch:self.dispatchEnd-self.dispatchStart,
    conversion:self.convertEnd-self.dispatchEnd,body_length:self.replySize,unit:self.payloadUnit}));
  const python=JSON.parse(await worker.evaluate(()=>self.profile()));
  const phases=(strategic || detail==='cargo-turn')?python.elapsed_ms:python.owners_ms;
  const py=(strategic || detail==='cargo-turn')?Object.values(phases).reduce((a,b)=>a+b,0):
    Object.values(python.functions).reduce((t,r)=>t+r[2],0);
  const buckets={...phases,worker_message_and_other:measured.fetch-py,
    response_decode_and_request:measured.request-measured.fetch,
    map:measured.map,other_render:measured.render-measured.map,
    other_main_thread:measured.total_ms-measured.request-measured.render};
  const canonicalView=(coherent || cargo)?await page.evaluate(async()=>{
    const bytes=new TextEncoder().encode(JSON.stringify(view,(_,v)=>v && typeof v==='object' && !Array.isArray(v)
      ? Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v));
    const hash=await crypto.subtle.digest('SHA-256',bytes);
    return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
  }):undefined;
  console.log(JSON.stringify({measured,python,buckets,bridge,canonical_view:canonicalView,v8_heap:readHeap?[heapBefore,await readHeap()]:undefined,browser_aggregate_rss_bytes:[rssBefore,await browserRss(browserSession)],worker_ready_ms:workerReady,pyodide_linear_memory_bytes:[memoryBefore,await worker.evaluate(()=>self.memory())],checksum:await page.evaluate(async()=>(await request('/api/save')).checksum)}));
} finally {await browser.close();}
