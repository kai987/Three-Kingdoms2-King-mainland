'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const folder=path.resolve(process.argv[2]);
const report=JSON.parse(fs.readFileSync(path.join(folder,'report','14-17.json'),'utf8'));
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(path.join(folder,'index.html')).href);
  for(const width of [1250,390]){
   await page.setViewportSize({width,height:880});
   assert.equal(await page.locator('#scenario option').count(),report.length);
   assert.equal(await page.locator('tbody tr').count(),report.length);
   assert.equal(await page.evaluate(()=>document.body.scrollWidth<=innerWidth),true);
   for(let i=0;i<report.length;i++){
    await page.locator('#scenario').selectOption(String(i));
    for(const [pos,key] of ['gold','grain','population'].entries()){
     await page.locator('#buttons button').nth(pos).click();
     const value=await page.locator('#stats b').nth(2).textContent();
     assert.equal(Number(value.replaceAll(',','')),report[i].end.trial[pos+1]);
    }
   }
   await page.locator('#list button').first().click();
   await page.locator('#tick').fill('0');
   assert.equal(await page.locator('#stats b').last().textContent(),'0.00%');
   await page.locator('#tick').fill('180');
   await page.locator('#buttons button').first().click();
   await page.evaluate(()=>window.scrollTo(0,0));
   await page.screenshot({path:'build/tax-long/chart-'+width+'.png'});
   console.log(width,report.length*3,'closing balances verified, opening reset, no page overflow');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
