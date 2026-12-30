'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const base=new URL(process.argv[2]||'http://127.0.0.1:18843/');
assert.ok(['127.0.0.1','localhost'].includes(base.hostname));
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage({viewport:{width:390,height:844},reducedMotion:'reduce'});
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
  await preset('stable');
  assert.equal(await el('#realm-support').inputValue(),'off');
  await preset('custom');
  assert.equal(await el('#realm-support').inputValue(),'local');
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
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({browser:browser.version(),overflow,version,config:cfg,errors},null,2));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
