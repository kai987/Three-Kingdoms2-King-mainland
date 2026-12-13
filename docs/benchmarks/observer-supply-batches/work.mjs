// Use a fresh, loopback-only worker for each diagnostic. Never hook a timing session.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,input,mode,output]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1'||!['work','batches'].includes(mode)) throw Error('Bad probe settings');
const browser=await chromium.launch({channel:'chromium'});
try{
  const page=await browser.newPage();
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
  await run(await readFile(new URL(mode+'.py',import.meta.url),'utf8'));
  const samples=[];
  for(let i=0;i<(mode==='work'?5:1);i++){
    const before=await worker.evaluate(()=>self.heap());
    await run('start_probe()');
    const time=await page.evaluate(async()=>{
      const turn=view.game.turn,start=performance.now();
      if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Command failed');
      return {turn,ms:performance.now()-start};
    });
    const detail=JSON.parse(await run('stop_probe()'));
    const after=await worker.evaluate(()=>self.heap());
    const state=await page.evaluate(async()=>{
      const saved=await request('/api/save');
      return {save:saved.checksum,rng:saved.state.rng};
    });
    samples.push({...time,...state,before,after,detail});
  }
  await writeFile(output,JSON.stringify({mode,browser:browser.version(),samples})+'\n',{flag:'wx'});
}finally{await browser.close();}
