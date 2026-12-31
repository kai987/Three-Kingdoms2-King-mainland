'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  for(const locale of ['zh-Hant','ja']){
   const page=await browser.newPage({viewport:{width:1440,height:900}});
   await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto('http://127.0.0.1:18947/#court');
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.locator('[data-chapter="mainland200-01"]').click({timeout:60000});
   await page.locator('[data-chapter="mainland200-01"][aria-pressed=true]').waitFor();
   const values=await page.evaluate(async()=>{
    const c=setupPreview.city_history.hefei;
    await showCityInformation('hefei');
    return {initial:neutralCityLabel(c,setupPreview),march:neutralCityLabel(c,{year:200,month:3}),
            april:neutralCityLabel(c,{year:200,month:4})};
   });
   const caption=await page.locator('.city-information-owner').innerText();
   console.log(JSON.stringify({locale,...values,caption,errors}));
   assert.match(values.initial,/孫策.*推定/);
   assert.equal(values.initial,values.march);
   assert.match(values.april,/無主/);
   assert(caption.includes(values.initial));
   assert.deepEqual(errors,[]);
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
