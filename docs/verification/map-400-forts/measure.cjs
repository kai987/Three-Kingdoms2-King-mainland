'use strict';
const {chromium} = require('../../../tools/browser-tests/node_modules/playwright');
const {resolve} = require('node:path');
const assert = require('node:assert/strict');

// Keep the original relative names and ordering in the three frozen reports.
async function measure(title, folder, names, symmetric) {
  const browser = await chromium.launch({channel: 'chromium'});
  try {
    const page = await browser.newPage({viewport: {width: 1040, height: 760}});
    const root = resolve(__dirname, '../../../art/map-400-forts', folder);
    const origin = 'http://map.test/';
    const files = new Map(names.map((name, i) => [origin + i, resolve(root, name)]));
    await page.route('**/*', route => {
      const url = route.request().url();
      if (url === origin) return route.fulfill({contentType: 'text/html', body: '<!doctype html><body>'});
      const path = files.get(url);
      return path ? route.fulfill({path}) : route.abort();
    });
    await page.goto(origin);
    const rows = await page.evaluate(async ({title, names, origin, mirror}) => {
      const labels = ['普通城', '大城', '巨城'];
      const icons = [[29, 19], [36, 27], [42, 31]];
      document.body.style.cssText = 'text-align:center;background:#061c19;color:#faebc9';
      const table = document.createElement('table');
      table.style.cssText = 'width:100%;table-layout:fixed;color:inherit;text-align:center';
      table.createCaption().innerText = '三國城郭 · ' + title;
      table.caption.style.cssText = 'font-size:30px;padding:24px;color:#f3d292';
      document.body.append(table);
      const full = table.insertRow(), labelsRow = table.insertRow();
      const near = table.insertRow(), small = table.insertRow();
      const rows = [];
      for (const [i, name] of names.entries()) {
        const img = new Image();
        img.src = origin + i;
        img.alt = labels[i];
        await img.decode();
        const w = img.naturalWidth, h = img.naturalHeight;
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const c = canvas.getContext('2d');
        c.drawImage(img, 0, 0);
        const data = c.getImageData(0, 0, w, h).data;
        let clear = 0, solid = 0, edge = 0, common = 0;
        for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
          const alpha = data[4 * (y * w + x) + 3];
          if (alpha === 0) clear++;
          if (alpha <= 127) continue;
          solid++;
          if (mirror && data[4 * (y * w + w - 1 - x) + 3] > 127) common++;
          if (x === 0 || x === w - 1 || y === 0 || y === h - 1) edge++;
        }
        const row = {name, w, h, clear, solid, edge};
        if (mirror) row.mirrorIoU = common / (solid * 2 - common);
        rows.push(row);
        labelsRow.insertCell().innerText = labels[i];
        const [width, height] = icons[i];
        for (const [line, size] of [[full, [306, 236]], [near, [width*5, height*5]], [small, [width, height]]]) {
          const copy = img.cloneNode();
          [copy.width, copy.height] = size;
          copy.style.cssText = 'object-fit:contain;object-position:center bottom';
          const cell = line.insertCell();
          cell.style.cssText = 'vertical-align:bottom;padding:12px 0';
          cell.append(copy);
        }
      }
      await Promise.all([...document.images].map(img => img.decode()));
      return rows;
    }, {title, names, origin, mirror: symmetric.length > 0});
    assert.equal(rows.length, 3);
    for (const row of rows) assert(row.clear > 0 && row.solid > 0 && row.edge === 0, row.name);
    for (const i of symmetric) assert(rows[i].mirrorIoU >= .94, rows[i].name);
    console.log(JSON.stringify(rows, null, 2));
    if (process.argv[2]) await page.screenshot({path: process.argv[2], fullPage: true});
  } finally {
    await browser.close();
  }
}

module.exports = (...args) => measure(...args).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
