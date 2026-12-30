'use strict';
// Run against a disposable game/serve.py session. This test creates new games.
const {chromium}=require('../browser-tests/node_modules/playwright');
const reveal=require('../../tests/council_navigation.cjs');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const out=process.argv[3]||'build/council-25';
const base=new URL(process.argv[2]||'http://127.0.0.1:18826/');
assert.ok(['127.0.0.1','localhost'].includes(base.hostname));
fs.mkdirSync(out,{recursive:true});

async function run(browser,width,height,locale,mode,theme){
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
 const name=[width,locale,mode,theme].join('-');
 const report={name,browser:browser.version(),tabs:[],commands:[],errors:[],quotes:0};
 const el=s=>page.locator(s);
 const shot=async key=>{
  await page.evaluate(()=>document.fonts.ready);
  await page.screenshot({path:path.join(out,name+'-'+key+'.jpg'),quality:92,animations:'disabled'});
 };
 const check=async selector=>{
  const excess=await el(selector).evaluate(e=>e.scrollWidth-e.clientWidth);
  assert.ok(excess<=1,selector+' overflow '+excess);
 };
 let config;
 page.setDefaultTimeout(12000);
 page.on('pageerror',e=>report.errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')report.errors.push(m.text().slice(0,140));});
 page.on('response',r=>{if(r.status()>=400)report.errors.push([r.status(),r.url()]);});
 page.on('request',r=>{
  const url=new URL(r.url());
  if(url.pathname==='/api/industry')report.quotes++;
  if(url.pathname==='/api/command'){
   const {kind,payload}=r.postDataJSON();
   report.commands.push(kind);
   if(kind==='new')config=payload;
  }
 });
 try{
  console.log('Start',name);
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto(base.href+(theme==='oil'?'#oil':''));
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').waitFor({timeout:50000});
  assert.equal(await el('html').getAttribute('data-interface'),theme);
  assert.equal(await el('#farm-mode').inputValue(),'0');
  await el('#scenario').selectOption('mainland234-02');
  await el('#full-world').setChecked(true);
  await el('input[name=faction][value=shu]').check();
  await el('#campaign-rules').scrollIntoViewIfNeeded();
  await check('.setup-fields');
  await shot('setup');
  await el('#campaign-rules').click();
  const preset=k=>el('[data-rules-preset='+k+']');
  assert.equal(await preset('stable').getAttribute('aria-pressed'),'true');
  for(const style of [theme==='oil'?'court':'oil',theme]){
   await el('#rule-picker [data-interface-choice='+style+']').click();
   assert.equal(await el('html').getAttribute('data-interface'),style);
  }
  await preset('custom').click();
  await el('#farm-mode').selectOption('28');
  await el('#realm-support').selectOption('civic');
  assert.ok(await el('#family-mode').isDisabled());
  assert.ok(await el('#field-area').isDisabled());
  await preset('stable').click();
  assert.equal(await el('#family-mode').inputValue(),'off');
  assert.equal(await el('#field-area').inputValue(),'off');
  await preset('custom').click();
  assert.equal(await el('#farm-mode').inputValue(),'28');
  assert.equal(await el('#realm-support').inputValue(),'civic');
  await check('.edition-body');
  await shot('custom');
  await preset(mode).click();
  await check('.edition-body');
  await shot('rules');
  await el('#rule-picker footer button').click();
  await el('#rule-picker').waitFor({state:'detached'});
  assert.equal(await el('.setup-options #farm-mode').count(),1);
  await el('#begin').click();
  await el('#map-topics').waitFor({timeout:90000});
  assert.ok(config?.terrain_march);
  assert.equal(config.seed,2026);
  assert.equal(config.operational_rules,mode==='full'?24:undefined);
  assert.equal(config.officer_bonds,mode==='full'?true:undefined);
  assert.equal(config.farmland,mode==='full'?true:undefined);
  assert.ok(!config.civic_affairs&&!config.realm_support);
  report.config=config;
  const modal=el('#event-dialog');
  await page.waitForTimeout(650);
  for(let i=0;i<10&&await modal.isVisible();i++){
   for(const key of ['history-back','history-close','skip','next']){
    const next=modal.locator('[data-event-'+key+']');
    if(await next.isVisible()){await next.click();break;}
   }
  }
  await modal.waitFor({state:'hidden'});
  await el('#city-jump').selectOption('shujun');
  await el('#strategy-open').scrollIntoViewIfNeeded();
  await shot('map');
  await el('#strategy-open').click();
  const nav=key=>el('#strategy [data-tab='+key+']');
  const enter=async key=>{
   const item=nav(key);
   await reveal(item);await item.click();
   assert.equal(await item.getAttribute('aria-pressed'),'true');
   assert.equal(await item.evaluate(e=>document.activeElement===e),true);
  };
  await nav('front').waitFor({timeout:30000});
  assert.equal(await el('.council-groups button').count(),5);
  await check('#strategy');await check('.council-content');
  await shot('front');
  const revision=await page.evaluate(()=>view.revision);
  if(mode==='full'){
   assert.match(await el('.strategy-stats').innerText(),/57\s*旬\s*7/);
   await el('.council-content [data-jump=granary]').click();
   await el('[data-granary-back]').click();
   await nav('front').waitFor();
   await el('.council-content [data-jump=local]').click();
   assert.equal(await el('#facility-tab-market').getAttribute('aria-selected'),'true');
   await el('.dialog-actions [data-cancel]').click();
   await nav('front').waitFor();
   await el('[data-order=buy-grain]').click();
   await el('[data-pick-bid]').first().waitFor();
   assert.equal(report.quotes,1);
   assert.equal(await el('[name=good]').inputValue(),'grain');
   assert.equal(await el('[name=sort]').inputValue(),'fast');
   assert.equal(await el('[data-pick-bid]').count(),2);
   assert.equal(await el('[data-bids] [data-jump=granary]').count(),1);
   assert.equal(await el('[data-bids] [data-jump=local]').count(),1);
   await check('.council-content');
   await el('[data-pick-bid]').last().click();
   await el('[data-terms]').scrollIntoViewIfNeeded();
   await shot('grain');
   await el('[name=qty]').selectOption('3');
   await el('[name=sort]').selectOption('cheap');
   assert.ok(await el('[data-order=shipOrder]').isDisabled());
   await el('[data-inquire]').click();
   await el('[name=bid]').waitFor();
   await nav('exchange').focus();await page.keyboard.press('Enter');
   assert.ok(await nav('exchange').evaluate(e=>e===document.activeElement));
   assert.equal(await el('[name=bid]').count(),1);
   await enter('food');
   const food=await el('.council-content').innerText();
   assert.match(food,/5,217/);assert.match(food,/5,237/);assert.match(food,/57\s*旬\s*7/);
   assert.deepEqual(await el('.food-flow td').evaluateAll(cells=>cells.filter(td=>{
    if(!/^[0-9,]+$/.test(td.innerText.trim()))return false;
    const range=document.createRange();range.selectNodeContents(td);
    return new Set(Array.from(range.getClientRects(),r=>r.top)).size>1;
   }).map(e=>e.innerText)),[]);
   await shot('food');
   await enter('exchange');
   const draft=async()=>el('.commerce-quote select').evaluateAll(v=>v.filter(e=>['good','direction','qty','sort'].includes(e.name)).map(e=>e.value));
   assert.deepEqual(await draft(),['buy','grain','3','cheap']);
   assert.equal(await el('[name=bid]').count(),0);
   assert.ok(await el('[data-order=shipOrder]').isDisabled());
   await el('#dialog-language').selectOption(locale==='ja'?'zh-Hant':'ja');
   assert.deepEqual(await draft(),['buy','grain','3','cheap']);
   await el('#dialog-language').selectOption(locale);
   await el('nav [data-jump=regional]').click();
   await el('.dialog-actions [data-cancel]').click();
   await nav('exchange').waitFor();
   assert.deepEqual(await draft(),['buy','grain','3','cheap']);
   assert.equal(report.quotes,2);
   if(width===1440){
    const peer=await page.evaluate(()=>Object.keys(view.game.cities).find(id=>
     id!=='shujun'&&view.game.cities[id].owner===view.game.player));
    for(const city of [peer,'shujun']){
     await el('#dialog .dialog-actions [data-cancel]').click();
     await el('#city-jump').selectOption(city);
     await el('#strategy-open').click();await nav('front').waitFor();
     await enter('exchange');
     assert.deepEqual(await draft(),['buy','grain','3','cheap']);
     assert.ok(await el('[data-order=shipOrder]').isDisabled());
     assert.equal(await el('[name=bid]').count(),0);
    }
    report.peer=peer;
   }
  }
  for(const key of await el('#strategy [data-tab]').evaluateAll(nodes=>nodes.map(n=>n.dataset.tab))){
   await enter(key);await check('.council-content');await check('#strategy');
   assert.ok(await el('.council-content').innerText());
   report.tabs.push(key);
   if(key==='construction')await shot('works');
  }
  assert.equal(await page.evaluate(()=>view.revision),revision);
  assert.deepEqual(report.commands,['new']);
  if(width===1440){
   // Test a real order only in the disposable desktop session.
   const state=()=>page.evaluate(()=>{
    const {game,catalog}=view,p=game.extension.strategy_council.industry;
    return {gold:game.cities.shujun.gold,stock:game.cities.shujun.grain,
     orders:p.orders.map(o=>o.id),next:p.next,books:catalog.command_books.factions[game.player].remaining};
   });
   const before=await state();
   await enter('front');await el('[data-order=buy-grain]').click();
   await el('[data-pick-bid]').first().waitFor();
   await el('[name=qty]').selectOption('1');
   await el('[data-inquire]').click();await el('[data-pick-bid]').first().click();
   const ship=el('[data-order=shipOrder]');
   await ship.click();await el('#order-confirm-accept').waitFor();
   const confirm=await el('#order-confirm-message').innerText();
   assert.ok(confirm.includes('#'+before.next),confirm);
   await shot('confirm');
   await el('#order-confirm-cancel').click();
   await ship.waitFor();
   assert.deepEqual(await state(),before);
   assert.deepEqual(report.commands,['new']);
   await ship.click();await el('#order-confirm-accept').click();
   await nav('exchange').waitFor({timeout:35000});
   const sent=await state();
   assert.deepEqual(sent.orders,[...before.orders,before.next]);
   assert.equal(sent.books,before.books-1);assert.equal(sent.gold,before.gold-2);
   assert.equal(sent.stock,before.stock);
   assert.deepEqual(report.commands,['new','strategy']);
   await enter('front');
   assert.match(await el('.strategy-stats').innerText(),/100/);
   await el('#dialog .dialog-actions [data-cancel]').click();
   await Promise.all([page.waitForEvent('download'),el('#save').click()]);
   await el('#load').click();await el('#load-local').click();
   await el('#dialog').waitFor({state:'hidden',timeout:35000});
   assert.deepEqual(await state(),sent);
   report.order={before,confirm,sent,loaded:true};
  }
  assert.deepEqual(report.errors,[]);
  report.pass=true;
 }catch(e){
  report.failure=e.message;await shot('failure');throw e;
 }finally{
  fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify(report,null,2)+'\n');
  console.log(name,report.pass||report.failure,report.tabs.length,report.errors.slice(0,2));
  await page.close();
 }
}
(async()=>{
 const browser=await chromium.launch();
 try{
  for(const plan of [[1440,900,'zh-Hant','full','oil'],[390,844,'zh-Hant','full','oil'],[320,700,'ja','full','oil'],[1024,768,'zh-Hant','stable','court']]){
   if(!process.argv[4]||process.argv[4]===String(plan[0]))await run(browser,...plan);
  }
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
