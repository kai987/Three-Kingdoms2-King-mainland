/* Exercise the actual game, including the opening, map and road controls. */
import {chromium,expect} from '../browser-tests/node_modules/@playwright/test/index.mjs';
import {waitIdle,waitForEnabled} from '../../tests/browser_readiness.mjs';
import {mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';

const url=process.argv[2] || 'http://127.0.0.1:18368/';
const output='build/frontier-seats';
await mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,channel:'chromium'});
async function check(touch){
 const tag=touch?'touch':'desktop';
 const viewport=touch?{width:932,height:430}:{width:1440,height:960};
 const context=await browser.newContext({acceptDownloads:true,serviceWorkers:'block',hasTouch:touch,isMobile:touch,viewport,locale:touch?'ja-JP':'zh-TW'});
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
 try{
  await enter();
  await loc('#scenario').selectOption('mainland234-02');
  await loc('#full-world').setChecked(!touch);
  await loc('input[name=faction][value=wu]').check();
  await press('#begin');
  await settle();
  if(!touch) {
   for(const [city,name] of [['wusun','赤谷城'],['cheshi','務塗谷'],['dongye','不耐城']]){
    await expect(loc('#city-jump option[value='+city+']')).toContainText(name);
   }
  }
  await expect(loc('[data-focus-road]')).toHaveCount(2);
  await loc('#map-roads').click();
  for(const id of ['jinniu','chencang']){
   const toggle=loc('[data-focus-road='+id+']');
   await toggle.click({timeout:5000});
   await expect(loc('#shu-roads .traced')).toHaveAttribute('data-shu-road',id);
   await expect(loc('#shu-roads .traced')).toBeInViewport();
   const r=await loc('#shu-roads .traced').boundingBox();
   console.log(tag,id,Math.round(r.width),Math.round(r.height));
   assert(Math.max(r.width,r.height)>130);
   await page.screenshot({path:output+'/'+tag+'-'+id+'.png'});
  }
  await loc('#map-roads').click();
  await expect(loc('#shu-roads .traced')).toHaveCount(0);
  assert.deepEqual(issues,[]);
  console.log(tag,'both corridors passed');
 }catch(e){
  console.log(issues.slice(0,4));
  await page.screenshot({path:output+'/'+tag+'-error.png'});
  throw e;
 }finally{await context.close()}
}
try{await check(false);await check(true)}finally{await browser.close()}
