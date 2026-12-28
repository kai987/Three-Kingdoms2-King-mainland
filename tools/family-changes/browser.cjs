'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const root='build/s29';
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
  const data=()=>page.evaluate(()=>({
   used:view.catalog.command_books.factions[view.game.player].used,revision:view.revision,
   gold:view.game.cities[window.familyCity].gold}));
  result.person=await page.evaluate(async()=>{
   const choices=await GameStrategy.readFamily(view,path=>request(path,undefined,{refreshOnConflict:false}));
   const person=[...choices.values()].find(p=>p.owner===view.game.player&&!p.female&&!p.pool_only&&p.limit>=1&&view.game.cities[p.city].gold>=810);
   if(!person)throw Error('missing eligible husband');
   window.familyCity=person.city;
   return {key:person.key,city:person.city,name:GameI18n.t(person.name)};
  });
  async function accept(before,price){
   const message=await el('#order-confirm-message').innerText();
   assert(message.includes(String(price)),message);
   assert(message.includes(result.person.name),message);
   await el('#order-confirm-accept').click();
   await page.waitForFunction(rev=>!busy&&view.revision>rev,before.revision);
   await skip();
   const after=await data();
   assert.equal(before.gold-after.gold,price);
   assert.equal(after.used-before.used,1);
   result.actions.push({message,before,after});
  }
  result.actions=[];
  for(const secondary of [false,true]){
   const before=await data();
   await page.evaluate(({first,secondary})=>{
    window.setupOrder=command('strategy',{city:window.familyCity,action:'marry',first,second:null,secondary});
   },{first:result.person.key,secondary});
   await accept(before,120);
   await page.evaluate(()=>window.setupOrder);
  }
  await page.evaluate(()=>openCouncilAt(window.familyCity,'family'));
  const op=key=>el('#strategy [data-order="family_change"][data-op="'+key+'"]');
  await op('separate').waitFor();
  assert.equal(await op('promote').count(),0);
  const untouched=await data();
  await op('dismiss').click();
  result.cancelled=await el('#order-confirm-message').innerText();
  assert(result.cancelled.includes('30')&&result.cancelled.includes(locale==='ja'?'側室を解く':'遣妾'));
  await el('#order-confirm-cancel').click();
  assert.deepEqual(await data(),untouched);
  await page.evaluate(()=>openCouncilAt(window.familyCity,'family'));
  for(const [name,price] of [['separate',50],['promote',50],['repudiate',100]]){
   const before=await data();
   await op(name).click();
   await accept(before,price);
   await el('#strategy [data-family]').first().waitFor();
  }
  assert.equal(await el('#strategy [data-order=family_change]').count(),0);
  result.history=await el('#strategy [data-family] summary').allTextContents();
  assert.equal(result.history.length,2);
  const words=locale==='ja'?['協議離婚','正妻に迎える','離縁']:['和離','扶正','休妻'];
  words.forEach((word,i)=>{
   assert(result.actions[i+2].message.includes(word));
   assert(result.history[i?1:0].includes('184年2月 '+word));
  });
  assert(result.actions.at(-1).message.includes('−20'));
  // Use the visible form for remarriage after the two dissolutions.
  const field=key=>el('#strategy .family-arrange [name='+key+']');
  async function arrange(union,method,price){
   await field('union').selectOption(union);
   await field('first').selectOption(String(result.person.key));
   await field('method').selectOption(method);
   const before=await data();
   await el('#strategy [data-order=marry]').click();
   await accept(before,price);
   await field('first').waitFor();
  }
  await arrange('primary','treaty',100);
  await op('break_treaty').waitFor();
  assert.equal(await op('repudiate').count(),0);
  const beforeTreaty=await data();
  await op('break_treaty').click();
  await accept(beforeTreaty,0);
  assert(result.actions.at(-1).message.includes('−10'));
  await arrange('primary','seek',120);
  await arrange('secondary','seek',120);
  const beforeDismiss=await data();
  await op('dismiss').click();
  await accept(beforeDismiss,30);
  await op('separate').waitFor();
  result.finalHistory=await el('#strategy [data-family] summary').allTextContents();
  assert.equal(result.finalHistory.length,5);
  assert(result.finalHistory[2].includes(locale==='ja'?'外交婚の解消':'解除外交聯姻'));
  assert(result.finalHistory[4].includes(locale==='ja'?'側室を解く':'遣妾'));
  assert.equal(await op('dismiss').count(),0);
  assert.deepEqual(result.errors,[]);
  console.log(locale,'all 5 orders, cancellation, remarriages and ledger OK');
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
