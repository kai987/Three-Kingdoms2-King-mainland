'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const d='docs/verification/map-523/',base='http://127.0.0.1:9000/';
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const p=await browser.newPage({viewport:{width:1280,height:850}});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  const ready=async()=>p.evaluate(async()=>{
   await Promise.all(Array.from(document.images,img=>img.decode()));
   return document.documentElement.scrollWidth<=innerWidth;
  });
  await p.goto(base);
  await p.waitForSelector('article');
  const tests={};
  for(const [k,total] of Object.entries({restore:8,redraw:5,late:27,keep:23,crown:11,focus:352,all:1220})){
   await p.locator('nav a[href="#'+k+'"]').click();
   await p.waitForSelector('nav a.active[href="#'+k+'"]');
   assert.ok(await ready());
   const length=await p.locator('article').count();
   assert.equal(length,Math.min(total,12));
   assert.ok((await p.locator('nav a.active').innerText()).endsWith(' '+total));
   if(k==='restore'||k==='crown')await p.screenshot({path:d+k+'.jpg',quality:89});
   if(k==='restore'){
    assert.equal(await p.locator('h2').first().innerText(),'王濬');
    assert.equal(await p.locator('article a[href*="晉書/卷042"]').count(),1);
    for(const v of ['5.16','5.17','5.18','5.19','5.20']){
     await p.selectOption('select',{label:v});
     assert.ok(await ready());
     assert.equal(await p.locator('img').first().getAttribute('src'),'/'+v.replace('.','')+'/681.webp');
    }
   }
   if(k==='crown')assert.equal(await p.locator('img').count(),11);
   if(total>12){
    await p.click('#next');assert.ok(await ready());
    assert.ok((await p.innerText('#page')).startsWith('2 /'));
    await p.click('#back');assert.ok(await ready());
   }
   tests[k]=total;
  }
  await p.setViewportSize({width:390,height:844});
  await p.fill('#search','王濬');assert.ok(await ready());
  assert.equal(await p.locator('article').count(),1);
  await p.click('summary');
  assert.ok((await p.innerText('details')).includes('279 年仕官 73 岁'));
  await p.screenshot({path:d+'mobile.jpg',quality:89});
  await p.goto(base+'#crown');await p.waitForSelector('#grid.crown');assert.ok(await ready());
  assert.deepEqual(errors,[]);
  fs.writeFileSync(d+'checks.json',JSON.stringify({tabs:tests,viewports:[[1280,850],[390,844]],versions:[516,517,518,519,520,522],errors},null,2)+'\n');
  console.log('OK',tests);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
