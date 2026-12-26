'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='build/m562/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce',locale:'zh-TW'});
 const el=q=>page.locator(q),errors=[];
 page.setDefaultTimeout(12000);
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 async function capture(name){
  await page.evaluate(()=>document.fonts.ready);
  await page.waitForTimeout(350);
  await page.screenshot({path:dir+name+'.jpg',quality:92});
 }
 async function verifyArt(selector){
  const dims=await el(selector).evaluate(async i=>{await i.decode();return [i.naturalWidth,i.naturalHeight]});
  assert.deepEqual(dims,[2172,724]);
 }
 try{
  // Exercise the real title layout without decoding 150 preceding slides.
  // Only this first navigation pins the new illustration in the test server response.
  const url='http://127.0.0.1:8631/';
  await page.route('**/loading-cover.js*',async route=>{
   const response=await route.fetch();
   const body=(await response.text()).replace('const first=initial[0];',
    "const first=paintings({id:'mainland221-07'}).find(row=>row.key==='record-201');");
   await route.fulfill({response,body});
  },{times:1});
  await page.setViewportSize({width:1440,height:810});
  await page.goto(url);
  await el('#game-loading-start:enabled').waitFor({timeout:90000});
  await el('.cover-painting[src*="record-201"]').first().evaluate(i=>i.decode());
  assert.match(await el('.loading-cover-scenario').innerText(),/西域/);
  await capture('carousel');
  console.log('Title screen preview with the embassy pinned first for the screenshot');
  await page.goto('about:blank');
  await page.setViewportSize({width:1360,height:944});
  await page.goto(url+'#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  await page.waitForFunction(()=>!busy);
  await el('#scenario').selectOption('mainland221-07',{force:true});
  await page.waitForFunction(()=>GameMapRegistration.epoch===22107&&!busy);
  const card=el('.scenario-scene[data-art="record-201"]');
  assert.equal(await card.locator('img').evaluate(async img=>{await img.decode();return img.naturalWidth}),1672);
  await card.click();
  assert.deepEqual(await el('.scenario-art-full[src$="/4k/record-201.webp"]').evaluate(async img=>{
   await img.decode();return [img.naturalWidth,img.naturalHeight]}),[3840,2160]);
  await el('#dialog [data-cancel]').click();
  console.log('Scenario preview and UHD edition decoded');
  assert(await page.evaluate(save=>loadSave(save),fs.readFileSync(dir+'before.json','utf8')));
  await el('#history-decide').waitFor();
  console.log('Loaded the actual 221-07 campaign after 21 turns');
  const location=await page.evaluate(()=>{
   const [x,y]=GameMapRegistration.position(view.catalog.cities.find(c=>c.id==='ruyin'));
   const shape=document.querySelector('#realm-areas [data-territory="ruyin"]');
   return {x,y,epoch:GameMapRegistration.epoch,seat:GameMapRegistration.seat('xiyu'),
           inside:shape.isPointInFill(new DOMPoint(x,y))};
  });
  console.log('Ruyin after founding',location);
  assert(location.inside&&location.epoch===22107&&location.seat==='柳中城');
  await el('#topic-index').click();
  const badge=await el('[data-only=seat] svg g').evaluate(g=>g.outerHTML);
  assert.equal(await el('[data-headquarters] > g').first().evaluate(g=>g.outerHTML),badge);
  await capture('legend');
  await page.keyboard.press('Escape');
  await el('#history-decide').click();
  await verifyArt('.history-choice img[src*="historical-arc-xiyu"]');
  await capture('choice');
  const owners=()=>page.evaluate(()=>Object.values(view.game.cities).map(c=>c.owner));
  const before=await owners();
  await el('.history-choice').filter({has:el('img[src*="historical-arc-xiyu"]')}).locator('[data-path=record]').click();
  const scene='[data-event-scene=historical-arc-xiyu]';
  await el(scene).waitFor();
  await verifyArt(scene);
  assert.deepEqual(await owners(),before);
  const events=await page.evaluate(()=>view.game.extension.events.items.filter(e=>e.kind==='historical_arc_xiyu'));
  assert.equal(events.length,1);
  console.log('One event, city owners preserved',before.length,events[0].id);
  for(const [language,name,term] of [['zh-Hant','event','龜茲'],['ja','event-ja','亀茲']]){
   await el('#event-dialog [data-language-picker]').selectOption(language);
   await el('#event-description').filter({hasText:term}).waitFor();
   await verifyArt(scene);
   assert(await el('#event-description').innerText().then(text=>text.includes('曹丕')));
   assert(await el('#event-panorama').evaluate(n=>n.getBoundingClientRect().bottom<=document.querySelector('.event-overlay').getBoundingClientRect().top+.5));
   await capture(name);
   console.log(language,await el('#event-title').innerText());
  }
  await el('#event-dialog [data-event-next]').click();
  if(!await el('#event-history').isVisible())await el('#utility-menu summary').click();
  await el('#event-history').click();
  await el('[data-event-history-entry="'+events[0].id+'"]').click();
  await verifyArt(scene);
  await page.setViewportSize({width:390,height:844});
  await capture('replay-phone');
  const panel=el('#event-dialog .event-overlay');
  await panel.evaluate(n=>{n.scrollTop=n.scrollHeight;});
  await el('#event-dialog .event-history-sources a').first().waitFor();
  assert(await panel.evaluate(n=>n.scrollTop+n.clientHeight>=n.scrollHeight-1));
  assert(await el('#event-dialog').evaluate(d=>d.scrollWidth<=d.clientWidth+1));
  assert.deepEqual(errors,[]);
  console.log('Replay on mobile passed, no page or HTTP errors');
  const preview=await browser.newPage({viewport:{width:540,height:172}});
  await preview.setContent('<!doctype html><body style="margin:0;display:flex;align-items:center;justify-content:space-evenly;background:linear-gradient(100deg,#061917,#13342c);height:100%">'+
   [16,20,32,64,128].map(n=>'<svg width="'+n+'" height="'+n+'" viewBox="-12 -12 24 24">'+badge+'</svg>').join(''));
  await preview.screenshot({path:dir+'crown.png'});
  assert.deepEqual(errors,[]);
 }catch(error){
  await capture('failure');throw error;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
