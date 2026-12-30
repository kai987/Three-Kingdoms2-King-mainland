'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1800,height:1140},reducedMotion:'reduce'});
  const events=[],errors=[];
  let down=false;
  page.on('pageerror',e=>errors.push(e.message));
  await page.route('**/map-detail/eqc-*-1.webp*',route=>{
   const tileName=down?'eqc-2-1.webp':'eqc-3-1.webp';
   if(!route.request().url().includes(tileName))return route.continue();
   const retry=new URL(route.request().url()).searchParams.get('retry');
   const ok=!down&&retry==='1';
   events.push({down,retry,ok});
   return ok?route.continue():route.abort();
  });
  await page.goto('http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  await page.locator('input[name=faction][value=wei]').check();
  const zoom=z=>page.evaluate(([x,z])=>mapNavigation.focus(x,411,z),[down?798:1111,z]);
  const tile=page.locator('#map-detail [data-tile="eqc-3-1"]');
  const before=await page.evaluate(()=>JSON.stringify(view.game));
  await zoom(24);
  await page.waitForSelector('#map-detail [href*="retry=1"]',{state:'attached'});
  await page.waitForLoadState('networkidle');
  assert.equal(await tile.count(),1);
  assert.equal(events.length,2);
  assert(events[1].ok);
  const craft=await page.locator('#merchant-shipping').evaluate(async group=>{
   const rows=[];
   for(const type of ['river','sea']){
    const art=group.querySelector('#merchant-'+type+' image');
    const image=new Image();image.src=art.getAttribute('href');await image.decode();
    const url=new URL(image.src);
    const count=group.querySelectorAll('use[data-vessel="'+type+'"]').length;
    rows.push([type,count,image.naturalWidth,image.naturalHeight,url.pathname.split('/').pop(),url.searchParams.get('v')?.length]);
   }
   return rows;
  });
  for(const row of craft)assert(row[1]>0&&row[2]>400&&row[5]===64);
  assert.notEqual(craft[0][4],craft[1][4]);
  await zoom(1);
  down=true;
  await zoom(24);
  await page.waitForLoadState('networkidle');
  await page.waitForFunction(()=>!document.querySelector('#map-detail [data-tile="eqc-2-1"]'));
  assert.equal(events.length,4);
  const background=await page.locator('#world-map>image').first().evaluate(async el=>{
   const im=new Image();im.src=el.getAttribute('href');await im.decode();
   return [im.naturalWidth,im.naturalHeight,getComputedStyle(el).visibility];
  });
  assert.deepEqual(background,[5616,5400,'visible']);
  assert.equal(before,await page.evaluate(()=>JSON.stringify(view.game)));
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({events,craft,background},null,1));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
