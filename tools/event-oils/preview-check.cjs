'use strict';
// Isolate the 191 preview that precedes the 190 relocation test.
const {chromium}=require('../browser-tests/node_modules/playwright');
const {spawn}=require('node:child_process'),assert=require('node:assert/strict');
const port=18947;
async function sample(browser,build){
 const host=spawn(process.execPath,['tests/browser_static_server.mjs',build],
  {env:{...process.env,TK2_STATIC_TEST_PORT:String(port)},stdio:['ignore','pipe','inherit']});
 const result=[];
 try{
  await new Promise((resolve,reject)=>{
   host.stdout.once('data',resolve);
   host.once('exit',code=>reject(new Error('Host exit '+code)));
  });
  for(const [width,height] of [[1280,800],[390,844]]){
   const page=await browser.newPage({viewport:{width,height},isMobile:width===390,hasTouch:width===390});
   await page.goto('http://127.0.0.1:'+port+'/Three-Kingdoms2-King-mainland/');
   await page.waitForFunction(()=>document.getElementById('begin')?.disabled===false,undefined,{timeout:120000});
   await page.locator('#game-loading-start').click();
   await page.locator('#game-loading-cover').waitFor({state:'hidden'});
   await page.locator('#world-map .city-hit').first().waitFor({state:'attached'});
   await page.locator('#scenario').selectOption('mainland191-10');
   await page.locator('#chapter-loading').waitFor({state:'detached'});
   for(const city of ['henan','jingzhao']){
    await page.locator('#city-jump').selectOption(city);
    const detail=page.locator('[data-inspected-city="'+city+'"]');
    const reserves=await detail.locator('.resources dd').nth(2).innerText();
    const active=await detail.locator('.city-information-strength').innerText();
    console.log(build,width,city,reserves,active);
    result.push({width,city,reserves,active});
    await page.keyboard.press('Escape');
    await page.locator('#dialog').waitFor({state:'hidden'});
   }
   await page.close();
  }
  return result;
 }finally{
  if(host.exitCode===null)await new Promise(done=>{host.once('exit',done);host.kill()});
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const base=await sample(browser,process.argv[2]);
  const work=await sample(browser,process.argv[3]);
  assert.deepEqual(work,base);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
