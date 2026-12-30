/* Measure the realm paint call on first load and reload, outside turn timing.
 * Run at repo root with BUILD_DIR and a compact Ma Teng save. */
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const {readFileSync}=require('node:fs');
const assert=require('node:assert/strict');

async function main(){
 const [build,file]=process.argv.slice(2);
 const save=readFileSync(file,'utf8'),port='18938';
 const server=spawn(process.execPath,['tests/browser_static_server.mjs',build],{
  env:{...process.env,TK2_STATIC_TEST_PORT:port},stdio:['ignore','pipe','inherit']
 });
 let browser;
 try{
  await Promise.race([once(server.stdout,'data'),once(server,'exit').then(()=>{throw Error('server exited');})]);
  browser=await chromium.launch({channel:'chromium'});
  const page=await browser.newPage({viewport:{width:1366,height:855},hasTouch:true});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('https://**/*',route=>route.abort());
  await page.goto(`http://127.0.0.1:${port}/Three-Kingdoms2-King-mainland/`);
  await page.locator('#game-loading-start').click({timeout:120000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  const load=async()=>assert(await page.evaluate(raw=>loadSave(raw),save));
  await page.evaluate(()=>{
   const paint=mapRealms.paint;
   window.realmTimings=[];
   mapRealms.paint=context=>{
    const start=performance.now();
    paint(context);
    window.realmTimings.push(performance.now()-start);
   };
  });
  for(const phase of ['first','repeat','repeat']){
   await load();
   const sample=await page.evaluate(()=>({
    elapsed:window.realmTimings.splice(0),sites:document.querySelectorAll('[data-territory]').length,
    seats:document.querySelectorAll('[data-headquarters]').length
   }));
   assert(sample.elapsed.length&&sample.sites===129&&sample.seats===29);
   console.log(JSON.stringify({phase,...sample}));
  }
  assert.deepEqual(errors,[]);
 }finally{
  await browser?.close();
  if(server.exitCode===null){server.kill('SIGTERM');await once(server,'exit');}
 }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
