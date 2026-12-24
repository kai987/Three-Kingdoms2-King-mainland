import {test, expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import {readFileSync} from 'node:fs';

test('御題體 uses the shipped brush faces across the entire corpus', async ({page}) => {
  await page.addInitScript(() => localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('./#red-fleet');
  await page.locator('#game-loading-start').waitFor({timeout:165000});
  const rows = readFileSync(new URL('./metrics.tsv', import.meta.url),'utf8').trimEnd()
    .split('\n').slice(1).map(line => line.split('\t'));
  const groups = ['court-inscription.woff', 'court-inscription-text.woff2'].map(face =>
    rows.filter(row=>row[1]===face).map(row=>String.fromCodePoint(parseInt(row[0].slice(2),16))).join(''));
  const styles = await page.evaluate(async text => {
    const start = document.querySelector('#game-loading-start');
    const sample = document.createElement('div');
    sample.id = 'brush-proof';
    // Keep the source codes intact when the game's live translator scans the page.
    sample.setAttribute('data-l10n-literal','');
    text.forEach((chars, index) => {
      const run = document.createElement('span');
      run.id = 'face-'+index;
      // Inspect each glyph independently, including alternate character forms.
      for (const ch of chars) {
        const cell = document.createElement('span');
        cell.style.display = 'inline-block';
        cell.textContent = ch;
        run.append(cell);
      }
      sample.append(run);
    });
    sample.style.cssText = 'position:fixed;inset:0;overflow:auto;white-space:pre-wrap;' +
      'overflow-wrap:anywhere;font:400 16px var(--ui)';
    document.body.append(sample);
    await document.fonts.ready;
    if (sample.textContent !== text.join('')) throw Error('Glyph sample changed after insertion');
    return [start, sample].map(el => {
      const style = getComputedStyle(el);
      return [style.fontWeight, style.fontSynthesisWeight, style.webkitTextStrokeWidth,
              el.scrollWidth-el.clientWidth];
    });
  }, groups);
  const session = await page.context().newCDPSession(page);
  await session.send('DOM.enable');
  await session.send('CSS.enable');
  const {root:{nodeId}} = await session.send('DOM.getDocument');
  for (const s of styles) expect(s).toEqual(['400','none','0px',0]);
  for (const [i, chars] of groups.entries()) {
    const {nodeIds} = await session.send('DOM.querySelectorAll',{nodeId,selector:'#face-'+i+' > span'});
    const expected = i?'CourtInscriptionText-Regular':'CourtInscription-Regular';
    const misses = [], codes = [...chars];
    expect(nodeIds.length).toBe(codes.length);
    for (let start=0; start<nodeIds.length; start+=64) {
      await Promise.all(nodeIds.slice(start,start+64).map(async (nodeId, offset) => {
        const {fonts} = await session.send('CSS.getPlatformFontsForNode',{nodeId});
        if (fonts.length !== 1 || fonts[0].postScriptName !== expected ||
            !fonts[0].isCustomFont || fonts[0].glyphCount !== 1)
          misses.push([codes[start+offset], fonts.map(f=>f.postScriptName)]);
      }));
    }
    console.log({styles,expected,count:codes.length,misses:misses.length,first:misses.slice(0,5)});
    expect(misses.length).toBe(0);
  }
});
