// A new instrumented worker per training scenario, never load a benchmark save.
import {createRequire} from 'node:module';
import {writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,out]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1')throw Error('Loopback training only');
const records=[];
for(const [scenario,seed] of [['mainland190-01',843001],['mainland208-10',843002]]){
  const browser=await chromium.launch({channel:'chromium'});
  try{
    const page=await browser.newPage();
    await page.route('**/browser-engine-worker.js*',async route=>{
      const response=await route.fetch(),source=await response.text();
      const key="booting=false;self.postMessage({type:'ready'";
      if(!source.includes(key))throw Error('Worker boot changed');
      const hook=`
        self.dumpProfile=()=>{
          const m=py._module;
          const size=Number(m.___llvm_profile_get_size_for_buffer());
          if(!Number.isSafeInteger(size)||size<1024||size>64*1024*1024)throw Error('Profile size '+size);
          const p=m._malloc(size);
          if(!p)throw Error('Allocation failed');
          try{
            if(m.___llvm_profile_write_buffer(p)!==0)throw Error('Profile write failed');
            return m.HEAPU8.slice(p,p+size);
          }finally{m._free(p);}
        };`;
      await route.fulfill({response,body:source.replace(key,hook+key).replace('boot.catch(()=>{','boot.catch(err=>{console.error(String(err));')});
    });
    page.on('console',m=>{if(m.type()==='error')console.error(m.text().slice(0,350));});
    await page.goto(url);
    await page.waitForFunction(()=>globalThis.GameBrowserEngine?.ready||globalThis.GameBrowserEngine?.failed,null,{timeout:120000});
    if(await page.evaluate(()=>GameBrowserEngine.failed))throw Error('Training worker startup failed');
    await page.locator('#game-loading-start').click({timeout:120000});
    await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
    const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
    const size=await worker.evaluate(()=>self.dumpProfile().length);
    console.log('training',scenario,seed,size);
    const rows=await page.evaluate(async ({scenario,seed})=>{
      if(!await command('new',{scenario,seed,faction:'observer'}))throw Error('Scenario start failed');
      const rows=[];
      for(let i=0;i<12;i++){
        const before=view.game.turn;
        if(!await command('observe_turn')||view.game.turn!==before+1)throw Error('Training turn failed');
        const s=await request('/api/save');
        if(s.scenario!==scenario)throw Error('Incorrect scenario');
        rows.push({turn:before,save:s.checksum,rng:s.state.rng});
      }
      return rows;
    },{scenario,seed});
    const data=await worker.evaluate(()=>{
      const raw=self.dumpProfile();
      let text='';
      for(let i=0;i<raw.length;i+=16384)text+=String.fromCharCode(...raw.subarray(i,i+16384));
      return btoa(text);
    });
    const bytes=Buffer.from(data,'base64');
    await writeFile(join(out,seed+'.profraw'),bytes);
    records.push({scenario,seed,rows,browser:browser.version(),bytes:bytes.length,sha256:createHash('sha256').update(bytes).digest('hex')});
  }finally{await browser.close();}
}
await writeFile(join(out,'training.json'),JSON.stringify(records,null,2)+'\n');
