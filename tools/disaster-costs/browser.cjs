'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='build/disaster-costs/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1366,height:900},reducedMotion:'reduce',locale:'zh-TW'});
 const el=q=>page.locator(q), errors=[];
 page.setDefaultTimeout(16000);
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 const shot=async key=>{
  await page.evaluate(()=>document.fonts.ready);
  const node=el('dialog[open] .disaster-cost').first();
  await node.scrollIntoViewIfNeeded();
  assert(await node.evaluate(n=>n.scrollWidth<=n.clientWidth));
  await page.screenshot({path:dir+key+'.jpg',quality:89});
  console.log(key,await node.innerText());
 };
 try{
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:8789/');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await page.waitForFunction(()=>!!setupPreview&&!busy,null,{timeout:40000});
  await el('#scenario').selectOption('mainland190-01',{force:true});
  await page.waitForFunction(()=>setupPreview?.id==='mainland190-01'&&!busy);
  assert(await page.evaluate(()=>setPreviewFaction('ma_teng','wuwei',true)));
  await page.evaluate(()=>{const seed=document.querySelector('#seed');seed.value='63996';seed.dispatchEvent(new Event('input',{bubbles:true}));});
  assert.equal(await el('#seed').inputValue(),'63996');
  await el('#begin').click();
  await page.waitForFunction(()=>!busy&&!setupPreview&&view.game?.player==='ma_teng');
  console.log(await page.evaluate(()=>[view.game.seed,view.catalog.full_world,view.catalog.disaster_advice?.items.map(r=>r.kind)]));
  assert.equal(await page.evaluate(()=>view.game.seed),63996);
  const skip=el('[data-event-skip],[data-event-next]').first();
  await skip.click({timeout:45000});
  await page.waitForFunction(()=>!document.querySelector('dialog[open]'));
  assert.equal(await page.evaluate(()=>view.game.extension.facilities.disaster_cost_version),1);
  await page.evaluate(()=>showDisasterAdvice());
  await shot('advice');
  await page.evaluate(()=>{dialog.close();facilitiesInterface().open('wuwei',{section:'civic',action:'recovery'});});
  for(const actor of ['768','803']){
   await el('#facility-actor').selectOption(actor);
   const quote=await page.evaluate(id=>view.catalog.facilities.cities.wuwei.recovery.relief_quotes[id].gold,actor);
   const cost=await el('#facility-total').innerText();
   console.log(actor,quote,cost);
   assert(cost.includes(String(quote)));
  }
  await shot('relief');
  await el('#facility-civic-prevention').click();
  await shot('prevention');
  await page.evaluate(()=>{dialog.close();cityDevelopmentInterface().open('wuwei');});
  await el('#development-kind').selectOption('develop_land');
  assert.match(await el('#development-quote').innerText(),/復耕田地/);
  await shot('recovery');
  assert.deepEqual(errors,[]);
 }catch(e){
  await page.screenshot({path:dir+'failed.jpg'});
  console.error(errors);
  throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
