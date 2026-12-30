'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  for(const locale of ['zh-Hant','ja']){
   const errors=[];
   const page=await browser.newPage({viewport:{width:1440,height:950},reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
   const el=q=>page.locator(q);
   await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
   try{
    await page.goto(process.env.TAX_URL);
    await el('#game-loading-start:enabled').click({timeout:135000});
    await page.waitForFunction(()=>!!setupPreview&&!busy,null,{timeout:70000});
    await el('#scenario').selectOption('mainland234-02');
    await el('#full-world').setChecked(true);
    await el('input[name=faction][value=shu]').check();
    await el('.setup-options > summary').click();
    assert.notEqual(await el('#farm-mode').inputValue(),'25');
    await el('#farm-mode').selectOption('25');
    await el('#seed').evaluate(node=>{node.value='18402';});
    await el('#begin').click();
    await el('#map-topics').waitFor({timeout:85000});
    const modal=el('#event-dialog');
    await modal.waitFor({state:'visible',timeout:3500}).catch(()=>{});
    for(let i=0;i<8&&await modal.isVisible();i++){
     for(const key of ['history-back','history-close','skip','next']){
      const b=modal.locator('[data-event-'+key+']');
      if(await b.isVisible()){await b.click();break;}
     }
    }
    await modal.waitFor({state:'hidden',timeout:9000});
    await el('#city-jump').selectOption('shujun');
    await el('#strategy-open').click();
    await revealCouncilTab(el('#strategy [data-tab="food"]'));
    await el('#strategy [data-tab="food"]').click();
    const panel=el('[data-grain-flow]');
    await panel.waitFor({timeout:10000});
    assert.equal(await page.evaluate(()=>view.game.extension.fiscal_balance),4);
    const first=await panel.innerText();
    assert.match(first,locale==='ja'?/冬の救済/:/冬賑/);
    assert.match(first,/民間加工/);
    assert.match(first,locale==='ja'?/市場への返済支援/:/協還市欠/);
    assert.match(first,locale==='ja'?/7月から2月/:/七月至二月/);
    for(const width of [1440,430]){
     await page.setViewportSize({width,height:1030});
     await panel.scrollIntoViewIfNeeded();
     assert(await panel.evaluate(n=>n.scrollWidth<=n.clientWidth+1&&n.getBoundingClientRect().width<=window.innerWidth));
     await panel.screenshot({path:'build/grain-security/'+locale+width+'.jpg',quality:90});
    }
    await revealCouncilTab(el('#strategy [data-tab="industry"]'));
    await el('#strategy [data-tab="industry"]').click();
    await el('.mine-works').waitFor({timeout:10000});
    await revealCouncilTab(el('#strategy [data-tab="taxation"]'));
    await el('#strategy [data-tab="taxation"]').click();
    await el('[data-settlement]').waitFor();
    assert.match(await el('[data-settlement]').innerText(),locale==='ja'?/工事用食糧/:/工程口糧/);
    await revealCouncilTab(el('#strategy [data-tab="food"]'));
    await el('#strategy [data-tab="food"]').click();
    assert.equal(first,await panel.innerText());
    assert.equal(await page.evaluate(()=>view.game.turn),1);
    assert.deepEqual(errors,[]);
    console.log(locale, first, '1440 / 430 OK');
   }catch(e){
    console.error(errors,(await el('body').innerText()).slice(-400));
    await page.screenshot({path:'build/grain-security/failed.jpg'});
    throw e;
   }finally{await page.close();}
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
