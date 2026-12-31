// Only run on an isolated local server. This starts disposable campaigns.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const port=process.argv[2]||'18947';
const dir='build/realm47/';
async function run(browser,locale,skin,width,height){
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
 const el=s=>page.locator(s),errors=[],result={locale,skin,width,height,errors};
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.setDefaultTimeout(30000);
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
 try{
 await page.goto('http://127.0.0.1:'+port+'/#'+skin);
 await el('#game-loading-start:enabled').click({timeout:90000});
 await el('#scenario').waitFor({timeout:65000});
 if(await el('#cancel-setup').isVisible())await el('#cancel-setup').click();
 else await page.keyboard.press('Escape');
 const init=await page.evaluate(async()=>command('new',{...newCampaignRules(true),scenario:'mainland208-10',faction:'wei',seed:2026}));
 assert(init);
 await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
  await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
 },{noWaitAfter:true});
 const origin=await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='xihe';render();return selectedCity;});
 const posts=[],reads=[];
 page.on('request',request=>{
  if(request.url().includes('/api/command'))posts.push(request.postDataJSON());
  if(request.url().includes('/api/map-military'))reads.push(request.url().split('?').pop());
 });
 if(locale==='ja'){
  await el('#strategy-open').click();
  await el('#strategy [data-tab]').first().waitFor();
  await el('[data-realm-open]').click();
 }else await el('#realm-open').click();
 const ui=s=>el('#realm-office '+s);
 const ready=async()=>ui('tbody tr').first().waitFor();
 await ready();
 await page.screenshot({path:dir+locale+'.png'});
 const area=k=>ui('[data-area="'+k+'"]').click();
 const tab=k=>ui('[data-table="'+k+'"]').click();
 const pick=key=>ui('tr[data-city="'+key+'"] [data-select]').first().click();
 const check=async()=>{
  const measures=await page.evaluate(()=>{
   const host=document.querySelector('#realm-office'),panel=host.querySelector('.realm-scroll');
   return [host.scrollWidth-host.clientWidth,dialog.scrollWidth-dialog.clientWidth,panel.clientHeight];
  });
  assert(measures[0]<=1&&measures[1]<=1&&measures[2]>100,JSON.stringify(measures));
 };
 const snapshot=city=>page.evaluate(id=>{
  const v=view,c=v.game.cities[id],a=v.catalog;
  return {gold:c.gold,grain:c.grain,reserves:c.reserves,governor:a.treasury.cities[id].governor,
   policy:a.strategic_granary.cities[id].rotation.policy,level:v.game.extension.strategy_council.industry.towns[id].level,
   books:GameCommandBooks.row(v).remaining};
 },city);
 const finished=async n=>{
  await page.waitForFunction(n=>!busy&&!document.querySelector('#realm-office')?.inert&&document.querySelector('#realm-office tbody tr')&&document.querySelector('#realm-status').textContent.includes(n+' / '),n,{timeout:30000});
 };
 const issue=async(selector,n=1,confirm=true)=>{
  const before=posts.length;
  await ui(selector).first().click();
  if(confirm)for(let i=0;i<n;i++)await el('#order-confirm-accept').click();
  await finished(n);
  assert.equal(posts.length,before+n);
 };
 const first=await snapshot(origin);
 result.officers=await ui('tbody tr').count();
 for(const key of ['personnel','finance','works','development','military','trade']){
  await area(key);await check();
  const tabs=await ui('[data-table]').evaluateAll(els=>els.map(e=>e.dataset.table));
  for(const k of tabs){
   await tab(k);await check();
   const name=await ui('[data-select]').first().innerText();
   await ui('[data-search]').fill(name);
   assert(await ui('tbody tr').count());
   await ui('[data-search]').fill('');
   await ui('thead button').last().click();
   await ui('[data-dir]').click();
   await ui('[data-field]').selectOption('');
  }
 }
 await area('personnel');await tab('officers');
 await ui('[data-sort=age]').click();
 const ages=await ui('tbody tr td:nth-child(4)').allTextContents();
 assert.deepEqual(ages,ages.slice().sort((a,b)=>+a-+b));
 await ui('[data-field]').selectOption('');
 await ui('[data-search]').fill('no-result-999');
 assert.equal(await ui('.realm-dock button').count(),0);
 await ui('[data-search]').fill('');
 assert.equal(posts.length,0);assert.equal(new Set(reads).size,reads.length);
 result.readsBeforeOrders=reads.length;
 await tab('candidates');
 const candidate=await ui('tr[aria-selected=true] [data-select]').innerText();
 await ui('[data-go=hire]').click();
 assert((await el('#recruit-person option:checked').innerText()).includes(candidate));
 await el('[data-back-realm]').click();await ready();await tab('officers');
 const other=locale==='ja'?'zh-Hant':'ja';
 for(const lang of [other,locale]){
  await el('#dialog-language').selectOption(lang);await ready();
  assert.equal(await el('#dialog-language').inputValue(),lang);
 }
 assert.equal(posts.length,0);
 assert.equal(reads.length,result.readsBeforeOrders);

 await pick('jingzhao');
 await ui('[data-go=move]').click();
 assert.equal(await el('input[name=transfer-officer]:checked').first().inputValue(),'2');
 await el('[data-back-realm]').click();await ready();
 assert.equal(await ui('tr[aria-selected=true]').getAttribute('data-city'),'jingzhao');
 await ui('[data-reward]').fill('35');
 await ui('[data-kind=reward_officer]').first().click();
 await el('#order-confirm-cancel').click();
 await finished(0);assert.equal(posts.length,0);
 const start=await snapshot('jingzhao');
 await issue('[data-kind=set_governor]',1,false);
 const after=await snapshot('jingzhao');assert.equal(after.governor,2);assert.equal(after.books,start.books);
 await ui('[data-reward]').fill('35');
 await issue('[data-kind=reward_officer]');
 assert.equal((await snapshot('jingzhao')).gold,start.gold-35);
 await area('finance');await tab('grain');await pick('jingzhao');
 await ui('[data-policy]').selectOption('reserve');
 await issue('[data-kind=grain_policy]',1,false);
 assert.equal((await snapshot('jingzhao')).policy,'reserve');
 await area('works');await pick('yingchuan');
 const pre=await snapshot('yingchuan');
 await issue('[data-issue]');
 const post=await snapshot('yingchuan');
 assert.equal(pre.gold-post.gold,198);assert.equal(pre.grain-post.grain,1350);
 await area('development');
 const cities=await ui('tr:has([data-mark]:enabled)').evaluateAll(els=>els.map(e=>e.dataset.city).filter(key=>key!=='xihe').slice(0,2));
 assert.equal(cities.length,2);
 for(const key of cities)await ui('tr[data-city="'+key+'"] [data-mark]').check();
 await issue('[data-batch]',2);
 assert.deepEqual(posts.slice(-2).map(p=>p.payload.city),cities);
 await area('military');await tab('military');await pick('jingzhao');
 const old=await snapshot('jingzhao');
 await issue('[data-kind=recruit]');
 const army=await snapshot('jingzhao');
 assert.equal(army.gold,old.gold-20);assert.equal(army.grain,old.grain-300);assert.equal(army.reserves,old.reserves+100);
 await area('trade');await tab('trade');await pick('jingzhao');
 await issue('[data-issue]');
 assert.equal((await snapshot('jingzhao')).level,old.level+1);
 await tab('market');await ui('[data-sort=quote]').click();await ui('[data-sort=quote]').click();
 await ui('tr:not([data-city=xihe]) [data-select]').first().click();
 await issue('[data-issue]');
 await ui('[data-go=exchange]').click();await el('#strategy [data-contracts]').waitFor({state:'attached'});
 await el('[data-back-realm]').click();await ready();
 const end=await snapshot(origin);
 assert.deepEqual(end,{...first,books:first.books-7});
 assert.equal(posts.length,9);
 result.commands=posts.map(p=>[p.kind,p.payload.city,p.payload.op||p.payload.action||'']);
 result.booksSpent=first.books-end.books;
 result.originUnchanged=true;
 await area('development');
 await ui('[data-plan]').selectOption('develop_town');
 const firstTwo=ui('tr:not([data-city=xihe]) [data-mark]:enabled');
 await firstTwo.nth(0).check();await firstTwo.nth(1).check();
 await ui('[data-batch]').click();
 await el('#order-confirm-accept').click();await el('#order-confirm-cancel').click();await finished(1);
 assert.equal(posts.length,10);
 assert.equal(posts.at(-1).kind,'develop_town');
 assert.equal((await snapshot(origin)).books,end.books-1);
 result.partialBatch={confirmed:1,cancelled:1};
 await area('military');await tab('military');await pick('jingzhao');
 await page.evaluate(()=>{view={...view,revision:view.revision+1};});
 await ui('[data-kind=recruit]').click();
 assert(!await el('#order-confirm-accept').isVisible());
 assert.equal(posts.length,10);
 assert(await el('#realm-status').innerText());
 result.staleBlocked=true;
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify(result));
 }catch(e){
  await page.screenshot({path:dir+'error.png'});
  console.error(await page.evaluate(()=>[document.querySelector('dialog[open]')?.innerText?.slice(-360),document.querySelector('#notice')?.textContent,view?.game?.phase,view?.catalog?.scenario_id]));
  throw e;
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  await run(browser,'ja','court',1440,900);
  await run(browser,'zh-Hant','oil',390,844);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
