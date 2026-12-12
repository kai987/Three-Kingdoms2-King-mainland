// Diagnostics only. Public-command timing uses separate, untouched workers.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const root=new URL('../../../',import.meta.url);
const {chromium}=createRequire(new URL('tools/browser-tests/package.json',root))('playwright');
const [url,file,expected,output]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1')throw Error('Loopback only');
const save=await readFile(file,'utf8');
const browser=await chromium.launch({channel:'chromium'});
try{
  const page=await browser.newPage();
  page.on('console',m=>{if(m.type()==='error')console.error(m.text().slice(0,500));});
  await page.route('**/browser-engine-worker.js*',async route=>{
    const response=await route.fetch(),source=await response.text();
    const marker="booting=false;self.postMessage({type:'ready'";
    if(!source.includes(marker))throw Error('Missing worker startup boundary');
    const hooks=`
      self.checkAllocator=()=>{
        const m=py._module;
        return {allocator:m.UTF8ToString(m.__PyMem_GetCurrentAllocatorName()),capacity:m.HEAPU8.byteLength};
      };
      self.probe=s=>py.runPython(s);
      self.put=(p,s)=>{py.FS.mkdirTree('/tmp/receipts');py.FS.writeFile('/tmp/receipts/'+p,s);};
    `;
    await route.fulfill({response,body:source.replace(marker,hooks+marker)});
  });
  const start=performance.now();
  await page.goto(url);
  await page.waitForFunction(()=>globalThis.GameBrowserEngine?.ready||globalThis.GameBrowserEngine?.failed,null,{timeout:180000});
  const ready_ms=performance.now()-start;
  if(await page.evaluate(()=>GameBrowserEngine.failed))throw Error('Engine startup failed');
  const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
  const boot=await worker.evaluate(()=>self.checkAllocator());
  if(boot.allocator!==expected)throw Error(JSON.stringify(boot));
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  if(!await page.evaluate(s=>loadSave(s),save))throw Error('Load failed');
  await page.locator('#observer-speed').selectOption('instant');
  const probe=s=>worker.evaluate(s=>self.probe(s),s);
  const put=(name,data)=>worker.evaluate(([p,s])=>self.put(p,s),[name,data]);
  const runtime=JSON.parse(await probe(`import os,json,sys,sysconfig,runpy
from pathlib import Path
from remake import ai_core
os.chdir('/tk2')
json.dumps(dict(python=sys.version,emscripten=list(sys._emscripten_info.emscripten_version),
                mimalloc=sysconfig.get_config_var('WITH_MIMALLOC'),wasm=ai_core._web_call is not None))`));
  if(!runtime.wasm)throw Error('Missing auxiliary WASM');
  const loaded=await worker.evaluate(()=>self.checkAllocator());
  const views=[];
  for(let i=0;i<5;i++){
    views.push(await page.evaluate(async()=>{
      const turn=view.game.turn;
      if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Failed observer command');
      const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)
        ?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
      const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
      const exported=await request('/api/save');
      return {turn,view:Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join(''),
              save:exported.checksum,rng:exported.state.rng};
    }));
  }
  const end=await worker.evaluate(()=>self.checkAllocator());
  for(const name of ['compare_supply_offers.py','verify-recovery-planning.py'])
    await put(name,await readFile(new URL('tools/campaign-checkpoints/'+name,root),'utf8'));
  await put('input.json',save);
  const replay=JSON.parse(await probe(`sys.path.insert(0,'/tmp/receipts')
capture=runpy.run_path('/tmp/receipts/verify-recovery-planning.py')['page_receipts']
json.dumps(capture(Path('/tmp/receipts/input.json'),5))`));
  const input=createHash('sha256').update(save).digest('hex');
  await writeFile(output,JSON.stringify({input,browser:browser.version(),ready_ms,boot,runtime,loaded,end,views,replay})+'\n',{flag:'wx'});
}finally{await browser.close();}
