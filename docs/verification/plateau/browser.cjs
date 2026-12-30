'use strict';
const {chromium}=require('playwright');
require('node:fs').mkdirSync('build/plateau',{recursive:true});
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const pages=process.argv.includes('--pages');
const server=pages?spawn(process.execPath,['tests/browser_static_server.mjs','build/plateau/web'],
 {env:{...process.env,TK2_STATIC_TEST_PORT:'18937'},stdio:['ignore','pipe','inherit']}):spawn('python3',['-I','-S','-B','game/serve.py','--test-lab','--port','0'],{stdio:['ignore','pipe','inherit']});
let browser,page;
(async()=>{
 const url=await new Promise((resolve,reject)=>{
  server.on('exit',code=>reject(Error('server quit '+code)));
  server.stdout.on('data',data=>{let link=data.toString().match(/http:\/\/127\.0\.0\.1:\d+\//);if(link)resolve(link[0]+(pages?'Three-Kingdoms2-King-mainland/':''));});
 });
 browser=await chromium.launch({channel:'chromium',headless:true});
 page=await browser.newPage({viewport:{width:1920,height:1080}});
 page.setDefaultTimeout(45000);
 await page.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort());
 const errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 const $=s=>page.locator(s);
 page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
 await page.goto(url);
 const art=$('.cover-painting:not(.history-slide)');
 await art.first().waitFor({state:'attached'});
 const covers=await art.evaluateAll(async nodes=>Promise.all(nodes.map(async n=>{
  await n.decode();
  return [n.naturalWidth,n.naturalHeight,new URL(n.src).pathname.split('/loading/').pop()];
 })));
 assert.deepEqual(covers,['river-dusk','winter-beacon','red-fleet','spring-town'].map(name=>[3840,2160,'4k/'+name+'.webp']));
 console.log(covers);
 await $('#cover-switch').click();
 await $('#cover-switch').click();
 await $('#game-loading-start').click();
 await page.setViewportSize({width:1380,height:900});
 await $('#scenario').selectOption('mainland208-10');
 await $('#full-world').check();
 await $('#map-districts').click();
 await page.waitForFunction(()=>document.querySelectorAll('path[data-district]').length===196);
 for(const id of ['huangzhong','liangshao','zhangzhung']){
  await $('input[name=faction][value=realm_'+id+']').check();
  const portrait=$('#setup-summary [data-portrait-person="world-'+id+'-chief"] img');
  await portrait.scrollIntoViewIfNeeded();
  await portrait.evaluate(n=>n.decode());
  assert.equal(await portrait.evaluate(n=>getComputedStyle(n).objectFit),'cover');
  assert.equal(await $('.city-hit[data-city='+id+']').getAttribute('data-owner'),'realm_'+id);
  await $('#city-jump').selectOption(id);
  console.log(id,await $('#district-name').innerText());
 }
 await $('#map-districts').click();
 await $('#begin').click();
 await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
 await $('#event-dialog[open]').waitFor();
 for(let i=0;i<20&&await $('#event-dialog').isVisible();i++){
  const skip=$('#event-dialog [data-event-skip]');await (await skip.count()?skip:$('#event-dialog [data-event-next]')).click();
 }
 await $('#city-jump').selectOption('zhangzhung');
 await $('.city-command-tabs [role=tab]').first().waitFor();
 await $('.city-roster-summary summary').first().click();
 const guard=$('.city-roster-list img[src*="world-zhangzhung-guard"]');
 await guard.scrollIntoViewIfNeeded();
 await guard.evaluate(n=>n.decode());
 assert.deepEqual(errors,[]);
 console.log('Zhangzhung commands and roster passed.');
 if(pages){
  await page.close();
  page=await browser.newPage({viewport:{width:1280,height:720}});
  let intercepted=0;
  await page.route('**/*',route=>{
   const u=route.request().url();
   if(!u.startsWith(url))return route.abort();
   if(u.includes('/refined/river-dusk.webp')){intercepted++;return route.abort();}
   return route.continue();
  });
  await page.goto(url);
  await page.waitForFunction(()=>Array.from(document.querySelectorAll('.cover-painting:not(.history-slide)'))
   .filter(n=>n.naturalWidth>0).length===4);
  const paths=await $('.cover-painting:not(.history-slide)').evaluateAll(ns=>
   ns.map(n=>new URL(n.currentSrc).pathname.split('/loading/')[1]));
  assert.equal(intercepted,1);
  assert.deepEqual(paths,['river-dusk.webp','refined/winter-beacon.webp','refined/red-fleet.webp','refined/spring-town.webp']);
  console.log('Small-screen original fallback passed.');
 }
})().catch(async err=>{
 console.error(err);process.exitCode=1;
 await page?.screenshot({path:'build/plateau/failure.png'});
}).finally(async()=>{await browser?.close();server.kill('SIGINT')});
