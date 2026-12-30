'use strict';
const {run,assert}=require('../../docs/verification/map-400/browser.cjs');
run(async b=>{
 for(const [width,height] of [[1440,900],[390,844]]){
  const page=await b.newPage({viewport:{width,height},isMobile:width<400,hasTouch:width<400});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  await page.goto('http://127.0.0.1:8977/map508/');
  assert.equal(await page.locator('figure').count(),90);
  assert.equal(await page.locator('section').count(),24);
  const images=await page.locator('figure img').evaluateAll(imgs=>Promise.all(imgs.map(async i=>{
   i.loading='eager';await i.decode();return i.src;
  })));
  assert.equal(new Set(images).size,90);
  await page.click('nav button');assert.equal(await page.locator('figure').count(),62);
  await page.click('nav button');
  await page.locator('select').selectOption('mainland208-10');
  assert.equal(await page.locator('figure').count(),11);
  await page.locator('select').evaluate(e=>e.blur());
  await page.evaluate(()=>window.scrollTo(0,0));
  await page.waitForTimeout(240);
  await page.screenshot({path:'build/m508/report-'+width+'.jpg',quality:92});
  assert(await page.evaluate(()=>innerWidth>=document.documentElement.scrollWidth));
  assert.deepEqual(errors,[]);
  console.log(width,'24 chapters, 90 paintings decoded, 62 new, 11 Chibi, no overflow');
  await page.close();
 }
}).catch(e=>{console.error(e);process.exitCode=1});
