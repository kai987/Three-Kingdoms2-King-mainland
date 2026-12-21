'use strict';
const {chromium}=require('playwright');
require('node:fs').mkdirSync('build/menu-atlas',{recursive:true});
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const pages=process.argv.includes('--pages');
const server=pages?spawn(process.execPath,['tests/browser_static_server.mjs','build/menu-atlas/web'],
 {env:{...process.env,TK2_STATIC_TEST_PORT:'18927'},stdio:['ignore','pipe','inherit']}):spawn('python3',['-I','-S','-B','game/serve.py','--test-lab','--port','0'],{stdio:['ignore','pipe','inherit']});
let browser,page;
(async()=>{
 const url=await new Promise((resolve,reject)=>{
  server.on('exit',code=>reject(Error('server quit '+code)));
  server.stdout.on('data',data=>{let link=data.toString().match(/http:\/\/127\.0\.0\.1:\d+\//);if(link)resolve(link[0]+(pages?'Three-Kingdoms2-King-mainland/':''));});
 });
 browser=await chromium.launch({channel:'chromium',headless:true});
 page=await browser.newPage({viewport:{width:1380,height:900}});
 page.setDefaultTimeout(45000);
 await page.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort());
 const errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 const $=s=>page.locator(s);
 await page.goto(url);
 if(pages)page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
 await $('#game-loading-start').click();
 await $('#scenario').selectOption('mainland208-10');
 await $('#full-world').check();
 const snap=async(name,el)=>el.screenshot({path:'build/menu-atlas/'+name+'.png'});
 const fits=async el=>assert(await el.evaluate(n=>n.scrollWidth<=n.clientWidth+1),await el.getAttribute('id'));
 const select=async faction=>{
  await $('input[name=faction][value='+faction+']').check();
  const img=$('#setup-summary [data-portrait-person] img').first();
  await img.scrollIntoViewIfNeeded();
  await img.evaluate(n=>n.decode());
  return img.evaluate(n=>[n.clientWidth,n.clientHeight,getComputedStyle(n).objectFit,n.currentSrc.split('/').pop()]);
 };
 const original=await select('wei'),added=await select('realm_taxila');
 console.log('Rulers',original,added);
 assert.deepEqual(added.slice(0,2),original.slice(0,2));
 assert.equal(added[2],'cover');
 assert.match(added[3],/taxila/);
 await $('#map-districts').click();
 await $('#city-jump').selectOption('saketa');
 await page.waitForFunction(()=>document.querySelectorAll('path[data-district]').length===193);
 for(const id of ['saketa','kausambi','pataliputra','campa']){
  assert.equal(await $('.city-hit[data-city='+id+']').getAttribute('data-owner'),'realm_taxila');
 }
 await fits($('#inspector'));
 await snap('setup',$('#inspector'));
 await page.screenshot({path:'build/menu-atlas/world.png'});
 await $('#map-districts').click();
 await $('#begin').click();
 await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
 for(let i=0;i<20&&await $('#event-dialog').isVisible();i++){
  const skip=$('#event-dialog [data-event-skip]');await (await skip.count()?skip:$('#event-dialog [data-event-next]')).click();
 }
 await $('#city-jump').selectOption('saketa');
 await $('.city-command-tabs [role=tab]').first().waitFor();
 await fits($('#inspector'));
 for(const tab of ['city','town','warehouse','army']){
  const control=$('#city-command-tab-'+tab);
  await control.click();
  assert.equal(await control.getAttribute('aria-selected'),'true');
  assert(await $('#city-command-panel-'+tab).isVisible());
  const backgrounds=await $('.city-command-tabs button').evaluateAll(nodes=>
   nodes.map(n=>getComputedStyle(n).backgroundColor));
  assert(new Set(backgrounds).size>=2);
 }
 await $('.city-roster-summary summary').first().click();
 const officer=$('.city-roster-list img[src*="world-saketa"]').first();
 await officer.scrollIntoViewIfNeeded();
 await officer.evaluate(n=>n.decode());
 const size=await officer.evaluate(n=>[n.clientWidth,n.clientHeight,getComputedStyle(n).objectFit]);
 console.log('Garrison',size);
 assert.deepEqual(size,[28,35,'cover']);
 await $('.city-roster-summary summary').first().click();
 await $('#inspector').evaluate(n=>n.scrollTop=0);
 await snap('orders',$('#inspector'));
 for(const width of [1380,390]){
  await page.setViewportSize({width,height:850});
  await fits($('#inspector'));
  if(!await $('#audio-settings').isVisible())await $('#utility-menu summary').click();
  await snap('tools-'+width,$('#utility-menu .utility-panel'));
  await $('#audio-settings').click();
  await $('#dialog').waitFor();
  await fits($('#dialog'));
  await snap('audio-'+width,$('#dialog'));
  await page.keyboard.press('Escape');
  await $('#dialog').waitFor({state:'hidden'});
  console.log('Passed city commands, settings, cancel at',width);
 }
 assert.deepEqual(errors,[]);
})().catch(async err=>{
 console.error(err);process.exitCode=1;
 await page?.screenshot({path:'build/menu-atlas/failure.png'});
}).finally(async()=>{await browser?.close();server.kill('SIGINT')});
