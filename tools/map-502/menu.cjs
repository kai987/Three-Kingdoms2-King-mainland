'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const root='http://127.0.0.1:'+(process.env.GAME_PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='build/m502/';
async function visit(b,mobile){
 const device=mobile?'mobile':'desktop';
 const p=await b.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:900},hasTouch:mobile,isMobile:mobile,reducedMotion:'reduce'});
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await p.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await p.goto(root+'#red-fleet');
 await p.click('#game-loading-start',{timeout:140000});
 await p.waitForSelector('.court-chapter');
 const groups=await p.evaluate(()=>[...document.querySelectorAll('.court-volume')].map((el,i)=>{
   const list=[...el.querySelectorAll('button')].map(btn=>btn.dataset.chapter);
   const fields=[...document.querySelectorAll('#scenario optgroup')[i].children].map(o=>o.value);
   const data=view.catalog.scenarios.filter(r=>!!r.main_scenario?.fictional===!!i);
   data.sort((a,b)=>a.year-b.year||a.month-b.month||a.id.localeCompare(b.id));
   return {label:el.querySelector('.court-volume-heading').innerText,fields,list,expected:data.map(r=>r.id)};
 }));
 assert.deepEqual(groups.map(g=>g.list.length),[24,6]);
 for(const g of groups){
  assert.deepEqual(g.list,g.fields);assert.deepEqual(g.list,g.expected);
  console.log(device,g.label,g.list.join(' '));
 }
 const shot=async name=>{
  if(mobile)await p.locator('.court-chapters').scrollIntoViewIfNeeded();
  await p.waitForTimeout(600);
  await p.screenshot({path:out+device+'-'+name+'.jpg',quality:91});
 };
 await shot('history');
 const sel=p.locator('#scenario');
 await sel.selectOption('mainland197-07');
 await p.waitForSelector('[data-chapter=mainland197-07][aria-pressed=true]');
 await shot('groups');
 const id='mainland210-11';
 const card=p.locator('[data-chapter='+id+']');
 await card.scrollIntoViewIfNeeded();
 if(mobile)await card.tap();else await card.click();
 await p.waitForFunction(id=>document.querySelector('#scenario').value===id,id);
 assert.equal(await card.getAttribute('aria-pressed'),'true');
 await shot('alternate');
 const banner=p.locator('#scenario-cover');
 assert.match(await banner.locator('img').getAttribute('src'),/history\/210-11\.webp/);
 await banner.click();
 const large=p.locator('img.scenario-art-full');
 await large.evaluate(el=>el.decode());
 assert.deepEqual(await large.evaluate(el=>[el.naturalWidth,el.naturalHeight]),[3840,2160]);
 await p.screenshot({path:out+device+'-cover.jpg',quality:91});
 await p.locator('#dialog [data-cancel]').last().click();
 await sel.selectOption('mainland279-11');
 await p.waitForSelector('[data-chapter=mainland279-11][aria-pressed=true]');
 assert.deepEqual(errors,[]);
 console.log(device,'history → alternate → 210-11 → 4K → history. errors',errors);
 await p.close();
}
(async()=>{
 const b=await chromium.launch();
 try{for(const m of [false,true])await visit(b,m)}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1;});
