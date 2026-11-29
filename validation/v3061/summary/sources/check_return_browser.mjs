import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';

const [repo, output, url] = process.argv.slice(2);
const { chromium, expect } = await import(join(repo, 'tools/browser-tests/node_modules/@playwright/test/index.mjs'));
const browser = await chromium.launch({headless: true});
const configs = [
  { id: 'desktop-zh-Hant', lang: 'zh-Hant', locale: 'zh-TW', viewport: {width: 1280, height: 800}, label: '返程糧（現況） 1717' },
  { id: 'touch-ja', lang: 'ja', locale: 'ja-JP', viewport: {width: 390, height: 844}, hasTouch: true, isMobile: true, label: '帰路糧（現況） 1717' },
];
const input = join(output, 'player.tk2.json');
const routes = [];
const canonical = `
import json, sys
sys.path.insert(0, 'source')
from remake.campaign import verified_save_content, digest
with open(sys.argv[1], encoding='utf-8') as f:
    value = verified_save_content(json.load(f))
print(json.dumps(dict(content_sha256=digest(value), state_sha256=digest(value['state']),
                      player=value['state']['player'], turn=value['state']['turn'],
                      rules=value['state']['extension'].get('army_ration_budget_rules_version'),
                      weather=value['state']['extension'].get('weather_forecast_version'))))
`;
async function exportState(page, file) {
  const downloaded = page.waitForEvent('download');
  await page.locator('#save').click();
  await (await downloaded).saveAs(file);
  return JSON.parse(execFileSync('python3.13', ['-B', '-c', canonical, file], {cwd: repo, encoding: 'utf8'}));
}

try {
  for (const {id, lang, label, ...config} of configs) {
    const context = await browser.newContext({...config, acceptDownloads: true});
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => {if (m.type() === 'error') errors.push(m.text());});
    page.on('response', r => {if (r.status() >= 400) errors.push(r.status() + ' ' + new URL(r.url()).pathname);});
    await page.goto(url);
    await expect(page.locator('#begin')).toBeEnabled({timeout: 180_000});
    await page.locator('#game-loading-start').click();
    await expect(page.locator('#game-loading-cover')).toBeHidden();
    await expect(page.locator('#game-engine-status')).toBeHidden();
    await expect(page.locator('html')).toHaveAttribute('lang', lang);
    await page.locator('#load').click();
    await page.locator('#save-file').setInputFiles(input);
    await expect(page.locator('#dialog')).toBeHidden({timeout: 60_000});
    await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
    await page.locator('#city-jump').selectOption('nanyang');
    const before = await exportState(page, join(output, id+'-before.json'));
    expect(before).toMatchObject({player: 'liu_zhang', turn: 43, rules: 306, weather: 231});
    await page.locator('#city-command-tab-army').click();
    await page.locator('#transfer').click();
    await page.locator('#transfer-city').selectOption('yiyang');
    await page.locator('input[name=transfer-officer][value="146"]').check();
    const land = page.locator('#route-mode option[data-route-kind="land"]');
    await page.locator('#route-mode').selectOption(await land.getAttribute('value'));
    const quote = page.locator('#dialog [data-logistics-quote]');
    await expect(quote).toBeVisible({timeout: 30_000});
    await expect(quote).toContainText(label, {useInnerText: true});
    const seasonal = quote.locator('[data-seasonal-forecast]');
    await expect(seasonal).toContainText(lang === 'ja' ? /季節予報 7 日/ : /季節預估 7 日/);
    await quote.scrollIntoViewIfNeeded();
    await page.screenshot({path: join(output, id+'.png'), animations: 'disabled'});
    const observed = await quote.innerText();
    const seasonalText = await seasonal.innerText();
    await page.locator('#dialog [data-cancel]').first().click();
    await expect(page.locator('#dialog')).toBeHidden();
    const after = await exportState(page, join(output, id+'-after.json'));
    expect(after).toEqual(before);
    expect(errors).toEqual([]);
    routes.push({id, lang, browser: browser.version(), viewport: config.viewport, touch: !!config.hasTouch,
                 quote: observed, current: 1717, seasonal_public_preview: seasonalText, before, after, errors, screenshot: id+'.png'});
    console.log(id, 'passed');
    await context.close();
  }
  const build = await readFile(join(output, 'build.log'));
  const {output: directory, ...fingerprint} = JSON.parse(build);
  await writeFile(join(output, 'browser-proof.json'), JSON.stringify({
    status: 'passed', fixture_sha256: createHash('sha256').update(await readFile(input)).digest('hex'),
    build_log_sha256: createHash('sha256').update(build).digest('hex'),
    build: fingerprint, profiles: routes,
  }, null, 2)+'\n');
} finally {
  await browser.close();
}
