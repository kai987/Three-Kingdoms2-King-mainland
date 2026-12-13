// Use a fresh, loopback-only worker for each diagnostic. Never hook a timing session.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,input,output]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1') throw Error('Bad probe settings');
const browser=await chromium.launch({channel:'chromium'});
try{
  const page=await browser.newPage();
  // Measure the JS/wasm ABI at the actual buffer and call boundaries.
  await page.route('**/march-abi.js*',async route=>{
    const response=await route.fetch();
    let body=await response.text();
    for(const [before,after] of [
      ['const bytes=encoder.encode(request)', 'const rec=globalThis.__abi, start=performance.now();const bytes=encoder.encode(request)'],
      ['output=api.march_call(', 'const copied=performance.now();output=api.march_call('],
      ['return decoder.decode(new Uint8Array(api.memory.buffer,output,length));',
       'const computed=performance.now(), result=decoder.decode(new Uint8Array(api.memory.buffer,output,length));'+
       'if(rec){rec.calls++;rec.input+=bytes.length;rec.output+=length;rec.prepare+=copied-start;rec.compute+=computed-copied;rec.decode+=performance.now()-computed;}return result;']
    ]){
      if(body.split(before).length!==2) throw Error('ABI changed');
      body=body.replace(before,after);
    }
    await route.fulfill({response,body});
  });
  await page.route('**/browser-engine-worker.js*',async route=>{
    const response=await route.fetch(), body=await response.text();
    const marker="booting=false;self.postMessage({type:'ready'";
    if(!body.includes(marker))throw Error('Worker changed');
    const hooks=`
      self.evaluatePython=s=>py.runPython(s);
      self.heap=()=>py._module.HEAPU8.byteLength;

    `;
    await route.fulfill({response,body:body.replace(marker,hooks+marker)});
  });
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
  const run=s=>worker.evaluate(s=>self.evaluatePython(s),s);
  if(!await page.evaluate(s=>loadSave(s),await readFile(input,'utf8')))throw Error('Load failed');
  await page.locator('#observer-speed').selectOption('instant');
  const hooks=await readFile('tools/browser-tests/observer-runtime-hooks.py','utf8');
  await run(hooks+'\n'+await readFile(new URL('diagnostic.py',import.meta.url),'utf8'));
  const samples=[];
  for(let i=0;i<5;i++){
    const before=await worker.evaluate(()=>self.heap());
    await run('start_probe()');
    await worker.evaluate(()=>{self.__abi={calls:0,input:0,output:0,prepare:0,compute:0,decode:0};});
    const time=await page.evaluate(async()=>{
      const turn=view.game.turn,start=performance.now();
      if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Command failed');
      return {turn,ms:performance.now()-start};
    });
    const detail=JSON.parse(await run('stop_probe()'));
    const abi=await worker.evaluate(()=>self.__abi);
    if(!abi.calls||abi.calls!==detail.calls)throw Error('ABI hook discrepancy '+abi.calls+' / '+detail.calls);
    const after=await worker.evaluate(()=>self.heap());
    const state=await page.evaluate(async()=>{
      const saved=await request('/api/save');
      const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)
        ? Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
      const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
      const hash=Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
      return {save:saved.checksum,rng:saved.state.rng,view:hash};
    });
    samples.push({...time,...state,before,after,abi,detail});
  }
  await writeFile(output,JSON.stringify({mode:'diagnostic',browser:browser.version(),samples})+'\n',{flag:'wx'});
}finally{await browser.close();}
