'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root='build/s28';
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
  await el('#family-mode').selectOption('on');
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
  const data=()=>page.evaluate(()=>({main:view.catalog.civil_staff.candidates.main.map(p=>p.id),
   used:view.catalog.command_books.factions[view.game.player].used,revision:view.revision,
   gold:view.game.cities[window.poolCity].gold}));
  result.player=await page.evaluate(()=>{
   window.poolCity=Object.values(view.game.cities).find(c=>c.owner===view.game.player&&c.gold>=120).id;
   showCivilStaff(window.poolCity);
   return view.game.player;
  });
  assert.equal(result.player,"han");
  await el('#staff-pool').click();
  result.title=await el('#dialog h2').first().innerText();
  const before=await data();
  const target=before.main[0];
  const action=(name,key)=>el('[data-pool-action="'+name+'"][data-key="'+key+'"]');
  await action('marry',target).click();
  await el('#staff-pool-cancel').click();
  await action('refresh',target).click();
  assert.match(await el('#order-confirm-message').innerText(),/60/);
  await el('#order-confirm-accept').click();
  await page.waitForFunction(rev=>!busy&&view.revision>rev,before.revision);
  await skip();
  const after=await data();
  assert.equal(before.gold-after.gold,60);
  assert.equal(after.used-before.used,1);
  assert.deepEqual(after.main.slice(0,-1),before.main.slice(1));
  assert(!after.main.includes(target));
  await action('drop',after.main[0]).click();
  await el('#staff-pool-confirm').click();
  await page.waitForFunction(rev=>!busy&&view.revision>rev,after.revision);
  const end=await data();
  assert.deepEqual(end.main,after.main.slice(1));
  assert.equal(end.gold,after.gold);
  assert.equal(end.used,after.used);
  const bride=await page.evaluate(()=>view.catalog.civil_staff.candidates.main.find(p=>p.gender==='female').id);
  await action('marry',bride).click();
  await el("#staff-pair").waitFor();
  assert(await el('#staff-pair option').count()>0);
  await el('#staff-pool-confirm').click();
  assert.match(await el('#order-confirm-message').innerText(),/40/);
  await el('#order-confirm-accept').click();
  await page.waitForFunction(rev=>!busy&&view.revision>rev,end.revision);
  await skip();
  const family=await data();
  assert.equal(family.used,end.used+1);
  assert.deepEqual(family.main,end.main.filter(id=>id!==bride));
  assert(await page.evaluate(id=>Object.values(view.catalog.civil_staff.people).some(p=>p.id===id&&p.discharge==='local'&&!p.working),bride));
  const recruit=family.main[0];
  await action('hire',recruit).click();
  assert.match(await el('#order-confirm-message').innerText(),/60/);
  await el('#order-confirm-accept').click();
  await page.waitForFunction(rev=>!busy&&view.revision>rev,family.revision);
  const paid=await data();
  assert.equal(paid.used,family.used+1);
  assert.equal(paid.gold,family.gold-60);
  assert.deepEqual(paid.main,family.main.slice(1));
  assert(await page.evaluate(id=>view.game.cities[window.poolCity].roster.officer_ids.includes(id),recruit));
  result.changes=[before,after,end,family,paid];
  assert.deepEqual(result.errors,[]);
  console.log(locale,result.title,'OK');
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
