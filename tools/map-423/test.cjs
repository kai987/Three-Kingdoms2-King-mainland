'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const data=process.env.REQUIRE_425?require('../../build/m425/public/national.json'):process.env.REQUIRE_424?require('../../build/m424/public/national.json'):require('../../build/m423/public/national.json');
const root='http://127.0.0.1:'+(process.env.PORT||18986)+'/';
async function check(browser,mobile){
 const p=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1360,height:830},isMobile:mobile,hasTouch:mobile});
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(!r.ok()&&r.status()>=400)errors.push(r.url())});
 await p.goto(root+'#national/20810/20810/qinling');
 await p.waitForSelector('#quick423');
 const info=async label=>assert((await p.innerText('#record')).includes(label),label);
 const go=async label=>p.locator('#quick423').getByText(label).click();
 const shot=async n=>{
  await p.waitForFunction(()=>document.querySelector('#guide').textContent.includes('精查格网'));
  await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.screenshot({path:'build/m423/'+n+(mobile?'-phone':'')+'.png'});
 };
 await info('秦岭三道');
 await shot('秦岭三道');
 for(const i of data.valleys){
  const r=data.roads[i];
  await p.locator('#record [data-pick="r'+i+'"]').click();
  await info(r.valley);await info('最高 '+r.peak);
  assert.equal(await p.locator('#record svg').count(),1);
  await go('秦岭三道');
 }
 for(const s of ['玄菟港','吕宋港']){
  await go(s);
  for(const text of ['陆侧港址','靠船点','接港路','原泊位'])await info(text);
  await shot(s);
 }
 await go('淮口津渡');await info('2 条道路');
 await info('甲岸');await info('乙岸');await shot('淮口津渡');
 await p.locator('#record [data-pick^="r"]').first().click();
 await info('津口 132');
 await p.locator('#item').selectOption('ford132');
 await p.reload();await p.waitForSelector('#quick423');await info('津口 132');
 await p.locator('#type').selectOption('ferry');
 assert.equal(await p.locator('#item option').count(),process.env.REQUIRE_424?189:138);
 for(const e of data.epochs){
  await p.selectOption('#epoch',String(e.date));
  const ids=await p.locator('#item option').evaluateAll(opts=>opts.map(o=>o.value).filter(id=>id.startsWith('ford')).sort());
  assert.deepEqual(ids,e.fords);
 }
 await p.selectOption('#epoch','20810');
 await p.selectOption('#work','23809');
 assert.equal(await p.locator('#item option').count(),process.env.REQUIRE_425?192:process.env.REQUIRE_424?191:140);
 assert.deepEqual(errors,[]);
 console.log(mobile?'mobile':'desktop','3 valley profiles, 2 ports, shared landings, direct links, 30 dated ferry lists and 238 opening OK');
 await p.close();
}
(async()=>{const b=await chromium.launch();try{for(const m of [false,true])await check(b,m)}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
