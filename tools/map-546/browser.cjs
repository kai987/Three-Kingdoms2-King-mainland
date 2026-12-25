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
  const prefix='build/m546/';
  require('node:fs').mkdirSync(prefix,{recursive:true});
  await page.goto(url);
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
  await menu('#library');
  for(const [column,expected,leader] of [['leadership',99,null],['martial',100,986],['intellect',100,439],['politics',99,null],['virtue',99,null]]){
   const header=get('[data-library-sort="'+column+'"]');
   await header.click();
   const index=await header.evaluate(button=>button.closest('th').cellIndex);
   const values=await get('#library-results tbody tr').evaluateAll((rows,i)=>rows.map(r=>parseInt(r.cells[i].textContent,10)),index);
   console.log(column,values);
   assert.equal(values[0],expected);
   assert(values.every((x,i)=>x>=1&&x<=100&&(!i||x<=values[i-1])));
   if(leader)assert.equal(await get('#library-results tbody [data-person]').first().getAttribute('data-person'),String(leader));
  }
  await get('[data-library-sort="intellect"]').click();
  assert(await get('#library-results').evaluate(el=>el.scrollWidth<=el.clientWidth));
  await page.screenshot({path:prefix+'library.png'});
  await get('#library-results tbody [data-person="439"]').click();
  assert.deepEqual(await get('.person-abilities dd').allTextContents(),['93','38','100','96','93']);
  const summary=await get('.person-profile-summary').first().innerText();
  console.log('detail',summary.slice(0,175));
  assert.match(summary,/統率\s*93.*武力\s*38.*[智知]力\s*100.*政治\s*96.*魅力.*93/s);
  await page.screenshot({path:prefix+'detail.png'});
  await get('#dialog-language').selectOption('ja');
  await get('.person-abilities').getByText('知力',{exact:true}).waitFor();
  await page.setViewportSize({width:390,height:844});
  assert.deepEqual(await get('.person-abilities dd').allTextContents(),['93','38','100','96','93']);
  assert(await get('.person-abilities').evaluate(el=>el.scrollWidth<=el.clientWidth));
  await page.screenshot({path:prefix+'detail-ja.png'});
  assert.deepEqual(errors,[]);
 }catch(e){
  if(page){
   console.log(await page.evaluate(()=>[document.querySelector('#notice')?.innerText,document.querySelector('#dialog')?.innerText?.slice(0,135),[...document.querySelectorAll('[id^="city-command-tab-"]')].map(a=>a.id)]));
   await page.screenshot({path:'build/m546/failure.png'});
  }
  throw e;
 }finally{server.kill();await browser?.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
