import {readFile,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';

const [repo,tmp]=process.argv.slice(2);
const {chromium,expect}=await import(join(repo,'tools/browser-tests/node_modules/@playwright/test/index.mjs'));
const port=await readFile(join(tmp,'port'),'utf8');
const url='http://127.0.0.1:'+port+'/';
const browser=await chromium.launch({headless:true});
const rows=[];
const options=[
 {label:'desktop-zh-Hant',locale:'zh-TW',viewport:{width:1280,height:800},text:'行軍備糧預測'},
 {label:'mobile-ja',locale:'ja-JP',viewport:{width:390,height:844},hasTouch:true,isMobile:true,text:'行軍の携行糧予測'},
];
const parse=String.raw`
import json,sys
sys.path.insert(0, 'source')
from remake.campaign import verified_save_content,digest
with open(sys.argv[1],encoding='utf-8') as f:
 data=verified_save_content(json.load(f))
print(json.dumps(dict(checksum=digest(data),mode=data['state']['extension'].get('army_ration_budget_rules_version'),weather=data['state']['extension'].get('weather_forecast_version'))))
`;
async function exportGame(page,store){
 const pending=page.waitForEvent('download',{timeout:60_000});
 await page.locator('#save').click();
 const download=await pending;
 await download.saveAs(store);
 return JSON.parse(execFileSync('python3.13',['-B','-c',parse,store],{cwd:repo,encoding:'utf8'}));
}
async function dismiss(page){
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/,{timeout:120_000});
 const dialog=page.locator('#event-dialog');
 for(let i=0;i<20&&await dialog.isVisible();i++){
  const skip=dialog.locator('[data-event-skip]');
  await (await skip.count()?skip:dialog.locator('[data-event-next]')).click();
 }
 await expect(dialog).toBeHidden();
}
try{
 for(const {label,text,...player} of options){
  const context=await browser.newContext({...player,acceptDownloads:true});
  const page=await context.newPage();
  const problems=[];
  page.on('pageerror',e=>problems.push(String(e)));
  page.on('console',m=>{if(m.type()==='error')problems.push(m.text())});
  const errors=[];
  page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),new URL(r.url()).pathname])});
  await page.goto(url);
  await expect(page).toHaveTitle(/大陸/);
  const startup=page.locator('#game-loading-start');
  await expect(page.locator('#begin')).toBeEnabled({timeout:180_000});
  await startup.click();
  await expect(page.locator('#game-loading-cover')).toBeHidden();
  await expect(page.locator('#game-engine-status')).toBeHidden();
  await expect(page.locator('#world-map .city-hit').first()).toBeAttached();
  const control=page.locator('#army-ration-budget-option');
  await expect(control).not.toBeChecked();
  await expect(page.locator('label').filter({has:control})).toContainText(text);
  await page.locator('#winter-climate-option').check();
  await page.locator('#winter-forecast-option').check();
  await control.check();
  await expect(control).toBeChecked();
  await control.scrollIntoViewIfNeeded();
  await page.screenshot({path:join(tmp,label+'.png'),fullPage:false,animations:'disabled'});
  await page.locator('#begin').click();
  await dismiss(page);
  const savedAt=join(tmp,label+'-initial.json');
  const saved=await exportGame(page,savedAt);
  expect(saved.mode).toBe(306);
  expect(saved.weather).toBe(231);
  await expect(page.locator('#save')).toBeEnabled();
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles(savedAt);
  await dismiss(page);
  const reread=await exportGame(page,join(tmp,label+'-restored.json'));
  expect(reread).toEqual(saved);
  expect(problems).toEqual([]);
  expect(errors).toEqual([]);
  rows.push({profile:label,text,viewport:player.viewport,defaultUnchecked:true,mode:saved.mode,weather:saved.weather,
             roundtripEqual:true,domReady:true,title:await page.title(),consoleErrors:problems,httpErrors:errors,
             screenshot:label+'.png'});
  console.log(label,'opt-in and save reload passed');
  await context.close();
 }
 const build=JSON.parse(await readFile(join(tmp,'build.json'),'utf8'));
 const {output,...fingerprint}=build;
 await writeFile(join(tmp,'browser-proof.json'),JSON.stringify({
  status:'passed',tool:'Playwright pinned by the repository, separate Browser plugin absent',
  build:fingerprint,host:'localhost',profiles:rows},null,2)+'\n');
}finally{await browser.close()}
