'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const {resolve}=require('node:path');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 try{
  const page=await browser.newPage({viewport:{width:1260,height:930}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(process.argv[2] || pathToFileURL(resolve('build/m553/preview/index.html')).href);
  const count=await page.locator('select option').count();
  assert.equal(count,9);
  for(let i=0;i<count;i++){
   if(i===7)await page.setViewportSize({width:390,height:844});
   await page.selectOption('select',String(i));
   await page.waitForFunction(i=>document.querySelector('main img')?.src.endsWith('/'+i+'-spring.webp'),i);
   const images=await page.evaluate(async()=>{
    const all=Array.from(document.images);
    for(const img of all)await img.decode();
    return [all.length,all.every(img=>img.naturalWidth===1280&&img.naturalHeight===768),
            document.documentElement.scrollWidth<=innerWidth];
   });
   assert.deepEqual(images,[4,true,true]);
  }
  assert.deepEqual(errors,[]);
  console.log('9 locations, 36 full-scale samples decoded, desktop and narrow layouts passed');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
