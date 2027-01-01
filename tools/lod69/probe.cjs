'use strict';
// Only presentation measurements, no commands or saves.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const plan=require('../../docs/verification/lod69/plan.json');
const url=new URL(process.argv[2]),out=process.argv[3],extra=process.argv[4]==='phones',ios=process.argv[4]==='iphone';
assert.equal(url.hostname,'127.0.0.1');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 const rows=[],errors=[];
 const all=ios?[[402,874,3],[440,956,3],[402,874,3],[440,956,3],[874,402,3],[956,440,3]]:extra?[[390,844,3],[844,390,2],[390,844,2]]:plan.scenes.viewports;
 try{
  for(const [i,[width,height,dpr]] of all.entries()){
   const mobile=width<1000,fullscreen=ios?i>=2:extra?i===2:plan.scenes.fullscreen[i];
   const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:dpr,hasTouch:mobile,isMobile:mobile,reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message.slice(0,160)));
   page.on('response',r=>{if(r.status()>=400)errors.push(new URL(r.url()).pathname);});
   await page.goto(url.href);
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.waitForFunction(()=>mapNavigation&&document.querySelector('#world-map[data-gis]'));
   if(fullscreen)await page.locator('#map-fullscreen').click();
   await page.evaluate(()=>document.fonts.ready.then(()=>true));
   for(const z of (ios?[1,4,8,12,16,20,24,28,32]:extra?[1,2,4,8,12,16,20,24,28,32]:plan.scenes.zoom)){
    await page.evaluate(([x,y,z])=>{
     window.oldLayer=document.querySelector('#world-map [data-gpu-layer=terrain] canvas');
     mapNavigation.focus(x,y,z);
    },[...plan.scenes.focus,z]);
    await page.waitForTimeout(500);
    await page.waitForFunction(z=>{
     const svg=document.querySelector('#world-map'),tiles=[...svg.querySelectorAll('#map-detail image')];
     return Number(svg.dataset.zoom)===z&&svg.dataset.gpu&&(!tiles.length||(tiles.every(t=>t.dataset.ready)&&
       svg.querySelector('#map-detail').hasAttribute('data-gpu-source')&&svg.querySelector('[data-gpu-layer=terrain] canvas')&&svg.querySelector('[data-gpu-layer=terrain] canvas')!==window.oldLayer));
    },z,{timeout:30000});
    const info=await page.evaluate(()=>{
     const svg=document.querySelector('#world-map'),ctm=svg.getScreenCTM(),box=svg.getBoundingClientRect();
     const tiles=[...svg.querySelectorAll('#map-detail image')],terrain=svg.querySelector('[data-gpu-layer=terrain] canvas');
     const src=node=>node.getAttribute('href').split('?')[0].split('/assets/map-426/').pop();
     return {camera:mapNavigation.snapshot(),view:svg.getAttribute('viewBox'),cities:svg.querySelectorAll('.city-hit').length,
      viewport:[box.width,box.height],display:+(ctm.a*devicePixelRatio).toFixed(4),
      drawn:tiles.length?+(terrain.width*ctm.a/terrain.getBoundingClientRect().width).toFixed(4):null,
      overview:src(svg.querySelector(':scope > image:first-of-type')),paths:tiles.map(src)};
    });
    const files=info.paths.length?info.paths:[info.overview];
    const mapFiles=files.map(f=>fs.readFileSync('game/assets/map-426/'+f));
    const sizes=mapFiles.map(a=>a.toString('ascii',12,16)==='VP8 '?[26,28].map(k=>a.readUInt16LE(k)&16383):[24,27].map(k=>a.readUIntLE(k,3)+1));
    const level=info.paths.length?(sizes[0][0]-2)/156:sizes[0][0]/(info.overview.endsWith('expanded.webp')?2184:1872);
    assert(sizes.every(d=>d[0]===sizes[0][0]&&d[1]===sizes[0][1]));
    const bytes=mapFiles.reduce((s,f)=>s+f.length,0),decoded=sizes.reduce((s,[w,h])=>s+w*h,0);
    rows.push({width,height,dpr,fullscreen,z,...info,level,bytes,decoded});
    console.log(width,height,dpr,+fullscreen,z,info.display,info.drawn,level,files.length,bytes);
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(out,JSON.stringify({browser:browser.version(),rows,errors},null,2)+'\n');
  await browser.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
