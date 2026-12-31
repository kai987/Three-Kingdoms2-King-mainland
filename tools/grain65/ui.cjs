'use strict';
// Launch an actual Shu campaign on localhost and check the city's market ledger.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const url = new URL(process.argv[2]||'http://127.0.0.1:18965/');
assert.equal(url.hostname,'127.0.0.1');
url.hash='';
const out='build/grain65';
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
  assert.equal(start[1],2);
  for(let k=0;k<6;k++){
   const skip=el('[data-event-skip]:visible,[data-event-next]:visible').first();
   if(!await skip.isVisible())break;
   await skip.click();
  }
  console.log(mode,'opening',start);
  await page.evaluate(()=>openCouncilAt('badong','food'));
  const ledger=el('dialog[open] [data-grain-flow]');
  await ledger.waitFor({state:'visible',timeout:15000});
  const detail=await ledger.innerText();
  assert.match(detail,mobile?/備蓄輸送中/:/備荒在途/);
  assert.match(detail,mobile?/民間商隊は自己資金/:/民間商隊自籌貨款/);
  const table=ledger.locator('table').first();
  const incoming=table.locator('tr').nth(1);
  await incoming.evaluate(node=>node.scrollIntoView({block:'center',behavior:'instant'}));
  await incoming.waitFor({state:'visible'});
  assert.ok(await incoming.evaluate(el=>{
   const b=el.getBoundingClientRect();
   return el.contains(document.elementFromPoint(b.left+10,b.top+b.height/2));
  }));
  const size=await table.evaluate(table=>{
   const box=table.getBoundingClientRect();
   return [Math.floor(box.left),Math.ceil(box.right),window.innerWidth];
  });
  assert.ok(size[0]>=0&&size[1]<=size[2]);
  assert.equal(start[0],await page.evaluate(()=>view.revision));
  await page.screenshot({path:out+'/'+mode+'.jpg',quality:90});
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({mode,size,rows:detail.split('\n').slice(0,3),errors}));
 }catch(err){
  console.log(mode,errors,await page.evaluate(()=>[...document.querySelectorAll('dialog[open]')].map(e=>[e.id,e.innerText.slice(0,160)])));
  await page.screenshot({path:out+'/'+mode+'-error.jpg'});
  throw err;
 }finally{await page.close()}
}
(async()=>{fs.mkdirSync(out,{recursive:true});const browser=await chromium.launch();
 try{await exercise(browser,false);await exercise(browser,true)}finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
