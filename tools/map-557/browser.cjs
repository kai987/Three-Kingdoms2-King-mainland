'use strict';
const assert=require('node:assert/strict'),{chromium}=require('../browser-tests/node_modules/playwright');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1240,height:790},locale:'ja-JP',reducedMotion:'reduce'});
 const get=s=>page.locator(s),errors=[];
 const output='build/m557/';
 page.on('pageerror',err=>{console.error(err.message);errors.push(err.message);});
 page.on('response',r=>{if(r.status()>=400){console.log(r.url(),r.status());errors.push([r.url(),r.status()]);}});
 try{
  const url=process.argv[2]||'http://127.0.0.1:8608/#map5=zhouhu';
  await page.goto(url.replace('=zhouhu','=typhoon'));
  await get('#game-loading-start:enabled').click({timeout:90000});
  await get('#world-map[data-map-month="6"][data-full-world]').waitFor({timeout:15000});
  const preset=await page.evaluate(()=>[document.querySelector('#scenario').value,document.querySelector('#seed').value]);
  console.log('storm preset',preset);
  assert.deepEqual(preset,['mainland188-06','156']);
  await page.goto('about:blank');
  await page.goto(url);
  await get('#game-loading-start:enabled').click({timeout:90000});
  await get('#world-map[data-full-world]').waitFor({timeout:15000});
  const fonts=await page.evaluate(async()=>{
   const test=async(f,text)=> (await document.fonts.load(f,text)).map(face=>face.family);
   const loaded=[await test('600 18px "Shippori Mincho"','戦況'),await test('500 18px "Noto Serif JP"','海上の台風')];
   return [document.documentElement.lang,...loaded,getComputedStyle(document.querySelector('.map-city-name')).fontFamily];
  });
  console.log('ja',fonts);
  assert.equal(fonts[0],'ja');assert.equal(fonts[1][0],'Shippori Mincho');assert.equal(fonts[2][0],'Noto Serif JP');
  assert.match(fonts[3],/Court Brush JP/);
  async function tiles(){
   await page.waitForFunction(()=>{const images=[...document.querySelectorAll('#map-detail image')];
    return images.length>0&&images.every(i=>i.dataset.ready);},null,{timeout:15000});
  }
  async function focus(x,y,z){
   await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
   await page.waitForTimeout(500);
  }
  const info=async()=>page.evaluate(()=>[document.querySelector('#map-zoom')?.textContent,
   document.querySelector('[data-territory="zhouhu"]')?.dataset.faction,document.querySelector('[data-landing^="zhouhu@"]')?.outerHTML,
   document.querySelectorAll('#map-detail image[data-ready]').length,document.querySelector('#scenario')?.value]);
  console.log('preview',await info());
  await tiles();
  const preview=await info();
  assert.equal(preview[0],'1200%');
  assert.equal(preview[1],'realm_zhouhu');
  assert.match(preview[2],/data-port-kind="sea"/);
  assert.equal(await get('[data-landing^="zhouhu@"]').count(),1);
  await page.evaluate(()=>{document.querySelector('input[value="realm_zhouhu"]').click();
   document.querySelector('#seed').value='156';document.querySelector('#begin').click();});
  await page.waitForFunction(()=>view.game?.player==='realm_zhouhu'&&!busy,null,{timeout:30000});
  await page.waitForTimeout(500);
  if(await get('[data-event-skip]').isVisible())await get('[data-event-skip]').click();
  await focus(1421.5,496.5,24);await tiles();
  console.log('play',await info());
  if(await get('#map-fullscreen').isVisible())await get('#map-fullscreen').click({timeout:4000});
  await focus(1421.5,496.5,24);await tiles();
  await page.screenshot({path:output+'zhouhu.jpg',quality:88});
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:390,height:844});
  await focus(1421.5,496.5,11.99);
  console.log('phone 1199',await info());
  assert.equal((await info())[3],0);
  await focus(1421.5,496.5,12);await tiles();
  console.log('phone 1200',await info());
  assert.equal((await info())[0],'1200%');
  await page.setViewportSize({width:1240,height:790});
  await page.evaluate(async()=>{
   if(!await command('new',{scenario:'mainland188-06',faction:'observer',seed:156,full_world:true,...newCampaignRules(true)}))throw Error('new');
  });
  async function dismiss(){
   for(let i=0;i<4;i++){
    const action=page.locator('[data-event-skip]:visible,[data-event-next]:visible').first();
    if(!await action.isVisible())break;
    await action.click({timeout:3000});
   }
  }
  const type=await page.evaluate(()=>['.event-description .event-facts','.event-copy .dialogue-speaker'].map(selector=>{
   const node=document.querySelector(selector);
   return node?getComputedStyle(node).fontFamily:'';
  }));
  console.log('event type',type);
  await dismiss();
  if(await get('#map-fullscreen').isVisible())await get('#map-fullscreen').click({timeout:4000});
  for(let stage=0;stage<6;stage++){
   if(stage===1)await page.emulateMedia({reducedMotion:'no-preference'});
   if(stage===2)await page.emulateMedia({reducedMotion:'reduce'});
   if(stage)await page.evaluate(async()=>{if(!await command('observe_turn'))throw Error('turn');});
   await dismiss();
   const storm=await page.evaluate(()=>[view.game.turn,view.catalog.map_regional.storms,document.querySelectorAll('#map-storms image').length]);
   console.log('storm',JSON.stringify(storm));
   assert.equal(storm[2],stage===5?0:2);
   if(stage===5)break;
   assert.equal(storm[1][0].stage,stage);
   const animation=await get('#map-storms animateTransform').count();
   assert.equal(animation,stage===1?4:0);
   if(stage===1)await page.waitForTimeout(1700);
   const [x,y]=storm[1][0].center;
   await focus((x-72)*26,(50-y)*30,5);
   await page.screenshot({path:output+'phase'+stage+'.jpg',quality:86});
  }
  if(process.argv[3]){
   await page.goto(process.argv[3]);
   await page.waitForFunction(()=>!!document.querySelector('#epoch')?.options.length);
   await page.waitForTimeout(850);
   assert.equal(await get('#epoch option').count(),30);
   await page.screenshot({path:output+'gis.jpg',quality:86});
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
