'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='docs/verification/map-567/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:process.argv.includes('trade')?1260:process.argv.includes('oxen')?1160:1024},reducedMotion:'reduce',locale:'ja-JP'});
 const el=q=>page.locator(q), errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.stack);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 try{
  const wa=process.argv.includes('wa'),trade=process.argv.includes('trade');
  assert.ok((await page.goto('http://127.0.0.1:8677/#map5=border')).ok());
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  const id=await page.evaluate(()=>view.catalog.scenarios.find(s=>s.year===208&&s.month===10).id);
  await el('#scenario').selectOption(id,{force:true});
  await page.waitForFunction(()=>GameMapRegistration.epoch===20810&&!busy);
  await el('#language').selectOption('ja',{force:true});
  await page.waitForFunction(()=>document.documentElement.lang==='ja'&&!busy);
  if((wa||trade)&&!(await el('#full-world').isChecked()))await el('#full-world').evaluate(c=>c.click());
  const player=wa?'realm_yamatai':trade?'shu':'wei';
  await page.waitForFunction(id=>setupPreview?.factions.some(f=>f.id===id),player);
  await page.evaluate(id=>setPreviewFaction(id),player);
  assert.equal(await el('#farm-mode').inputValue(),'0');
  const cattle=wa||trade||process.argv.includes('oxen');
  await el('#farm-mode').selectOption(cattle?'5':'3',{force:true});
  await el('#begin').click();
  await page.waitForFunction(id=>!busy&&!setupPreview&&view.game?.player===id,player);
  async function closeEvents(){
   for(let i=0;i<20&&await el('#event-dialog').isVisible();i++){
    const skip=el('#event-dialog [data-event-skip]');
    await(await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
   }
  }
  if(trade)await el("#event-dialog").waitFor();
  await closeEvents();
  if(trade){
   await el('#city-jump').selectOption('jiangxia');
   await el('#map-topics [data-topic=grain]').click();
   assert.equal(await el('[data-grain-city=changsha] [data-cattle-stock]').count(),1);
   await page.evaluate(()=>cityDevelopmentInterface().open('jiangxia'));
   await el('#development-farm').selectOption('civil');
   await el('#cattle-market summary').click();
   const snapshot=()=>page.evaluate(()=>{
    const {cities}=view.game,f=view.catalog.city_agriculture.jiangxia.farming;
    return {oxen:f.oxen,gold:cities.jiangxia.gold,seller:cities.changsha.gold,
      stock:view.catalog.city_agriculture.changsha.farming.cattle_stock,
      books:view.catalog.command_books.factions.shu.remaining};
   });
   const before=await snapshot();
   assert.equal(before.oxen.shortage,2);
   const index=before.oxen.offers.findIndex(b=>b.source==='changsha');
   assert(index>=0);
   const price=before.oxen.offers[index].unit*2;
   await el('#cattle-source').selectOption(String(index));
   await el('#cattle-amount').selectOption('2');
   await page.evaluate(()=>document.fonts.ready);
   await page.screenshot({path:dir+'trade.jpg',quality:90});
   await el('#cattle-buy').click();
   await el('#order-confirm-accept').click();
   await page.waitForFunction(()=>!busy&&view.catalog.city_agriculture.jiangxia.farming.oxen.purchased===2);
   const after=await snapshot();
   assert.equal(before.gold-after.gold,price);
   assert.equal(after.seller-before.seller,price);
   assert.equal(before.books-after.books,1);
   assert.equal(before.stock-after.stock,2);
   assert.equal(after.oxen.public,10);
   assert.deepEqual(errors,[]);
   console.log('verified cattle purchase',before,after);
   return;
  }
  if(wa){
   await el('#city-jump').selectOption('yamatai');
   await page.evaluate(()=>cityDevelopmentInterface().open('yamatai'));
   await el('#development-farm').waitFor();
   assert.equal(await el('#development-farm option[value^=civil]').count(),0);
   assert.equal(await el('#development-farm option[value=water]').count(),1);
   assert.match(await el('[data-development-dialog] [data-cattle]').innerText(),/通常の開墾/);
   await page.evaluate(()=>document.fonts.ready);
   await page.screenshot({path:dir+'wa.jpg',quality:90});
   assert.deepEqual(errors,[]);
   console.log('Wa farming verified');
   return;
  }
  const read=()=>page.evaluate(()=>view.catalog.city_agriculture.henan.farming);
  assert.equal(await page.evaluate(()=>view.catalog.city_agriculture.yingchuan.farming.policy),'許下屯田');
  const before=await read();
  await el('#city-jump').selectOption('henan');
  await page.evaluate(()=>cityDevelopmentInterface().open('henan'));
  await el('#development-farm').selectOption('civil');
  await page.evaluate(()=>document.fonts.ready);
  await el('#development-confirm').click();
  await el('#order-confirm-accept').click();
  await page.waitForFunction(()=>!busy&&view.catalog.city_agriculture.henan.farming.level===1);
  await el('#dialog [data-cancel]').click();
  await closeEvents();
  const after=await read();
  assert.equal(after.kind,'civil');assert(after.total>before.total);
  await el('#map-topics [data-topic=grain]').click();
  assert.equal(await el('[data-grain-city=henan] [data-farm=civil]').count(),1);
  assert.equal(await el('[data-grain-city=yingchuan] [data-farm=policy]').count(),1);
  await page.evaluate(()=>cityDevelopmentInterface().open('henan'));
  await el('#development-farm').selectOption('civil');
  assert.match(await el('#development-tenure').innerText(),/典農都尉/);
  assert.equal(after.split.public,Math.floor(after.split.harvest*6/10));
  assert.equal(after.split.harvest,after.split.public+after.split.retained);
  assert.match(await el('#development-share').innerText(),/取り分/);
  await el('#development-confirm').scrollIntoViewIfNeeded();
  if(cattle){
   assert.equal(after.teams,Math.min(10,after.oxen.total));
   assert.match(await el('#development-cattle').innerText(),/官牛.*私牛/);
   assert.equal(await el('[data-development-dialog] [data-cattle]').count(),1);
   await page.screenshot({path:dir+'cattle.jpg',quality:90});
  }else await page.screenshot({path:dir+'farm.jpg',quality:90});
  await el('#development-farm').selectOption('civil_private');
  await el('#development-confirm').click();
  await el('#order-confirm-accept').click();
  await page.waitForFunction(()=>!busy&&view.catalog.city_agriculture.henan.farming.kind==='civil_private');
  const lease=await read();
  assert.equal(lease.level,2);
  assert.equal(lease.split.public,Math.floor(lease.split.harvest/2));
  await el('#dialog [data-cancel]').click();
  await closeEvents();
  await page.evaluate(()=>cityDevelopmentInterface().open('henan'));
  await el('#development-farm').selectOption('military');
  assert.match(await el('#development-duty').innerText(), /現役兵/);
  if(!cattle)await page.screenshot({path:dir+'duty.jpg',quality:90});
  await el('#development-confirm').click();
  await el('#order-confirm-accept').click();
  await page.waitForFunction(()=>!busy&&view.catalog.city_agriculture.henan.farming.kind==='military');
  const army=await read();
  assert.equal(army.duty.workers+army.duty.relief,army.duty.garrison);
  assert.equal(army.duty.workers,Math.floor(army.duty.garrison*4/5));
  assert.equal(army.office,'軍屯主將');
  assert.equal(army.split.retained,0);
  console.log('paid orders',before,after,lease,army);
  assert.deepEqual(errors,[]);
 }catch(e){
  await page.screenshot({path:'build/m567/debug.jpg',quality:75});console.log(errors.slice(0,3));throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
