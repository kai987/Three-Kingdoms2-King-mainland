/* Measure the real browser Worker while a generated physical chain is in progress. */
import {createRequire} from 'node:module';
import path from 'node:path';
import fs from 'node:fs/promises';
import {gunzipSync} from 'node:zlib';
import assert from 'node:assert/strict';

const {chromium,expect}=createRequire(path.resolve('tools/browser-tests/package.json'))('@playwright/test');
const [url,fixture]=process.argv.slice(2);
const save=gunzipSync(await fs.readFile(fixture));
const browser=await chromium.launch({channel:'chromium'});
let sequence=1;

async function sample(viewport){
 const context=await browser.newContext({viewport,hasTouch:viewport.width===390});
 const page=await context.newPage();
 const errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 const control=await browser.newBrowserCDPSession();
 try{
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:90_000});
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'active-wharf.save.json',mimeType:'application/json',buffer:save});
  await expect(page.locator('[data-map-wharf]')).toHaveCount(6,{timeout:90_000});
  await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
  const snapshot=()=>page.evaluate(()=>({
   turn:view.game.turn, jobs:Object.values(view.game.extension.transport_infrastructure.jobs).map(row=>({
    id:row.id,phase:row.phase,at:row.at,bank:row.balances.bank0+row.balances.bank1,
   })),
  }));
  const before=await snapshot();
  assert(before.jobs.some(row=>row.bank>0),'loaded archive has an actual partial unload');
  const {targetInfos}=await control.send('Target.getTargets');
  const worker=targetInfos.find(t=>t.type==='worker'&&t.url.includes('/browser-engine-worker.js'));
  assert(worker,'Game Worker target is registered');
  const {sessionId}=await control.send('Target.attachToTarget',{targetId:worker.targetId,flatten:false});
  async function inspect(method){
   const id=sequence++;
   const response=new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>{
     control.off('Target.receivedMessageFromTarget',listener);
     reject(new Error(method+' timed out'));
    },10000);
    function listener(row){
     if(row.sessionId!==sessionId)return;
     const result=JSON.parse(row.message);
     if(result.id!==id)return;
     clearTimeout(timer);
     control.off('Target.receivedMessageFromTarget',listener);
     if(result.error)reject(new Error(result.error.message));
     else resolve(result.result);
    }
    control.on('Target.receivedMessageFromTarget',listener);
   });
   await control.send('Target.sendMessageToTarget',{sessionId,message:JSON.stringify({id,method})});
   return response;
  }
  await inspect('HeapProfiler.collectGarbage');
  const openingHeap=await inspect('Runtime.getHeapUsage');
  const played=performance.now();
  await page.locator('#end-turn').click();
  await page.locator('#run-ai').click({timeout:90_000});
  await page.waitForFunction(turn=>view.game.turn===turn+1,before.turn,{timeout:90_000});
  await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
  const turnMs=performance.now()-played;
  const after=await snapshot();
  const compact=await page.evaluate(async()=>{
   const start=performance.now();
   const data=await (await fetch('/api/save?compact=1')).text();
   return {saveMs:performance.now()-start,saveBytes:new TextEncoder().encode(data).byteLength};
  });
  await inspect('HeapProfiler.collectGarbage');
  const closingHeap=await inspect('Runtime.getHeapUsage');
  assert.deepEqual(errors,[]);
  return {viewport,before,after,openingHeap,closingHeap,turnMs,...compact,
   build:await page.locator('html').getAttribute('data-game-build')};
 }finally{
  await control.detach();
  await context.close();
 }
}

try{
 const measurements=[];
 for(const viewport of [{width:1280,height:800},{width:390,height:844}])
  measurements.push(await sample(viewport));
 console.log(JSON.stringify({browser:browser.version(),measurements,unit:'bytes and milliseconds',
  api:'Chrome Runtime.getHeapUsage after explicit garbage collection'},null,2));
}finally{
 await browser.close();
}
