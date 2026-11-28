/* Measure a real observer turn and compact save through the shipped browser Worker. */
const {chromium,devices}=require('../../tools/browser-tests/node_modules/playwright');
const {execFileSync}=require('node:child_process');
const {writeFileSync}=require('node:fs');
const assert=require('node:assert/strict');

const fixture=execFileSync('python3',['-B','-c',`
import json,sys
sys.path[:0]=['source','tests']
from test_remake_transport_safety import start
g,target=start('march','observer',weather=23)
print(json.dumps(g.export_save(compact=True),ensure_ascii=False))
`],{maxBuffer:32*1024*1024,timeout:30_000});

async function profile(){
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const found=[];
  for(const touch of [false,true]){
   const viewport=touch?{width:390,height:844}:{width:1280,height:800};
   const context=await browser.newContext({...(touch?devices['iPhone 13']:devices['Desktop Chrome']),viewport});
   const page=await context.newPage();
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
   const start=performance.now();
   await page.goto('http://127.0.0.1:18926/Three-Kingdoms2-King-mainland/');
   const launch=page.locator('#game-loading-start');
   await launch.click({timeout:120000});
   const bootMs=performance.now()-start;
   await page.locator('#load').click();
   await page.locator('#save-file').setInputFiles({name:'audit-road-relief.tk2.json',mimeType:'application/json',buffer:fixture});
   await page.locator('#observer-step').waitFor({state:'visible',timeout:90000});
   await page.waitForFunction(()=>!document.body.classList.contains('busy'));
   const dismiss=async()=>{
    const modal=page.locator('#event-dialog');
    for(let i=0;i<15&&await modal.isVisible();i++){
     const skip=modal.locator('[data-event-skip]');
     await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
    }
   };
   await dismiss();
   const cdp=await context.newCDPSession(page);
   const initialPageHeap=await cdp.send('Runtime.getHeapUsage');
   const before=await page.evaluate(()=>view.game.turn);
   const samples=[];
   for(let i=0;i<2;i++){
    const began=performance.now();
    const step=page.locator('#observer-step');
    if(touch)await step.tap();else await step.click();
    await page.waitForFunction(turn=>view.game.turn===turn&&!document.body.classList.contains('busy'),before+i+1,{timeout:120000});
    samples.push(performance.now()-began);
    await dismiss();
   }
   const state=await page.evaluate(async()=>{
    const time=performance.now();
    const response=await fetch('/api/save?compact=1');
    const raw=await response.text();
    return {saveMs:performance.now()-time,bytes:new TextEncoder().encode(raw).length,
      history:view.catalog.route_safety.history,workerCount:performance.getEntriesByType('resource').filter(f=>f.name.includes('worker')).length};
   });
   assert.equal(state.history.length,1);
   assert.equal(state.history[0].received,98);
   assert.equal(state.history[0].returned.city,'xindu');
   assert.deepEqual(errors,[]);
   const finalPageHeap=await cdp.send('Runtime.getHeapUsage');
   found.push({viewport,bootMs,turnAndRenderMs:samples,saveWorkerRequestMs:state.saveMs,saveBytes:state.bytes,
     initialPageHeap,finalPageHeap,browserWorkerTargets:page.workers().length,finalReceipt:state.history[0]});
   await context.close();
  }
  writeFileSync('build/v305/acceptance/technical/browser-worker-perf.json',
    JSON.stringify({chromium:browser.version(),scope:'Worker turn + rendered response, page heap via Chromium CDP',measurements:found},null,2)+'\n');
  console.log(found.map(a=>({viewport:a.viewport,turnAndRenderMs:a.turnAndRenderMs,saveBytes:a.saveBytes})));
 }finally{
  await browser.close();
 }
}
profile().catch(error=>{console.error(error);process.exitCode=1;});
