// Independent bounded startup, scenario switch and real replacement-worker check.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
const root=new URL('../../../',import.meta.url);
const {chromium}=createRequire(new URL('tools/browser-tests/package.json',root))('playwright');
const [url,file,out,variant]=process.argv.slice(2);
if(new URL(url).hostname!=='127.0.0.1')throw Error('Loopback only');
const save=await readFile(file,'utf8');
const browser=await chromium.launch({channel:'chromium'});
try{
 const page=await browser.newPage(), workers=[];
 page.on('worker',w=>workers.push(w));
 await page.route('**/browser-engine-worker.js*',async route=>{
   const res=await route.fetch(); let body=await res.text();
   function sub(a,b){if(!body.includes(a))throw Error('Changed worker boundary');body=body.replace(a,b);}
   sub("  bytes('wasm/march_core.wasm'", "  (self.wasmStart=performance.now(),bytes('wasm/march_core.wasm'");
   sub('.then(data=>WebAssembly.instantiate(data,{}))', '.then(data=>{self.verifiedAt=performance.now();return WebAssembly.instantiate(data,{})})');
   sub('.then(({instance})=>globalThis.Tk2MarchABI.createRawClient(instance))',
       '.then(({instance})=>{self.instantiatedAt=performance.now();self.abiMemory=instance.exports.memory;return globalThis.Tk2MarchABI.createRawClient(instance)}))');
   sub("booting=false;self.postMessage({type:'ready'", "self.runProbe=s=>py.runPython(s);self.heap=()=>py._module.HEAPU8.buffer.byteLength;booting=false;self.postMessage({type:'ready'");
   await route.fulfill({response:res,body});
 });
 const started=performance.now();
 await page.goto(url);await page.locator('#game-loading-start').click({timeout:180000});
 await page.waitForFunction(()=>typeof view!=='undefined' && view && !busy);
 const ready=performance.now()-started;
 const initial=workers.at(-1);
 const boot=await initial.evaluate(()=>({verified_ms:self.verifiedAt-self.wasmStart,instantiate_ms:self.instantiatedAt-self.verifiedAt,
    py_heap:self.heap(),abi_heap:self.abiMemory.buffer.byteLength}));
 const check=async()=>page.evaluate(async()=>{const s=await request('/api/save');return {save:s.checksum,rng:s.state.rng,turn:s.state.turn,scenario:s.scenario};});
 async function restore(){if(!await page.evaluate(s=>loadSave(s),save))throw Error('restore')}
 async function step(){if(!await page.evaluate(()=>command('observe_turn')))throw Error('observe')}
 await restore();await step();const first=await check();
 const scenario=await page.evaluate(()=>view.catalog.scenarios.find(x=>x.id!==view.catalog.scenario_id).id);
 if(!await page.evaluate(s=>command('new',{faction:'observer',seed:850502,scenario:s}),scenario))throw Error('scenario switch');
 const switched=await check();if(switched.scenario!==scenario)throw Error('wrong scenario');
 await restore();
 const injection=`from remake import transport_coordination as tc
original = tc._commit
armed = True
${variant==='candidate'?'from remake import resident_recovery as rr':''}
def fault(game,state,bid):
    global armed
    result = original(game,state,bid)
    if armed and result[0] and ${variant==='candidate'?'rr.active() is not None':'True'}:
        armed = False
        raise RuntimeError('bounded worker recovery after payment')
    return result
tc._commit = fault`;
 await initial.evaluate(code=>self.runProbe(code),injection);
 await step();
 const recovered=await check(), replacement=workers.at(-1);
 if(JSON.stringify(first)!==JSON.stringify(recovered)||workers.length!==2||initial===replacement)throw Error('Recovery mismatch');
 const memory=await replacement.evaluate(()=>({py_heap:self.heap(),abi_heap:self.abiMemory.buffer.byteLength}));
 await writeFile(out,JSON.stringify({browser:browser.version(),ready_ms:ready,boot,first,switched,recovered,workers:workers.length,memory})+'\n');
}finally{await browser.close();}
