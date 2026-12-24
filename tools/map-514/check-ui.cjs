'use strict';
const {run,assert,fs}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:8977/map514/',folder='docs/verification/map-514/';
run(async browser=>{
 for(const mobile of [false,true]){
  const page=await browser.newPage({viewport: mobile?{width:390,height:844}:{width:1460,height:926},isMobile:mobile,hasTouch:mobile});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  await page.goto(url);
  await page.waitForSelector('#info img',{timeout:8000});
  const snap=async tag=>{
   await page.evaluate(()=>Promise.all([...document.querySelectorAll('img')].map(p=>p.decode())));
   await page.waitForTimeout(200);
   await page.screenshot({path:folder+(mobile?'phone':'large')+'-gis-'+tag+'.jpg',quality:89,fullPage:true});
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  };
  assert.equal(await page.locator('#scenario option').count(),30);
  await page.selectOption('#site','balkh');
  assert.match(await page.locator('#info').innerText(),/貴霜　城邑/);
  await page.selectOption('#scenario','mainland249-01');
  assert.match(await page.locator('#info').innerText(),/貴霜沙王國/);
  await snap('west');
  await page.click('#north');
  await page.selectOption('#scenario','mainland208-10');
  await page.locator('g[data-site=orkhon] circle').click();
  assert.equal(await page.inputValue('#site'),'orkhon');
  await snap('north');
  for(const id of ['north','west']){
   await page.click('#'+id);
   const options=await page.locator('#site option').evaluateAll(rows=>rows.map(r=>r.value));
   for(const key of options){
    await page.selectOption('#site',key);
    await page.evaluate(()=>Promise.all([...document.querySelectorAll('img')].map(p=>p.decode())));
   }
   assert.equal(options.length,id==='west'?8:6);
  }
  await page.click('#ways');await page.click('#colour');
  assert.deepEqual(errors,[]);
  console.log(mobile?'phone':'large','14 seats and all portraits, no overflow');
  await page.close();
 }
});
