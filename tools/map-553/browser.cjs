'use strict';
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {chromium}=require('../browser-tests/node_modules/playwright');
const out='build/m553/';
(async()=>{
 const errors=[];
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1340,height:880},locale:'ja-JP',reducedMotion:'reduce'});
 const get=s=>page.locator(s);
 page.on('pageerror',err=>errors.push(err.message));
 page.on('response',response=>{if(response.status()>=400)errors.push([response.url(),response.status()]);});
 const server=spawn('python3',['-I','-S','-Bu','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
 try{
  const url=await new Promise((resolve,reject)=>{
   server.once('error',reject);
   server.once('exit',code=>reject(Error('server exited '+code)));
   server.stdout.on('data',b=>{
    const address=String(b).match(/http:\/\/127\.0\.0\.1:\d+\//);
    if(address)resolve(address[0]);
   });
  });
  await page.goto(url);
  await get('#game-loading-start:enabled').click({timeout:100000});
  await get('#full-world').setChecked(true);
  for(const [id,season] of [['184-02','winter'],['198-03','spring'],['194-06','summer'],['208-10','autumn']]){
   await get('#scenario').selectOption('mainland'+id);
   const month=Number(id.slice(-2));
   await get('#world-map[data-map-month="'+month+'"][data-full-world]').waitFor();
   const prefix='/assets/map-426/'+(season==='autumn'?'':season+'/');
   assert.equal(await get('#world-map > image').first().getAttribute('href'),prefix+'expanded.webp');
   await page.evaluate(()=>mapNavigation.focus(1066,586,24));
   await page.waitForFunction(()=>{
    const images=[...document.querySelectorAll('#map-detail image')];
    return images.length && images.every(t=>t.dataset.ready);
   });
   const paths=await get('#map-detail image').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('href')));
   assert(paths.every(src=>src.startsWith(prefix+'eqc-')));
   console.log(id,season,paths.join(' '));
   await page.waitForTimeout(450);
   await page.screenshot({path:out+season+'.jpg',quality:86});
  }
  const stats=await page.evaluate(()=>{
   const svg=document.querySelector('#world-map');
   const refresh=()=>GameMapLandscape.detail(svg,6);
   const nodes=()=>Array.from(svg.querySelectorAll('#map-detail image'));
   refresh();
   const old=nodes();
   svg.dataset.mapMonth='11';refresh();
   const stable=old.every((el,i)=>nodes()[i]===el);
   svg.dataset.mapMonth='12';refresh();
   const changed=nodes().every(el=>!old.includes(el)&&el.getAttribute('href').includes('/winter/'));
   svg.dataset.mapMonth='10';refresh();
   const names=Array.from({length:12},(_,i)=>GameMapLandscape.seasonName(i+1)).join('');
   return {stable,changed,names};
  });
  assert.deepEqual(stats,{stable:true,changed:true,names:'冬冬春春春夏夏夏秋秋秋冬'});
  await get('input[name=faction][value=wei]').check();
  await get('#begin').click();
  await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('.setup-menu'));
  await get('#event-dialog[open]').waitFor();
  for(let i=0;i<15&&await get('#event-dialog').isVisible();i++)
   await get('#event-dialog '+(await get('#event-dialog [data-event-skip]').count()?'[data-event-skip]':'[data-event-next]')).click();
  const local=await page.evaluate(()=>view.catalog.weather.local_climate);
  assert.equal(Object.keys(local).length,71);
  assert.equal(local.orkhon.mean,.2);
  assert.equal(local.orkhon.rain,7);
  await get('#city-jump').selectOption('orkhon');
  await get('#city-information').click();
  await get('[data-local-climate]').first().waitFor({state:'visible',timeout:7000});
  const info=await get('[data-local-climate]').first().innerText();
  const road=get('[data-city-weather] details').first();
  await road.locator('summary').click();
  assert.match(await road.innerText(),/街道の広域観測/);
  assert.doesNotMatch(await road.innerText(),/<span/);
  assert.match(info,/0\.2 °C/);
  assert.match(info,/7 mm/);
  console.log(stats, '71 stations',info.trim().replace(/\s+/g,' '));
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:390,height:844});
  await page.evaluate(()=>mapNavigation.focus(790,76,24));
  await page.waitForFunction(()=>document.querySelector('#map-detail image[data-ready]'));
  assert.deepEqual(errors,[]);
  console.log('narrow viewport and campaign city sheet OK, no HTTP or page errors');
 }finally{await browser.close();server.kill();}
})().catch(e=>{console.error(e);process.exitCode=1});
