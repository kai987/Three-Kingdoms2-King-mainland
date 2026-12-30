'use strict';
// Local web-build regression, isolated profiles. Never connects to a saved campaign.
const { chromium } = require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const deep=process.argv.includes('--deep');
const root=process.argv[2] || 'build/systems-review/ui';
fs.mkdirSync(root+'/screens',{recursive:true});
const plan=JSON.parse(fs.readFileSync('docs/verification/systems-review/plan.json'));
async function sample(browser,locale,mode) {
 const page=await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
 const id=locale+'-'+mode, errors=[],el=s=>page.locator(s);
 const result={id,errors,steps:[]};
 page.setDefaultTimeout(17000);
 page.on('pageerror',e=>errors.push(e.message));
 const width=async mobile=>page.setViewportSize(mobile?{width:390,height:844}:{width:1440,height:900});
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
   await control.click();await el('#strategy [data-tab="'+k+'"][aria-pressed=true]').waitFor();
 };
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto('http://127.0.0.1:8976/');
  await el('#game-loading-start:enabled').click({timeout:135000});
  await el('#scenario').waitFor({timeout:70000});
  await el('#scenario').selectOption('mainland'+plan.ui.opening);
  await el('#full-world').setChecked(true);
  await el('input[name=faction][value=shu]').check();
  await el('.setup-options > summary').click();
  result.modes=await el('#farm-mode option').allTextContents();
  result.defaultMode=await el('#farm-mode').inputValue();
  await el('#farm-mode').selectOption(String(mode));
  result.areaForced=await el('#field-area').isDisabled();
  await el('#farm-mode').focus();
  if(!deep&&mode&&locale==='zh-Hant')await capture('01-setup');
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
  await el('#city-jump').selectOption(plan.ui.city);
  if(!deep&&mode&&locale==='zh-Hant') await capture('02-order');
  await el('#strategy-open').click();
  const nav=el('#strategy [data-tab]');await nav.first().waitFor();
  const tabs=await nav.evaluateAll(ns=>ns.map(e=>e.dataset.tab));
  // Separate stress sample. The initial three profiles are left intact.
  if(deep){
   await tab('exchange');
   const goods=el('#strategy select[name=good]');
   await goods.selectOption('grain');
   await el('#strategy select[name=qty]').selectOption('3');
   const inputs=async()=>el('#strategy .commerce-quote select').evaluateAll(v=>v.map(x=>[x.name,x.value]));
   result.before=await inputs();
   result.accessible=await el('#strategy .commerce-quote').ariaSnapshot();
   const key=el('#strategy [data-tab=exchange]');
   await key.focus();
   await page.keyboard.press('Enter');
   result.focusAfterEnter=await page.evaluate(()=>document.activeElement.outerHTML.slice(0,75));
   result.after=await inputs();
   await page.keyboard.press('Tab');
   result.tabTo=await page.evaluate(()=>document.activeElement.outerHTML.slice(0,90));
   await tab('district');
   result.targets=await page.evaluate(()=>[...document.querySelectorAll('#strategy input[type=checkbox]')].filter(e=>!e.disabled).map(e=>{
    const r=e.getBoundingClientRect(),l=e.closest('label')?.getBoundingClientRect();
    return [[r.width,r.height],l?[l.width,l.height]:null];
   }));
   await capture('13-district');
   await tab('food');
   await page.setViewportSize({width:320,height:700});
   await el('#strategy table').first().scrollIntoViewIfNeeded();
   await capture('14-narrow');
   await page.keyboard.press('Escape');
   await el('#dialog').waitFor({state:'hidden'});
   await width(false);
   await el('#city-information').click();
   await el('#dialog .city-information').waitFor();
   result.shortcuts=await el('#dialog button[id^=city-information-]').allTextContents();
   await capture('15-info');
   const market=el('#city-information-regional-market');
   if(await market.isVisible()){
    await market.click();
    await capture('16-market');
   }
   await page.keyboard.press('Escape');
   await width(true);
   await el('#strategy-open').click();
   await tab('exchange');
   await el('#strategy select[name=good]').selectOption('grain');
   await el('#strategy [data-inquire]').click();
   await el('#strategy [data-bids] select').waitFor();
   await el('#strategy [data-terms]').scrollIntoViewIfNeeded();
   await capture('17-narrowtrade');
   assert.deepEqual(errors,[]);
   return;
  }
  const local=locale==='zh-Hant';
  if(!mode)await capture('03-default');
  for(const k of tabs){
   await tab(k);
   const file=mode&&local?({front:'04-council',delegate:'05-delegate',industry:'06-industry',exchange:'07-trade'})[k]:null;
   await capture(file||null);
   if(k==='exchange'){
    const good=el('#strategy select[name=good]');
    result.goods=await good.locator('option').allTextContents();
    await good.selectOption('grain');
    await el('#strategy [data-inquire]').click();
    await el('#strategy [data-inquire]:enabled').waitFor();
    result.quotes=(await el('#strategy [data-bids]').innerText()).slice(0,370);
    if(local)await capture('08-bids');
   }
  }
  await width(true);
  for(const k of tabs){
   await tab(k);
   const file=mode&&local?({front:'09-compact',food:'10-food',taxation:'11-tax'})[k]:mode&&k==='food'?'12-ja':null;
   await capture(file||null);
  }
  assert.deepEqual(errors,[]);
  console.log(id,tabs.length,result.steps.length);
 }catch(e){result.failure=e.message;console.error(id,e.message);process.exitCode=1;}
 finally { save();await page.close(); }
}
(async()=>{
 const b=await chromium.launch({channel:'chromium',headless:true});
 try{if(deep)return await sample(b,'zh-Hant',25);for(const [lang,m] of [['zh-Hant',25],['zh-Hant',0],['ja',25]])await sample(b,lang,m);}
 finally{await b.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
