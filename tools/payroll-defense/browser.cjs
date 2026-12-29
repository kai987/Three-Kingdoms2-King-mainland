'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root='build/pay26';
async function test(browser,locale){
 const page=await browser.newPage({viewport:{width:1280,height:860},reducedMotion:'reduce'});
 const el=s=>page.locator(s),result={locale,errors:[]};
 page.setDefaultTimeout(60000);
 page.on('pageerror',e=>result.errors.push(e.message));
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/');
  await el('#game-loading-start:enabled').click({timeout:150000});
  await el('#scenario').waitFor({timeout:95000});
  await el('#farm-mode').evaluate(e=>e.closest('details').open=true);
  assert.equal(await el('#realm-support').inputValue(),'off');
  for(const n of [27,28,29,30,0]){
   await el('#farm-mode').selectOption(String(n));
   assert.equal(await el('#realm-support').isEnabled(),n>=28);
   if(n===29)await el('#realm-support').selectOption('on');
  }
  if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
  else await page.keyboard.press('Escape');
  await el('#load').click();
  await el('#save-file').setInputFiles(root+'/family.json');
  await el('#save-file').waitFor({state:'hidden'});
  await el('#city-jump').selectOption('shanyang');
  await el('#city-command-tab-city').click();
  await el('#civil-staff').click();
  await el('#hire-civil-staff').click();
  await el('#order-confirm-accept').click();
  const button=el('[data-staff-service]');
  await button.waitFor();
  result.identity=await button.getAttribute('data-staff-service');
  await button.click();
  await el('#staff-service-back').click();
  assert.equal(await button.getAttribute('data-staff-service'),result.identity);
  const books=()=>el('[data-civil-staff-dialog] [data-command-books-remaining]').first().getAttribute('data-command-books-remaining');
  const before=Number(await books());
  await button.click();
  result.warning=await el('[data-civil-staff-dialog=confirm]').innerText();
  await el('#staff-service-confirm').click();
  await button.filter({hasText:/復聘|再雇用/}).waitFor();
  result.after=await el('.civil-staff-card').first().innerText();
  assert.match(result.after,/無俸|無給/);
  assert.equal(Number(await books()),before);
  assert.equal(await button.getAttribute('data-staff-service'),result.identity);
  await el('#dialog [data-cancel]').click();

  await el('#strategy-open').click();
  await revealCouncilTab(el('#strategy [data-tab=family]'));
  await el('#strategy [data-tab=family]').click();
  const adult=el('#strategy [name=first]');
  await adult.selectOption(result.identity);
  result.candidate=await adult.locator('option:checked').innerText();
  assert.match(result.candidate,/離職|退職/);
  await el('#strategy [name=method]').selectOption('seek');
  await el('[data-order=marry]').click();
  const preview=await el('#order-confirm-message').innerText();
  assert.match(preview,/120/);
  await el('#order-confirm-cancel').click();
  if(await el('#dialog').isVisible())await page.keyboard.press('Escape');
  await el('#city-command-tab-city').click();
  await el('#civil-staff').click();
  await button.click();
  result.rehire=await el('#order-confirm-message').innerText();
  assert.match(result.rehire,/60/);
  await el('#order-confirm-accept').click();
  await button.filter({hasText:/辭退|解任/}).waitFor();
  assert.equal(Number(await books()),before-1);
  assert.equal(await button.getAttribute('data-staff-service'),result.identity);
  await page.setViewportSize({width:1024,height:720});
  result.overflow=await el('#dialog').evaluate(e=>e.scrollWidth-e.clientWidth);
  assert.ok(result.overflow<=1);
  assert.deepEqual(result.errors,[]);
  console.log(locale,'ok');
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
