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
  assert(await page.evaluate(()=>command('new',{...Object.fromEntries(Object.entries(newCampaignRules(true)).filter(([k])=>k!=='opening_marriages')),scenario:'mainland208-10',faction:'wei',seed:2026})));
  await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
   await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
  },{noWaitAfter:true});
  await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='wei';render();});
  await page.evaluate(()=>openCouncilAt('wei','family'));
  await field('method').waitFor();
  for(const locale of ['zh-Hant','ja']){
   if(locale==='ja')await el('#dialog-language').selectOption('ja');
   await field('union').selectOption('primary');
   const details=el('#strategy details').filter({hasText:locale==='ja'?'皇帝は120人':'天子 120 人'}).first();
   await details.evaluate(d=>{d.open=true;});
   const rules=await details.innerText();
   for(const line of (locale==='ja'?['太守は4人','五職専任は3人','6人、4人、2人','15,000']:['太守 4 人','五職專官 3 人','6、4、2 人','15,000']))assert(rules.includes(line),line);
   for(const [key,limit] of [['520',8],['525',6],['392',8]]){
    await field('first').selectOption(key);
    const preview=el('[data-family-preview]');
    const text=(await preview.innerText()).split('\n')[0];
    assert(text.includes('側室 0/'+limit),text);
    console.log(locale,key,text);
    if(key==='525'){
     await preview.scrollIntoViewIfNeeded();
     await page.evaluate(()=>document.fonts.ready);
     await preview.screenshot({path:'build/kin56/'+locale+'.png'});
    }
   }
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
