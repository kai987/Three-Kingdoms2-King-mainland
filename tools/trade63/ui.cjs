'use strict';
// Use the real command, map hit, offer and confirmation flow on localhost.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const url = new URL(process.argv[2]||'http://127.0.0.1:18973/');
assert.equal(url.hostname,'127.0.0.1');
url.hash='trade63';
const out='build/trade63';
async function exercise(browser,mobile) {
 const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:900},
   hasTouch:mobile,isMobile:mobile,reducedMotion:'reduce'});
 const errors=[],mode=mobile?'mobile':'desktop';
 page.setDefaultTimeout(90000);
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),mobile?'ja':'zh-Hant');
 const el=s=>page.locator(s);
 try {
  assert.ok((await page.goto(url.href)).ok());
  await el('#game-loading-start:enabled').click();
  await el('#scenario').selectOption('mainland234-02');
  await el('#full-world').setChecked(true);
  await el('input[name=faction][value=shu]').check();
  await el('#begin').click();
  await page.waitForFunction(()=>view?.game?.player==='shu'&&!busy&&!setupPreview);
  const start=await page.evaluate(()=>[view.revision,view.game.extension.strategy_council.industry.market?.version]);
  assert.equal(start[1],1);
  for(let k=0;k<6;k++){
   const skip=el('[data-event-skip]:visible,[data-event-next]:visible').first();
   if(!await skip.isVisible())break;
   await skip.click();
  }
  console.log(mode,'opening',start);
  await el('#map-topics [data-topic=resources]').click();
  await el('#resource-filter').selectOption('workshop');
  const pin=el('[data-workshop=badong]').first();
  await pin.evaluate(e=>mapNavigation.focus(e.transform.baseVal.getItem(0).matrix.e,e.transform.baseVal.getItem(0).matrix.f,18));
  await pin.locator('.mine-symbol').click();
  const panel=el('dialog.site-market');
  await panel.locator('select[name=home]').selectOption('badong');
  await panel.locator('select[name=item]').selectOption('silk');
  await panel.locator('select[name=months]').selectOption('3');
  await panel.locator('[name=sell]').click();
  const quote=el('.commerce-quote');
  const options=quote.locator('[name=bid] option');
  await options.first().waitFor({state:'attached'});
  const offers=await options.allTextContents();
  const prices=offers.map(x=>Number(x.match(/(?:資金\s*)?(\d+)/)[1]));
  assert.ok(offers.length>1 && prices.every((n,i)=>!i||prices[i-1]>=n));
  assert.equal(await quote.locator('[name=months]').inputValue(),'3');
  for(let i=0;i<offers.length;i++){
   await quote.locator('[name=bid]').selectOption(String(i));
   if((await quote.locator('[data-terms]').innerText()).split('→').length>2)break;
  }
  const terms=await quote.locator('[data-terms]').innerText();
  assert.match(terms,/\d+%/);
  assert.ok(terms.split('→').length>2);
  assert.equal(start[0],await page.evaluate(()=>view.revision));
  const size=await quote.evaluate(q=>[q.scrollWidth,q.clientWidth]);
  assert.ok(size[0]<=size[1]+2);
  const confirm=quote.locator('[data-order=shipOrder]');
  await confirm.scrollIntoViewIfNeeded();
  await page.screenshot({path:out+'/'+mode+'.jpg',quality:90});
  await confirm.click();
  await el('#order-confirm-accept').click();
  await page.waitForFunction(()=>!busy&&view.game.extension.strategy_council.industry.contracts?.length===1);
  const order=await page.evaluate(()=>{
   const {orders,contracts}=view.game.extension.strategy_council.industry;
   return [orders.at(-1).cargo[0].legs.length,contracts.at(-1).months,orders.at(-1).target];
  });
  assert.ok(order[0]>1 && order[1]===3);
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({mode,offers:offers.length,prices,size,order,terms,errors}));
 }catch(err){
  console.log(mode,errors,await page.evaluate(()=>[...document.querySelectorAll('dialog[open]')].map(e=>[e.id,e.innerText.slice(0,160)])));
  await page.screenshot({path:out+'/'+mode+'-error.jpg'});
  throw err;
 }finally{await page.close()}
}
(async()=>{fs.mkdirSync(out,{recursive:true});const browser=await chromium.launch();
 try{await exercise(browser,false);await exercise(browser,true)}finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
