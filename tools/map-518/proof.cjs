'use strict';
// Check all pages of the comparison site and collect the live roster thumbnails.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {chromium} = require('../browser-tests/node_modules/playwright');
const revision = ['519','520'].includes(process.env.TK2_PORTRAITS) ? Number(process.env.TK2_PORTRAITS) : 518;
const d = 'docs/verification/map-' + revision + '/';
const records = name => fs.readFileSync(d + name + '.jsonl','utf8').trim().split('\n').map(JSON.parse);
const base = records('baseline');
const changed = records('selection').filter(r => r.key !== 'old');
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({viewport:{width:1200,height:860}});
    await page.goto('http://127.0.0.1:' + (8990 + 2*(revision - 518)) + '/');
    await page.waitForSelector('#grid article');
    const shots = [], urls = [];
    const pages = Math.ceil(changed.length/20);
    for (let n=0; n<pages; n++) {
      const batch = await page.locator('#grid article').evaluateAll(async cards =>
        Promise.all(cards.map(async card => {
          const [old,art,face] = card.querySelectorAll('img');
          await Promise.all([old,art,face].map(i=>i.decode()));
          if (face.src !== art.src || '/old' + new URL(art.src).pathname !== new URL(old.src).pathname ||
              getComputedStyle(face).objectFit !== 'cover') throw Error('Mismatched source');
          return {src:new URL(art.src).pathname, html:card.querySelector('.portrait-frame').outerHTML};
        })));
      for (const row of batch) {
        shots.push(row.html);
        urls.push(row.src);
      }
      if (n+1<pages) await page.locator('#next').click();
    }
    assert.deepEqual(urls.sort(), changed.map(r=>base[r.num].path).sort());
    await page.evaluate(async shots=>{
      const panel = document.createElement('article');
      panel.style.cssText='display:grid;grid-template-columns:repeat(13,76px);gap:5px;width:max-content;cursor:auto';
      panel.innerHTML=shots.join('');
      document.body.replaceChildren(panel);
      await Promise.all([...document.images].map(i=>i.decode()));
    }, shots);
    await page.locator('article').screenshot({path:d+'roster.jpg',quality:93});
    console.log(shots.length+' changed portraits on '+pages+' pages match roster crops and before/after paths.');
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
