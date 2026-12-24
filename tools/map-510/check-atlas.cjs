'use strict';
const {run,assert}=require('../../docs/verification/map-400/browser.cjs');
run(async b=>{
 for(const touch of [false,true]){
  const page=await b.newPage({viewport:touch?{width:402,height:832}:{width:1420,height:860},hasTouch:touch,isMobile:touch});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  const shot=key=>page.screenshot({path:'build/m510/'+(touch?'touch-':'')+key+'.jpg',quality:92});
  await page.goto('http://127.0.0.1:8977/map510/');
  await page.waitForSelector('#info h2');
  for(const [key,n] of [['north',14],['west',24],['all',38]]){
   await page.click('[data-map="'+key+'"]');
   await page.waitForTimeout(200);
   await shot(key);
   assert.equal(await page.locator('#place option').count(),n);
   await page.click('#plus');await page.click('#fit');
  }
  await page.selectOption('#place','961886');assert.match(await page.locator('h2').innerText(),/巴爾赫/);
  await page.selectOption('#era','260');assert.match(await page.locator('#chron').innerText(),/薩珊/);
  await page.click('#chapters');assert.equal(await page.locator('#list tbody tr').count(),30);
  assert(await page.evaluate(()=>innerWidth>=document.documentElement.scrollWidth));
  await page.locator('#list button').click();
  await page.locator('[href="sources.html"]').click();
  await page.waitForSelector('h1');
  assert(await page.evaluate(()=>innerWidth>=document.documentElement.scrollWidth));
  await page.locator('nav:first-of-type [href="./#west"]').click();
  await page.waitForSelector('#info h2');
  assert.match(await page.locator('h2').innerText(),/白沙瓦/);
  await page.goto('http://127.0.0.1:8977/map510/#check');
  await page.waitForSelector('#list[open]');
  assert.deepEqual(errors,[]);
  console.log(touch?'touch':'desktop','38 entries, 30 scenarios. Regional switching, focus, date and zoom passed.');
  await page.close();
 }
}).catch(e=>{console.error(e);process.exitCode=1});
