'use strict';
const assert=require('node:assert/strict'),{chromium}=require('../browser-tests/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1240,height:860},locale:'zh-CN'});
 const errors=[];
 page.on('pageerror',err=>{console.error(err.message);errors.push(err.message);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 try{
  const address=process.argv[2]||'http://127.0.0.1:8604/map556/';
  await page.goto(address+'#luoyang');
  await page.waitForFunction(()=>document.querySelector('#readout').textContent.includes('°E'),null,{timeout:9000});
  await page.waitForFunction(()=>images.expanded?.naturalWidth);
  assert.equal(await page.locator('#epoch option').count(),30);
  for(const [area,date,expected] of [['luoyang',18402,198],['liaokou',20810,210],['peninsula',27911,227],['pearl',18402,198]]){
   await page.locator('#epoch').selectOption(String(date));
   await page.goto(address+'#'+area);
   if(area==='luoyang')await page.locator('#old').check();
   else await page.locator('#old').uncheck();
   if(area==='pearl')await page.setViewportSize({width:390,height:880});
   await page.waitForTimeout(450);
   const counts=await page.evaluate(()=>[snapshot.fills.length,snapshot.waters.length,document.querySelector('#place').value]);
   console.log(date,counts);
   assert.equal(counts[0],expected);
   await page.screenshot({path:'build/m556/gis-'+area+'.jpg',quality:90});
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
