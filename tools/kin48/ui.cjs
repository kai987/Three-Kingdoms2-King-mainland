// Only run on an isolated local server. This starts disposable campaigns.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const port=process.argv[2]||'18947';
const dir='build/kin48/';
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
 const init=await page.evaluate(async()=>command('new',{...newCampaignRules(true),scenario:'mainland208-10',faction:'shu',seed:2026}));
 assert(init);
 await page.addLocatorHandler(el('#event-dialog[open]'),async()=>{
  await page.evaluate(()=>(document.querySelector('#event-dialog [data-event-skip]')||document.querySelector('#event-dialog[open] [data-event-next]'))?.click());
 },{noWaitAfter:true});
 const origin=await page.evaluate(()=>{setupPreview=null;if(dialog.open)dialog.close();selectedCity='jiangxia';render();return selectedCity;});
 const posts=[];
 page.on('request',r=>{if(r.url().includes('/api/command'))posts.push(r.postDataJSON());});
 await page.evaluate(()=>openCouncilAt('jiangxia','family'));
 const field=k=>el('#strategy [name="'+k+'"]');
 await field('method').waitFor();
 await field('method').selectOption('seek');
 await field('bond-city').selectOption(origin);
 const a=locale==='ja'?'999':'439',b=locale==='ja'?'119':'98';
 await field('bond-a').selectOption(a);
 await field('bond-b').selectOption(b);
 const adopt=el('#strategy [data-op=adopt]');
 const list=el('[data-match-list=first]');
 await list.locator('.match-bar select').selectOption({index:2});
 const before=await field('first').inputValue();
 result.switches=[];
 for(const lang of [locale==='ja'?'zh-Hant':'ja',locale]){
  await el('#dialog-language').selectOption(lang);
  const menu=await field('method').locator('option:checked').innerText();
  const rule=await el('[data-family-hint]').innerText();
  const title=await adopt.innerText();
  assert((await el('[data-bond-score]').innerText()).includes(lang==='ja'?'年齢差は問いません':'不限年齡差'));
  const details=await el('#strategy .council-content').textContent();
  assert(details.includes(lang==='ja'?'忠誠が5':'忠誠 +5'));
  assert(!details.includes('undefined'));
  const table=el('#strategy .fertility-rates');
  await table.evaluate(table=>table.closest('details').open=true);
  const checked=await table.evaluate(table=>({
   rows:[...table.tBodies[0].rows].map(r=>[...r.cells].map(c=>c.textContent)),
   fits:table.getBoundingClientRect().width<=table.parentElement.clientWidth+1
  }));
  assert(checked.fits);
  assert.equal(checked.rows.length,8);
  assert.deepEqual(checked.rows[1],[lang==='ja'?'16–19歳':'16–19歲','22.5%','11%']);
  assert.deepEqual(checked.rows.at(-1),[lang==='ja'?'45歳以上':'45歲以上','1.5%','55.25%']);
  result.rates=checked.rows;
  result.switches.push({lang,menu,rule,title});
  assert(menu.includes(lang==='ja'?'配偶者探し':'隨機招親'),menu);
  assert(rule.includes(lang==='ja'?'女性は13～15歳':'女性 13～15 歲'),rule);
  assert.equal(await field('first').inputValue(),before);
  assert.equal(await list.locator('.match-bar select').evaluate(e=>e.selectedIndex),2);
  assert.equal(await field('bond-a').inputValue(),a);
  assert.equal(await field('bond-b').inputValue(),b);
  assert(title.includes(b==='119'?'養女':'養子'),title);
 }
 assert.equal(posts.length,0);
 assert(await adopt.isEnabled());
 const status=()=>page.evaluate(()=>[view.revision,view.game.cities.jiangxia.gold]);
 const [rev,gold]=await status();
 await adopt.click();
 await el('#order-confirm-accept').click();
 await page.waitForFunction(r=>!busy&&view.revision>r,rev);
 assert.equal(posts.length,1);
 result.cost=gold-(await status())[1];assert.equal(result.cost,30);
 result.edge=await page.evaluate(()=>Object.values(view.game.extension.households.social.edges).find(e=>e.kind==='adopt'));
 assert.equal(result.edge.a,+a);assert.equal(result.edge.b,+b);
 result.roles=[];
 for(const [root,other,role] of [[a,b,b==='119'?'養女':'養子'],[b,a,'養父']]){
  const key=await page.evaluate(([id,target])=>{
   showPerson(+id);return view.game.officers[target].person_id;
  },[root,other]);
  await el('[data-lineage-open]').click();
  await el('[data-kin-mode=campaign]').click();
  const target=el('.kin-canvas [data-person-key="'+key+'"]');
  const text=await target.innerText();result.roles.push(text);
  assert(text.includes(role),text);
  await el('[data-kin-mode=history]').click();
  assert.equal(await target.count(),0);
 }
 await page.evaluate(()=>openCouncilAt('jiangxia','family'));
 await field('method').selectOption('seek');
 await field('first').selectOption('967');
 const [next]=await status();
 await el('[data-order=marry]').click();
 await el('#order-confirm-accept').click();
 await page.waitForFunction(r=>!busy&&view.revision>r,next);
 const stats=el('[data-match-stats]').first();
 result.stats=await stats.innerText();
 assert.match(result.stats,/統\s*\d+.*武\s*\d+.*知\s*\d+.*政\s*\d+.*魅\s*\d+/);
 result.age=await page.evaluate(()=>{
  const row=Object.values(view.game.extension.households.matches)[0];
  return (row.start-row.birth)/12;
 });
 assert([13,14,15].includes(result.age));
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
