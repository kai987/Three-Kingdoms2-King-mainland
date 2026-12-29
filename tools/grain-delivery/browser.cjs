'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
// Local web-build regression, isolated profiles. Never connects to a saved campaign.
const { chromium } = require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root=process.argv[2] || 'build/grain-delivery/ui';
fs.mkdirSync(root+'/screens',{recursive:true});
const plan=JSON.parse(fs.readFileSync('docs/verification/grain-delivery/plan.json'));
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
   const control=el('#strategy [data-tab="'+k+'"]');assert.equal(await control.count(),1);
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
  await el('#seed').evaluate((e,n)=>{e.value=n},String(plan.seed));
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
  await el('#city-jump').selectOption('shujun');
  await el('#strategy-open').click();
  const nav=el('#strategy [data-tab]');await nav.first().waitFor();

  assert.equal(result.defaultMode,'0');
  assert.match(result.modes.at(-1),/㉑/);
  await tab('exchange');
  const quote=el('#strategy .commerce-quote');
  await quote.locator('[name=good]').selectOption('grain');
  await quote.locator('[name=qty]').selectOption('3');
  const inputs=()=>quote.locator('select').evaluateAll(v=>v.map(x=>[x.name,x.value]));
  result.before=await inputs();
  const key=el('#strategy [data-tab=exchange]');
  await key.focus();await page.keyboard.press('Enter');
  result.focus=await page.evaluate(()=>document.activeElement.dataset.tab);
  assert.equal(result.focus,'exchange');
  assert.deepEqual(await inputs(),result.before);
  await tab('food');await tab('exchange');
  result.after=await inputs();
  assert.deepEqual(result.after,result.before);
  assert(await quote.locator('[data-order=shipOrder]').isDisabled());
  result.balance=await quote.locator('[data-balance]').innerText();
  assert.match(result.balance,/100/);
  await quote.locator('[data-inquire]').click();
  await quote.locator('select[name=bid]').waitFor();
  result.terms=await quote.locator('[data-terms]').innerText();
  for(const width of plan.browser.widths){
   await page.setViewportSize({width,height:width===1440?900:width===390?844:700});
   await quote.scrollIntoViewIfNeeded();
   await capture(id+'-quote-'+width);
  }
  await tab('food');
  for(const width of plan.browser.widths){
   await page.setViewportSize({width,height:width===1440?900:width===390?844:700});
   await el('#strategy table').last().scrollIntoViewIfNeeded();
   await capture(id+'-food-'+width);
  }
  await page.keyboard.press('Escape');
  await el('#dialog').waitFor({state:'hidden'});
  await page.setViewportSize({width:1440,height:900});
  await el('#utility-menu > summary').click();
  await el('#faction-diplomacy').click();
  await el('#diplomacy-action').selectOption('trade');
  await el('#diplomacy-target').selectOption('realm_shan');
  await el('#diplomacy-city').selectOption('badong');
  await el('#diplomacy-deal').selectOption('buy-grain');
  const lots=el('#diplomacy-lots');
  await lots.fill('3');
  result.three=await el('#trade-total').innerText();
  assert.match(result.three,/每百糧到岸價|糧100あたり/);
  await lots.fill('1');
  result.total=await el('#trade-total').innerText();
  assert.match(result.total,/41\D.*179\D+19/);
  await capture(id+'-trade');
  await el('#diplomacy-submit').click();
  const accept=el('#order-confirm-accept');
  await accept.waitFor();
  result.confirm=await accept.locator('xpath=ancestor::dialog').innerText();
  assert.match(result.confirm,/41\D.*179\D+19/);
  await accept.click();
  await el('#dialog').getByText(/已發運|発送済み/).first().waitFor();
  result.shipped=true;
  await page.keyboard.press('Escape');
  await el('#dialog').waitFor({state:'hidden'});
  await el('#city-jump').selectOption('badong');
  await el('#strategy-open').click();
  await nav.first().waitFor();
  await tab('front');
  result.inbound=await el('#strategy section').innerText();
  assert.match(result.inbound,/商隊 #\d+ · (?:糧\s*100|100\s*(?:糧|兵糧))/);
  await capture(id+'-inbound');
  assert.deepEqual(errors,[]);
  for(const step of result.steps){
   assert.deepEqual(step.wrappedNumbers,[]);
   assert.deepEqual(step.selectWithoutLabel,[]);
  }
  console.log(id,result.total);
 }catch(e){result.failure=e.message;console.error(id,e.message);process.exitCode=1;
   await page.screenshot({path:root+'/screens/'+id+'-failure.jpg'});}
 finally {save();await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{for(const lang of plan.browser.locales)await sample(browser,lang,27);}
 finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
