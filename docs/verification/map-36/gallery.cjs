const {chromium} = require('../../../tools/browser-tests/node_modules/playwright');
const assert = require('node:assert/strict');

(async () => {
  const browser = await chromium.launch();
  try {
    for (const width of [1440, 390]) {
      const page = await browser.newPage({viewport: {width, height: 880}});
      await page.goto('http://127.0.0.1:8949/map36/#ye');
      const views = await page.locator('option').evaluateAll(list => list.map(item => item.value));
      assert.equal(views.length, 21);
      for (const key of views) {
        await page.selectOption('select', key);
        await page.waitForFunction(k => document.getElementById('latest').src.endsWith(k + '-map.png'), key);
        await page.evaluate(() => Promise.all([...document.images].map(img => img.decode())));
        const [old, now, fits] = await page.evaluate(() => {
          const size = img => [img.naturalWidth, img.naturalHeight, img.offsetWidth, img.offsetHeight];
          return [size(document.getElementById('prior')), size(document.getElementById('latest')),
            document.documentElement.scrollWidth <= innerWidth];
        });
        assert.deepEqual(now, old, key);
        assert.ok(fits && Math.min(...now) > 0, key);
      }
      await page.locator('[data-pos="0"]').click();
      assert.equal(await page.locator('input').inputValue(), '0');
      await page.locator('[data-view="same"]').first().click();
      await page.locator('[data-pos="0"]').filter({hasText:'近景圖塊'}).waitFor();
      await page.locator('[data-pos="0"]').click();
      await page.locator('input').focus();
      await page.keyboard.press('ArrowRight');
      assert.equal(await page.locator('input').inputValue(), '1');
      console.log(width, 'px', views.length, 'decoded pairs matched. Layout, toggle and slider passed.');
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
