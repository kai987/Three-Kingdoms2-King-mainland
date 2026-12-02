// Time the published observer and file controls without replacing any game function.
import {chromium} from 'playwright';
import {createHash} from 'node:crypto';
import {appendFile, readFile, writeFile} from 'node:fs/promises';
import {basename} from 'node:path';
import {gunzipSync, gzipSync} from 'node:zlib';
import os from 'node:os';

const [url, manifestFile, output, publicCommit] = process.argv.slice(2);
const releaseSmoke = url==='https://kai987.github.io/Three-Kingdoms2-King-mainland/' && /^[0-9a-f]{40}$/.test(publicCommit??'');
if (!output || !(releaseSmoke || ['127.0.0.1', 'localhost'].includes(new URL(url).hostname)))
  throw Error('Usage: node long-campaign.mjs LOCAL_URL sample-manifest.json NEW.jsonl');
const samples = JSON.parse(await readFile(manifestFile, 'utf8'));
if (releaseSmoke && (samples.length!==1 || samples[0].repeats!==1 || !samples[0].expectedChecksum))
  throw Error('A public smoke needs one previously verified checkpoint and outcome');
await writeFile(output, '', {flag:'wx'});
const browser = await chromium.launch({channel:'chromium'});
try {
  const histories = new Map();
  for (const sample of samples) {
    const input = gunzipSync(await readFile(sample.file));
    const header = JSON.parse(input).state;
    const annual = header.month === 12 && header.day === 21;
    const prior = sample.priorFile ? gunzipSync(await readFile(sample.priorFile)).toString('utf8') : histories.get(sample.case);
    const context = await browser.newContext({locale:'ja-JP',viewport:{width:1440, height:900}});
    try {
      const page = await context.newPage();
      const events=page.locator('#event-dialog');
      await page.addLocatorHandler(events, async ()=>{
        const skip=events.locator('[data-event-skip]');
        await (await skip.count() ? skip : events.locator('[data-event-next]')).click();
      });
      await page.goto(url);
      if (releaseSmoke) {
        const manifest=await page.request.get(new URL('runtime/build.json?verify='+publicCommit,url).href);
        if ((await manifest.json()).commit!==publicCommit) throw Error('Public build is not the requested commit');
      }
      await page.locator('#game-loading-start').click({timeout:180000});
      await page.waitForFunction(() => typeof view !== 'undefined' && view && !busy);
      async function load(bytes, turn) {
        await page.locator('#load').click();
        const before = await page.evaluate(() => view.revision);
        const start = performance.now();
        await page.locator('#save-file').setInputFiles({name:'campaign.tk2.json',mimeType:'application/json',buffer:bytes});
        await page.waitForFunction(([rev, target]) => !busy && !dialog.open && view.revision > rev
            && view.game.turn === target, [before, turn], {timeout:90000});
        return performance.now() - start;
      }
      let expected;
      for (let repeat=0; repeat<sample.repeats; repeat++) {
        // Each annual measurement includes a fresh persisted annual recovery point.
        await page.evaluate(raw => {
          if (raw) localStorage.setItem(GameAutosave.STORAGE_KEY, raw);
          else localStorage.removeItem(GameAutosave.STORAGE_KEY);
        }, prior ?? null);
        const importMs = await load(input, header.turn);
        await page.locator('#observer-speed').selectOption('instant');
        const measured = await page.evaluate(async () => {
          const start = performance.now();
          if (!await command('observe_turn')) throw Error('Uncommitted observer turn');
          const ms = performance.now()-start;
          const g = view.game;
          return {ms, turn:g.turn, date:[g.year,g.month,g.day], annual:localAutosave.list()
            .some(row=>row.reason==='observer-year' && row.turn===g.turn && row.year===g.year)};
        });
        if (measured.turn!==header.turn+1 || measured.annual!==annual) throw Error('Turn or annual checkpoint mismatch');
        const start = performance.now();
        const download = page.waitForEvent('download');
        await page.locator('#save').evaluate(button => button.click());
        const file = await (await download).path();
        const downloaded = await readFile(file);
        const exportMs = performance.now()-start;
        if (repeat===0 && !releaseSmoke)
          await writeFile(output+'.after-'+sample.case+'-'+measured.turn+'.gz', gzipSync(downloaded));
        if (annual && repeat+1===sample.repeats) {
          const history=await page.evaluate(()=>localStorage.getItem(GameAutosave.STORAGE_KEY));
          histories.set(sample.case, history);
          if (!releaseSmoke) await writeFile(output+'.annual-'+sample.case+'-'+sample.period+'.gz', gzipSync(history));
        }
        const full = await page.evaluate(async () => (await request('/api/save')).checksum);
        if (!full || (expected && expected!==full)) throw Error('Different result for identical starting file');
        expected = full;
        if (sample.expectedChecksum && full!==sample.expectedChecksum) throw Error('Published result differs from local');
        const reloadMs = await load(downloaded, measured.turn);
        if (await page.evaluate(async ()=>(await request('/api/save')).checksum)!==full)
          throw Error('Downloaded save did not reproduce the committed domain');
        const row={case:sample.case, checkpoint:basename(sample.file), period:sample.period, repeat,
          before:[header.year,header.month,header.day], ...measured, importMs, exportMs, reloadMs,
          locale:await page.evaluate(()=>GameI18n.locale), priorHash:createHash('sha256').update(prior??'').digest('hex'), priorRecoveryBytes:Buffer.byteLength(prior??''), inputBytes:input.length, exportBytes:downloaded.length, checksum:full, browser:browser.version(),
          inputSha256:createHash('sha256').update(input).digest('hex'), machine:os.cpus()[0].model};
        await appendFile(output, JSON.stringify(row)+'\n');
      }
    } finally { await context.close(); }
  }
} finally { await browser.close(); }
