'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
// Local web-build regression, isolated profiles. Never connects to a saved campaign.
const { chromium } = require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root=process.argv[2] || 'build/navy-offices/ui';
fs.mkdirSync(root+'/screens',{recursive:true});
const plan=JSON.parse(fs.readFileSync('docs/verification/navy-offices/plan.json'));
async function sample(browser,locale,mode) {
 const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
 const id=locale+'-'+mode, errors=[],el=s=>page.locator(s);
 const result={id,errors,steps:[]};
 page.setDefaultTimeout(17000);
 page.on('pageerror',e=>errors.push(e.message));
 const save=()=>fs.writeFileSync(root+'/'+id+'.json',JSON.stringify(result,null,1)+'\n');
 const capture=async name=>{
   await page.evaluate(async()=>{ await document.fonts.ready;await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))); });
   const metrics=await page.evaluate(()=>{
    const all=s=>Array.from(document.querySelectorAll(s)).filter(e=>e.getClientRects().length>0);
    const tabs=all('#strategy [data-tab]');
    const controls=all('#strategy button,#strategy input,#strategy select').filter(e=>!e.disabled);
    const active=tabs.find(k=>k.getAttribute('aria-pressed')==='true');
    const unlabelled=controls.filter(e=>e.tagName==='SELECT'&&!e.labels.length&&!e.hasAttribute('aria-label')&&!e.hasAttribute('aria-labelledby')&&!e.title);
    const wrapped=all('#strategy td').filter(e=>/^\s*[\d,]+\s*$/.test(e.textContent)).filter(e=>{
      const r=document.createRange(); r.selectNodeContents(e);return new Set([...r.getClientRects()].map(x=>x.top)).size>1;
    });
    const d=document.scrollingElement;
    return {width:innerWidth,height:innerHeight,pageWidth:d.scrollWidth,pageHeight:d.scrollHeight,scroll:d.scrollTop,
     focus:document.activeElement.tagName,dialog:document.querySelector('dialog[open]')?.id || null,
     panel:active?.dataset.tab||null,tabLabels:tabs.map(v=>v.innerText),controls:controls.length,
     small:controls.filter(e=>Math.min(e.offsetHeight,e.offsetWidth)<24).length,
     selectWithoutLabel:unlabelled.map(e=>e.name),wrappedNumbers:wrapped.map(e=>e.textContent),
     lead:document.querySelector('#strategy section')?.innerText?.slice(0,220)};
   });
   result.steps.push({name,...metrics});save();
   if(name) await page.screenshot({path:root+'/screens/'+name+'.jpg',quality:88});
 };
 const tab=async k=>{
   const control=el('#strategy [data-tab="'+k+'"]');await control.waitFor({state:'attached'});assert.equal(await control.count(),1);
   await revealCouncilTab(control);
   await control.click();await el('#strategy [data-tab="'+k+'"][aria-pressed=true]').waitFor();
 };
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto('http://127.0.0.1:8976/');
  await el('#game-loading-start:enabled').click({timeout:135000});
  await el('#scenario').waitFor({timeout:70000});
  await el('#scenario').selectOption('mainland'+'234-02');
  await el('#full-world').setChecked(true);
  await el('input[name=faction][value=shu]').check();
  await el('.setup-options > summary').click();
  result.modes=await el('#farm-mode option').allTextContents();
  result.defaultMode=await el('#farm-mode').inputValue();
  await el('#farm-mode').selectOption(String(mode));
  result.areaForced=await el('#field-area').isDisabled();
  await el('#farm-mode').focus();
  await el('#seed').evaluate((e,n)=>{e.value=n},String(plan.cases[2][1]));
  await el('#begin').click();await el('#map-topics').waitFor({timeout:85000});
  const modal=el('#event-dialog');
  await modal.waitFor({state:'visible',timeout:3500}).catch(()=>{});
  for(let i=0;i<8&&await modal.isVisible();i++){
    for(const k of ['history-back','history-close','skip','next']){
      const b=modal.locator('[data-event-'+k+']');
      if(await b.isVisible()){await b.click();break}
    }
  }
  await modal.waitFor({state:'hidden'});
  await el('#city-jump').selectOption('fuling');
  await el('#strategy-open').click();
  const nav=el('#strategy [data-tab]');await nav.first().waitFor();

  assert.equal(result.defaultMode,'0');
  assert.match(result.modes.at(-1),/㉔/);
  await tab('delegate');
  await el('[data-authority] select[name=scope]').selectOption('city');
  const pay=el('[name=permit-payroll]');
  assert.equal(await pay.inputValue(),'');
  await pay.selectOption('yes');
  await el('[data-order=authority]').click();
  await page.waitForFunction(()=>document.querySelector('#strategy [data-authority]')?.innerText.match(/欠俸時|不足時|無餘貨|余剰/));
  await tab('district');
  assert.ok(await el('#strategy [name=leader] option').count());
  await tab('delegate');
  assert.equal(await pay.inputValue(),'yes');
  await capture(id+'-rights');
  await tab('navy');
  await capture(id+'-navy');
  await tab('delegate');
  await page.keyboard.press('Escape');
  await el('#load').click();
  await el('#save-file').setInputFiles('build/navy24/ship.json');
  await el('#save-file').waitFor({state:'hidden',timeout:45000});
  await el('#city-jump').selectOption('fuling');
  await el('#strategy-open').click();
  await tab('navy');
  const amount=el('#strategy [name=cargo0]');
  await el('#strategy [name=lane0]').selectOption('escort|fuling:badong:river');
  assert.equal(await amount.inputValue(),'2200');
  const free=async()=>Number((await el('#strategy section').innerText()).match(/(?:可動糧|使用可能)\s*(\d+)/)[1]);
  result.available=[await free()];
  await amount.fill('2201');
  assert.equal(await el('#strategy [data-order=sail]').isDisabled(),true);
  await amount.fill('137');
  await el('#strategy [data-order=sail]').click();
  result.quote=await el('#order-confirm-message').innerText();
  assert.match(result.quote,/169/);
  await el('#order-confirm-accept').click();
  await el('#strategy [data-order=return]').waitFor();
  result.available.push(await free());
  await el('#strategy [data-order=return]').scrollIntoViewIfNeeded();
  await capture(id+'-loaded');
  assert.match(await el('#strategy section').innerText(),/137/);
  await el('#strategy [data-order=return]').click();
  await el('#strategy [name=lane0]').waitFor();
  result.available.push(await free());
  assert.deepEqual(result.available,[41750,41581,41750]);
  await tab('delegate');
  await page.setViewportSize({width:1024,height:720});
  await capture(id+'-compact');
  for(const step of result.steps){
   assert.ok(step.pageWidth<=step.width);
   assert.equal(step.dialog,'dialog');
   assert.deepEqual(step.selectWithoutLabel,[]);
  }
  assert.deepEqual(errors,[]);
  console.log(id,'ok');
 }catch(e){result.failure=e.message;console.error(id,e.stack);process.exitCode=1;
   await page.screenshot({path:root+'/screens/'+id+'-failure.jpg'});}
 finally {save();await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{for(const lang of plan.browser)await sample(browser,lang,30);}
 finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
