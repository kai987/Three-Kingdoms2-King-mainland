'use strict';
// Instrument the real zoom levels and keep the same physical 4K output.
// No game, saved session or command is created.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const url=new URL(process.argv[2]||'http://127.0.0.1:18966/');
assert.equal(url.hostname,'127.0.0.1');
const out=process.argv[3]||'build/realm67';
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const b=await chromium.launch(),rows=[],errors=[];
 try{
  for(const dpr of [1,1.5,2]){
   const page=await b.newPage({viewport:{width:3840/dpr,height:2160/dpr},deviceScaleFactor:dpr,reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto(new URL('#oil',url).href);
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.locator('#full-world').evaluate(e=>{if(!e.checked)e.click()});
   await page.locator('[data-chapter="mainland279-11"]').evaluate(el=>el.click());
   await page.waitForFunction(()=>setupPreview?.id==='mainland279-11');
   await page.evaluate(()=>document.fonts.ready.then(()=>true));
   for(const fullscreen of [false,true]){
    if(fullscreen)await page.locator('#map-fullscreen').click();
    await page.waitForTimeout(400);
    for(const zoom of [2,8,12,16,24]){
     await page.evaluate(z=>mapNavigation.focus(1010,520,z),zoom);
     await page.waitForTimeout(480);
     await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready),null,{timeout:45000});
     // Decoded images can precede the worker's WebGL frame.
     if(await page.locator('#map-detail image').count()){
      await page.waitForFunction(()=>document.querySelector('#world-map [data-gpu-layer="terrain"] canvas'),null,{timeout:20000});
     }
     const info=await page.evaluate(()=>{
      const s=document.querySelector('#world-map'),rect=s.getBoundingClientRect(),ctm=s.getScreenCTM();
      const tiles=[...s.querySelectorAll('#map-detail image')];
      const measure=tiles[0]?.getBoundingClientRect();
      const terrain=s.querySelector('[data-gpu-layer="terrain"] canvas');
      return {zoom:mapNavigation.snapshot().zoom,dpr:devicePixelRatio,
       viewport:[rect.width,rect.height].map(n=>Math.round(n*devicePixelRatio)),
       pxPerUnit:+(ctm.a*devicePixelRatio).toFixed(3),
       tilePx:measure?[measure.width,measure.height].map(n=>Math.round(n*devicePixelRatio)):[],
       terrain:terrain?[terrain.width,terrain.height]:[],
       renderedPxPerUnit:terrain?+(terrain.width*ctm.a/terrain.getBoundingClientRect().width).toFixed(3):null,
       files:tiles.map(el=>el.getAttribute('href').split('?')[0])};
     });
     assert.equal(info.zoom,zoom);
     for(const path of info.files)assert(/^\/assets\/map-426\//.test(path),path);
     const bytes=info.files.reduce((sum,f)=>sum+fs.statSync('game'+f).size,0);
     rows.push({fullscreen,...info,bytes});
     console.log(dpr,+fullscreen,zoom,info.viewport.join('x'),info.pxPerUnit,info.files.length,bytes,info.renderedPxPerUnit);
    }
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(out+'/panel.json',JSON.stringify({browser:b.version(),rows},null,2)+'\n');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
