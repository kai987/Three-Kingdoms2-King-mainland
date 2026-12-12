// Keep the delivered client and the public command. Only disposable measurement
// workers record costs around the actual calls and the actual ABI buffers.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,file,out,mode]=process.argv.slice(2);
if(mode!==undefined&&mode!=="--once")throw Error("Unexpected diagnostic mode");
if(new URL(url).hostname!=='127.0.0.1') throw Error('Loopback only');
function edit(source,marker,replacement){
  if(source.split(marker).length!==2)throw Error('Unexpected ABI marker '+marker);
  return source.replace(marker,replacement);
}
const input=await readFile(file,'utf8');
const browser=await chromium.launch({channel:'chromium'});
try {
  const page=await browser.newPage();
  page.on('console',msg=>{if(msg.type()==='error')console.error(msg.text().slice(0,180));});
  await page.route('**/march-abi.js*', async route=>{
    const response=await route.fetch();
    let body=await response.text();
    body=edit(body,'const bytes=encoder.encode(request)', 'const entered=performance.now(); let start,done; const bytes=encoder.encode(request)');
    body=edit(body,'output=api.march_call(input,bytes.length);','start=performance.now(); output=api.march_call(input,bytes.length); done=performance.now();');
    body=edit(body,'api.march_free(input,bytes.length);',`api.march_free(input,bytes.length);
      if(self.trace)self.trace.push({in_bytes:bytes.length,out_bytes:length,js_in_ms:start-entered,
       wasm_ms:done-start,js_out_ms:performance.now()-done,linear_bytes:api.memory.buffer.byteLength});`);
    await route.fulfill({response,body});
  });
  await page.route('**/browser-engine-worker.js*',async route=>{
    const response=await route.fetch(),marker="booting=false;self.postMessage({type:'ready'";
    await route.fulfill({response,body:edit(await response.text(),marker,'self.probe=expr=>py.runPython(expr);'+marker)});
  });
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  if(!await page.evaluate(s=>loadSave(s),input))throw Error('Restore failed');
  await page.locator('#observer-speed').selectOption('instant');
  const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
  await worker.evaluate(source=>self.probe(source),await readFile(new URL('transfer.py',import.meta.url),'utf8'));
  const samples=[];
  for(let i=0;i<(mode==="--once"?1:5);i++){
    await worker.evaluate(()=>{self.trace=[];self.probe('begin_measurement()');});
    const turn=await page.evaluate(async()=>{
      const t=view.game.turn;
      if(!await command('observe_turn')||view.game.turn!==t+1)throw Error('Observer failed');
      return t;
    });
    const measured=await worker.evaluate(()=>{
      const wires=self.trace;self.trace=null;
      const data=JSON.parse(self.probe('finish_measurement()'));
      if(!wires.length||wires.length!==data.calls.length)throw Error('Unpaired browser ABI calls');
      data.calls.forEach((c,i)=>Object.assign(c,wires[i]));
      return data;
    });
    const state=await page.evaluate(async()=>{
      const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)
        ?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
      const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
      const saved=await request('/api/save');
      return {view:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join(''),
              save:saved.checksum,rng:saved.state.rng};
    });
    samples.push({turn,...state,...measured});
  }
  await writeFile(out,JSON.stringify({input:createHash('sha256').update(input).digest('hex'),
     browser:browser.version(),samples})+'\n',{flag:'wx'});
} finally {await browser.close();}
