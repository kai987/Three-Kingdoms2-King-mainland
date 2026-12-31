'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
async function main(){
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
  const errors=[], el=q=>page.locator(q), field=k=>el('#strategy [name="'+k+'"]');
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/#court');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').waitFor({timeout:60000});
  page.setDefaultTimeout(15000);
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  assert(await page.evaluate(()=>command('new',{...newCampaignRules(true),scenario:'mainland225-07',faction:'wei',seed:2026})));
  await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
   await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
  },{noWaitAfter:true});
  await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='henan';render();});
  await page.evaluate(()=>openCouncilAt('henan','family'));
  await field('method').waitFor();
  for(const locale of ['zh-Hant','ja']){
   if(locale==='ja')await el('#dialog-language').selectOption('ja');
   await field('union').selectOption('secondary');
   await field('first').selectOption('525');
   const preview=el('[data-family-preview]');
   const expected=locale==='ja'?'皇帝':'天子';
   const text=await preview.innerText();
   assert(text.includes(expected+' 側室 ')&&text.includes('/120'),text);
   const summaries=await el('[data-family] summary').allTextContents();
   assert(summaries.some(t=>t.includes(expected+' 側室 ')&&t.includes('/120')));
   const details=el('#strategy details').filter({hasText:locale==='ja'?'皇帝は120人':'天子 120 人'}).first();
   await details.evaluate(d=>{d.open=true;});
   const rules=await details.innerText();
   assert(rules.includes(locale==='ja'?'三・四品（太守）は3人':'三、四品（太守）3 人'),rules);
   await preview.scrollIntoViewIfNeeded();
   await page.evaluate(()=>document.fonts.ready);
   await preview.screenshot({path:'build/kin55/'+locale+'.png'});
   console.log(locale,text.split('\n')[0],summaries.filter(t=>t.includes('/120')).length);
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
