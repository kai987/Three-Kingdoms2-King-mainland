'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const base=new URL(process.argv[2]||'http://127.0.0.1:18853/');
assert.ok(['127.0.0.1','localhost'].includes(base.hostname));
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
  page.setDefaultTimeout(90000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  const el=s=>page.locator(s);
  await page.goto(base.href+'#oil');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#scenario').selectOption('mainland234-02');
  await el('#full-world').setChecked(true);
  await el('input[name=faction][value=shu]').check();
  await el('#campaign-rules').click();
  const preset=k=>el('[data-rules-preset='+k+']').click();
  await preset('custom');
  assert.equal(await el('#realm-support').inputValue(),'off');
  await el('#farm-mode').selectOption('30');
  await el('#realm-support').selectOption('local');
  await el('#grain-rotation').selectOption('on');
  await preset('stable');
  assert.equal(await el('#grain-rotation').inputValue(),'off');
  assert.ok(await el('#grain-rotation').isDisabled());
  assert.equal(await el('#realm-support').inputValue(),'off');
  await preset('custom');
  assert.equal(await el('#realm-support').inputValue(),'local');
  assert.equal(await el('#grain-rotation').inputValue(),'on');
  assert.ok(await el('#family-mode').isDisabled());
  assert.equal(await el('#family-mode').inputValue(),'social');
  const overflow=await el('.edition-body').evaluate(e=>e.scrollWidth-e.clientWidth);
  assert.equal(overflow,0);
  await el('#rule-picker footer button').click();
  const response=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/command'&&r.request().postDataJSON().kind==='new');
  await el('#begin').click();
  const reply=await response;
  assert.ok(reply.ok());
  const cfg=reply.request().postDataJSON().payload;
  for(const key of ['realm_support','winter_supply','civic_affairs','adaptive_payroll','local_finance','households','officer_bonds'])
   assert.equal(cfg[key],true,key);
  await el('#map-topics').waitFor({timeout:90000});
  const version=await page.evaluate(()=>view.game.extension.civic_affairs.version);
  assert.equal(version,3);
  assert.equal(cfg.grain_rotation,true);
  await page.waitForFunction(()=>!busy && !setupPreview);

  await page.evaluate(()=>openStrategicGranary('shujun',()=>dialog.close()));

  await el('[data-grain-age]').waitFor();
  const ledger=()=>page.evaluate(()=>view.catalog.strategic_granary.cities.shujun);
  const original=await ledger();
  assert.equal(original.rotation.bands.reduce((a,b)=>a+b,0),original.total);
  assert.equal(original.rotation.policy,'auto');
  await el('[data-grain-age]').scrollIntoViewIfNeeded();
  const excess=await el('[data-grain-age]').evaluate(e=>e.scrollWidth-e.clientWidth);
  assert.equal(excess,0);
  if(process.argv[3])await page.screenshot({path:process.argv[3]});
  for(const policy of ['reserve','sell','manual','auto']){
   await el('#grain-policy select').selectOption(policy);
   const next=page.waitForResponse(r=>new URL(r.url()).pathname==='/api/command'&&r.request().postDataJSON().kind==='grain_policy');
   await el('#grain-policy button').click();
   const post=await next;
   if(!post.ok())throw new Error((await post.text()).slice(0,400));
   console.log('sent',policy,post.request().postDataJSON());
   await page.waitForFunction(()=>!busy,null,{timeout:90000});
   console.log('got', (await ledger()).rotation.policy, await page.evaluate(()=>[view.revision,dialog.open,document.querySelector('#grain-policy select')?.value]));
   assert.equal((await ledger()).rotation.policy,policy);
   assert.equal((await ledger()).total,original.total);
  }
  console.log(JSON.stringify({age:original.rotation,excess}));
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({browser:browser.version(),overflow,version,config:cfg,errors},null,2));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
