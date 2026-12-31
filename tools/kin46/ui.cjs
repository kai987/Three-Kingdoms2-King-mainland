// Run against an isolated game/serve.py instance, never the player's session.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const [file1,file2,phase='after',port='18947']=process.argv.slice(2);
const plan=require('../../docs/verification/kin46/plan.json');
const before=phase==='before';
const hash=file=>crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex');
async function load(page,turn){
 const file=turn===159?file1:file2;
 assert.equal(hash(file),plan.fixtures['turn'+turn]);
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles(file);
 await page.waitForFunction(n=>!busy&&view?.game?.turn===n&&!dialog.open,turn);
}
async function run(browser,locale,skin,width,height){
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
 const errors=[],report={phase,locale,skin,width,height,errors};
 page.on('pageerror',e=>errors.push(e.message));
 const el=s=>page.locator(s);
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
 await page.goto('http://127.0.0.1:'+port+'/#'+skin);
 await el('#game-loading-start:enabled').click({timeout:90000});
 await el('#scenario').waitFor({timeout:65000});
 if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
 else await page.keyboard.press('Escape');
 await load(page,159);
 await page.evaluate(()=>showPerson(951));
 await el('[data-lineage-open]').click();
 await el('.kin-canvas [data-person-key="clerk-000394"]').click();
 const sibling=el('.kin-canvas [data-kin-group=siblings][data-person-key="clerk-000490"]');
 await sibling.waitFor();
 report.siblings=await el('[data-kin-group=siblings]').count();
 report.motherGroups=await el('.kin-sib-mother').count();
 const shot=name=>page.screenshot({path:'build/kin46/'+skin+'-'+name+'.jpg',quality:92});
 const field=n=>el('.family-arrange [name='+n+']');
 const pick=(side,key)=>el('[data-match-list='+side+'] [data-pick="'+key+'"]');
 const submit=el('[data-order=marry]');
 const snapshot=()=>page.evaluate(()=>{
  const g=view.game,book=g.extension.command_books.factions[g.player];
  return {revision:view.revision,used:book.used,orders:book.orders.length,marriages:g.extension.households.couples.length,
   gold:Object.fromEntries(Object.entries(g.cities).filter(([,c])=>c.owner===g.player).map(([k,c])=>[k,c.gold]))};
 });
 const verifyWidth=async()=>{
  const issues=await el('.match-picker,.match-scroll,.match-line,.council-content').evaluateAll(list=>list.filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className));
  assert.deepEqual(issues,[]);
 };
 if(!before){
  await shot('tree');
  assert.equal(report.motherGroups,2);
  assert.match(await sibling.getAttribute('aria-description'),/糜氏/);
  assert.equal(await el('.kin-canvas [data-kin-group=siblings][aria-description$="糜氏"]').count(),5);
  assert.equal(await el('.kin-canvas [data-kin-group=siblings][aria-description$="甘氏"]').count(),4);
  const cards=el('.kin-canvas [data-person-key]');
  const ids=await cards.evaluateAll(es=>es.map(e=>e.dataset.personKey));
  assert.equal(new Set(ids).size,ids.length);
  for(const [i,mother] of ['糜氏','甘氏'].entries()){
   await el('[data-kin-siblings="'+i+'"]').click();
   const caption=el('.kin-sib-mother').nth(i);
   assert.match(await caption.innerText(),new RegExp(mother));
   assert.ok(await caption.evaluate(e=>{
    const a=e.getBoundingClientRect(),p=e.closest('.kin-paper').getBoundingClientRect();
    return a.left>=p.left&&a.right<=p.right&&a.top>=p.top&&a.bottom<=p.bottom;
   }));
  }
  await el('.kin-sib-mother').nth(1).click();
  assert.match(await el('.kin-canvas [aria-current=true]').innerText(),/甘氏/);
  await el('[data-kin=back]').click();
  assert.match(await el('.kin-canvas [aria-current=true]').innerText(),/劉[德徳]英/);
 }
 await page.evaluate(()=>dialog.close());
 if(!before){
  const initial=await snapshot();
  await page.evaluate(()=>openCouncilAt('dunhuang','family'));
  await el('.family-arrange').waitFor();
  assert.equal(await field('first').locator('option').count(),27);
  assert.equal(await pick('first',765).count(),0);
  assert.equal(await pick('first','clerk-000529').count(),0);
  await verifyWidth();
  const search=el('[data-match-list=first] input');
  await search.fill(await page.evaluate(()=>GameI18n.t(cityName('tianshui'))));
  assert.equal(await field('first').locator('option').count(),7);
  await pick('first',258).click();
  assert.ok(await submit.isDisabled());
  await search.fill('xxx');
  assert.equal(await field('first').inputValue(),'');
  assert.ok(await submit.isDisabled());
  await search.fill('');
  await el('[data-match-list=first] .match-bar select').selectOption('1');
  const scores=await el('[data-match-list=first] [data-pick]').evaluateAll(es=>es.map(e=>Number(e.children[3].textContent)));
  assert.deepEqual(scores,[...scores].sort((a,b)=>b-a));
  await pick('first',473).click();
  await pick('second',1253).click();
  assert.equal(await field('second').inputValue(),'1253');
  await verifyWidth();
  await shot('internal');
  assert.ok(await submit.isEnabled());
  assert.match(await el('[data-family-seat]').innerText(),/安定/);
  const seat=el('[name=change-city]');
  await seat.selectOption('tianshui');
  assert.equal(await el('[data-fee="0"]:enabled').count(),2);
  await submit.click();
  assert.match(await el('#order-confirm-message').innerText(),/安定/);
  await el('#order-confirm-cancel').click();
  await el('.family-arrange').waitFor();
  assert.equal(await field('first').inputValue(),'473');
  assert.equal(await field('second').inputValue(),'1253');
  assert.deepEqual(await snapshot(),initial);
  await submit.click();
  await el('#order-confirm-accept').click();
  await page.waitForFunction(r=>!busy&&view.revision>r,initial.revision);
  const after=await snapshot();
  const expected={...initial.gold,anding:initial.gold.anding-40};
  assert.deepEqual(after.gold,expected);
  assert.equal(after.marriages,initial.marriages+1);
  assert.equal(after.used,initial.used+1);
  assert.equal(after.orders,initial.orders+1);
  report.remoteOrder={origin:'anding',delta:after.gold.anding-initial.gold.anding,books:after.used-initial.used};
  await el('.family-arrange').waitFor();
  assert.equal(await pick('first',473).count(),0);
  assert.equal(await pick('first',1253).count(),0);
  await page.evaluate(()=>dialog.close());
 }
 await load(page,237);
 await page.evaluate(()=>openCouncilAt('qiao','family',true));
 await el('.family-arrange').waitFor();
 await field('method').selectOption('internal');
 report.initiators=await field('first').evaluate(s=>s.options.length);
 report.remote=await field('first').locator('option[value="146"]').count();
 report.visibleRows=await el('[data-match-list=first] [data-pick]').count();
 if(before){
  assert.equal(report.remote,0);
  assert.equal(report.motherGroups,0);
 }else{
  assert.equal(report.remote,1);
  assert.equal(report.initiators,15);
  assert.equal(report.visibleRows,15);
  const initial=await snapshot();
  const payer=el('[name=change-city]');
  await payer.selectOption('xiapi');
  assert.equal(await el('[data-fee="100"]:disabled').count(),2);
  assert.equal(await el('[data-fee="50"]:enabled').count(),2);
  await payer.selectOption('qiao');
  assert.equal(await el('[data-fee="100"]:enabled').count(),2);
  const city=el('[name=bond-city]');
  await city.selectOption('xiapi');
  assert.equal(await el('[name=bond-a] option[value="146"]').count(),1);
  assert.equal(await el('[name=bond-a] option[value="951"]').count(),0);
  await el('[data-order=bond_action][data-op=visit]').click();
  assert.match(await el('#order-confirm-message').innerText(),/下邳/);
  await el('#order-confirm-cancel').click();
  await field('method').selectOption('seek');
  await pick('first',146).click();
  assert.ok(await submit.isDisabled());
  assert.ok(await el('[data-partners]').isHidden());
  await field('method').selectOption('treaty');
  await pick('second',564).click();
  const cells=(side,key)=>pick(side,key).evaluate(e=>[...e.children].slice(1).map(c=>Number(c.textContent)));
  assert.deepEqual(await cells('first',146),[44,94,97,75,63,94]);
  assert.deepEqual(await cells('second',564),[13,67,80,57,56,80,50]);
  await verifyWidth();
  await shot('treaty');
  assert.ok(await submit.isDisabled());
  await field('union').selectOption('secondary');
  await pick('first',951).click();
  await pick('second',564).click();
  await field('offer-direction').selectOption('receive');
  assert.match(await el('[data-score]').innerText(),/100%/);
  assert.ok(await submit.isEnabled());
  assert.deepEqual(await snapshot(),initial);
 }
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify(report));
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  await run(browser,'ja','court',1440,900);
  await run(browser,'zh-Hant','oil',390,844);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
