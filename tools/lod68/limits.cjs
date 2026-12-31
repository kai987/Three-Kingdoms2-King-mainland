'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const url=new URL(process.argv[2]);
assert.equal(url.hostname,'127.0.0.1');
(async()=>{
 const rows=[],errors=[],browser=await chromium.launch({channel:'chromium'});
 try{
  for(const [width,height,dpr] of [[1440,920,1],[390,844,2],[2560,1440,1.5]]){
   const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:dpr,hasTouch:width===390,isMobile:width===390,reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.url().includes('/map-426/')&&r.status()>=400)errors.push(r.url());});
   await page.goto(url.href);
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.waitForFunction(()=>mapNavigation&&document.querySelector('#world-map[data-gis]'));
   if(width===2560)await page.locator('#map-fullscreen').click();
   await page.evaluate(()=>document.fonts.ready.then(()=>true));
   for(const [x,y,z] of [[1051,470,1],[1051,470,12],[1051,470,20],[1051,470,24],[1051,470,80],[-5000,-5000,32],[5000,5000,32],[1051,470,12],[1051,470,1]]){
    await page.evaluate(([x,y,z])=>mapNavigation.focus(x,y,z),[x,y,z]);
    await page.waitForTimeout(280);
    await page.waitForFunction(z=>{
     const svg=document.querySelector('#world-map'),tiles=[...svg.querySelectorAll('#map-detail image')];
     if(z===1)return !tiles.length;
     return tiles.length&&tiles.every(t=>t.dataset.ready)&&svg.querySelector('[data-gpu-layer="terrain"] canvas');
    },z,{timeout:30000});
    const data=await page.evaluate(()=>{
     const svg=document.querySelector('#world-map'),tiles=[...svg.querySelectorAll('#map-detail image')];
     const t=svg.querySelector('[data-gpu-layer="terrain"] canvas'),ctm=svg.getScreenCTM();
     return {camera:mapNavigation.snapshot(),label:document.querySelector('#map-zoom').textContent,
      limited:document.querySelector('#map-zoom-in').disabled,view:svg.getAttribute('viewBox'),
      pixels:t?+(t.width*ctm.a/t.getBoundingClientRect().width).toFixed(3):null,
      paths:tiles.map(n=>n.getAttribute('href').split('?')[0])};
    });
    const zoom=Math.min(z,32);
    assert.equal(data.camera.zoom,zoom);assert.equal(data.label,zoom*100+'%');assert.equal(data.limited,zoom===32);
    assert.equal(new Set(data.paths).size,data.paths.length);
    const medium=zoom===12||((zoom===20||zoom===24)&&width!==2560);
    assert(data.paths.every(path=>path.includes('/mid/')===medium));
    rows.push({width,height,dpr,x,y,z,...data});
    if(z===80)console.log(width,data.label,data.pixels,data.paths.length);
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(process.argv[3],JSON.stringify({rows,errors},null,2)+'\n');await browser.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1});
