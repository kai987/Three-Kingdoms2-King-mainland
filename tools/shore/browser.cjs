'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='docs/verification/shore/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce',locale:'ja-JP'});
 const el=q=>page.locator(q), errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.stack);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 const frame=async(name,x,y,z)=>{
  await page.evaluate(([x,y,z])=>mapNavigation.focus(x,y,z),[x,y,z]);
  await page.evaluate(()=>document.fonts.ready);
  await page.waitForTimeout(1150);
  await page.screenshot({path:dir+name+'.jpg',quality:91});
 };
 try{
  await page.goto('http://127.0.0.1:8774/#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  const id=await page.evaluate(()=>view.catalog.scenarios.find(s=>s.year===208).id);
  await el('#scenario').selectOption(id,{force:true});
  await page.waitForFunction(()=>Math.floor(GameMapRegistration.epoch/100)===208&&!busy);
  await page.evaluate(()=>setPreviewFaction('realm_mokji'));
  await el('#map-fullscreen').click({timeout:5000});
  await frame('mahan',1442,438,8);
  await frame('jeju',1417,481,21);
  await frame('islands',1413,456,30);
  await frame('yalu',1363,297,33);
  await frame('estuary',1259,541,23);
  await frame('shanyin',1280,595,22);
  const port=el('[data-landing^="mokji@"]');
  assert.equal(await port.count(),1);
  console.log('port',await port.getAttribute('transform'));
  await el('#map-tray [data-map-panel=exit]').click({timeout:5000});
  await el('#begin').click();
  await page.waitForFunction(()=>!busy&&!setupPreview&&view.game?.cities?.mokji?.owner==='realm_mokji');
  await el('[data-event-skip]').first().click({timeout:12000});
  await page.waitForTimeout(550);
  await frame('campaign',1418,475,13);
  assert.equal(await port.count(),1);
  await page.setViewportSize({width:412,height:860});
  await frame('mobile',1417,469,15);
  await page.setViewportSize({width:1360,height:944});
  await page.goto(require('node:url').pathToFileURL(require('node:path').resolve('tools/shore/index.html')).href);
  await el('#key').waitFor({state:'visible'});
  for(const epoch of await el('#epoch option').evaluateAll(nodes=>nodes.map(n=>n.value))){
   await el('#epoch').selectOption(epoch);
   assert((await el('#key').textContent()).includes('共邊'));
  }
  await el('#epoch').selectOption('20810');
  await el('#place').selectOption('廣陵與吳');
  await page.screenshot({path:dir+'survey.jpg',quality:91});
  assert.deepEqual(errors,[]);
  console.log('preview, campaign, mobile passed');
 }catch(e){
  await page.screenshot({path:'build/shore/debug.jpg',quality:75});console.log(errors.slice(0,3));throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
