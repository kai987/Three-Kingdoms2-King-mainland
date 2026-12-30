// Render the same strings at the same sizes with the original and calibrated outlines.
const {chromium} = require('../../../tools/browser-tests/node_modules/playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

async function render(browser) {
  const page = await browser.newPage({viewport: {width: 1160, height: 720}});
  let css = '', body = '';
  for (const [i, folder] of ['tools/court-seal/source', 'game/assets'].entries()) {
    for (const [j, suffix] of ['.woff', '-text.woff2'].entries()) {
      const data = fs.readFileSync(path.join(folder, 'court-inscription'+suffix)).toString('base64');
      css += `@font-face{font-family:F${i}${j};src:url(data:font/${j?'woff2':'woff'};base64,${data})}`;
    }
    body += `<section style="font-family:F${i}0,F${i}1">
      <header>${i ? '校準後' : '校準前'}</header>
      <div><strong>開始遊戲</strong>208年・赤壁，周瑜督戰</div>
      <div>曹操　劉備　孫權　　軍事　內政　下一旬</div>
      <aside>戰役紀錄　進階設定與劇本資料　漢中　荊州　洛陽　建安十三年</aside>
      <aside>一二三口日目　城池道路　人口錢糧　上中下旬　匈奴烏桓　祭祀</aside>
      <aside>208年10月1日　156,000　0123456789　DLC　鬱鑿權籌</aside>
    </section>`;
  }
  await page.setContent(`<meta charset="utf-8"><style>${css}
    body{margin:0;background:#092623;color:#fff0c8;font-synthesis:none}
    section{padding:22px 42px 26px;font-size:50px;line-height:1.46;white-space:nowrap}
    header{display:flex;align-items:center;gap:22px;font:600 20px system-ui;color:#d9b779;
           letter-spacing:4px;margin-bottom:14px}
    header::after{content:"";background:#906d3c;height:1px;flex:auto}
    strong{display:inline-block;color:#2c210f;background:#f5d48f;padding:0 28px;
           margin-right:36px;font-weight:400;border:3px double #745222}
    section:first-of-type strong{-webkit-text-stroke:.014em currentColor}
    aside{font-size:36px}
  </style>${body}`);
  await page.evaluate(() => document.fonts.ready);
  assert(await page.evaluate(() => Array.from(document.fonts).every(f=>f.status==='loaded')
    && [...document.querySelectorAll('div,aside')].every(n=>n.scrollWidth<=n.clientWidth)));
  await page.locator('body').screenshot({path:path.join(process.argv[2],'specimen.png')});
}
(async () => {
  const browser = await chromium.launch({channel:'chromium'});
  try { await render(browser); } finally { await browser.close(); }
})();
