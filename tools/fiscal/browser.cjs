'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const revised=process.env.TEST_RESERVES==='1';
const dir=revised?'build/reserves/':'build/fiscal/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const errors=[];
 try{
  for(const [locale,stage] of [['zh-Hant',5],['ja',5]]){
   const page=await browser.newPage({viewport:{width:1440,height:930},reducedMotion:'reduce'});
   const el=q=>page.locator(q);
   page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
   page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
   await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),locale);
   try{
    await page.goto(process.env.TAX_URL||'http://127.0.0.1:8977/');
    await el('#game-loading-start:enabled').click({timeout:125000});
    await page.waitForFunction(()=>!!setupPreview&&!busy,null,{timeout:70000});
    await el('#scenario').selectOption('mainland234-02');
    await el('#full-world').setChecked(true);
    await el('input[name=faction][value=shu]').check();
    await el('.setup-options > summary').click();
    await el('#farm-mode').selectOption(revised?'23':'22');
    assert.equal(await el('#field-area').inputValue(),'on');
    await el('#seed').evaluate(node=>{node.value='18402';});
    await el('#begin').click();
    await el('#map-topics').waitFor({timeout:70000});
    const modal=el('#event-dialog');
    await modal.waitFor({state:'visible',timeout:3500}).catch(()=>{});
    for(let i=0;i<8&&await modal.isVisible();i++){
     for(const key of ['history-back','history-close','skip','next']){
      const b=modal.locator('[data-event-'+key+']');
      if(await b.isVisible()){await b.click();break;}
     }
    }
    await modal.waitFor({state:'hidden',timeout:6000});
    page.setDefaultTimeout(8000);
    console.log(locale,await page.evaluate(()=>[view.game.turn,view.game.extension.food?.stage,selectedCity]));
    await el('#city-jump').selectOption('shujun');
    await el('#city-command-tab-city').click();
    await el('#city-development').click();
    assert.deepEqual(await el('#development-kind option').evaluateAll(opts=>opts.map(o=>o.value)),['develop_land','develop_population']);
    await el('#dialog [data-cancel]').click();
    await el('#strategy-open').click();
    await revealCouncilTab(el('#strategy [data-tab="taxation"]'));
    await el('#strategy [data-tab="taxation"]').click();
    const panel=el('#strategy'),table=el('[data-taxation]');
    await table.waitFor();
    assert.equal(await page.evaluate(()=>view.game.extension.fiscal_balance),revised?2:1);
    const kept=await page.evaluate(()=>view.catalog.city_development.cities.shujun.assessment.protected);
    assert(kept.gold>0&&kept.grain>0&&kept.months===3);
    const policy=await el('[data-fiscal]').innerText();
    assert(policy.includes(String(kept.gold))&&policy.includes(String(kept.grain)),policy);
    assert.match(policy,locale==='ja'?/俸給3か月/:/三個月官俸/);
    console.log('protected',kept);
    await el('[name=land]').selectOption('75');
    await el('[name=household]').selectOption('75');
    assert.equal(await el('[name=cloth]').count(),1);
    if(stage>=2){
     await el('[name=cloth]').selectOption('1');
     await el('[name=relief]').selectOption('1');
    }
    await el('[name=service]').selectOption('0');
    assert.equal(await el('[data-service]').count(),1);
    assert.equal(await el('[data-order=adopt_salt]').count(),stage===5?1:0);
    const draft=el('[data-levy] output');
    assert.match(await draft.innerText(),/11069/);
    assert.match(await draft.innerText(),stage>=2?/66/:/96/);
    await el('[name=scope]').selectOption('realm');
    assert.doesNotMatch(await draft.innerText(),/11069/);
    await el('[name=scope]').selectOption('city');
    console.log(locale,stage,await draft.innerText());
    const snapshot=()=>page.evaluate(()=>{
     const r=view.game.extension.taxation.cities.shujun,q=view.catalog.city_development.cities.shujun.assessment;
     return [q.house,q.rebate,q.due,q.cash-q.tax,q.silk,r.reserve,r.policy.relief];
    });
    const a=await snapshot();
    await el('[data-order=levy]').click();
    await el('#order-confirm-accept').click();
    await page.waitForFunction(()=>view.game.extension.taxation.cities.shujun.policy.land===75);
    await table.waitFor();
    const b=await snapshot();
    assert.equal(a[1],0);
    assert.deepEqual(b,stage>=2?[128,550,96,66,1,0,true]:[128,550,96,96,0,0,false]);
    assert(await el('[data-order=levy]').isDisabled());
    console.log(locale,a,b);
    const stem=dir+locale+'-'+(stage+12);
    await page.setViewportSize({width:1440,height:1440});
    await panel.screenshot({path:stem+'.jpg',quality:86});
    await page.setViewportSize({width:430,height:830});
    assert(await table.evaluate(el=>el.clientWidth<=el.parentElement.clientWidth+1));
    await page.setViewportSize({width:430,height:1600});
    await panel.screenshot({path:stem+'-small.jpg',quality:86});
    assert.equal(await el('[name=service]').inputValue(),'0');
    await el('[name=workers]').selectOption('600');
    assert.match(await el('[data-crew]').innerText(),/12.*36/);
    await el('[data-service]').evaluate(n=>n.scrollIntoView({block:'end'}));
    await panel.screenshot({path:stem+'-work.jpg',quality:88});
    const openingGold=await page.evaluate(()=>view.game.cities.shujun.gold);
    await el('[data-order=repair_district]').click();
    await el('#order-confirm-accept').click();
    await page.waitForFunction(()=>view.game.extension.taxation.cities.shujun.project.workers===600);
    await table.waitFor();
    assert.equal(await page.evaluate(()=>view.catalog.city_development.cities.shujun.assessment.protected.gold),kept.gold+(revised?0:36));
    if(revised){
     const receipt=await el('[data-settlement]').innerText();
     assert.match(receipt,/36.*金/);
     assert.equal(await page.evaluate(()=>view.game.cities.shujun.gold),openingGold-36);
     await panel.screenshot({path:stem+'-deposit.jpg',quality:88});
    }
    await el('[data-order=cancel_repair]').click();
    await el('#order-confirm-accept').click();
    await page.waitForFunction(()=>!view.game.extension.taxation.cities.shujun.project.workers);
    assert.equal(await page.evaluate(()=>view.catalog.city_development.cities.shujun.assessment.protected.gold),kept.gold);
    if(revised){
     assert.equal(await page.evaluate(()=>view.game.cities.shujun.gold),openingGold);
     assert.equal(await page.evaluate(()=>view.catalog.city_development.cities.shujun.assessment.protected.deposit),0);
    }
    if(stage===5){
     await el('[data-order=adopt_salt]').click();
     await el('#order-confirm-accept').click();
     await page.waitForFunction(()=>view.game.extension.taxation.cities.shujun.edicts.salt==='adopted');
    }
    await revealCouncilTab(el('#strategy [data-tab="revenue"]'));
    await el('#strategy [data-tab="revenue"]').click();
    await el('[data-revenue]').waitFor();
    await revealCouncilTab(el('#strategy [data-tab="exchange"]'));
    await el('#strategy [data-tab="exchange"]').click();
    assert.equal(await page.evaluate(()=>view.game.turn),1);
   }catch(e){
    await page.screenshot({path:dir+'failed.jpg'});
    console.error((await el('body').innerText()).slice(-300),errors);
    throw e;
   }finally{await page.close();}
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
