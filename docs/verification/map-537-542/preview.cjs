'use strict';
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const url=process.argv[2]||'http://127.0.0.1:8602/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  for(const mobile of [false,true]){
   const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1280,height:890},hasTouch:mobile,isMobile:mobile,
    reducedMotion:mobile?'reduce':'no-preference'});
   const errors=[];
   page.on('pageerror',e=>errors.push(String(e)));
   page.on('response',r=>{if(r.status()!==200&&r.status()!==304)errors.push(r.status()+' '+r.url());});
   await page.goto(url+'battle-preview.html');
   await page.locator('#play:enabled').waitFor();
   for(const name of ['danyang','hanzhong','chibi']){
    if(name!=='danyang')await page.locator('nav a[href="#'+name+'"]').click();
    await page.waitForFunction(n=>document.querySelector('canvas').dataset.scene===n,name);
    if(!mobile)await page.locator('#play').click();
    await page.locator('#toggle').click();
    await page.locator('#toggle').click();
    if(mobile)await page.locator('#play').tap();
    assert(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
    const size=await page.evaluate(()=>{const c=document.querySelector('canvas');return [c.width,c.height,c.getBoundingClientRect().width];});
    console.log(name,mobile?'mobile':'desktop',size);
    await page.screenshot({path:'build/m542/'+name+(mobile?'-touch':'')+'.png'});
   }
   assert.deepEqual(errors,[]);
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
