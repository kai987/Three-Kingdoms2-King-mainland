'use strict';
// From the project root, after installing the existing browser-tests dependencies.
const {chromium}=require('node:module').createRequire(process.cwd()+'/tools/browser-tests/package.json')('playwright');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const args=['--num-raster-threads=1'];
(async()=>{
 const server=spawn('python3',['-I','-S','-B','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
 let browser,page;
 try{
  const url=await new Promise((resolve,reject)=>{
   server.once('error',reject);server.once('exit',code=>reject(Error('server exited '+code)));
   server.stdout.on('data',bytes=>{const match=String(bytes).match(/http:\/\/127\.0\.0\.1:\d+\//);if(match)resolve(match[0]);});
  });
  browser=await chromium.launch({channel:'chromium',headless:true,timeout:90000,args});
  page=await browser.newPage({viewport:{width:1410,height:920},locale:'zh-TW',reducedMotion:'reduce'});
  page.setDefaultTimeout(27000);
  const get=s=>page.locator(s),errors=[];
  page.on('pageerror',e=>{console.error(e.message);errors.push(e.message);});
  page.on('dialog',d=>d.accept());
  const prefix='build/politics/';
  require('node:fs').mkdirSync(prefix,{recursive:true});
  await page.route('**/loading/history/184-02.webp',async r=>{await new Promise(resolve=>setTimeout(resolve,9300));await r.continue();});
  await page.addInitScript(()=>{
   const shown=window.record=[];
   new MutationObserver(entries=>{
    for(const e of entries)for(const el of e.addedNodes){
     if(el.classList?.contains('history-slide'))shown.push([el.src.split('/').pop(),performance.now(),el.naturalWidth]);
    }
   }).observe(document,{subtree:true,childList:true});
  });
  await page.goto(url);
  await page.waitForFunction(()=>record.length>=2,null,{timeout:60000});
  const times=await page.evaluate(()=>record);
  console.log(times.slice(0,2));
  assert.equal(times[0][0],'184-02.webp');assert.equal(times[1][0],'changshe.webp');
  assert(times[0][1]>9000);assert(times[1][1]-times[0][1]>=5995);
  assert(times.every(t=>t[2]>0));
  assert.equal(await get('.history-slide').count(),1);
  await get('#game-loading-start:enabled').click({timeout:120000});
  await get('#scenario').selectOption('mainland208-10');
  await get('input[name=faction][value=wei]').check();
  await get('#begin').click();
  await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('.setup-menu'));
  // The 208 Wei prologue waits for portraits before opening its modal.
  await get('#event-dialog[open]').waitFor();
  for(let i=0;i<15&&await get('#event-dialog').isVisible();i++)
   await get('#event-dialog '+(await get('#event-dialog [data-event-skip]').count()?'[data-event-skip]':'[data-event-next]')).click();
  async function menu(sel){
   if(!await get(sel).isVisible())await get('#utility-menu summary').click();
   await get(sel).click();
   await get('#dialog[open]').waitFor();
  }
  async function back(){await page.keyboard.press('Escape');await get('#dialog').waitFor({state:'hidden'});}
  await menu('#library');
  await get('[data-library-sort="politics"]').click();
  const col=await get('[data-library-sort="politics"]').evaluate(b=>b.closest('th').cellIndex);
  const vals=await get('#library-results tbody tr').evaluateAll((rows,i)=>rows.map(r=>parseInt(r.cells[i].textContent,10)),col);
  assert(vals.length>1&&vals.every((x,i)=>x>0&&x<=99&&(!i||x<=vals[i-1])));
  console.log('library',vals);
  await page.screenshot({path:prefix+'library.png'});
  await get('#library-results tbody [data-person]').first().click();
  assert.match(await get('.person-profile-head').innerText(),/政治/);
  await back();
  await menu('#faction-domestic');
  console.log('domestic',await get('.domestic-preview .civil-yield').first().innerText());
  assert.match(await get('#office-civil option:checked').innerText(),/政/);
  await page.screenshot({path:prefix+'domestic.png'});
  await back();
  await menu('#faction-diplomacy');
  for(const action of ['goodwill','alliance']){
   await get('#diplomacy-action').selectOption(action);
   for(const id of await get('#diplomacy-target option').evaluateAll(opts=>opts.filter(o=>!o.disabled).map(o=>o.value))){
    if(await get('[data-negotiation-chance]').count())break;
    await get('#diplomacy-target').selectOption(id);
   }
   assert.equal(await get('[data-negotiation-chance]').count(),1,action);
   const chance=await get('[data-negotiation-chance] strong').innerText();
   assert.match(chance,/^(100|[1-9]?[0-9])%$/);
   console.log(action,chance);
  }
  await page.screenshot({path:prefix+'diplomacy.png'});
  await back();
  await get('#city-jump').selectOption('jiujiang');
  if(!await get('#city-development').isVisible())await get('[id^="city-command-tab-"]').first().click();
  await get('#city-development').click();
  for(const kind of ['develop_land','develop_industry']){
   await get('#development-kind').selectOption(kind);
   const actor=get('#development-actor');
   assert.equal(await actor.evaluate(el=>el.selectedIndex),0);
   const text=await get('#development-quote').innerText();
   assert.match(text,/開發能力/);console.log(kind,text);
  }
  await page.screenshot({path:prefix+'city.png'});
  const actor=get('#development-actor');
  if(await get('#development-actor option').count()>1){
   await actor.selectOption({index:1});
   const chosen=await actor.inputValue();
   await get('#development-kind').selectOption('develop_land');
   assert.equal(await actor.inputValue(),chosen);
  }
  assert.deepEqual(errors,[]);
 }catch(e){
  if(page){
   console.log(await page.evaluate(()=>[document.querySelector('#notice')?.innerText,document.querySelector('#dialog')?.innerText?.slice(0,135),[...document.querySelectorAll('[id^="city-command-tab-"]')].map(a=>a.id)]));
   await page.screenshot({path:'build/politics/failure.png'});
  }
  throw e;
 }finally{server.kill();await browser?.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
