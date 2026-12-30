'use strict';
const {chromium} = require('../browser-tests/node_modules/playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
(async()=>{
  const browser = await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', e=>errors.push(e.message));
    await page.goto(process.argv[2] || pathToFileURL('docs/verification/map-552/index.html').href);
    for(const width of [1160,390]) {
      await page.setViewportSize({width,height:850});
      await page.locator('summary').click();
      for (const b of await page.locator('button').all()) {
        await b.click();
        assert.equal(await page.locator('[aria-pressed=true]').count(),1);
        const dims = await page.locator('#map').evaluate(async img=>{
          await img.decode();
          return [img.naturalWidth,img.naturalHeight,img.src===img.parentElement.href];
        });
        assert.deepEqual(dims,[1350,880,true]);
      }
      await page.locator('#type').scrollIntoViewIfNeeded();
      await page.evaluate(async()=>{for(const i of document.images){i.loading='eager';await i.decode();}});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      console.log(width,'4 coastal views, cover comparison and type specimen OK');
    }
    assert.deepEqual(errors,[]);
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
