'use strict';
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  for(const hash of ['', '#battle=536']){
   const page=await browser.newPage({locale:'zh-TW',viewport:{width:1420,height:920}});
   const url=(process.argv[2]||'http://127.0.0.1:8599/')+hash;
   const response=await page.goto(url);
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.locator('#scenario').selectOption('mainland208-10');
   const check=page.locator('#survey-battles');
   assert.equal(await check.isChecked(),Boolean(hash));
   assert.equal(response.status(),200);
   console.log(url,response.status(),'survey',await check.isChecked());
   await check.setChecked(!hash);
   assert.equal(await check.isChecked(),!hash);
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
