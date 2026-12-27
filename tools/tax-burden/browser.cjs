'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const root='docs/production-trade/tax-burden/';
const source=pathToFileURL(root+'index.html').href;
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  for(const [width,height] of [[1340,960],[393,852]]){
   const page=await browser.newPage({viewport:{width,height}});
   const errors=[];
   page.on('pageerror',err=>errors.push(err.message));
   await page.goto(source);
   assert.deepEqual(errors,[]);
   const $=k=>page.locator('#'+k);
   const stat=()=>page.evaluate(()=>['gold','grain','days'].map(k=>Number(document.getElementById(k).textContent.replaceAll(',',''))));
   const fit=()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
     [...document.querySelectorAll('aside,article,.stat,.row,select')].every(x=>x.scrollWidth<=x.clientWidth+2));
   await page.screenshot({path:'build/tax-burden/ledger-'+width+'.png',fullPage:true});
   assert(await fit());
   assert.deepEqual(await stat(),[128,11619,18000]);
   await page.locator('[data-mode="0"]').click();
   assert.deepEqual(await stat(),[96,11069,0]);
   await page.locator('[data-mode="2"]').click();
   assert.deepEqual(await stat(),[160,11619,18000]);
   await page.locator('#more summary').click();
   await $('history').selectOption('1');
   await $('cloth').selectOption('1');
   assert.deepEqual(await stat(),[130,11894,18000]);
   assert(await fit());
   await $('town').selectOption('danhan');
   assert.deepEqual(await stat(),[20,0,12960]);
   await $('request').selectOption('0');
   assert.deepEqual(await stat(),[20,0,0]);
   await $('hidden').selectOption('20');
   assert.deepEqual(await stat(),[16,0,0]);
   const counts=[];
   for(const date of ['184-02','208-10','234-02','235-01','263-05']){
     await $('date').selectOption(date);
     counts.push(await page.locator('#town option').count());
     assert(await fit());
   }
   assert.deepEqual(counts,[115,205,219,222,224]);
   assert.deepEqual(errors,[]);
   console.log(width,height,'OK',counts,'7 fiscal checks, all date switches');
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
