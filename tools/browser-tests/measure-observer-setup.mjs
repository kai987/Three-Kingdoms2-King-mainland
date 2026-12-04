// Separate cold-start and restore measurements, outside full-turn acceptance.
import {readFile} from 'node:fs/promises';
import {chromium} from 'playwright';

const [url, path] = process.argv.slice(2);
if (!path || !['localhost', '127.0.0.1'].includes(new URL(url).hostname)) {
  throw Error('Expected local game URL and save');
}
const save = await readFile(path, 'utf8');
const browser = await chromium.launch({channel:'chromium'});
try {
  const page = await browser.newPage();
  const start = performance.now();
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout:180000});
  await page.waitForFunction(() => typeof view !== 'undefined' && view && !busy);
  const startup = performance.now() - start;
  const restores = await page.evaluate(async raw => {
    const times = [];
    for (let i = 0; i < 2; i++) {
      const t = performance.now();
      if (!await loadSave(raw)) throw Error('Restore failed');
      times.push(performance.now()-t);
    }
    return times;
  }, save);
  console.log(JSON.stringify({browser:browser.version(), startup_ms:startup, restores_ms:restores,
    checksum: await page.evaluate(async () => (await request('/api/save')).checksum)}));
} finally {
  await browser.close();
}
