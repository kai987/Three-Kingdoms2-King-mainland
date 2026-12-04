// Whole observer-command latency. Restore the same input before every sample.
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {chromium} from 'playwright';

const [url, path, repetitions = '6'] = process.argv.slice(2);
const count = Number(repetitions);
if (!url || !path || !['localhost', '127.0.0.1'].includes(new URL(url).hostname) ||
    !Number.isSafeInteger(count) || count < 1) {
  throw Error('Usage: node measure-saved-turn.mjs LOCAL_GAME_URL SAVE_JSON [REPETITIONS]');
}
const save = await readFile(path, 'utf8');
const browser = await chromium.launch({channel: 'chromium'});
try {
  const page = await browser.newPage();
  await page.goto(url);
  await page.locator('#game-loading-start').click({timeout: 180000});
  await page.waitForFunction(() => typeof view !== 'undefined' && view && !busy);
  const samples = [];
  for (let i = 0; i < count; i++) {
    if (!await page.evaluate(data => loadSave(data), save)) throw Error('Save rejected');
    await page.locator('#observer-speed').selectOption('instant');
    const row = await page.evaluate(async () => {
      const turn = view.game.turn;
      const start = performance.now();
      const ok = await command('observe_turn');
      const ms = performance.now() - start;
      if (!ok || view.game.turn !== turn + 1) throw Error('Observer turn did not advance once');
      return {turn, ms, checksum: (await request('/api/save')).checksum};
    });
    if (!row.checksum || (i && samples[0].checksum !== row.checksum)) throw Error('Replay diverged');
    samples.push(row);
  }
  console.log(JSON.stringify({browser: browser.version(), input: createHash('sha256').update(save).digest('hex'), samples}));
} finally {
  await browser.close();
}
