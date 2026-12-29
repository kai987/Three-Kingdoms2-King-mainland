'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root='build/s27';
async function test(browser,locale){
 const page=await browser.newPage({viewport:{width:1280,height:860},reducedMotion:'reduce'});
 const el=s=>page.locator(s),result={locale,errors:[]};
 page.setDefaultTimeout(150000);
 page.on('pageerror',e=>result.errors.push(e.message));
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/');
  await el('#game-loading-start:enabled').click();
  await el('#scenario').waitFor();
  await el('#farm-mode').evaluate(e=>e.closest('details').open=true);
  assert.equal(await el('#realm-support').inputValue(),'off');
  for(const n of [27,28,29,30,0,29]){
   await el('#farm-mode').selectOption(String(n));
   assert.equal(await el('#realm-support').isEnabled(),n>=28);
   if(n===28)await el('#realm-support').selectOption('on');
   if(n===29)await el('#realm-support').selectOption('winter');
  }
  result.label=await el('#realm-support option:checked').textContent();
  assert.match(result.label,/提前運糧|早期輸送/);
  await el('#family-mode').selectOption('on');
  await el('#seed').evaluate(e=>e.closest('details').open=true);
  await el('#seed').fill('20810');
  await el('#begin').click();
  await el('#scenario').waitFor({state:'hidden'});
  await el('#save:enabled').waitFor({state:'attached'});
  await page.waitForFunction(()=>view?.game && !busy);
  const events=el('#event-dialog[open]');
  for(let i=0;i<12&&await events.isVisible();i++){
   const skip=events.locator('[data-event-skip]');
   if(await skip.isVisible())await skip.click();
   else await events.locator('[data-event-next]').click();
  }
  await el('#event-dialog').waitFor({state:'hidden'});
  const [download]=await Promise.all([page.waitForEvent('download',{timeout:30000}),el('#save').evaluate(button=>button.click())]);
  const path=await download.path();
  const saved=fs.readFileSync(path,'utf8');
  result.scenario=JSON.parse(saved).scenario;
  fs.writeFileSync(root+'/'+locale+'-winter.json',saved);
  assert.deepEqual(result.errors,[]);
  console.log(locale,result.label,result.scenario);
 }catch(e){
  result.failure=e.message;console.error(locale,e.stack,await el('dialog[open]').allInnerTexts().then(s=>s.join(' ').slice(-300)));
  process.exitCode=1;await page.screenshot({path:root+'/'+locale+'-failure.jpg'});
 }finally{
  fs.writeFileSync(root+'/'+locale+'.json',JSON.stringify(result,null,2)+'\n');await page.close();
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{for(const locale of ['zh-Hant','ja'])await test(browser,locale);}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
