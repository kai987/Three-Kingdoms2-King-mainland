// Identical self-hosted export, private per-run worker, ordinary public command.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
const dir=new URL('./',import.meta.url),root=new URL('../../../',dir);
const {chromium}=createRequire(new URL('tools/browser-tests/package.json',root))('playwright');
const [url,path,config,mode,output]=process.argv.slice(2);
if(!['localhost','127.0.0.1'].includes(new URL(url).hostname)||!['A','B'].includes(config))throw Error('Loopback A/B only');
const save=await readFile(path,'utf8');
const browser=await chromium.launch({channel:'chromium'});
try{
 const page=await browser.newPage();
 await page.route('**/browser-engine-worker.js*',async route=>{
  const response=await route.fetch();let src=await response.text();
  function sub(from,to){if(!src.includes(from))throw Error('Missing worker boundary '+from);src=src.replace(from,to);}
  if(config==='B')sub('install_web(_tk2_ai_call)','install_web(None)');
  sub('const result=typeof message.view_cache','const start=performance.now();const result=typeof message.view_cache');
  sub('const value=result.toJs({dict_converter:Object.fromEntries});',
      'const engine=performance.now();const value=result.toJs({dict_converter:Object.fromEntries});if(message.path==="/api/command")self.lastEngine={ms:engine-start,conversion_ms:performance.now()-engine,bytes:value.body.byteLength};');
  if(mode==='integrity')sub("booting=false;self.postMessage","py.globals.set('_arch_runtime',bridge);booting=false;self.postMessage");
  sub("booting=false;self.postMessage({type:'ready'", "self.pyEval=s=>py.runPython(s);self.put=(p,s)=>{py.FS.mkdirTree(p.slice(0,p.lastIndexOf('/')));py.FS.writeFile(p,s)};self.heap=()=>py._module.HEAPU8.buffer.byteLength;booting=false;self.postMessage({type:'ready'");
  await route.fulfill({response,body:src});
 });
 const start=performance.now();await page.goto(url);
 await page.waitForFunction(()=>globalThis.GameBrowserEngine?.ready||globalThis.GameBrowserEngine?.failed,null,{timeout:180000});
 const ready=performance.now()-start;
 if(await page.evaluate(()=>GameBrowserEngine.failed))throw Error('Boot failed');
 const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
 const call=s=>worker.evaluate(s=>self.pyEval(s),s);
 const put=(p,s)=>worker.evaluate(([p,s])=>self.put(p,s),[p,s]);
 const identity=JSON.parse(await call(`import os,sys,json
from pathlib import Path
from remake import ai_core,march_core
os.chdir('/tk2')
json.dumps(dict(python=sys.version,web_callback=ai_core._web_call is not None,march=march_core.backend_status()))`));
 if(identity.web_callback!==(config==='A')||identity.march.engine!=='python')throw Error('Wrong backend');
 const result={config,mode,browser:browser.version(),identity,init_ms:ready,input:createHash('sha256').update(save).digest('hex'),samples:[]};
 await page.locator('#game-loading-start').click({timeout:180000});await page.waitForFunction(()=>view&&!busy);
 if(mode==='phases'){
  await call(await readFile(new URL('phases.py',dir),'utf8')+'\nprof=Phases();prof.active=False');
  await page.evaluate(()=>{
   window.archTimes=null;
   const wrap=(fn,key)=>function(...args){
    if(!archTimes)return fn.apply(this,args);
    const t=performance.now(),v=fn.apply(this,args);
    const add=()=>{archTimes[key]=(archTimes[key]||0)+performance.now()-t;};
    if(v?.then)return v.finally(add);
    add();return v;
   };
   window.fetch=wrap(window.fetch,'fetch');
   Response.prototype.json=wrap(Response.prototype.json,'json');
   request=wrap(request,'request');viewCache.hydrate=wrap(viewCache.hydrate,'hydrate');
   render=wrap(render,'render');
  });
 }
 for(let i=0;i<(mode==='receipts'?1:3);i++){
  if(!await page.evaluate(data=>loadSave(data),save))throw Error('Restore failed');
  await page.locator('#observer-speed').selectOption('instant');
  if(mode==='integrity'){
   result.integrity=JSON.parse(await call(await readFile(new URL('integrity.py',dir),'utf8')+'\njson.dumps(integrity(_arch_runtime))'));
   result.wasm_capacity=await worker.evaluate(()=>self.heap());
   const cdp=await browser.newBrowserCDPSession();
   const ids=(await cdp.send('SystemInfo.getProcessInfo')).processInfo.map(x=>x.id).filter(x=>x>0);
   const {execFileSync}=await import('node:child_process');
   result.browser_aggregate_rss_bytes=execFileSync('ps',['-o','rss=','-p',ids.join(',')],{encoding:'utf8'}).trim().split(/\s+/).reduce((n,s)=>n+Number(s)*1024,0);
   await cdp.detach();break;
  }
  if(mode==='receipts'){
   await put('/tmp/probes/save.json',save);
   for(const file of ['compare_supply_offers.py','verify-recovery-planning.py'])
    await put('/tmp/probes/'+file,await readFile(new URL('tools/campaign-checkpoints/'+file,root),'utf8'));
   result.receipts=JSON.parse(await call("import runpy;sys.path.insert(0,'/tmp/probes');json.dumps(runpy.run_path('/tmp/probes/verify-recovery-planning.py')['page_receipts'](Path('/tmp/probes/save.json'),1))"));
   break;
  }
  if(mode==='phases')await call('prof.reset()');
  const row=await page.evaluate(async profile=>{
   const turn=view.game.turn;
   if(profile)window.archTimes={};
   const t=performance.now();
   if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
   const full_ms=performance.now()-t,times=window.archTimes;
   if(profile)window.archTimes=null;
   const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
   const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
   return {turn,full_ms,...(profile?{main:times}:{}),view:Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('')};
  },mode==='phases');
  const metrics=await worker.evaluate(()=>({...self.lastEngine,heap:self.heap()}));
  if(mode==='phases')row.phases=JSON.parse(await call('json.dumps(prof.stop())'));
  row.engine_utf8_ms=metrics.ms;row.byte_count=metrics.bytes;row.conversion_ms=metrics.conversion_ms;row.wasm_capacity=metrics.heap;
  const state=await page.evaluate(async()=>{const s=await request('/api/save');return {save:s.checksum,rng:s.state.rng};});
  result.samples.push({...row,...state});
 }
 await writeFile(output,JSON.stringify(result)+'\n');
}finally{await browser.close();}
