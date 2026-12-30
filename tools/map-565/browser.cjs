'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='build/m565/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce',locale:'ja-JP'});
 const el=q=>page.locator(q), errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 const cdp=await page.context().newCDPSession(page);
 await cdp.send('DOM.enable');await cdp.send('CSS.enable');
 const inspect=async selector=>{
  const {root}=await cdp.send('DOM.getDocument');
  const {nodeId}=await cdp.send('DOM.querySelector',{nodeId:root.nodeId,selector});
  assert(nodeId,selector);
  const text=await el(selector).first().textContent();
  const {fonts}=await cdp.send('CSS.getPlatformFontsForNode',{nodeId});
  console.log(selector,text,JSON.stringify(fonts));
  return {text,fonts};
 };
 try{
  await page.goto('http://127.0.0.1:8655/#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  await el('#scenario').selectOption('mainland184-02',{force:true});
  await page.waitForFunction(()=>GameMapRegistration.epoch===18402&&!busy);
  await page.evaluate(()=>setPreviewFaction('south_xiongnu'));
  await el('.setup-ruler-portrait img').evaluate(e=>e.decode());
  const src=await el('.setup-ruler-portrait img').getAttribute('src');
  assert(src.includes('world-xiongnu-chief.webp'),src);
  const camp=el('.city-hit[data-city=xihe][data-owner=south_xiongnu]');
  assert.equal(await camp.locator('.fort-walls').getAttribute('href'),'#town-xiongnu-normal');
  const [x,y]=await camp.evaluate(e=>e.dataset.roadTown.split(' ').slice(-2).map(Number));
  await page.evaluate(([x,y])=>mapNavigation.focus(x,y,24),[x,y]);
  await page.waitForTimeout(950);
  await page.screenshot({path:dir+'camp.jpg',quality:87});
  console.log('184 西河',x,y,await camp.getAttribute('aria-label'),src);
  await page.setViewportSize({width:390,height:844});
  await page.waitForTimeout(400);
  await page.screenshot({path:dir+'camp-mobile.jpg',quality:87});
  await page.setViewportSize({width:1360,height:944});
  const option=await page.evaluate(()=>view.catalog.scenarios.find(s=>s.year===227).id);
  await el('#scenario').selectOption(option,{force:true});
  await page.waitForFunction(()=>GameMapRegistration.epoch===22702&&!busy);
  assert.equal(await el('use[href="#town-xiongnu-normal"]').count(),0);
  await page.evaluate(()=>setPreviewFaction('shu'));
  await page.waitForTimeout(500);
  await page.evaluate(()=>document.fonts.ready);
  const card=await inspect('.setup-ruler-portrait + * strong');
  assert.equal(card.text,'蜀漢');
  assert.equal(card.fonts.find(f=>f.familyName==='Court Brush JP')?.glyphCount,2);
  console.log('selected',card.text,await page.evaluate(()=>[document.documentElement.lang,GameI18n.t('孙吴'),GameI18n.t('蜀汉')]));
  await el('#map-fullscreen').click({timeout:5000});
  await page.evaluate(()=>mapNavigation.focus(1050,560,2.1));
  await page.waitForTimeout(1000);
  await page.evaluate(()=>document.fonts.ready);
  await page.screenshot({path:dir+'map.jpg',quality:90});
  for(const [id,expected] of [['shu','蜀漢'],['wu','孫呉']]){
   const {text,fonts}=await inspect('[data-realm-title="'+id+'"]');
   assert.equal(text,expected);
   assert.equal(fonts.length,1);
   assert.equal(fonts[0].glyphCount,2);
   assert(fonts[0].isCustomFont);
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
