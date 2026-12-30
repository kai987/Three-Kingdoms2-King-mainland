'use strict';
const {chromium}=require('playwright');
require('node:fs').mkdirSync('build/history21',{recursive:true});
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const pages=process.argv.includes('--pages');
const server=pages?spawn(process.execPath,['tests/browser_static_server.mjs','build/history21/web'],
 {env:{...process.env,TK2_STATIC_TEST_PORT:'18946'},stdio:['ignore','pipe','inherit']}):spawn('python3',['-I','-S','-B','game/serve.py','--test-lab','--port','0'],{stdio:['ignore','pipe','inherit']});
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
 await $('#game-loading-start').click();
 assert.equal(await $('#scenario option').count(),30);
 assert.equal(await $('#scenario-count').getAttribute('data-scenario-count'),'30');
 await $('#scenario').selectOption('mainland279-11');
 const preview=$('#scenario-cover img[src$="/history/279-11.webp"]');
 await preview.waitFor();
 const dimensions=async locator=>locator.evaluate(async n=>{await n.decode();return [n.naturalWidth,n.naturalHeight]});
 assert.deepEqual(await dimensions(preview),[1672,941]);
 await $('#scenario-cover').click();
 assert.deepEqual(await dimensions($('.scenario-art-full')),[3840,2160]);
 await $('#dialog [data-cancel]').click();
 const art=await page.evaluate(async()=>{
  const scene=new Image();
  scene.src=new URL('assets/event-scenes/historical-arc-floodfan.webp',document.baseURI);
  await scene.decode();
  return [scene.naturalWidth,scene.naturalHeight];
 });
 assert.deepEqual(art,[2172,724]);
 console.log('279-11 preview, UHD and flood scene decoded.');

 await $('input[name=faction][value=wei]').check();
 await $('#begin').click();
 await $('#event-dialog[open]').waitFor();

 const clear=async()=>{
  await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
  for(let i=0;i<20&&await $('#event-dialog').isVisible();i++){
   const skip=$('#event-dialog [data-event-skip]');await (await skip.count()?skip:$('#event-dialog [data-event-next]')).click();
  }
 };
 await clear();
 await $('#history-decide').waitFor({timeout:10000});
 await $('#history-decide').click({timeout:5000});
 await $('.history-choice img').evaluate(n=>n.decode());
 assert.deepEqual(await $('.history-choice img').evaluate(n=>[n.naturalWidth,n.naturalHeight]),[2172,724]);
 await page.screenshot({path:'build/history21/'+(pages?'pages':'server')+'.png'});
 await $('#dialog [data-cancel]').click();
 await $('#history-decide').click();
 if(!pages){
  await $('[data-path=record]').click();
  await $('#event-dialog[open] [data-event-scene=historical-arc-fleet]').waitFor({timeout:12000});
  await clear();
  await $('#history-decide').click();
  await $('[data-path=record]').click();
  await $('#event-dialog[open] [data-event-scene=historical-arc-jiahq]').waitFor({timeout:12000});
  await clear();
  assert.equal(await $('#history-decide').count(),0);
  assert.deepEqual(errors,[]);
  console.log('Choice, cancel, invasion and Jia Chong headquarters passed.');
  return;
 }
 await $('[data-path=diverge]').click();
 await $('#event-dialog[open] [data-event-scene=historical-arc-fleet]').waitFor({timeout:12000});
 console.log(await $('#event-dialog').innerText());
 await clear();
 assert.equal(await $('#history-decide').count(),0);
 assert.deepEqual(errors,[]);
 console.log('Choice, cancel, alternate and event playback passed.');
})().catch(async err=>{
 console.error(err);process.exitCode=1;
 await page?.screenshot({path:'build/history21/failure.png'});
}).finally(async()=>{await browser?.close();server.kill('SIGINT')});
