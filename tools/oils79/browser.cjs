'use strict';
// Exercise both skins through the real event dialog on a CDN-enabled Pages build.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const {origin,groups}=require('../../game/config/art-delivery.json');
const {rows,catalog}=require('./fixtures.cjs');
const base=new URL(process.argv[2]||'http://127.0.0.1:19183/Three-Kingdoms2-King-mainland/');
const out=process.argv[3]||'build/oils79/screens';
assert(['localhost','127.0.0.1','kai987.github.io'].includes(base.hostname));
const sizes=[[1440,900],[390,844],[844,390],[320,568],[2560,1080]];
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const errors=[];
  for(const [n,locale] of ['ja','zh-Hant'].entries()){
   const page=await browser.newPage({hasTouch:n===1,reducedMotion:'reduce'});
   page.setDefaultTimeout(12000);
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url())});
   // The fixture owns the dialog. Do not start a second event controller or campaign.
   await page.route('**/app.js?*',route=>route.fulfill({contentType:'application/javascript',body:''}));
   await page.goto(base.href,{waitUntil:'domcontentloaded'});
   await page.waitForFunction(()=>!!window.GameEvents);
   const modal=page.locator('#event-dialog');
   for(const [i,key] of Object.keys(rows).entries()){
    const trials=['prevention-improved','child-birth'].includes(key)?sizes:[sizes[(i+n)%sizes.length]];
    for(const [width,height] of trials){
     const skin=(i+n)%2?'classic':'oil';
     await page.setViewportSize({width,height});
     await page.evaluate(({row,catalog,locale,skin})=>{
      window.oilTest?.dispose();
      document.documentElement.dataset.interface=skin;
      const {year,month,day,turn}=row;
      const items=[row];
      if(row.kind==='child_birth')items.push({...row,id:2,details:{father:'趙雲',mother:'張氏',children:['趙平']}});
      const view={revision:4,catalog,game:{year,month,day,turn,seed:2026,player:'shu',officers:{},rng:{state:2026,draws:0},
       extension:{events:{next_id:items.length+1,items}}}};
      window.oilTest=GameEvents.create({i18n:{locale},getView:()=>view});
      window.oilTest.observe(view,{newGame:true});
     },{row:rows[key],locale,catalog,skin});
     const art=modal.locator('img.event-scene[data-event-scene="'+key+'"]');
     await art.waitFor();
     const url=origin+'/v1/'+groups['event-scenes']+'/assets/event-scenes/'+key+'.webp';
     const state=await art.evaluate(async img=>{
      await img.decode();
      await document.fonts.ready;
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      const r=img.getBoundingClientRect(),panel=img.closest('[data-event-kind]');
      const text=panel.querySelector('.event-overlay').getBoundingClientRect();
      const footer=panel.querySelector('.event-footer').getBoundingClientRect();
      return {src:img.src,alt:img.alt,fit:getComputedStyle(img).objectFit,image:[img.naturalWidth,img.naturalHeight],
       frame:[r.width,r.height].map(Math.round),overlap:r.bottom>text.top+1&&r.right>text.left+1,
       offscreen:footer.bottom>innerHeight+1||r.top<0||r.left<0||r.right>innerWidth+1};
     });
     assert.equal(state.src,url);
     if(key==='child-birth'){
      assert.match(await modal.innerText(),/劉備.*甘氏.*劉伯安.*劉明英[\s\S]*趙雲.*張氏.*趙平/);
      assert.equal(await modal.locator('.event-births li').count(),2);
      assert.equal(await page.evaluate(()=>window.oilTest.snapshot().total),1);
     }
     assert.deepEqual(state.image,[2172,724]);
     assert(state.alt&&state.fit==='contain'&&state.frame.every(x=>x>0)&&!state.offscreen&&!state.overlap,JSON.stringify({key,...state}));
     const name=[key,width,locale].join('-');
     await modal.screenshot({path:path.join(out,name+'.jpg'),quality:92});
     await modal.locator('[data-scene-open]').click();
     await modal.locator('[data-scene-size]').click();
     assert.deepEqual(await art.evaluate(n=>[n.src,n.clientWidth,n.clientHeight]),[url,2172,724]);
     await modal.locator('[data-scene-return]').click();
     await modal.locator('[data-event-next]').click();
     assert(await page.evaluate(()=>window.oilTest.history()));
     await modal.locator('[data-event-history-entry="1"]').click();
     assert.equal(await art.evaluate(n=>n.src),url);
     await modal.locator('[data-event-history-back]').click();
     await modal.locator('[data-event-history-close]').click();
     delete state.src;
     console.log(JSON.stringify({key,locale,width,height,skin,...state}));
    }
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
