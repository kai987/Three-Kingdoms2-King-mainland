'use strict';
// A local, disposable browser profile. No campaigns, saves or commands.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const base=new URL(process.argv[2]||'http://127.0.0.1:18966/');
assert.equal(base.hostname,'127.0.0.1');
const stage=process.argv[3]||'after';
const out=process.argv[4]||'build/bohai66';
const world=process.argv[5]==='full';
(async()=>{
 const browser=await chromium.launch();
 const page=await browser.newPage({viewport:{width:1580,height:910},reducedMotion:'reduce'});
 try{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 if(stage==='before'){
  const {execFileSync}=require('node:child_process');
  const baseline='d669f23a484986c454475887af295552b6717c2b';
  for(const file of ['app','map-survey-view','map-gis','map-ice-surfaces','map-chronology']){
   const body=execFileSync('git',['show',baseline+':game/'+file+'.js'],{maxBuffer:16<<20});
   await page.route('**/'+file+'.js*',r=>r.fulfill({contentType:'text/javascript',body}));
  }
 }
 await page.goto(new URL('#oil',base).href);
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 await page.locator('#world-map [data-territory]').first().waitFor({state:'attached'});
 await page.waitForLoadState('networkidle');
 fs.mkdirSync(out,{recursive:true});
 const shot=async (name,full)=>{
  // The first frame may still be using the SVG fallback while the
  // worker builds its atlas. Compare only like-for-like presentations.
  if(name==='off'||name.startsWith('off-'))await page.waitForTimeout(1200);
  else await page.waitForFunction(()=>document.querySelector('#world-map [data-gpu-layer="terrain"]'),null,{timeout:12000});
  await page.waitForTimeout(350);
  await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
  await page.evaluate(()=>document.fonts.ready.then(()=>true));
  await (full?page:page.locator('.map-frame')).screenshot({path:out+'/'+stage+'-'+name+'.jpg',quality:94});
 };

 const select=async year=>{
  await page.locator('[data-chapter="mainland'+year+'"]').evaluate(el=>el.click());
  await page.waitForFunction(y=>setupPreview?.id==='mainland'+y,year);
 };
 // A running loopback campaign can preselect a different world size.
 // Pin the preview only. Never start, save or alter the running campaign.
 await page.locator('#full-world').evaluate((el,full)=>{if(el.checked!==full)el.click()},world);
 if(stage==='outlets'){
  const mouths=[['淮水口','huai',1223,492,'996,379:1101,359'],
    ['長江口','yangtze',1279,553,'1155,425:1183,415'],
    ['錢塘江口','qian',1287,595,'sea425:1147,483:bay'],
    ['遼水口','liao',1300,284,'1111,131:1147,101']];
  await select('208-10');
  assert.equal(await page.evaluate(()=>!!setupPreview.full_world),world);
  await page.evaluate(()=>{cityLabels='none';renderMap()});
  for(const [width,height] of [[1580,910],[844,390]]){
   await page.setViewportSize({width,height});
   for(const [,name,x,y,key] of mouths){
    const cuts=await page.locator('[data-water-section="'+key+'"]').evaluateAll(els=>els.map(e=>e.classList[0]));
    assert(cuts.includes('river-lane')&&cuts.includes('coastal-lane'),name+': '+cuts);
    await page.evaluate(v=>mapNavigation.focus(...v),[x,y,19]);
    await shot(name+'-'+width,false);
    console.log(world,name,width,cuts);
   }
  }
  await page.evaluate(()=>{
   document.querySelector('#stage').dataset.network='true';
   for(const q of ['#world-map','#stage .map-frame'])document.querySelector(q).dataset.layersOff='land';
  });
  for(const [,name,x,y] of mouths){
   await page.evaluate(v=>mapNavigation.focus(...v),[x,y,19]);
   await shot('off-'+name,false);
   assert(await page.evaluate(()=>getComputedStyle(document.querySelector('#world-map .road-line')).display==='none'));
  }
  await page.goto(require('node:url').pathToFileURL(require('node:path').resolve('tools/shore/index.html')).href);
  for(const [place,name] of mouths){
   await page.locator('#place').selectOption(place);
   await page.locator('#map').screenshot({path:out+'/survey-'+name+'.jpg',quality:94});
  }
  assert.deepEqual(errors,[]);
  return;
 }
 await select('184-02');
 for (const [id,x,y,z] of [['port',1143,366,24],['changshan',1107,356,24],['shanyang',1160,440,24],['bohai',1180,340,21],['north',1171,340,24]]){
  if(id==='north')await select('279-11');
  assert.equal(await page.evaluate(()=>!!setupPreview.full_world),world);
  await page.evaluate(()=>{cityLabels='none';renderMap()});
  await page.evaluate(v=>mapNavigation.focus(...v),[x,y,z]);
  await shot(id,false);
  const arm=page.locator('#world-map [data-river-reach="941,165:992,184"]');
  assert.equal(await arm.count(),stage==='before'?0:1);
  console.log(id,stage,'southern arm',await arm.count());
 }
 if(stage==='after'){
  await page.evaluate(()=>{
   document.querySelector('#stage').dataset.network='true';
   for(const q of ['#world-map','#stage .map-frame'])document.querySelector(q).dataset.layersOff='land';
  });
  await shot('off',false);
  assert(await page.evaluate(()=>getComputedStyle(document.querySelector('#world-map .road-line')).display==='none'));
  await page.evaluate(()=>{
   document.querySelector('#stage').dataset.network='false';
   for(const q of ['#world-map','#stage .map-frame'])delete document.querySelector(q).dataset.layersOff;
  });
  await page.setViewportSize({width:844,height:390});
  await page.locator('#map-fullscreen').click();
  await page.evaluate(()=>mapNavigation.focus(1178,338,21));
  await shot('mobile',true);
  await page.goto(require('node:url').pathToFileURL(require('node:path').resolve('tools/shore/index.html')).href);
  await page.locator('#historic').check();
  await page.locator('#epoch').selectOption('18402');
  for(const place of ['渤海雙汊','常山共渡','山陽共渡','河間港']){
   await page.locator('#place').selectOption(place);
   assert(await page.locator('#overlay [data-survey-road]').count()>0);
  }
  assert.equal(await page.locator('#overlay [data-survey-road="hejian@879,168"]').count(),5);
  await page.locator('#place').selectOption('渤海雙汊');
  await page.locator('#map').screenshot({path:out+'/survey.jpg',quality:94});
 }
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
