'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const out='build/relief43/';
const address='http://127.0.0.1:18938/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try {
  for(const theme of ['court','oil'])for(const lang of ['ja','zh-Hant']){
   const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
   page.setDefaultTimeout(120000);
   await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),lang);
   await page.goto(address+'#'+theme);
   await page.locator('#game-loading-start:enabled').click();
   await page.locator('#difficulty').waitFor();
   await page.locator('#difficulty').selectOption('hard');
   await page.locator('#lifespan').selectOption('historical');
   await page.evaluate(()=>document.fonts.ready);
   for(const [width,height] of [[1440,900],[1920,1080],[1350,801],[1280,720],[1024,768],[390,844]]){
    await page.setViewportSize({width,height});
    await page.waitForTimeout(300);
    const fields=page.locator('#inspector>.setup-fields');
    await fields.scrollIntoViewIfNeeded();
    const row=await fields.evaluate(e=>{
     const all=[...e.querySelectorAll('select')];
     const measure=()=>all.map(x=>Math.round(x.getBoundingClientRect().width));
     const actual=measure();
     return {locale:document.documentElement.lang,actual,overflow:e.scrollWidth-e.clientWidth,labels:all.map(x=>x.parentNode.innerText.trim().split('\n')[0]),values:all.map(x=>x.value)};
    });
    console.log(JSON.stringify({theme,lang,width,height,...row}));
    if([1440,390].includes(width))await fields.screenshot({path:out+theme+'-'+lang+'-'+width+'.png'});
    assert.equal(row.overflow,0);
    assert.deepEqual(row.values,['hard','historical']);
    assert.equal(row.locale,lang);
    if(width>=1001)assert.deepEqual(row.actual,[1,2].map(()=>Math.round(Math.min(222,.119*width))));
   }
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
