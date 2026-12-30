'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch();
 try{
  for(const width of [390,1440]){
   const page=await browser.newPage({viewport:{width,height:920}});
   const errors=[];
   page.on('pageerror',err=>errors.push(err.message));
   await page.goto(pathToFileURL('docs/verification/estuary/index.html').href);
   for(const button of await page.locator('nav button').all()){
    await button.click();
    await page.evaluate(()=>Promise.all(Array.from(document.images,img=>img.decode())));
    const old=await page.locator('#old').boundingBox(),fresh=await page.locator('#new').boundingBox();
    assert.deepEqual(old,fresh);
    await page.locator('input').press('Home');
    assert.match(await page.locator('#old').getAttribute('style'),/100%/);
    await page.locator('input').press('End');
    assert.equal(await page.locator('input').inputValue(),'100');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
   }
   assert.deepEqual(errors,[]);
   await page.close();
   console.log(width,'four matched frames, slider, image decoding OK');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1;});
