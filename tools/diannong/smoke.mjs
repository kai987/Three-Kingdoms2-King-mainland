/* Exercise the actual game, including confirmation, compressed save and replay. */
import {chromium,expect} from '../browser-tests/node_modules/@playwright/test/index.mjs';
import {waitIdle,waitForEnabled} from '../../tests/browser_readiness.mjs';
import {readFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';

const url=process.argv[2] || 'http://127.0.0.1:18366/';
const output='build/diannong';
await mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,channel:'chromium'});
async function check(touch){
 const tag=touch?'touch':'desktop';
 const viewport=touch?{width:932,height:430}:{width:1440,height:960};
 const context=await browser.newContext({acceptDownloads:true,serviceWorkers:'block',hasTouch:touch,isMobile:touch,viewport,locale:'zh-TW'});
 const page=await context.newPage(), loc=selector=>page.locator(selector);
 page.setDefaultTimeout(45000);
 const issues=[];
 page.on('console',m=>{if(m.type()==='error')issues.push(m.text())});
 page.on('pageerror',e=>issues.push(e.message));
 page.on('response',r=>{if(r.status()>=400)issues.push(r.status()+' '+r.url())});
 async function enter(){
  await page.goto(url,{waitUntil:'domcontentloaded',timeout:90000});
  await waitForEnabled(page,'#begin',180000);
  await loc('#game-loading-start').click();
  await expect(loc('#game-loading-cover')).toBeHidden({timeout:20000});
 }
 async function press(id){
  if(!await loc(id).isVisible() && await loc('#inspector-toggle').isVisible())await loc('#inspector-toggle').click();
  await loc(id).click();
 }
 async function settle(){
  await waitIdle(page);
  await expect(loc('#map-date')).toContainText('234',{timeout:30000});
  const skip=loc('#event-dialog [data-event-skip]');
  for(let i=0;i<20&&await loc('#event-dialog').isVisible();i++)
   await (await skip.count()?skip:loc('#event-dialog [data-event-next]')).click();
  await expect(loc('#event-dialog')).toBeHidden();
  await waitIdle(page);
 }
 async function save(){
  const [download]=await Promise.all([page.waitForEvent('download'),press('#save')]);
  const data=await readFile(await download.path());
  assert.equal(JSON.parse(data).format,'three-kingdoms-remake-save');
  return data;
 }
 async function inspect(){
  await expect(loc('#city-jump option[value=xiangcheng]')).toHaveCount(0);
  await loc('#city-jump').selectOption('piling');
  await press('#city-information');
  const city=loc('[data-inspected-city=piling]');
  await expect(city.locator('[data-city-administration]')).toContainText('毗陵典農校尉');
  await city.locator('.city-history > summary').click();
  await expect(city.locator('.city-history')).toContainText('武進');
  await page.screenshot({path:output+'/'+tag+'-city.png'});
  await page.keyboard.press('Escape');
  await loc('#map-history').click();
  await loc('#history-site').selectOption('piling');
  await expect(loc('#history-info')).toContainText('雲陽');
  await loc('#history-site').selectOption('xiangcheng');
  await expect(loc('#history-info')).toContainText('襄城典農中郎將');
  await loc('#history-close').click();
 }
 try{
  await enter();
  await loc('#scenario').selectOption('mainland234-02');
  await loc('input[name=faction][value=wu]').check();
  await press('#begin');
  await settle();
  await inspect();
  const data=await save();
  await enter();
  await press('#load');
  await loc('#save-file').setInputFiles({name:'roundtrip.json',mimeType:'application/json',buffer:data});
  await settle();
  assert(data.equals(await save()),'Save changed on restore');
  await expect(loc('#city-jump option[value=piling]')).toHaveCount(1);
  assert.deepEqual(issues,[]);
  console.log(tag, '234 Piling, Xiangcheng, history, county list and byte-identical reload passed');
 }catch(e){
  console.log(issues.slice(0,4));
  await page.screenshot({path:output+'/'+tag+'-error.png'});
  throw e;
 }finally{await context.close()}
}
try{await check(false);await check(true)}finally{await browser.close()}
