'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const out='build/kin37/';
const addr=process.argv[2]||'http://127.0.0.1:18938/';
assert.equal(new URL(addr).hostname,'127.0.0.1');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 const errors=[];
 try{
  for(const mode of ['oil','court']){
   const mobile=mode==='court';
   const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1410,height:900},reducedMotion:'reduce',hasTouch:mobile});
   const el=q=>page.locator(q);

   page.setDefaultTimeout(10000);
   page.on('pageerror',e=>errors.push(e.message));

   page.on('response',r=>{if(r.status()>=400)console.log(r.url(),r.status()),r.text().then(b=>console.log(b.slice(0,100))),errors.push([r.status(),r.url()]);});
   page.on('console',e=>{if(e.type()==='error')console.log(e.text().slice(0,150));});
   async function shot(id){
    await page.evaluate(()=>document.fonts.ready);
    await page.waitForTimeout(420);
    await page.screenshot({path:out+mode+'-'+id+'.jpg',quality:92});
   }
   try{
    await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
    await page.goto(addr+(mobile?'':'#oil'));
    await el('#game-loading-start:enabled').click({timeout:105000});
    await el('#scenario').waitFor({timeout:65000});
    await page.evaluate(()=>showCityInformation('henan'));
    await el('[data-city-information-officer="520"]').click();
    await el('[data-lineage-open="san14-candidate-0521"]').click();
    await el('[data-kin-group=center][data-person-key="san14-candidate-0521"]').waitFor();
    assert.equal(await el('[data-person-key^="clerk-"]').count(),0);
    await el('.kin-canvas [data-person-key="san14-candidate-0526"]').click();
    await el('[data-kin-info]').click();
    assert.equal(await el('[data-lineage-open]').getAttribute('data-lineage-open'),'san14-candidate-0526');
    await el('#back-lineage').click();
    await el('[data-kin-return]').click();
    await el('#back-city-roster').click();
    await el('[data-city-information-officer="520"]').waitFor();
    await page.keyboard.press('Escape');
    console.log(mode,'verified opening preview and city return');
    if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
    else await page.keyboard.press('Escape');
    await page.evaluate(()=>{
     window.kinReads=0;
     const run=window.fetch;
     window.fetch=function(url,...args){
      if(String(url).includes('/api/lineage?'))window.kinReads++;
      return run.call(this,url,...args);
     };
    });
    await el('#load').click();
    await el('#save-file').setInputFiles(path.resolve(out+'family.json'));
    await el('#save-file').waitFor({state:'hidden',timeout:55000});
    await el('#city-jump').selectOption('wei');
    await el('.city-roster-summary summary').click();
    await el('#city-roster-520').click();
    await shot('entry');
    const button=el('[data-lineage-open]');
    assert.equal(await button.getAttribute('data-lineage-open'),'san14-candidate-0521');
    const state=()=>page.evaluate(()=>[view.revision,view.game.turn,JSON.stringify(view.game.extension.households)]);
    const before=await state();
    await button.click();
    const current=el('[data-kin-group=center]');
    const kin=key=>el('.kin-canvas [data-person-key="'+key+'"]');
    const name=async k=>{await el('[data-kin-group=center][data-person-key="'+k+'"]').waitFor();};
    await name('san14-candidate-0521');
    console.log(mode,await el('.kin-jumps').innerText(),await current.innerText());
    await shot('tree');
    await kin('historical-lady-ding').click();
    await el('[data-kin-group=center]').click();
    assert.equal(await button.getAttribute('data-lineage-open'),'historical-lady-ding');
    await el('#back-lineage').click();
    await el('[data-kin=back]').click();await name('san14-candidate-0521');
    await kin('@曹嵩').click();
    await name('@曹嵩');
    assert.equal(await el('[data-kin-info]').count(),0);
    await el('[data-kin=back]').click();await name('san14-candidate-0521');

    for(const q of ['#dialog','.kin-controls','.kin-record','body']){
     const over=await el(q).evaluate(e=>e.scrollWidth-e.clientWidth);assert(over<2,q+': '+over);
    }
    await el('[data-kin=down]').click();
    await el('[data-kin=minus]').click();
    await el('[data-kin=plus]').click();
    const child='clerk-000066';
    await kin(child).click();
    await name(child);
    assert.match(await el('.kin-id').innerText(),/13/);
    assert.match(await kin('san14-candidate-0521').innerText(),/父親/);
    assert.match(await kin('san14-candidate-0816').innerText(),/母親/);
    assert.equal(await el('[data-kin-group=up]').count()>=2,true);
    assert.equal(await el('[data-kin-group=siblings]').count()>=2,true);
    await shot('child');
    await el('[data-kin-info]').click();
    assert.equal(await el('.person-profile-head [data-person-age]').innerText(),'13歲');
    await el('#back-lineage').click();await name(child);
    await kin('san14-candidate-0521').click();
    await kin('san14-candidate-0526').click();
    await name('san14-candidate-0526');
    await el('[data-kin-info]').click();
    assert.equal(await button.getAttribute('data-lineage-open'),'san14-candidate-0526');
    await button.click();await name('san14-candidate-0526');
    await el('[data-kin=back]').click();await name('san14-candidate-0521');
    await el('#dialog-language').selectOption('ja');
    await el('#dialog-title').filter({hasText:'家系図'}).waitFor();
    await shot('ja');
    await el('[data-kin-return]').click();
    assert.equal(await button.getAttribute('data-lineage-open'),'san14-candidate-0521');
    await button.click();await name('san14-candidate-0521');
    await el('[data-kin-return]').click();
    await el('#dialog [data-cancel]').click();
    await page.evaluate(()=>showPerson(520));
    await button.click();await name('san14-candidate-0521');
    const reads=await page.evaluate(()=>window.kinReads);
    assert.equal(reads,1);
    assert.deepEqual(await state(),before);
    console.log('verified',mode,'pending reads',reads,'errors',errors);
   }catch(e){await shot('failed');throw e;}
   finally{await page.close();}
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
