'use strict';
// A local, disposable browser profile. No campaigns, saves or commands.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const base=new URL(process.argv[2]||'http://127.0.0.1:18964/');
assert.equal(base.hostname,'127.0.0.1');
const stage=process.argv[3]||'after';
const out=process.argv[4]||'docs/verification/river64';
(async()=>{
 const browser=await chromium.launch();
 const page=await browser.newPage({viewport:{width:1440,height:920},reducedMotion:'reduce'});
 try{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 if(stage==='before'){
  const {execFileSync}=require('node:child_process');
  const ref='59c0f97301d9dcdde07900e08e5d196a24129c2d';
  const files=new Set(execFileSync('git',['diff','--name-only',ref,'--','game/assets','game/map-gis-data.js','game/map-shores.js','game/map-survey-view.js','game/map-chronology.js','game/map-fort-sites.js','game/map-canal-beds.js'],{encoding:'utf8'}).trim().split('\n'));
  await page.route('**/*',r=>{
   const file='game'+new URL(r.request().url()).pathname;
   if(!files.has(file))return r.continue();
   return r.fulfill({contentType:file.endsWith('.js')?'application/javascript':'image/webp',
    body:execFileSync('git',['show',ref+':'+file],{maxBuffer:32<<20})});
  });
 }
 await page.goto(new URL('#oil',base).href);
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 await page.locator('#world-map [data-territory]').first().waitFor({state:'attached'});
 await page.waitForLoadState('networkidle');
 const metrics=await page.evaluate(()=>{
  const css=s=>getComputedStyle(document.querySelector(s));
  return {line:css('label[for=lifespan]').borderLeftWidth,render:css('#oil-relief').imageRendering,
   overflow:document.documentElement.scrollWidth-innerWidth};
 });
 console.log(metrics);
 fs.mkdirSync(out,{recursive:true});
 const shot=async (name,full)=>{
  await page.waitForTimeout(1000);
  await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
  await (full?page:page.locator('.map-frame')).screenshot({path:out+'/'+stage+'-'+name+'.jpg',quality:94});
 };

 const select=async year=>{
  await page.locator('[data-chapter="mainland'+year+'"]').evaluate(el=>el.click());
  await page.waitForFunction(y=>setupPreview?.id==='mainland'+y,year);
 };
 await select('279-11');
 await page.evaluate(()=>{cityLabels='none';renderMap()});
 const roads=page.locator('#map-roads');

 for(const [id,x,y,z] of [['hebei',1106,365,12],['changshan',1105,356,24],['hejian',1132.5,360.75,29],['bohai',1172,340,17]]){
  if(id==='bohai')await select('200-01');
  await page.evaluate(()=>{cityLabels='none';renderMap()});
  if(await roads.getAttribute('aria-pressed')==='true')await roads.click();
  await page.evaluate(v=>mapNavigation.focus(...v),[x,y,z]);
  await shot(id,false);
 }
 if(stage==='after'){
  await select('279-11');
  await page.evaluate(()=>{
   cityLabels='none';
   renderMap();
   mapNavigation.focus(1106,365,12);
   document.querySelector('#stage').dataset.network='true';
   for(const q of ['#world-map','#stage .map-frame'])document.querySelector(q).dataset.layersOff='land';
  });
  await page.waitForTimeout(500);
  assert(await page.evaluate(()=>['.road-line','#bridge-layer','[data-ferry-bank]'].every(q=>
    getComputedStyle(document.querySelector('#world-map '+q)).display==='none')));
  await shot('hebei-off',false);
  await page.evaluate(()=>{document.querySelector('#stage').dataset.network='false';for(const q of ['#world-map','#stage .map-frame'])delete document.querySelector(q).dataset.layersOff});
  await page.setViewportSize({width:844,height:390});
  await page.locator('#map-fullscreen').click();
  await page.evaluate(()=>mapNavigation.focus(1110,396,14));
  await shot('zhang-mobile',true);
 }
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
