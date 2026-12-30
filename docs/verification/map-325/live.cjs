const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const base=process.argv.includes('--base'),out='build/m325/',label=base?'before':'after';
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
 for(const [width,height] of [[1600,960],[844,390]]){
 const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1.5,reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(!r.ok()&&/court-|map-/.test(r.url()))errors.push(r.url())});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto('http://127.0.0.1:'+(base?process.env.BASE_PORT||8947:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
 const start=page.locator('#game-loading-start');
 await start.waitFor({state:'visible',timeout:165000});
 await page.evaluate(()=>document.fonts.ready);
 const session=await page.context().newCDPSession(page);
 await session.send('DOM.enable');await session.send('CSS.enable');
 const {root}=await session.send('DOM.getDocument');
 for(const [key,selector] of [['game','#game-loading-start'],['caption','.loading-cover-scenario']]){
   const {nodeId}=await session.send('DOM.querySelector',{nodeId:root.nodeId,selector});
   const {fonts}=await session.send('CSS.getPlatformFontsForNode',{nodeId});
   const info=await page.locator(selector).evaluate(el=>[el.innerText,getComputedStyle(el).fontWeight]);
   console.log(width,key,info,fonts);
   assert(info[0].includes(key==='game'?'開始遊戲':'周瑜督戰'));
   assert(fonts.length&&fonts.every(f=>f.isCustomFont));
   if(!base)assert.equal(info[1],'400');
   await page.locator(selector).screenshot({path:out+key+width+'-'+label+'.png'});
 }
 if(width===1600){
  await start.click();
  await page.locator('#scenario').selectOption('mainland208-10');
  await page.locator('input[name=faction][value=wei]').check();
  if(!base){
   const board=page.locator('#world-map');
   await page.locator('#full-world').uncheck();
   await page.locator('#map-projection').click();
   await page.locator('#world-map[data-projection="laea"]').waitFor();
   assert.equal(await board.locator('#map-estuaries svg').count(),16);
   await page.locator('#map-projection').click();
   await page.locator('#world-map[data-projection="eqc"]').waitFor();
  }
  await page.locator('#full-world').check();
  await page.locator('#begin').click();
  await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
  await page.waitForTimeout(1300);
  for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)
   await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  const colour=page.locator('#map-realm-colour');
  if(await colour.getAttribute('aria-pressed')==='true')await colour.click();
  const map=page.locator('#world-map');
  if(!base){
   assert.equal(await map.locator('#map-estuaries svg').count(),26);
   assert.equal(await map.locator('#estuary-atlas').evaluate(el=>getComputedStyle(el).imageRendering),'auto');
   await map.evaluate(svg=>window.originalEstuary=svg.querySelector('#map-estuaries'));
  }
  for(const [key,x,y] of [['yellow',1204,376],['yangtze',1238,534],['huai',1236,477],['liao',1302,279],['pearl',1075,809]]){
   await page.evaluate(([x,y])=>mapNavigation.focus(x,y,45),[x,y]);
   await page.waitForTimeout(600);
   await map.evaluate(svg=>Promise.all([...svg.querySelectorAll('#map-detail image,#map-estuaries image')].map(n=>{
    const img=new Image();img.src=n.getAttribute('href');return img.decode();
   })));
   if(!base)assert(await map.evaluate(svg=>window.originalEstuary===svg.querySelector('#map-estuaries')));
   await map.screenshot({path:out+key+'-'+label+'.png',scale:'css'});
  }
  if(!base)for(const topic of ['army','people','grain']){
   await page.locator('#map-topics button[data-topic="'+topic+'"]').click({timeout:8000});
   const filters=await map.evaluate(el=>['#map-estuaries','#map-detail image'].map(sel=>getComputedStyle(el.querySelector(sel)).filter));
   console.log(topic,filters);
   assert.equal(filters[0],filters[1]);assert.notEqual(filters[0],'none');
  }
 }
 assert.deepEqual(errors,[]);await page.close();
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
