'use strict';
// Run against an isolated local game/serve.py. Starts a new game.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const base=new URL(process.argv[2]||'http://127.0.0.1:18841/');
const out=process.argv[3]||'build/estuary/probe';
assert.ok(['localhost','127.0.0.1'].includes(base.hostname));
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch();
 const page=await browser.newPage({viewport:{width:1440,height:920},reducedMotion:'reduce'});
 const report={errors:[],commands:[],screens:[]};
 const find=s=>page.locator(s);
 const shot=async name=>{
  await page.waitForTimeout(450);
  await page.screenshot({path:path.join(out,name+'.jpg'),quality:92});
  report.screens.push(name);
  console.log(name);
 };
 page.on('pageerror',e=>report.errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)report.errors.push([r.status(),r.url()]);});
 page.on('request',r=>{
  if(r.url().includes('/api/command'))report.commands.push(r.postDataJSON().kind);
 });
 try{
  page.setDefaultTimeout(12500);
  await page.goto(base.href+'#oil');
  await find('#game-loading-start:enabled').click({timeout:90000});
  await find('#scenario').selectOption('mainland234-02');
  await find('#full-world').setChecked(true);
  await find('input[name=faction][value=shu]').check();
  await find('#campaign-rules').click();
  await find('[data-rules-preset=full]').click();
  await find('#rule-picker footer button').click();
  await find('#begin').click();
  await find('#map-topics').waitFor({timeout:90000});
  await page.waitForTimeout(750);
  const event=find('#event-dialog');
  for(let i=0;i<20&&await event.isVisible();i++){
   for(const key of ['history-back','history-close','skip','next']){
    const next=event.locator('[data-event-'+key+']');
    if(await next.isVisible()){await next.click();break;}
   }
  }
  await event.waitFor({state:'hidden'});
  await find('#city-jump').selectOption('shujun');
  await find('#map-topics button[data-topic=trade]').click();
  const key=find('#commerce-key');
  await key.locator('[name=trade-city]').selectOption('shujun');
  await key.locator('[data-deal=buy]').click();
  await find('#strategy [name=months]').selectOption('3');
  await find('[data-order=shipOrder]').scrollIntoViewIfNeeded();
  await shot('sign');
  await find('[data-order=shipOrder]').click();
  await find('#order-confirm-accept').waitFor();
  assert.match(await find('#order-confirm-message').innerText(),/個月供貨/);
  await find('#order-confirm-accept').click();
  const pool=()=>view.game.extension.strategy_council.industry;
  await page.waitForFunction(()=>view.game.extension.strategy_council.industry.contracts?.length===1);
  report.contract=await page.evaluate(pool).then(p=>p.contracts[0]);
  const back=find('dialog[open]:has(#strategy) .dialog-actions [data-cancel]');
  await back.first().click();
  await key.locator('#resource-filter').selectOption('transit');
  await find('[data-caravan]').first().waitFor({state:'attached'});
  await page.evaluate(()=>mapNavigation.focus(838,577,9));
  await shot('caravan');
  await find('[data-caravan] .cargo-pin').first().click();
  await find('#map-topic-list[open] .commerce-body [data-locate]').first().waitFor();
  await find('#map-topic-list [data-dismiss]').click();
  await key.locator('[data-deal=contracts]').click();
  await find('[data-order=cancel_supply]').first().click();
  await page.waitForFunction(()=>view.game.extension.strategy_council.industry.contracts.length===0);
  assert.ok((await page.evaluate(pool)).orders.length);
  await back.first().click();
  await page.setViewportSize({width:390,height:844});
  await shot('phone');
  for(const button of await key.locator('[data-deal]').all()){
   const box=await button.boundingBox();
   assert.ok(box.x>=0 && box.x+box.width<=390);
  }
  await key.locator('[name=trade-city]').selectOption('badong');
  await key.locator('[data-deal=sell]').click();
  await find('#strategy [name=good]').selectOption('silk');
  await find('[data-inquire]').click();
  await find('#strategy [name=months]').selectOption('6');
  await find('[data-order=shipOrder]').scrollIntoViewIfNeeded();
  await shot('sale');
  await find('[data-order=shipOrder]').click();
  await find('#order-confirm-accept').waitFor();
  assert.match(await find('#order-confirm-message').innerText(),/個月供貨/);
  await find('#order-confirm-accept').click();
  await page.waitForFunction(()=>view.game.extension.strategy_council.industry.contracts.some(c=>c.sale));
  report.sale=await page.evaluate(pool).then(p=>p.contracts[0]);
  assert.deepEqual(report.errors,[]);
  fs.writeFileSync(path.join(out,'ui.json'),JSON.stringify(report,null,2)+'\n');
 }catch(e){
  console.error(e,report);
  await shot('failed');
  throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
