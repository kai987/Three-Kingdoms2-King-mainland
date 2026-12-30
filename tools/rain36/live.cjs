'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const out=process.env.OUT||'build/rain36';
const port=process.env.PORT||8879;
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  for(const place of ['zitong','licao']){
   const page=await browser.newPage({viewport:{width:1440,height:930},reducedMotion:'reduce'});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
   await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
   await page.goto('http://127.0.0.1:'+port+'/#map5='+place);
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.locator('#world-map[data-full-world]').waitFor({timeout:30000});
   await page.waitForFunction(()=>!busy&&GameMapRegistration.epoch===Number(GameGIS.sample.slice(-6).replace('-','')));
   await page.locator('#map-fullscreen').click();
   await page.evaluate(()=>document.fonts.ready);
   await page.waitForTimeout(1250);
   const check=await page.evaluate(()=>{
    const svg=document.querySelector('#world-map');
    const banks=[...svg.querySelectorAll('[data-ferry-bank]')].filter(el=>{
     const [x,y]=el.dataset.ferryBank.split(',').map(Number);
     return Math.hypot(x-851.6,y-544)<2;
    });
    const canal=svg.querySelector('image[data-canal="historical_canal_li"]');
    return {epoch:GameMapRegistration.epoch,range:svg.dataset.range,
     banks:banks.map(el=>[el.dataset.ferryBank,getComputedStyle(el).display]),
     canal:canal?.getAttribute('href'),focus:GameMapRegistration.gis.focus,
     xy:banks.map(el=>[el.getBoundingClientRect().x,el.getBoundingClientRect().y]),
     box:svg.getAttribute('viewBox')};
   });
   console.log(place,JSON.stringify(check),errors);
   await page.screenshot({path:out+'/'+place+'.jpg',quality:94});
   if(place==='zitong'){
    assert.equal(check.banks.length,2);
    assert(check.banks.every(([k,v])=>v!=='none'));
    await page.evaluate(()=>{
     document.querySelector('#stage').dataset.network='true';
     for(const q of ['#world-map','#stage .map-frame'])document.querySelector(q).dataset.layersOff='land';
    });
    await page.waitForTimeout(300);
    const hidden=await page.evaluate(()=>['.road-line','#bridge-layer','[data-ferry-bank]'].map(q=>
     getComputedStyle(document.querySelector('#world-map '+q)).display));
    console.log('roads off',hidden);
    await page.screenshot({path:out+'/off.jpg',quality:94});
    assert(hidden.every(v=>v==='none'));
   }else{
    assert(check.canal.includes('/li-summer.webp'));
    await page.evaluate(()=>{
     document.querySelector('#stage').dataset.network='true';
     document.querySelector('#stage .map-frame').dataset.layersOff='river land';
    });
    const visible=await page.locator('#world-map image[data-canal="historical_canal_li"]').isVisible();
    assert(visible);
    await page.evaluate(()=>{
     delete document.querySelector('#stage').dataset.network;
     delete document.querySelector('#stage .map-frame').dataset.layersOff;
    });
    await page.evaluate(()=>{location.hash='oil';});
    await page.waitForFunction(()=>document.documentElement.dataset.interface==='oil');
    await page.waitForTimeout(650);
    await page.screenshot({path:out+'/licao-oil.jpg',quality:94});
    await page.locator('[data-map-panel="exit"]').click();
    await page.locator('#scenario').selectOption('mainland249-01',{force:true});
    await page.waitForFunction(()=>GameMapRegistration.epoch===24901&&!busy);
    await page.locator('#map-fullscreen').click();
    await page.evaluate(()=>mapNavigation.focus(1111,404,24));
    await page.waitForTimeout(1150);
    const winter=await page.locator('#world-map image[data-canal]').evaluateAll(ns=>ns.map(n=>n.getAttribute('href').split('?')[0]));
    console.log('winter',winter);
    assert.equal(winter.length,10);
    assert(winter.every(url=>url.endsWith('-winter.webp')));
    await page.screenshot({path:out+'/licao-winter.jpg',quality:94});
   }
   assert.deepEqual(errors,[]);
   await page.close();
  }
  const survey=await browser.newPage();
  const errors=[];
  survey.on('pageerror',e=>errors.push(e.message));
  await survey.goto(require('node:url').pathToFileURL(require('node:path').resolve('tools/shore/index.html')).href);
  await survey.locator('#place').selectOption('梓潼共渡');
  await survey.locator('#historic').check();
  assert.equal(await survey.locator('[data-survey-road$=":zitong"][stroke-dasharray]').count(),1);
  await survey.locator('#place').selectOption('利漕渠');
  const bed=survey.locator('[data-canal="historical_canal_li"]');
  assert.equal(await bed.count(),0);
  await survey.locator('#epoch').selectOption('21508');
  assert.equal(await bed.count(),1);
  assert.deepEqual(errors,[]);
  console.log('Survey page, Zitong ferry and dated Li canal verified');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
