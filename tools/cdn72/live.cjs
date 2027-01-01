'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright'),assert=require('node:assert/strict'),fs=require('node:fs');
const expected=process.argv[2],site='https://kai987.github.io/Three-Kingdoms2-King-mainland/';
const {files,commit}=JSON.parse(fs.readFileSync(process.argv[3]+'/runtime/build.json'));
assert.equal(expected,commit);
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const [width,height,dpr] of [[2560,1440,1.5],[440,956,3]]){
   const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:dpr,isMobile:dpr===3,hasTouch:dpr===3,reducedMotion:'reduce'});
   page.setDefaultTimeout(110000);
   const errors=[],programs=[],checks=[];
   page.on('pageerror',e=>errors.push(e.message.slice(0,220)));
   page.on('response',r=>{
    const u=new URL(r.url());
    if(r.status()>=400)errors.push([u.pathname,r.status()]);
    if(/\/(map-landscape|map-navigation|map-layers|paths|map-terrain)\.js$/.test(u.pathname)){
     const name=u.pathname.split('/').pop();
     programs.push(name);
     checks.push(r.body().then(bytes=>require('node:crypto').createHash('sha256').update(bytes).digest('hex')===files[name].sha256).catch(()=>false));
    }
   });
   await page.goto(site+'?v='+expected,{waitUntil:'domcontentloaded'});
   await page.locator('#game-loading-start:enabled').click();
   await page.locator('#map-fullscreen').click();
   await page.waitForFunction(()=>!!navigator.serviceWorker.controller);
   console.log(width,await page.evaluate(()=>navigator.serviceWorker.controller.scriptURL));
   await page.waitForTimeout(600);
   for(const z of [4,6,32,4,1]){
    await page.evaluate(n=>mapNavigation.focus(1051,470,n),z);
    await page.waitForTimeout(650);
    await page.waitForFunction(n=>{
     const svg=document.querySelector('#world-map'),detail=svg.querySelector('#map-detail');
     return Number(svg.dataset.zoom)===n&&svg.dataset.gpu&&!detail.querySelector('image:not([data-ready])')&&
      (!detail.children.length||detail.hasAttribute('data-direct')?!detail.hasAttribute('data-gpu-source'):detail.hasAttribute('data-gpu-source'));
    },z);
    const row=await page.evaluate(()=>{
     const s=document.querySelector('#world-map'),group=s.querySelector('#map-detail');
     return {zoom:s.dataset.zoom,count:group.children.length,cities:s.querySelectorAll('.city-hit').length,direct:group.hasAttribute('data-direct'),src:group.firstElementChild?.getAttribute('href')?.split('?')[0]};
    });
    console.log(width,JSON.stringify(row));
    assert.ok(row.cities>0);
    if(z===32)assert.match(row.src,/map-426\/winter\/eqc-/);
    if(width===2560&&z===4)assert.ok(row.direct&&row.src.includes('map-426/d4/'));
   }
   console.log(width,programs,await Promise.all(checks),errors);
   assert.equal(new Set(programs).size,5);
   assert.ok((await Promise.all(checks)).every(Boolean));
   assert.deepEqual(errors,[]);
   const stored=await page.evaluate(async()=>{
    const cacheName=(await caches.keys()).find(k=>k.startsWith('tk2-map-'));
    if(!cacheName)return 0;
    return (await (await caches.open(cacheName)).keys()).length;
   });
   console.log('cached files',stored);
   assert.ok(stored>0&&stored<=160);
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
