/* Live survey regression in a single small headless browser on a private ephemeral port. */
'use strict';
const {chromium}=require('../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),{spawn}=require('node:child_process');
const out='build/route-art/';
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const server=spawn('python3',['-I','-S','-B','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
 let browser;
 try{
  const url=await new Promise((resolve,reject)=>{
   server.once('error',reject);
   server.once('exit',code=>reject(Error('server exited '+code)));
   server.stdout.on('data',bytes=>{const match=String(bytes).match(/http:\/\/127\.0\.0\.1:\d+\//);if(match)resolve(match[0]);});
  });
  browser=await chromium.launch({channel:'chromium',headless:true,timeout:90000,args:['--num-raster-threads=1']});
  for(const scenario of ['184-02','227-02']){
   const page=await browser.newPage({viewport:{width:1410,height:920},locale:'zh-TW',reducedMotion:'reduce'});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),r.url()]);});
   page.on('dialog',d=>d.accept());
   await page.addInitScript(()=>localStorage.setItem('three-kingdoms-realm-colour','off'));
   await page.goto(url);
   await page.locator('#game-loading-start:enabled').click({timeout:120000});
   await page.locator('#scenario').selectOption('mainland'+scenario);
   await page.waitForFunction(id=>document.querySelector('#world-map')&&setupPreview?.id===id,'mainland'+scenario);
   await page.locator('#map-fullscreen').click();
   await page.waitForTimeout(600);
   const samples=scenario==='184-02'?[['xiapi',1182,483,20]]:[['yiyang',1111,531,24],['yanjin',1096,443,23]];
   for(const [key,x,y,z] of samples){
    await page.evaluate(v=>mapNavigation.focus(...v),[x,y,z]);
    await page.waitForTimeout(600);
    await page.waitForFunction(()=>{const tiles=[...document.querySelectorAll('#map-detail image')];return tiles.length&&tiles.every(t=>t.dataset.ready);});
    const metrics=await page.evaluate(([x,y])=>{
      const spans=[...document.querySelectorAll('[data-ferry]')].map(el=>el.getAttribute('d')).filter(d=>{
       const [a,b]=d.slice(1).split('L')[0].split(' ').map(Number);
       return Math.hypot(a-x,b-y)<13;
      });
      return {x:mapCamera.x,y:mapCamera.y,spans,outline:getComputedStyle(document.querySelector('.realm-rim')).display};
    },[x,y]);
    assert.equal(metrics.x,x);
    assert.equal(metrics.y,y);
    assert.equal(metrics.outline,'none');
    if(key!=='xiapi')assert.equal(metrics.spans.length,1);
    console.log(scenario,key,metrics);
    await page.screenshot({path:out+key+'-review.png'});
   }
   if(scenario==='184-02'){
    await page.locator('#map-realm-colour').click();
    assert.notEqual(await page.locator('.realm-rim').first().evaluate(el=>getComputedStyle(el).display),'none');
   }
   assert.deepEqual(errors,[]);
   await page.close();
  }
 }finally{server.kill();await browser?.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
