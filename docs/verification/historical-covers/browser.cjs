'use strict';
const {chromium}=require('playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const root='build/historical-covers/';
fs.mkdirSync(root,{recursive:true});
const server=process.argv[2]?null:spawn('python3',['-I','-S','-B','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
let browser;
(async()=>{
 const url=process.argv[2]||await new Promise((resolve,reject)=>{
  server.on('exit',code=>reject(Error('server quit '+code)));
  server.stdout.on('data',data=>{let link=data.toString().match(/http:\/\/127\.0\.0\.1:\d+\//);if(link)resolve(link[0]);});
 });
 browser=await chromium.launch({channel:'chromium',headless:true});
 const p=await browser.newPage({viewport:{width:1380,height:900}});
 p.setDefaultTimeout(45000);
 await p.route('**/*',r=>r.request().url().startsWith(url)?r.continue():r.abort());
 const errors=[],art=[],tested=[];
 if(process.argv[2])await p.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 p.on('pageerror',err=>errors.push(err.message));
 p.on('response',r=>{if(r.url().includes('/loading/history/'))art.push([r.url().split('/history/').pop().split('?')[0],r.status()]);});
 const $=s=>p.locator(s);
 await p.goto(url);
 await $('#game-loading-start').waitFor();
 if(!process.argv[2]){
  await p.waitForFunction(()=>document.querySelector('.history-slide')?.naturalWidth===1672);
  await p.waitForFunction(()=>document.querySelector('.loading-cover-scenario').textContent.includes('188年'));
  await p.waitForFunction(()=>document.querySelectorAll('.history-slide').length===1);
  await p.screenshot({path:root+'carousel.png'});
  assert(art.length<=3);assert(art.every(a=>!a[0].startsWith('4k/')));
  await $('#cover-switch').click();assert.equal(await $('.history-slide').count(),0);
  await $('#cover-switch').click();
 }
 await $('#game-loading-start').click();
 const rows=await $('#scenario option').evaluateAll(os=>os.map(o=>[o.value,o.parentNode===document.querySelector('#scenario optgroup')]));
 assert.equal(rows.length,29);assert.equal(rows.filter(row=>row[1]).length,23);
 // A failed high resolution download must not invalidate the campaign selection.
 const fallback='**/history/4k/184-02.webp*';
 await p.route(fallback,r=>r.abort());
 await $('#scenario').selectOption('mainland184-02');
 await $('#scenario-cover').click();
 await p.waitForFunction(()=>document.querySelector('.scenario-art-full')?.naturalWidth===1672);
 assert(await $('#dialog .dialog-actions a').isHidden());
 await p.keyboard.press('Escape');
 await p.unroute(fallback);
 await $('#scenario').selectOption('mainland188-06');
 for(const [id,historical] of rows){
  await $('#scenario').selectOption(id);
  const name=id.replace('mainland','')+'.webp';
  if(!historical){assert.equal(await $('#scenario-cover').count(),0);continue;}
  const size=selector=>$(selector).evaluate(async i=>{await i.decode();return [i.naturalWidth,i.naturalHeight,new URL(i.src).pathname.split('/history/').pop()];});
  assert.deepEqual(await size('#scenario-cover img'),[1672,941,name]);
  assert(!art.some(a=>a[0]==='4k/'+name));
  if(id==='mainland208-10')await p.screenshot({path:root+'selector.png'});
  await $('#scenario-cover').click();
  assert.deepEqual(await size('#dialog .scenario-art-full'),[3840,2160,'4k/'+name]);
  assert((await $('#dialog-title').textContent()).includes(id.slice(8,11)+'年'));
  if(id==='mainland208-10'){
   await p.screenshot({path:root+'art.png'});
   await p.setViewportSize({width:390,height:844});
   await p.screenshot({path:root+'mobile.png'});
   assert(await $('#dialog').evaluate(d=>d.scrollWidth<=d.clientWidth+1));
   await p.setViewportSize({width:1380,height:900});
   await $('#dialog [data-cancel]').click();
  }else await p.keyboard.press('Escape');
  await $('#dialog').waitFor({state:'hidden'});
  assert.equal(await $('#scenario').inputValue(),id);
  tested.push(id);
 }
 await $('#scenario').selectOption('mainland208-10');
 await $('#full-world').check();
 assert((await $('#scenario-cover img').getAttribute('src')).endsWith('/208-10.webp'));
 await $('#begin').click();
 await p.waitForFunction(()=>!document.body.classList.contains('busy')&&document.querySelector('#utility-menu summary'));
 assert.equal(new Set(art.map(a=>a[0])).size,46);
 assert.deepEqual(errors,[]);assert(art.every(a=>a[1]===200));
 console.log(JSON.stringify({entry:process.argv[2]?'static':'server',tested,fictional:rows.length-tested.length,distinct:new Set(art.map(a=>a[0])).size,errors,started:true}));
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(async()=>{await browser?.close();server?.kill();});
