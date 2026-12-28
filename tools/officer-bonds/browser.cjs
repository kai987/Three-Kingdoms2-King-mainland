'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root='build/s30';
async function test(browser,locale){
 const page=await browser.newPage({viewport:{width:1280,height:860},reducedMotion:'reduce'});
 const el=s=>page.locator(s),result={locale,errors:[]};
 page.setDefaultTimeout(150000);
 page.on('pageerror',e=>result.errors.push(e.message));
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto('http://127.0.0.1:'+process.argv[2]+'/');
  await el('#game-loading-start:enabled').click();
  await el('#scenario').waitFor();
  await el('#farm-mode').evaluate(e=>e.closest('details').open=true);
  await el('#farm-mode').selectOption('29');
  await el('#family-mode').selectOption("social");
  await el('input[name=faction][value=han]').evaluate(e=>e.click());
  await el('#seed').evaluate(e=>e.closest('details').open=true);
  await el('#seed').fill('20810');
  await el('#begin').click();
  await el('#scenario').waitFor({state:'hidden'});
  await page.waitForFunction(()=>view?.game && !busy);
  page.setDefaultTimeout(20000);
  async function skip(){
   const events=el('#event-dialog[open]');
   for(let i=0;i<15&&await events.isVisible();i++){
    const skip=events.locator('[data-event-skip]');
    if(await skip.isVisible())await skip.click();
    else await events.locator('[data-event-next]').click();
   }
  }
  await el('#event-dialog[open]').waitFor();
  await skip();
  const snapshot=()=>page.evaluate(()=>({
   gold:view.game.cities.chenliu.gold,used:view.catalog.command_books.factions[view.game.player].used,
   revision:view.revision,edges:Object.keys(view.game.extension.households.social.edges).length
  }));
  await page.evaluate(()=>openCouncilAt('chenliu','family'));
  const first=el('[name=bond-a]'),second=el('[name=bond-b]');
  const op=key=>el('[data-order=bond_action][data-op="'+key+'"]');
  await first.waitFor();
  result.before=await snapshot();
  const training=await page.evaluate(()=>{
   const pick=document.querySelector('[name=bond-a]');
   const ids=[...pick.options].map(x=>x.value);
   const map=view.game.officers;
   const edges=Object.values(view.game.extension.households.social.edges);
   for(const a of ids)for(const b of ids){
    if(map[a].profile.intellect>=map[b].profile.intellect+10&&
       !edges.some(e=>[String(e.a),String(e.b)].includes(a)&&[String(e.a),String(e.b)].includes(b)))return [a,b];
   }
  });
  assert(training);
  await first.selectOption(training[0]);
  await second.selectOption(training[1]);
  result.preview=await el('[data-bond-score]').innerText();
  assert(await op('mentor').isEnabled());
  assert(!await op('sworn').isEnabled());
  await op('mentor').click();
  result.confirm=await el('#order-confirm-message').innerText();
  assert(result.confirm.includes('30'));
  await el('#order-confirm-accept').click();
  await page.waitForFunction(r=>!busy&&view.revision>r,result.before.revision);
  await skip();
  await first.waitFor();
  result.after=await snapshot();
  assert.equal(result.before.gold-result.after.gold,30);
  assert.equal(result.after.used-result.before.used,1);
  assert.equal(result.after.edges-result.before.edges,1);
  await el('[name=bond-filter]').selectOption(training[1]);
  result.mentor=await el('.bond-list li:visible').allTextContents();
  assert(result.mentor.some(v=>v.includes(locale==='ja'?'師弟':'師徒')&&v.includes('60')));
  assert.equal(await first.locator('option[value="'+training[0]+'"]').count(),0);
  await op('gift').click();
  await el('#order-confirm-cancel').click();
  assert.deepEqual(await snapshot(),result.after);
  await page.evaluate(()=>openCouncilAt('chenliu','family'));
  await el('#strategy [name=method]').selectOption('seek');
  await el('#strategy [data-order=marry]').click();
  await el('#order-confirm-accept').click();
  await page.waitForFunction(r=>!busy&&view.revision>r,result.after.revision);
  await skip();
  result.family=await el('[data-family] summary').first().innerText();
  assert(result.family.includes(locale==='ja'?'親密度':'親善'));
  assert(/%|出産予定|預計出生/.test(result.family));
  assert(!/NaN|undefined/.test(result.family));
  assert.deepEqual(result.errors,[]);
  console.log(locale,'social opening, mentoring, filter, costs, gift cancellation and family projection OK');
 }catch(e){
  result.failure=e.message;console.error(locale,e.stack,await el('dialog[open]').allInnerTexts().then(s=>s.join(' ').slice(-300)));
  process.exitCode=1;await page.screenshot({path:root+'/'+locale+'-failure.jpg'});
 }finally{
  fs.writeFileSync(root+'/'+locale+'.json',JSON.stringify(result,null,2)+'\n');await page.close();
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{for(const locale of ['zh-Hant','ja'])await test(browser,locale);}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
