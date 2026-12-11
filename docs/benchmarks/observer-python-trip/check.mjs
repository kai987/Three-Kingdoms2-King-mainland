// Loopback-only verification. Diagnostic hooks never enter a benchmark export.
import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {performance} from 'node:perf_hooks';
const require=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url));
const {chromium}=require('playwright');
const [url,savePath,mode,output]=process.argv.slice(2);
if(!['127.0.0.1','localhost'].includes(new URL(url).hostname)||!output)throw Error('Expected local build, save, mode and output');
const root=new URL('../../../',import.meta.url);
const browser=await chromium.launch({channel:'chromium'});
try{
 const page=await browser.newPage();
 page.on('console',m=>{if(m.type()==='error')console.error(m.text());});
 await page.route('**/browser-engine-worker.js*',async route=>{
  const response=await route.fetch();
  let source=await response.text();
  if(mode==='startup'){
   source=source.replace("py=runtime;stage='initializing';", "py=runtime;self.unpackStart=performance.now();stage='initializing';")
    .replace("installCatalog(initial,initialData);","self.unpackEnd=performance.now();installCatalog(initial,initialData);");
  }
  const marker="booting=false;self.postMessage({type:'ready'";
  if(!source.includes(marker))throw Error('Worker initialization boundary changed');
  await route.fulfill({response,body:source.replace('boot.catch(()=>{','boot.catch(error=>{console.error(String(error));')
   .replace(marker,"self.checkPython=s=>py.runPython(s);self.putFile=(p,v)=>{py.FS.mkdirTree(p.slice(0,p.lastIndexOf('/')));py.FS.writeFile(p,v)};self.heap=()=>py._module.HEAPU8.buffer.byteLength;"+marker)});
 });
 const start=performance.now();
 await page.goto(url);
 await page.waitForFunction(()=>globalThis.GameBrowserEngine?.failed||globalThis.GameBrowserEngine?.ready,null,{timeout:180000});
 if(await page.evaluate(()=>GameBrowserEngine.failed))throw Error('Worker failed to initialize');
 const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
 const call=s=>worker.evaluate(s=>self.checkPython(s),s);
 const put=(path,data)=>worker.evaluate(([p,v])=>self.putFile(p,v),[path,data]);
 const result={browser:browser.version(),ready_ms:performance.now()-start,heap_at_ready:await worker.evaluate(()=>self.heap())};
 result.identity=JSON.parse(await call(`import os, json, sys, platform, hashlib, importlib, sysconfig
from pathlib import Path
from remake import transport_candidates as tc, granary_planning as gp, regional_procurement as rp
os.chdir('/tk2')
json.dumps(dict(python=sys.version, platform=sysconfig.get_platform(), emscripten=list(sys._emscripten_info.emscripten_version),
 modules={m.__name__:dict(file=m.__file__, sha256=hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest(), entry=type(f).__name__) for m,f in ((tc,tc.commit),(gp,gp.dispatch),(rp,rp.Planner.options))}))`));
 result.layout=JSON.parse(await call(`import importlib.machinery, types
layout=getattr(tc,'_trip_kernel',None)
json.dumps(None if layout is None else dict(origin=layout.__spec__.origin,loader=type(layout.__loader__).__name__,
  python_functions=all(isinstance(fn,types.FunctionType) and fn.__code__.co_filename==layout.__file__
   for fn in (layout.evaluate,layout._layout,layout._direction,layout.project,layout.supports,layout.physical_facts)),
  sha256=hashlib.sha256(Path(layout.__file__).read_bytes()).hexdigest(),
  old_extension_loaded='remake._trip_kernel' in sys.modules,limit=layout.MAX_LAYOUTS))`));
 const expected=JSON.parse(await readFile(new URL('generation.json',import.meta.url),'utf8'));
 if(url.includes('/candidate/')){
  if(result.layout?.origin!=='/tk2/source/remake/trip_layout.py'||result.layout.loader!=='SourceFileLoader'||
     !result.layout.python_functions||result.layout.old_extension_loaded||result.layout.limit!==1024||
     result.layout.sha256!==expected.module_sha256)throw Error('Python trip identity mismatch: '+JSON.stringify(result.layout));
 }else if(result.layout!==null)throw Error('Control unexpectedly selected a trip layout');
 await page.locator('#game-loading-start').click({timeout:180000});
 await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 const save=await readFile(savePath,'utf8');
 if(!await page.evaluate(data=>loadSave(data),save))throw Error('Save rejected');
 await page.locator('#observer-speed').selectOption('instant');
 await put('/tmp/pilot.json',save);
 if(mode==='edges'||mode==='lifetimes'){
  await put('/tmp/probes/compare-seasonal-projections.py',await readFile(new URL('tools/campaign-checkpoints/compare-seasonal-projections.py',root),'utf8'));
  const script=mode==='edges'?'../observer-connected-trip/edge-check.py':'check-lifetimes.py';
  result[mode]=JSON.parse(await call(await readFile(new URL(script,import.meta.url),'utf8')));
 }else if(mode==='coverage'){
  await call(`from collections import Counter
from remake import winter_forecast as wf
coverage=Counter()
layout=getattr(tc,'_trip_kernel',None)
import weakref
dated=[]
if layout:
    prior_init=layout.DatedRoutes.__init__
    def note_init(inst,*a,**kw):
        prior_init(inst,*a,**kw)
        dated.append(weakref.ref(inst))
    layout.DatedRoutes.__init__=note_init
original_route=wf._route
def routed(*args,**kw):
    execution=wf._trip_projection.get() if hasattr(wf,'_trip_projection') else None
    misses=original_route.cache_info().misses
    answer=original_route(*args,**kw)
    if execution is not None:
        assert execution is layout.project
        coverage['layout_projection' if original_route.cache_info().misses>misses else 'shared_projection_hit']+=1
    return answer
wf._route=routed
if layout:
    orig=layout.evaluate
    def invoke(*args):
        coverage['layout_trips']+=1
        return orig(*args)
    layout.evaluate=invoke
old_trip=tc.Pass.trip
def trip(instance,*args,**kw):
    n=len(instance.trips)
    answer=old_trip(instance,*args,**kw)
    coverage['hit' if len(instance.trips)==n else 'miss']+=1
    return answer
tc.Pass.trip=trip`);
  result.coverage=[];
  for(let pos=0;pos<3;pos++){
   if(pos&&!await page.evaluate(data=>loadSave(data),save))throw Error('Repeat restore failed');
   await call("coverage.clear();dated.clear()");
   if(!await page.evaluate(()=>command('observe_turn')))throw Error('Failed live turn');
   result.coverage.push(JSON.parse(await call(`json.dumps(dict(counts=coverage,dated_created=len(dated),
      dated_live=sum(ref() is not None for ref in dated),layouts=len(layout._layouts) if layout else 0,
      override_active=bool(getattr(wf,'_trip_projection',None) and wf._trip_projection.get())))`)));
  }
  result.save=await page.evaluate(async()=>(await request('/api/save')).checksum);
 }else if(mode==='short'||mode.startsWith('window')){
  const n=mode==='short'?1:5;
  for(const name of ['compare_supply_offers.py','verify-recovery-planning.py'])
   await put('/tmp/probes/'+name,await readFile(new URL('tools/campaign-checkpoints/'+name,root),'utf8'));
  result.replay=JSON.parse(await call(`import sys, runpy
sys.path.insert(0, '/tmp/probes')
_check = runpy.run_path('/tmp/probes/verify-recovery-planning.py')['page_receipts']
json.dumps(_check(Path('/tmp/pilot.json'), ${n}))`));
  await call(`from collections import Counter
_calls=Counter()
def _wrap(cls, key):
    prior=getattr(cls,key)
    def entry(*a,**kw):
        _calls[cls.__name__+'.'+key]+=1
        return prior(*a,**kw)
    setattr(cls,key,entry)
for _cls,_fn in ((tc.Pass,'build'),(gp.Network,'__init__'),(rp.Planner,'__init__'),(tc,'commit'),(gp,'refresh_reserves'),(gp,'dispatch')):
    _wrap(_cls,_fn)`);
  result.views=[];
  for(let i=0;i<n;i++) result.views.push(await page.evaluate(async()=>{
   const turn=view.game.turn;
   if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
   const canonical=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
   const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical));
   return {turn,view:Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join(''),save:(await request('/api/save')).checksum};
  }));
  result.calls=JSON.parse(await call('json.dumps(_calls)'));
 }else if(mode==='campaign-720'||mode==='campaign-180'){
  await put('/tmp/probes/compare-observer-years.py',await readFile(new URL('tools/campaign-checkpoints/compare-observer-years.py',root),'utf8'));
  const cold=mode==='campaign-180';
  if(cold)await put('/tmp/opening.json',await readFile(new URL('docs/benchmarks/experiments/observer-cold-opening.json',root),'utf8'));
  const args=cold?['game/data/campaigns/184-02.json','--opening-options','/tmp/opening.json','--turns','180']:['/tmp/pilot.json','--turns','720'];
  const raw=await call(`import io, runpy, contextlib
sys.argv = ['compare-observer-years.py', *${JSON.stringify(args)}]
_output = io.StringIO()
with contextlib.redirect_stdout(_output):
    runpy.run_path('/tmp/probes/compare-observer-years.py', run_name='__main__')
_output.getvalue()`);
  result.campaign=raw.trim().split('\n').map(s=>JSON.parse(s));
 }else if(mode==='startup'){
  const stats=()=>worker.evaluate(()=>({heap:self.heap(),python_tracked:self.checkPython("__import__('gc').get_objects().__len__()")}));
  result.worker=await worker.evaluate(()=>{
   const entry=performance.getEntriesByType('resource').find(e=>e.name.includes('/runtime/python.zip'));
   return {bundle_ms:entry.duration,transfer_bytes:entry.transferSize,encoded_bytes:entry.encodedBodySize,
    unpack_ms:self.unpackEnd-self.unpackStart,};
  });
  result.after_restore=await stats();
  if(!await page.evaluate(()=>command('observe_turn')))throw Error('Diagnostic turn failed');
  result.after_turn=await stats();
 }else if(mode==='context'){
  result.context=JSON.parse(await call(await readFile(new URL('../observer-cython-pilot/context-check.py',import.meta.url),'utf8')));
 }else if(mode==='fixtures'){
  const tests=['campaign_fixtures','test_remake_transport_coordination','test_remake_regional_market','test_remake_convoy_rescue',
   'test_remake_domestic','test_remake_strategic_granary','test_remake_battle_objectives','test_remake_tactical_ai','test_remake_logistics'];
  for(const n of tests)await put('/tk2/tests/'+n+'.py',await readFile(new URL('tests/'+n+'.py',root),'utf8'));
  for(const id of ['208-10','217-07'])await put('/tk2/game/data/campaigns/'+id+'.json',await readFile(new URL('game/data/campaigns/'+id+'.json',root),'utf8'));
  result.fixtures=JSON.parse(await call(await readFile(new URL('../observer-cython-pilot/mutation-checks.py',import.meta.url),'utf8')));
 }else throw Error('Unknown probe mode');
 await writeFile(output,JSON.stringify(result)+'\n');
}finally{await browser.close();}
