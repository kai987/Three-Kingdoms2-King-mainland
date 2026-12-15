import {createRequire} from 'node:module';
import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {loadavg} from 'node:os';
const {chromium}=createRequire(new URL('../../../tools/browser-tests/package.json',import.meta.url))('playwright');
const [url,input,mode,output]=process.argv.slice(2);
assert.equal(new URL(url).hostname,'127.0.0.1');
const save=await readFile(input,'utf8');
const hooks=await readFile(new URL('hooks.py',import.meta.url),'utf8');
const browser=await chromium.launch({channel:'chromium'});
const events=[];
try {
  const page=await browser.newPage();
  await page.route('**/browser-engine-worker.js*',async route=>{
    const response=await route.fetch();
    let code=await response.text();
    const inject=(from,to)=>{
      assert.equal(code.split(from).length,2,from);
      code=code.replace(from,to);
    };
    inject("booting=false;self.postMessage({type:'ready'", [
      'self.records=[];self.enable=script=>{',
      'self.pyStats=py.runPython(script+"\\ncollect");',
      'const mod=py._module, spot=mod._malloc(256);',
      'self.heap=()=>{mod._mallinfo(spot); const row=Array.from(mod.HEAPU32.subarray(spot/4,spot/4+10));',
      'if(row[7]<=0 || row[7]+row[8]!==row[0]+row[4])throw Error("Unexpected allocator stats "+row);',
      'return {heap:mod.HEAPU8.byteLength,inUse:row[7],free:row[8],chunks:row[1]}};return self.heap()};',
      "booting=false;self.postMessage({type:'ready'"
    ].join('\n'));
    inject('const result=typeof message.view_cache',[
      'const track=self.pyStats&&/^\\/api\\/(load|save|command)\\b/.test(message.path);',
      'let r;if(track){ self.pyStats();r={op:message.path,before:self.heap(),id:self.records.length};',
      'performance.mark("tk-worker-b"+r.id);r.start=performance.now();}',
      'const result=typeof message.view_cache'
    ].join('\n'));
    inject('const value=result.toJs(', 'if(track){r.bridge=performance.now()-r.start;}const value=result.toJs(');
    inject('if(ArrayBuffer.isView(value.body))', 'if(track){r.bytes=value.body.byteLength??value.body.length;r.convert=performance.now()-r.start-r.bridge;}if(ArrayBuffer.isView(value.body))');
    inject('}finally{result.destroy();}', [
      '}finally{result.destroy();',
      'if(track){r.runtime=performance.now()-r.start;performance.mark("tk-worker-e"+r.id);',
      'r.after=self.heap();r.python=JSON.parse(self.pyStats());self.records.push(r);}}'
    ].join('\n'));
    await route.fulfill({response,body:code});
  });
  await page.goto(url);
  const click=performance.now(),paired=process.argv[6]==='paired';
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  const ready_ms=performance.now()-click;
  const worker=page.workers().find(w=>w.url().includes('browser-engine-worker'));
  const heap=await worker.evaluate(s=>self.enable(s),hooks);
  const cdp=await browser.newBrowserCDPSession();
  cdp.on('Tracing.dataCollected',({value})=>{
    for(const {name,ph,pid,tid,ts,dur} of value){
      if(name.startsWith('tk-')||(['MinorGC','MajorGC'].includes(name)&&ph==='X')||
         (ph==='X'&&/wasm.*(compil|tier)|^V8\.GC(Type|Finalize|Scavenger|IncrementalMarking)/i.test(name)))
        events.push({name,pid,tid,ts,dur});
    }
  });
  await cdp.send('Tracing.start',{categories:'devtools.timeline,v8,blink.user_timing,disabled-by-default-v8.gc,disabled-by-default-v8.wasm',transferMode:'ReportEvents'});
  const samples=[];
  const n=mode==='continuous'?5:4;
  for(let i=0;i<n;i++){
    if(i===0||mode!=='continuous'){
      assert(await page.evaluate(data=>loadSave(data),save));
      await page.locator('#observer-speed').selectOption('instant');
    }
    samples.push(await page.evaluate(async idx=>{
      const turn=view.game.turn;
      performance.mark('tk-ui-b'+idx);
      const start=performance.now(),ok=await command('observe_turn'),ms=performance.now()-start;
      performance.mark('tk-ui-e'+idx);
      if(!ok||view.game.turn!==turn+1)throw Error('No turn');
      return {turn,ms};
    },i));
    if(mode==='restore'||i===n-1){
      const mark=await page.evaluate(async()=>{
        const s=await request('/api/save');return {save:s.checksum,rng:s.state.rng};
      });
      Object.assign(samples[i],mark);
    }
  }
  const complete=new Promise(resolve=>cdp.once('Tracing.tracingComplete',resolve));
  await cdp.send('Tracing.end');await complete;
  const calls=await worker.evaluate(()=>self.records);
  function metrics(where,id) {
    const start=events.find(e=>e.name==='tk-'+where+'-b'+id);
    const end=events.find(e=>e.name==='tk-'+where+'-e'+id);
    assert(start&&end&&start.pid===end.pid&&start.tid===end.tid);
    const stats={minor:0,major:0,minor_ms:0,major_ms:0,other_gc_events:0,wasm_events:0};
    for(const event of events) {
      if(event.pid!==start.pid||event.ts<start.ts||event.ts>end.ts||!event.dur)continue;
      if(event.name.toLowerCase().includes('wasm'))stats.wasm_events++;
      if(event.tid!==start.tid)continue;
      if(event.name.startsWith('V8.GC'))stats.other_gc_events++;
      if(event.name==='MinorGC'||event.name==='MajorGC'){
        const k=event.name==='MinorGC'?'minor':'major';
        stats[k]++;stats[k+'_ms']+=Math.min(event.dur,end.ts-event.ts)/1000;
      }
    }
    return stats;
  }
  samples.forEach((s,i)=>s.main=metrics('ui',i));
  calls.forEach(r=>{r.js=metrics('worker',r.id);delete r.start;});
  assert.equal(calls.filter(c=>c.op==='/api/command').length,n);
  const result={mode,browser:browser.version(),input:createHash('sha256').update(save).digest('hex'),heap,samples,calls};
  if(paired)Object.assign(result,{ready_ms,load1:loadavg()[0]});
  await writeFile(output,JSON.stringify(result,null,2)+'\n',{flag:'wx'});
}finally{await browser.close();}
