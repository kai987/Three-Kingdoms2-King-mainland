'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const out='build/court58/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce'});
  const errors=[],el=q=>page.locator(q);
  page.on('pageerror',e=>{errors.push(e.message);console.error(e.stack);});
  page.setDefaultTimeout(18000);
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/#court');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').waitFor({timeout:60000});
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await el('#load').click();
  await el('#save-file').setInputFiles(out+'player.tk2.json');
  await page.waitForFunction(()=>!busy&&view?.game?.player==='wei'&&!dialog.open);
  await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
   await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
  },{noWaitAfter:true});
  await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='wei';render();});
  const advice=el('#inspector .marriage-advice');
  await advice.locator('summary').click();
  const text=await advice.innerText();
  console.log(text);
  assert(text.includes('夏侯惇')&&text.includes('2000'));
  await advice.locator('summary').click();
  // Synthetic ownership for the photographed interfaces, with the actual dated map.
  await page.evaluate(()=>{
   const v=structuredClone(view);window.originalCourtView=view;view=v;
   for(const [key,value] of Object.entries({qiao:'shu',pengcheng:'neutral',xiapi:'shu',guangling:'wu',jiujiang:'wu'}))v.game.cities[key].owner=value;
   renderMap();
  });
  await el('#map-fullscreen').click();
  await page.evaluate(()=>mapNavigation.focus(1176,490,24));
  await page.evaluate(()=>document.fonts.ready);
  await page.waitForTimeout(1000);
  const status=await page.evaluate(()=>{
   const ink=document.querySelector('.navigation-ink'),yellow=document.querySelector('.realm-river.covered');
   const mask=document.querySelector('#realm-channel-cut path');
   return {width:getComputedStyle(yellow).strokeWidth,mask:getComputedStyle(ink).maskImage,shared:yellow.getAttribute('d').length,colour:getComputedStyle(yellow).stroke,
    aligned:mask.getAttribute('d')===yellow.getAttribute('d'),dash:getComputedStyle(yellow).strokeDasharray};
  });
  console.log('map',status);
  await page.screenshot({path:out+'river.jpg',quality:92});
  assert(status.aligned&&status.shared&&status.mask.includes('realm-channel-cut'));
  assert(parseFloat(status.width)>=1.8);
  assert.equal(status.colour,'rgb(255, 219, 112)');
  const vis=await page.evaluate(()=>{
   const frame=document.querySelector('#stage .map-frame'),stage=document.querySelector('#stage');
   const old=[stage.dataset.network,frame.dataset.layersOff];
   stage.dataset.network='true';
   frame.dataset.layersOff='river';
   const visible=getComputedStyle(document.querySelector('.realm-river.covered')).display;
   const hidden=getComputedStyle(document.querySelector('.navigation-ink [data-river-reach]')).display;
   old[0]==null?delete stage.dataset.network:stage.dataset.network=old[0];
   old[1]==null?delete frame.dataset.layersOff:frame.dataset.layersOff=old[1];
   return [visible,hidden];
  });
  assert.notEqual(vis[0],'none');
  assert.equal(vis[1],'none');
  await el('#map-tray [data-map-panel=exit]').click();
  await page.evaluate(()=>{view=window.originalCourtView;render();});
  await page.evaluate(()=>openCouncilAt('wei','family'));
  await el('#strategy .marriage-advice summary').click();
  assert((await el('#strategy .marriage-advice').innerText()).includes('2000'));
  await el('#strategy .marriage-advice').scrollIntoViewIfNeeded();
  await page.screenshot({path:out+'proposal.jpg',quality:90});
  await page.evaluate(()=>{dialog.close();openCouncilAt('wei','taxation');});
  const field=k=>el('#strategy [data-levy] [name="'+k+'"]'),slide=k=>el('#strategy [data-levy] [data-rate="'+k+'"]');
  await field('land').waitFor();
  for(const locale of ['zh-Hant','ja']){
   if(locale==='ja')await el('#dialog-language').selectOption('ja');
   const revision=await page.evaluate(()=>view.revision);
   await field('land').fill('83');
   assert.equal(await slide('land').inputValue(),'83');
   await slide('household').fill('79');
   await slide('household').press('ArrowRight');
   assert.equal(await field('household').inputValue(),'80');
   await field('service').fill('3');
   const values=await el('.levy-totals b').allTextContents();
   const q=await page.evaluate(()=>view.catalog.city_development.cities.wei.assessment);
   assert.equal(+values[0],Math.floor(q.quota*.83));
   assert.equal(+values[1],Math.floor(q.house*80*q.listed/(100*q.population)));
   assert.equal(+values[3],+values[1]+q.tax);
   console.log(locale,revision,values);
   await el('fieldset[data-levy]').scrollIntoViewIfNeeded();
   await page.screenshot({path:out+locale+'-tax.jpg',quality:90});
   await field('land').fill('126');
   assert(await el('[data-order=levy]').isDisabled());
   assert.equal(await el('.levy-totals b').count(),0);
   await field('land').fill('82');
   assert(!await el('[data-order=levy]').isDisabled());
   await field('scope').selectOption('realm');
   const all=await el('.levy-totals b').allTextContents();
   assert(+all[1]>+values[1]&&+all[0]>+values[0]);
   await field('scope').selectOption('city');
   assert.equal(revision,await page.evaluate(()=>view.revision));
  }
  await page.setViewportSize({width:390,height:844});
  await field('household').fill('81');
  assert.equal(await slide('household').inputValue(),'81');
  await el('fieldset[data-levy]').scrollIntoViewIfNeeded();
  await page.screenshot({path:out+'mobile.jpg',quality:91});
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
