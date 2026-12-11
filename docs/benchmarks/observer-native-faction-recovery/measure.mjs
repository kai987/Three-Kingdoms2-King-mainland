import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const root=new URL('../../../',import.meta.url);
const {chromium}=createRequire(new URL('tools/browser-tests/package.json',root))('playwright');
const [url,file,out,probeFile,repeats]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1') throw Error('Local diagnostics only');
const save=await readFile(file,'utf8');
const probe=await readFile(probeFile??new URL('profile.py',import.meta.url),'utf8');
const browser=await chromium.launch({channel:'chromium'});
try {
 const page=await browser.newPage();
 await page.route('**/browser-engine-worker.js*',async route=>{
   const response=await route.fetch(),source=await response.text();
   const marker="booting=false;self.postMessage({type:'ready'";
   if(!source.includes(marker))throw Error('Worker setup changed');
   await route.fulfill({response,body:source.replace(marker,'self.probe=s=>py.runPython(s);'+marker)});
 });
 await page.goto(url);
 await page.locator('#game-loading-start').click({timeout:180000});
 await page.waitForFunction(()=>typeof view!=='undefined' && view && !busy);
 const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
 const run=s=>worker.evaluate(s=>self.probe(s),s);
 const identity=await run("from remake import ai_core, march_core\nimport json,sys\njson.dumps([sys.version, bool(ai_core._web_call),march_core.backend_status()])");
 if(!JSON.parse(identity)[1])throw Error('Expected production auxiliary WASM');
 await run(probe+'\nprof=RecoveryProfile()');
 const samples=[];
 for(let i=0;i<Number(repeats??3);i++){
   if(!await page.evaluate(s=>loadSave(s),save))throw Error('Load failed');
   await page.locator('#observer-speed').selectOption('instant');
   await run('prof.reset()');
   const result=await page.evaluate(async()=>{
     const start=performance.now();
     if(!await command('observe_turn'))throw Error('Command failed');
     const ms=performance.now()-start;
     const state=await request('/api/save');
     return {ms,save:state.checksum,rng:state.state.rng};
   });
   samples.push({...result,...JSON.parse(await run('json.dumps(prof.finish())'))});
 }
 await writeFile(out,JSON.stringify({input:createHash('sha256').update(save).digest('hex'),identity:JSON.parse(identity),browser:browser.version(),samples})+'\n');
} finally {await browser.close();}
