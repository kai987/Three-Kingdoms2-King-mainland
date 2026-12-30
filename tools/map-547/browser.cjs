'use strict';
// Launch a private server so the running player's game cannot be changed.
const {chromium}=require('node:module').createRequire(process.cwd()+'/tools/browser-tests/package.json')('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {spawn}=require('node:child_process');
const prefix='build/m547/';
fs.mkdirSync(prefix,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,timeout:90000,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1410,height:920},locale:'zh-TW',reducedMotion:'reduce'});
 const get=s=>page.locator(s),errors=[];
 page.setDefaultTimeout(25000);
 page.on('pageerror',e=>{console.error(e.message);errors.push(e.message);});
 page.on('dialog',d=>d.accept());
 let server;
 try{
  await page.goto(require('node:url').pathToFileURL(prefix+'review.html').href);
  assert.equal(await get('#scenario option').count(),60);
  assert.equal(await get('#a tbody tr').count(),16);
  assert.equal(await get('#b tbody tr').count(),36);
  await get('#cross').check();
  assert.equal(await get('#b tbody tr').count(),8);
  await get('#scenario').selectOption('215-08 world');
  await get('#flag').check();
  assert.match(await get('#a tbody').innerText(),/23→28/);
  await get('#time').selectOption('0');
  assert.match(await get('#a tbody').innerText(),/没有符合/);
  console.log('OK report, 60 cases, 36 officers, 8 tactic changes');
  server=spawn('python3',['-I','-S','-Bu','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
  const url=await new Promise((resolve,reject)=>{
   server.once('error',reject);
   server.once('exit',code=>reject(Error('server exited '+code)));
   server.stdout.on('data',chunk=>{
    const match=String(chunk).match(/http:\/\/127\.0\.0\.1:\d+\//);
    if(match)resolve(match[0]);
   });
  });
  await page.goto(url);
  await get('#game-loading-start:enabled').click({timeout:120000});
  await get('#scenario').selectOption('mainland208-10');
  await get('input[name=faction][value=wei]').check();
  await get('#begin').click();
  await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('.setup-menu'));
  await get('#event-dialog[open]').waitFor();
  for(let i=0;i<15&&await get('#event-dialog').isVisible();i++)
   await get('#event-dialog '+(await get('#event-dialog [data-event-skip]').count()?'[data-event-skip]':'[data-event-next]')).click();
  if(!await get('#library').isVisible())await get('#utility-menu summary').click();
  await get('#library').click();
  await get('#dialog[open]').waitFor();
  for(const [id,values,notes] of [
   [944,[3,5,9,4,68],[]], [766,[67,79,60,35,38],[]], [767,[78,72,68,78,84],['79 → 84']],
   [951,[83,73,74,78,99],['76 → 83']], [655,[86,98,55,22,44],['33 → 55']],
   [459,[67,60,62,86,58],['71 → 86']], [278,[90,61,81,65,75],['73 → 81','51 → 65']],
   [617,[89,89,80,57,72],['69 → 80']]
  ]){
   await get('#library-search').fill('san14-candidate-'+String(id+1).padStart(4,'0'));
   const link=get('#library-results [data-person="'+id+'"]');
   const cells=await link.evaluate(el=>Array.from(el.closest('tr').cells).slice(4,9).map(x=>Number(x.textContent)));
   assert.deepEqual(cells,values);
   await link.click();
   await get('.person-abilities').waitFor();
   assert.deepEqual((await get('.person-abilities dd').allTextContents()).map(Number),values);
   const review=get('.ability-review');
   assert.equal(await review.count(),Number(!!notes.length));
   for(const note of notes)assert((await review.innerText()).includes(note));
   console.log(id,cells.join('/'),notes.join(',')||'unchanged');
   if(id!==617)await get('#back-library').click();
  }
  await get('.ability-review').scrollIntoViewIfNeeded();
  await page.screenshot({path:prefix+'zh.jpg',quality:83});
  await get('#dialog-language').selectOption('ja');
  await get('.person-abilities').getByText('知力',{exact:true}).waitFor();
  assert.match(await get('.ability-review').innerText(),/知力 69 → 80/);
  await page.setViewportSize({width:390,height:844});
  await get('.ability-review').scrollIntoViewIfNeeded();
  assert(await get('.ability-review').evaluate(el=>el.scrollWidth<=el.clientWidth));
  await page.screenshot({path:prefix+'ja.jpg',quality:83});
  assert.deepEqual(errors,[]);
  console.log('OK 208 Wei, library and detail, zh-TW + ja');
 }catch(e){
  console.log((await get('body').innerText()).slice(-600));
  await page.screenshot({path:prefix+'failure.jpg',quality:75});
  throw e;
 }finally{server?.kill();await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
