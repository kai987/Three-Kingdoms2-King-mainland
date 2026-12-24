'use strict';
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const fs = require('node:fs'), path = require('node:path');
const root = path.resolve(__dirname, '../../..');
const {chromium} = require(path.join(root, 'tools/browser-tests/node_modules/playwright'));
const base = 'd9c87dcd160e17fa2a1a4258cf5c40ec0118d734';

async function run(browser, source) {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== 'https://local.test') return route.abort();
      if (url.pathname === '/') return route.fulfill({contentType: 'text/html',
        body: '<!doctype html><meta charset="utf-8"><main></main><aside data-l10n-original></aside>'});
      if (!/^\/locales\/[a-z-]+\.json$/.test(url.pathname)) return route.abort();
      return route.fulfill({path: path.join(root, 'game', url.pathname)});
    });
    await page.goto('https://local.test/');
    await page.addScriptTag({content: source});
    const results = await page.evaluate(async () => {
      const api = window.GameI18n;
      await api.ready;
      let walks = 0;
      const walk = document.createTreeWalker.bind(document);
      document.createTreeWalker = (...args) => { walks++; return walk(...args); };
      const main = document.querySelector('main'), aside = document.querySelector('aside');
      const result = {};
      for (const lang of ['zh-Hant', 'ja']) {
        api.setLocale(lang);
        walks = 0;
        const list = main.appendChild(document.createElement('section'));
        const buttons = Array.from({length: 128}, () => {
          const row = list.appendChild(document.createElement('button'));
          row.title = '存';
          row.title = '保存进度';
          const label = row.appendChild(document.createTextNode('关'));
          label.data = '关羽';
          return row;
        });
        const snapshot = () => buttons.filter(row => row.isConnected).map(row => [row.textContent, row.title]);
        aside.append(buttons[0]);
        buttons[1].remove();
        await Promise.resolve();
        const first = snapshot(), initialWalks = walks;
        walks = 0;
        list.append(buttons[1]);
        await Promise.resolve();
        const second = snapshot(), reinsertWalks = walks;
        api.setLocale(lang === 'ja' ? 'zh-Hant' : 'ja');
        result[lang] = {first, second, switched: snapshot(), initialWalks, reinsertWalks};
        main.replaceChildren();
        aside.replaceChildren();
        await Promise.resolve();
      }
      return result;
    });
    const hash = createHash('sha256'), counts = {};
    for (const [lang, result] of Object.entries(results)) {
      for (const key of ['first', 'second', 'switched']) {
        const japanese = (lang === 'ja') !== (key === 'switched');
        const values = result[key];
        assert.equal(values.length, key === 'first' ? 127 : 128);
        values.forEach((row, i) => assert.deepEqual(row, japanese && i ? ['関羽', 'セーブ'] : ['關羽', '保存進度']));
        hash.update(JSON.stringify(values));
      }
      counts[lang] = {initialWalks: result.initialWalks, reinsertWalks: result.reinsertWalks};
    }
    assert.deepEqual(errors, []);
    return {counts, outputSha256: hash.digest('hex')};
  } finally { await page.close(); }
}

(async () => {
  const browser = await chromium.launch({channel: 'chromium', headless: true});
  try {
    const control = await run(browser, execFileSync('git', ['show', base + ':game/i18n.js'], {cwd: root, encoding: 'utf8'}));
    const candidate = await run(browser, fs.readFileSync(path.join(root, 'game/i18n.js'), 'utf8'));
    assert.equal(control.outputSha256, candidate.outputSha256);
    for (const row of Object.values(candidate.counts)) assert.deepEqual(row, {initialWalks: 2, reinsertWalks: 1});
    console.log(JSON.stringify({chromium: browser.version(), base, control, candidate}, null, 2));
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
