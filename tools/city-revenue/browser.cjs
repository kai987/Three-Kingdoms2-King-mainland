'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const dir='build/city-revenue/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const errors=[];
 try{
  for(const locale of ['zh-Hant','ja']){
   const page=await browser.newPage({viewport:{width:1440,height:930},reducedMotion:'reduce'});
   const el=q=>page.locator(q);
   page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
   page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
   await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),locale);
   try{
    await page.goto(process.env.REVENUE_URL||'http://127.0.0.1:8976/');
    await el('#game-loading-start:enabled').click({timeout:125000});
    await page.waitForFunction(()=>!!setupPreview&&!busy,null,{timeout:70000});
    await el('#scenario').selectOption('mainland208-10');
    await el('#full-world').setChecked(true);
    await el('input[name=faction][value=wu]').check();
    await el('.setup-options > summary').click();
    await el('#farm-mode').selectOption('16');
    assert.equal(await el('#field-area').inputValue(),'on');
    await el('#seed').evaluate(node=>{node.value='18402';});
    await el('#begin').click();
    await el('#map-topics').waitFor({timeout:70000});
    const modal=el('#event-dialog');
    await modal.waitFor({state:'visible',timeout:12000});
    for(let i=0;i<8&&await modal.isVisible();i++){
     for(const key of ['history-back','history-close','skip','next']){
      const b=modal.locator('[data-event-'+key+']');
      if(await b.isVisible()){await b.click();break;}
     }
    }
    await modal.waitFor({state:'hidden',timeout:6000});
    page.setDefaultTimeout(8000);
    console.log(locale,await page.evaluate(()=>[view.game.turn,view.game.extension.food?.stage,selectedCity]));
    await el('#city-jump').selectOption('wujun');
    await el('#city-command-tab-city').click();
    await el('#city-development').click();
    assert.deepEqual(await el('#development-kind option').evaluateAll(opts=>opts.map(o=>o.value)),['develop_land','develop_population']);
    await el('#dialog [data-cancel]').click();
    await el('#strategy-open').click();
    await revealCouncilTab(el('#strategy [data-tab="revenue"]'));
    await el('#strategy [data-tab="revenue"]').click();
    const panel=el('#strategy');
    const table=el('[data-revenue]');
    await table.waitFor();
    await el('[name=cityGood]').selectOption('silk');
    const snapshot=()=>page.evaluate(()=>{
     const game=view.game,r=game.extension.city_revenue.cities.wujun,c=view.catalog.city_development.cities.wujun;
     return [game.cities.wujun.gold,game.extension.strategy_council.industry.towns.wujun.stock.silk,r.current.local,c.income.gold,r.used];
    });
    const a=await snapshot();
    await el('[data-order=city_market]').click();
    await el('#order-confirm-accept').click();
    await page.waitForFunction(()=>view.game.extension.city_revenue.cities.wujun.used===1);
    await table.waitFor();
    const b=await snapshot();
    assert.deepEqual(b,[a[0]+20,a[1]-1,20,a[3],1]);
    console.log(locale,a,b);
    await panel.locator('section').screenshot({path:dir+locale+'.jpg',quality:86});
    await page.setViewportSize({width:430,height:830});
    assert(await table.evaluate(el=>el.clientWidth<=el.parentElement.clientWidth+1));
    await panel.locator('section').screenshot({path:dir+locale+'-small.jpg',quality:86});
    await revealCouncilTab(el('#strategy [data-tab="industry"]'));
    await el('#strategy [data-tab="industry"]').click();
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
