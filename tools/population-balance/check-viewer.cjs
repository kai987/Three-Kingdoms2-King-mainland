'use strict';
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {chromium} = require('../browser-tests/node_modules/playwright');

(async () => {
 const browser = await chromium.launch({channel:'chromium',headless:true});
 try {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(pathToFileURL(process.argv[2]).href);
  const cases = await page.locator('#scenario option').count();
  assert.equal(cases, Number(process.argv[3] || 30));
  for (const width of [1280,390]) {
   await page.setViewportSize({width,height:900});
   await page.waitForFunction(() => Math.abs(document.querySelector('svg').viewBox.baseVal.width -
                                     document.querySelector('svg').getBoundingClientRect().width)<1);
   const count = await page.evaluate(() => {
    const get = id => document.getElementById(id);
    const choose=(id,i)=>{ get(id).selectedIndex=i; get(id).onchange(); };
    let n=0;
    for(let s=0;s<get('scenario').length;++s) {
     choose('scenario',s);
     for(let j=0;j<get('seed').length;++j) {
      choose('seed',j);
      for(let mode=0;mode<3;++mode){
       choose('mode',mode);
       for(let k=0;k<get('metric').length;++k){
        choose('metric',k);
        if(document.querySelectorAll('tbody tr').length!==(mode===2?4:2) ||
          /undefined|NaN/.test(document.querySelector('main').innerHTML) ||
          document.documentElement.scrollWidth>window.innerWidth)throw Error('Invalid chart');
        n++;
       }
      }
     }
    }
    return n;
   });
   console.log(width,count);
   assert.equal(count,cases*2*24);
  }
  assert.deepEqual(errors,[]);
 } finally { await browser.close(); }
})().catch(e=>{ console.error(e);process.exitCode=1; });
