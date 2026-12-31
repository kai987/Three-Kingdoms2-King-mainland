'use strict';
const {chromium,webkit}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const url=process.argv[2]||'local';
// The development server keeps one live game. Never let an observation in
// one test turn the next test's scenario picker into a running campaign.
async function boot(server){
 let output='';
 for await (const data of server.stdout.iterator({destroyOnReturn:false})){
  output+=data;
  const origin=output.match(/http:\/\/127\.0\.0\.1:\d+\//);
  if(origin)return origin[0];
 }
 throw Error('Map test server failed to start');
}
const results=[],errors=[];
if(url!=='local')assert.ok(['127.0.0.1','localhost'].includes(new URL(url).hostname));
async function test(engine,mobile,disable=false){
 const browser=await engine.launch(engine===chromium?{channel:'chromium',args:disable?['--disable-webgl']:[]}:{});
 const server=url==='local'?spawn('python3',['-I','-S','-B','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']}):null;
 const row={engine:engine.name(),version:browser.version(),mobile,disable};
 results.push(row);
 try{
  const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:920},
   isMobile:mobile,hasTouch:mobile,deviceScaleFactor:mobile?2:1,reducedMotion:'reduce'});
  page.setDefaultTimeout(90000);
  page.on('pageerror',e=>errors.push(e.message.slice(0,170)));
  const overviews=[];
  page.on('response',r=>{
   const path=new URL(r.url()).pathname;
   if(/map-426\/(?:atlas[124]\/)?(?:(?:spring|summer|winter)\/)?(?:expanded|world)\.webp$/.test(path))overviews.push(path);
  });
  page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+new URL(r.url()).pathname);});
  const el=q=>page.locator(q),svg=el('#world-map');
  const layers=()=>svg.evaluate(s=>[...s.querySelectorAll('[data-gpu-layer]')].map(n=>n.dataset.gpuLayer));
  const wait=async name=>{
   await page.waitForFunction(n=>!!document.querySelector('#world-map [data-gpu-layer="'+n+'"]'),name,{timeout:18000});
  };
  if(!mobile||disable){
   // --disable-webgl alone may leave the worker context available.
   // Force loss on the actual map context after it has presented a frame.
   await page.route('**/map-layers.js*',async route=>{
    const res=await route.fetch();
    const probe=disable?
     "if(typeof document==='undefined'){const old=OffscreenCanvas.prototype.getContext;"+
     "OffscreenCanvas.prototype.getContext=function(k,...args){return k==='webgl2'?null:old.call(this,k,...args);}}":
     "if(typeof document==='undefined'){const old=OffscreenCanvas.prototype.getContext;"+
     "OffscreenCanvas.prototype.getContext=function(k,...args){const c=old.call(this,k,...args);if(k==='webgl2')globalThis.testMapGl=c;return c;}}";
    await route.fulfill({response:res,body:(await res.text())+'\n'+probe});
   });
  }
  await page.goto((server?await boot(server):url)+'#oil',{waitUntil:'domcontentloaded'});
  await el('#game-loading-start:enabled').click();
  await el('#scenario').selectOption('mainland210-11');
  await el('#world-map .city-hit').first().waitFor({state:'attached'});
  await page.evaluate(()=>mapNavigation.focus(1051,470,19));
  await page.waitForTimeout(2200);
  row.viewport=await svg.evaluate(s=>[s.clientWidth,s.clientHeight,devicePixelRatio]);
  row.theme=await page.evaluate(()=>document.documentElement.dataset.interface);
  assert.equal(row.theme,'oil');
  row.cities=await el('#world-map .city-hit').count();
  row.gl=await page.evaluate(()=>!!document.createElement('canvas').getContext('webgl2'));
  if(!disable){
   await wait('terrain');await wait('border');await wait('ports');
  }
  row.layers=await layers();
  row.originalOverview=await svg.evaluate(s=>!s.querySelector(':scope > image:first-of-type')?.hasAttribute('data-gpu-source'));
  assert.ok(row.originalOverview);
  if(disable){
   await page.waitForFunction(()=>!document.querySelector('#world-map [data-off-map]'));
   row.layers=await layers();assert.equal(row.layers.length,0);
  }
  row.aligned=await svg.evaluate(s=>{
   const a=s.getBoundingClientRect();
   return [...s.querySelectorAll('[data-gpu-layer]')].every(e=>{
    const b=e.getBoundingClientRect();
    return b.left<=a.left&&b.top<=a.top&&b.right>=a.right&&b.bottom>=a.bottom;
   });
  });
  assert.ok(row.aligned);
  if(!disable&&engine===chromium){
   // Toggle the atlas filter against the live GIS scene and verify that
   // reusing a framebuffer neither flips nor changes the underlying rivers.
   const digest=()=>el('#world-map [data-gpu-layer=terrain] canvas').evaluate(async canvas=>{
    const blob=await new Promise(resolve=>canvas.toBlob(resolve));
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await blob.arrayBuffer())))
     .map(v=>v.toString(16).padStart(2,'0')).join('');
   });
   row.terrain=await digest();
   // Re-publish this exact scene once, exercising the cached texture.
   await svg.evaluate(s=>s.closest('#stage').setAttribute('data-network','false'));
   await wait('terrain');
   row.cached=await digest();
   assert.equal(row.cached,row.terrain);
   const original=await svg.evaluate(s=>{
    const stage=s.closest('#stage'),prev=[stage.dataset.network,s.dataset.layersOff];
    stage.dataset.network='true';s.dataset.layersOff='land';
    return prev;
   });
   // Network mode applies a CSS filter to the base, so the unfiltered
   // terrain layer must yield to SVG while the water remains visible.
   await wait('border');
   row.channels=await svg.evaluate(s=>['.river-lane','.coastal-lane'].every(q=>{
    const el=s.querySelector(q);
    return el&&getComputedStyle(el).display!=='none'&&getComputedStyle(el).visibility==='visible';
   }));
   assert.ok(row.channels);
   row.network=await layers();
   row.hiddenRoads=!(await layers()).some(name=>name.startsWith('road-'));
   assert.ok(row.hiddenRoads);
   row.hiddenInSvg=await svg.evaluate(s=>[...s.querySelectorAll('[data-road-tier] > use')]
    .every(node=>getComputedStyle(node).display==='none'));
   assert.ok(row.hiddenInSvg);
   await svg.evaluate((s,[network,off])=>{
    const stage=s.closest('#stage');
    if(network==null)delete stage.dataset.network;else stage.dataset.network=network;
    if(off==null)delete s.dataset.layersOff;else s.dataset.layersOff=off;
   },original);
   await wait('road-trunk');await wait('terrain');
  }
  if(!mobile&&!disable){
   const worker=page.workers().find(w=>w.url().includes('map-layers.js'));
   assert.ok(worker);
   await worker.evaluate(()=>testMapGl.getExtension('WEBGL_lose_context').loseContext());
   await page.waitForFunction(()=>!document.querySelector('[data-gpu-layer],[data-gpu-source],[data-off-map]'));
   row.lossRestored=await el('#world-map .city-hit').count();
   assert.equal(row.lossRestored,row.cities);
  }
  // Use a real pointer/touch on a visible city and check capture before the
  // regular event handler refreshes the scene.
  const hit=await svg.evaluate(s=>{
   const rect=s.getBoundingClientRect();
   for(const c of s.querySelectorAll('.city-hit')){
    const r=c.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
    if(x<rect.left+12||y<rect.top+12||x>rect.right-12||y>rect.bottom-12)continue;
    const node=document.elementFromPoint(x,y)?.closest('[data-city]');
    if(!node)continue;
    document.addEventListener('click',e=>{window.clicked=e.target.closest('[data-city]')?.dataset.city;},{once:true,capture:true});
    return {x,y,id:node.dataset.city};
   }
  });
  assert.ok(hit);
  if(mobile)await page.touchscreen.tap(hit.x,hit.y);else await page.mouse.click(hit.x,hit.y);
  await page.waitForTimeout(300);
  row.tap=await page.evaluate(()=>window.clicked);
  assert.equal(row.tap,hit.id);
  if(await el('#dialog[open]').count())await page.keyboard.press('Escape');
  await el('#dialog[open]').waitFor({state:'hidden'});
  console.log('tap',row.engine,mobile,row.tap,row.layers);
  if(!disable&&engine===chromium){
   await el('#begin-observation:enabled').click();
   await el('#observer-status[data-observer-state=playing]').waitFor();
   await el('#observer-toggle:enabled').click();
   await el('#observer-status[data-observer-state=paused]').waitFor();
   await page.evaluate(()=>mapNavigation.focus(1051,470,19));
   await el('#map-topics [data-topic=army]').evaluate(b=>b.click());
   await wait('army');
   row.army=await layers();
   row.pins=await el('#army-marks [data-army-city]').count();
   assert.ok(row.pins>0);
   await el('#map-topics [data-topic=realm]').evaluate(b=>b.click());
   await wait('border');
   assert.ok(!(await layers()).includes('army'));
   await el('#map-interface').evaluate(b=>b.click());
   await wait('terrain');
   row.switched=await page.evaluate(()=>document.documentElement.dataset.interface);
   assert.equal(row.switched,'court');
  }
  row.overviews=overviews;
  assert.equal(new Set(overviews).size,overviews.length);
  row.overflow=await page.evaluate(()=>document.documentElement.scrollWidth-document.documentElement.clientWidth);
  assert.equal(row.overflow,0);
  console.log(row);
 }finally{server?.kill();await browser.close();}
}
(async()=>{
 try{
  await test(chromium,false);await test(chromium,true);
  await test(chromium,true,true);await test(webkit,true);
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(process.argv[3]||'build/gl61/scenes.json',JSON.stringify({url,results,errors},null,2)+'\n');
 }
})().catch(e=>{console.error(e);process.exitCode=1});
