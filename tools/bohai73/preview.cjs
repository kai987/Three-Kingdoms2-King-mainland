'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
const out='build/bohai73';
(async()=>{
 const browser=await chromium.launch();
 try{
  fs.mkdirSync(out,{recursive:true});
  const errors=[];
  for(const size of [{width:1190,height:808},{width:390,height:844}]){
   const page=await browser.newPage({viewport:size});
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto(pathToFileURL('docs/verification/bohai73/index.html').href);
   const buttons=page.locator('nav button');
   assert.equal(await buttons.count(),9);
   for(let i=0;i<9;i++){
    await buttons.nth(i).click();
    assert.equal(await page.locator('h2').innerText(),await buttons.nth(i).innerText());
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    assert(await page.evaluate(()=>document.getElementById('river').getTotalLength()>0));
    const check=page.locator('input');
    if(await check.isVisible()){
     await check.uncheck();
     assert(!await page.locator('#compare').isVisible());
     await check.check();
     assert(await page.locator('#compare').isVisible());
    }
    if(i===0)await page.screenshot({path:out+'/report-'+size.width+'.png',fullPage:true});
   }
   await page.close();
   console.log('Comparison checks',size.width,size.height,9);
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
