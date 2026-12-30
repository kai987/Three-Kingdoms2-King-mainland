'use strict';
// Run against an isolated local game/serve.py. Starts a new game.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const base=new URL(process.argv[2]||'http://127.0.0.1:18841/');
const out=process.argv[3]||'build/granary-resilience/probe';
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
  await page.evaluate(()=>facilitiesInterface().open('shujun',{section:'civic'}));
  await find('#facility-civic-granary').click();
  const work=find('#facility-warehouse-work');
  await work.waitFor();
  const details=()=>page.evaluate(()=>view.catalog.facilities.cities.shujun.granary.safety);
  report.before=await details();
  assert.equal(report.before.work,'fortify');
  assert.equal(report.before.can_service,true);
  const select=find('#facility-warehouse-choice');
  await select.selectOption('expand');
  assert.match(await find('#facility-total').innerText(),/400/);
  await select.selectOption('fortify');
  assert.match(await find('#facility-total').innerText(),/100/);
  for(const [width,height] of [[1440,920],[390,844]]){
   await page.setViewportSize({width,height});
   await find('.warehouse-safety').evaluate(el=>el.scrollIntoView({block:'center'}));
   await shot('warehouse-'+width);
   const over=await work.evaluate(b=>{const d=b.closest('dialog');return d.scrollWidth-d.clientWidth;});
   report['overflow'+width]=over;
   assert.ok(over<=1);
  }
  await work.click();
  const accept=find('#order-confirm-accept');
  await accept.waitFor();
  assert.match(await accept.evaluate(b=>b.closest('dialog').innerText),/加固官倉/);
  await accept.click();
  await page.waitForFunction(()=>view.catalog.facilities.cities.shujun.granary.safety.fort===1);
  report.after=await details();
  assert.ok(report.after.busy);
  assert.deepEqual(report.errors,[]);
  fs.writeFileSync(path.join(out,'ui.json'),JSON.stringify(report,null,2)+'\n');
  console.log('Warehouse work confirmed');
 }catch(e){
  console.error(e,report);
  await shot('failed');
  throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
