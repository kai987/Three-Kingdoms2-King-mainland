const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const width of [1440,390]){
   const page=await browser.newPage({viewport:{width,height:820}});
   await page.goto('http://127.0.0.1:8949/map361/');
   for(const key of ['xin','west']){
    await page.locator('[data-view="'+key+'"]').click();
    await page.waitForFunction(k=>document.querySelector('#current').src.endsWith(k+'-new.png'),key);
    const sizes=await page.evaluate(async()=>{
     await Promise.all([...document.images].map(i=>i.decode()));
     return [...document.images].map(i=>[i.naturalWidth,i.naturalHeight,i.width]);
    });
    assert.deepEqual(sizes[0],sizes[1]);
    assert.deepEqual(sizes[0].slice(0,2),[1376,532]);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    for(const n of [100,50,0]){
     await page.locator('[data-split="'+n+'"]').click();
     assert.equal(await page.locator('input').inputValue(),String(n));
    }
    console.log(key,width,sizes[0],'OK');
   }
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
