'use strict';
// Run against an isolated local game/serve.py. Starts a new game.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const base=new URL(process.argv[2]||'http://127.0.0.1:18841/');
const out=process.argv[3]||'build/oil-ui/campaign';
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
  for(let i=0;i<10&&await event.isVisible();i++){
   if(i===0){
    await event.locator('.event-scene').evaluate(e=>e.decode());
    for(const [width,height] of [[1440,920],[390,844],[320,690]]){
     await page.setViewportSize({width,height});
     await shot('event-'+width);
     const frame=await event.evaluate(dialog=>{
      const box=s=>dialog.querySelector(s).getBoundingClientRect();
      const canvas=box('.event-panorama'),image=box('.event-scene'),caption=box('.event-overlay');
      return {paint:Math.min(canvas.height,image.height),overlap:canvas.bottom-caption.top,
       overflow:dialog.scrollWidth-dialog.clientWidth,footer:box('.event-footer').bottom};
     });
     report['event'+width]=frame;
     assert.ok(frame.paint>90&&frame.overlap<=1&&frame.overflow<=1&&frame.footer<=height+1,JSON.stringify(frame));
    }
    await page.setViewportSize({width:1440,height:920});
   }
   for(const key of ['history-back','history-close','skip','next']){
    const next=event.locator('[data-event-'+key+']');
    if(await next.isVisible()){await next.click();break;}
   }
  }
  await event.waitFor({state:'hidden'});
  await find('#city-jump').selectOption('shujun');
  await shot('city');
  const rev=await page.evaluate(()=>view.revision);
  const toggle=find('#map-interface');
  await toggle.click();
  assert.equal(await toggle.getAttribute('aria-checked'),'false');
  await toggle.click();
  assert.equal(await toggle.getAttribute('aria-checked'),'true');
  const topic=async t=>find('#map-topics [data-topic='+t+']').click();
  await topic('resources');
  const filter=find('#resource-filter');
  for(const value of ['minerals','workshop','shipwright','brocade']){
   await filter.selectOption(value);
   await page.evaluate(()=>mapNavigation.focus(1051,470,6));
   await shot(value);
   const selector=value==='minerals'?'[data-mine] .oil-icon use':'#mineral-marks > .oil-icon use';
   const n=await find(selector).count();
   report[value]=n;
   assert.ok(n>0,value);
   const types=await find(selector).evaluateAll(icons=>[...new Set(icons.map(i=>i.getAttribute('href')))].sort());
   report[value+'Symbols']=types;
   if(value==='workshop')assert.deepEqual(types,['#oil-forge','#oil-salt','#oil-spice','#oil-stable','#oil-tea','#oil-timber','#oil-weaving']);
   if(value==='shipwright')assert.deepEqual(types,['#oil-shipyard']);
   if(value==='brocade')assert.deepEqual(types,['#oil-weaving']);
   assert.equal(await find(selector).first().evaluate(e=>getComputedStyle(e).pointerEvents),'none');
   const count=await find('[data-mine]').count();
   await toggle.click();
   assert.equal(await find(selector).first().evaluate(e=>!!e.getClientRects().length),false);
   assert.equal(await find('[data-mine]').count(),count);
   await toggle.click();
   assert.equal(await filter.inputValue(),value);
  }
  await topic('army');
  await find('#stage[data-army=ready]').waitFor();
  report.armies=await find('#army-marks .oil-icon').count();
  assert.ok(report.armies>0);
  await shot('army');
  await topic('realm');
  await find('#strategy-open').click();
  await find('#strategy [data-tab=front]').waitFor();
  await shot('council');
  await find('#strategy [data-group=trade]').click();
  await find('#strategy [data-tab=exchange]').click();
  const market=find('#strategy .commerce-quote');

  report.quotes={};
  for(const [good,direction] of [['tools','buy'],['tools','sell'],['grain','buy']]){
   await market.locator('select[name=good]').selectOption(good);
   await market.locator('select[name=direction]').selectOption(direction);
   const result=page.waitForResponse(r=>r.url().includes('/api/industry?')&&r.url().includes('direction='+direction));
   await market.locator('[data-inquire]').click();
   const {offers}=await (await result).json();
   report.quotes[good+'-'+direction]=offers.length;
   await market.locator('[data-inquire]:enabled').waitFor();
   assert.equal(await market.locator('select[name=bid] option').count(),offers.length);
   if(good==='grain')await shot('cargo');
  }
  assert.equal(await page.evaluate(()=>view.revision),rev);
  assert.deepEqual(report.commands,['new']);
  assert.deepEqual(report.errors,[]);
 }catch(e){await shot('failure');throw e;}
 finally{
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify(report,null,2)+'\n');
  await browser.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
