import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { execFileSync } from 'node:child_process';

const [repo, output, url] = process.argv.slice(2);
const {chromium, expect} = await import(join(repo,'tools/browser-tests/node_modules/@playwright/test/index.mjs'));
const browser = await chromium.launch({headless:true});
const profiles = [
  {id:'desktop-zh-Hant', locale:'zh-TW', lang:'zh-Hant', viewport:{width:1280,height:800},
   option:'途中補糧保留城糧', preview:'保留城糧後估計可領'},
  {id:'touch-ja', locale:'ja-JP', lang:'ja', viewport:{width:390,height:844}, hasTouch:true, isMobile:true,
   option:'中継補給と都市の食糧確保', preview:'都市の食糧を確保した後の補給見込み'},
];
const decode = String.raw`
import json,sys
sys.path.insert(0,'source')
from remake.campaign import verified_save_content, digest
with open(sys.argv[1], encoding='utf-8') as f:
 x=verified_save_content(json.load(f))
s=x['state'];e=s['extension']
print(json.dumps(dict(saved_sha256=digest(x),player=s['player'],rule=e.get('node_refill_rules_version'),
                     army=e.get('army_ration_budget_rules_version'),weather=e.get('weather_rules_version'))))
`;
const outcomes = [];
async function idle(page) {
  await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/, {timeout:90000});
}
async function download(page,id) {
  await idle(page);
  const [downloaded]=await Promise.all([page.waitForEvent('download'),page.locator('#save').click()]);
  const location=join(output,id+'.json');
  await downloaded.saveAs(location);
  return JSON.parse(execFileSync('python3.13',['-B','-c',decode,location],{cwd:repo,encoding:'utf8'}));
}
async function dismiss(page) {
  const event=page.locator('#event-dialog');
  await expect(event).toBeVisible();
  for(let i=0;i<12&&await event.isVisible();i++){
    const skip=event.locator('[data-event-skip]');
    await (await skip.count()?skip:event.locator('[data-event-next]')).click();
  }
  await expect(event).toBeHidden();
}
try {
  for (const {id,lang,option,preview,...config} of profiles) {
    const context=await browser.newContext({...config,acceptDownloads:true});
    const page=await context.newPage();
    const errors=[];
    const network=[];
    page.on('pageerror',e=>errors.push(e.message));
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text());});
    page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+new URL(r.url()).pathname);});
    page.on('requestfailed',r=>network.push({path:new URL(r.url()).pathname, failure:r.failure()?.errorText}));
    await page.goto(url);
    await expect(page).toHaveTitle(/大陸/);
    await expect(page.locator('#begin')).toBeEnabled({timeout:180000});
    await page.locator('#game-loading-start').click();
    await expect(page.locator('#game-loading-cover')).toBeHidden();
    await expect(page.locator('#game-engine-status')).toBeHidden();
    await expect(page.locator('html')).toHaveAttribute('lang',lang);
    await expect(page.locator('#world-map .city-hit').first()).toBeAttached();
    const node=page.locator('#node-refill-option');
    await expect(node).not.toBeChecked();
    await page.locator('#scenario').selectOption('mainland217-07');
    await page.locator('input[name=faction][value=shu]').check();
    await page.locator('#winter-climate-option').check();
    await expect(page.locator('#army-ration-budget-option')).not.toBeChecked();
    await expect(page.locator('label').filter({has:node})).toContainText(option,{useInnerText:true});
    await node.check();
    await page.locator('#begin').click();
    await expect(page.locator('#allocate')).toBeEnabled({timeout:90000});
    await idle(page);
    await dismiss(page);
    await page.locator('#city-jump').selectOption('shujun');
    const before=await download(page,id+'-before');
    expect(before).toMatchObject({player:'shu',rule:3062,army:null,weather:23});
    const inspector=page.locator('#inspector-toggle');
    if(!await page.locator('#city-command-tab-army').isVisible() && await inspector.isVisible())
      await inspector.click();
    await page.locator('#city-command-tab-army').click();
    await page.locator('#transfer').click();
    await page.locator('#transfer-city').selectOption('nanjun');
    await page.locator('input[name=transfer-officer][value="370"]').check();
    const stop=page.locator('#transfer-refill-forecast [data-march-refill-stop="guanghan"]');
    await expect(stop).toContainText(preview,{useInnerText:true,timeout:30000});
    await expect(stop).toHaveAttribute('data-current-grain',/^\d+$/);
    await stop.scrollIntoViewIfNeeded();
    const brief=await stop.innerText();
    const layout=await page.locator('#dialog').evaluate(node=>({
      viewport:innerWidth, dialog:node.getBoundingClientRect().width, content:node.scrollWidth,
      horizontal:document.documentElement.scrollWidth-innerWidth,
    }));
    expect(layout.horizontal).toBeLessThanOrEqual(1);
    await page.screenshot({path:join(output,id+'.png'),animations:'disabled'});
    await page.locator('#dialog [data-cancel]').first().click();
    await expect(page.locator('#dialog')).toBeHidden();
    const after=await download(page,id+'-after');
    expect(after).toEqual(before);
    expect(errors,JSON.stringify(network)).toEqual([]);
    outcomes.push({id,lang,profile:config,option,defaultOff:true,proof:brief,original:before,
                   after,layout,errors,network,screenshot:id+'.png'});
    console.log(id,'passed');
    await context.close();
  }
  const {output:path,...build}=JSON.parse(await readFile(join(output,'build.log'),'utf8'));
  await writeFile(join(output,'browser-proof.json'),JSON.stringify({
    build,tool:'Repository Playwright, Browser plugin absent',chrome:browser.version(),outcomes,
  },null,2)+'\n');
} finally {
  await browser.close();
}
