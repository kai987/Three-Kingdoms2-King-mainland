'use strict';
const revealCouncilTab=require('../../tests/council_navigation.cjs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const dir='build/food-stages/';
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
    await page.goto(process.env.FOOD_URL||'http://127.0.0.1:8974/');
    await el('#game-loading-start:enabled').click({timeout:125000});
    await page.waitForFunction(()=>!!setupPreview&&!busy,null,{timeout:70000});
    await el('#scenario').selectOption('mainland208-10');
    await el('#full-world').setChecked(true);
    await el('input[name=faction][value=wu]').check();
    await el('.setup-options > summary').click();
    await el('#farm-mode').selectOption('15');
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
    await el('#strategy-open').click();
    await revealCouncilTab(el('#strategy [data-tab="food"]'));
    await el('#strategy [data-tab="food"]').click();
    const panel=el('#strategy');
    assert.equal(await panel.locator('.food-flow tr').count(),6);
    const flow=el('.food-flow');
    await flow.screenshot({path:dir+locale+'.jpg',quality:90});
    await el('[name=foodMethod]').selectOption('brine');
    await el('[data-order=food_method]').click();
    await page.waitForFunction(()=>view.game.extension.food?.cities.wujun.method==='brine');
    await el('[data-order=food_landing]').click();
    await el('#order-confirm-accept').click();
    await page.waitForFunction(()=>view.game.extension.food?.cities.wujun.level===1);
    await el('#strategy [data-tab="food"]').waitFor();
    await page.setViewportSize({width:430,height:830});
    await flow.waitFor();
    assert(await flow.evaluate(table=>table.clientWidth<=table.parentElement.clientWidth+1));
    await flow.screenshot({path:dir+locale+'-small.jpg',quality:90});
    await page.setViewportSize({width:1440,height:930});
    await revealCouncilTab(el('#strategy [data-tab="exchange"]'));
    await el('#strategy [data-tab="exchange"]').click();
    await el('#strategy [name=good]').selectOption('dried_fish');
    await el('#strategy [data-inquire]').click();
    await el('#strategy [data-inquire]:enabled').waitFor();
    await el('#dialog [data-cancel]').click();
    await el('#map-topics [data-topic=resources]').click();
    await el('#topic-index').click();
    for(const good of ['cereals','meat','fish','river_fish','sea_fish','chicken','waterfowl','hill_chicken','mixed_fowl']){
     await el('#commerce-filter').selectOption(good);
     const count=await el('#map-topic-list [data-locate]').count();
     console.log(locale,good,count);assert(count>0);
    }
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
