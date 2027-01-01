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
async function show(page,modal,key,locale,skin){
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
 return art;
}
// Measure the same open dialog through resizes. A pre-change build is for comparison only.
const measure=['--measure','--baseline'].includes(out);
if(!measure)fs.mkdirSync(out,{recursive:true});
async function measureWidths(page,modal,locale){
 const keys=['prevention-improved','child-birth','wedding','works-xuxia','domestic-report'];
 const viewports=[[1024,540],[1000,600],[1280,720],[1280,800],[1440,900],[1920,1080],[2560,1440],[3840,2160]];
 rows['works-xuxia']={id:1,kind:'historical_works_xuxia',year:196,month:1,day:1,turn:1,person_ids:[],
  city_ids:['home'],factions:[],audience:'world',details:{}};
 for(const skin of ['classic','oil'])for(const key of keys){
  const art=await show(page,modal,key,locale,skin);
  await art.evaluate(n=>n.decode());
  for(const [width,height] of viewports){
   await page.setViewportSize({width,height});
   const dims=await art.evaluate(async n=>{
    await document.fonts.ready;
    await new Promise(f=>requestAnimationFrame(()=>requestAnimationFrame(f)));
    const r=n.getBoundingClientRect(),panel=n.closest('[data-event-kind]');
    const text=panel.querySelector('.event-overlay').getBoundingClientRect();
    const budget=panel.querySelector('.works-estimate')?.getBoundingClientRect();
    const footer=panel.querySelector('.event-footer').getBoundingClientRect();
    return {dialog:n.closest('dialog').getBoundingClientRect().width,art:[r.width,r.height],
     gutter:Math.max(0,(r.width-r.height*n.naturalWidth/n.naturalHeight)/2),fit:getComputedStyle(n).objectFit,
     text:text.height,budget:budget?.height,overlap:r.bottom>text.top+0.5||text.bottom>footer.top+0.5,
     offscreen:r.left<0||r.right>innerWidth+1||r.top<0||footer.bottom>innerHeight+1};
   });
   console.log(JSON.stringify({key,locale,skin,width,height,...dims}));
   if(out==='--measure'){
    assert(!dims.overlap&&!dims.offscreen&&dims.text>0&&dims.fit==='contain');
    if(key==='works-xuxia')assert(dims.budget>0);
    assert.equal(dims.dialog-dims.art[0],6);
    assert(Math.abs(dims.art[0]-3*dims.art[1])<0.1);
   }
  }
 }
}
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
   if(measure)await measureWidths(page,modal,locale);
   else for(const [i,key] of Object.keys(rows).entries()){
    const trials=['prevention-improved','child-birth'].includes(key)?sizes:[sizes[(i+n)%sizes.length]];
    for(const [width,height] of trials){
     const skin=(i+n)%2?'classic':'oil';
     await page.setViewportSize({width,height});
     const art=await show(page,modal,key,locale,skin);
     const url=origin+'/v1/'+groups['event-scenes']+'/assets/event-scenes/'+key+'.webp';
     const state=await art.evaluate(async img=>{
      await img.decode();
      await document.fonts.ready;
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      const r=img.getBoundingClientRect(),panel=img.closest('[data-event-kind]');
      const text=panel.querySelector('.event-overlay').getBoundingClientRect();
      const footer=panel.querySelector('.event-footer').getBoundingClientRect();
      return {src:img.src,alt:img.alt,fit:getComputedStyle(img).objectFit,image:[img.naturalWidth,img.naturalHeight],
       frame:[r.width,r.height].map(Math.round),ratioError:Math.abs(r.width-3*r.height),
       frameBorder:img.closest('dialog').getBoundingClientRect().width-r.width,overlap:r.bottom>text.top+1&&r.right>text.left+1,
       offscreen:footer.bottom>innerHeight+1||r.top<0||r.left<0||r.right>innerWidth+1};
     });
     assert.equal(state.src,url);
     if(key==='child-birth'){
      assert.match(await modal.innerText(),/劉備.*甘氏.*劉伯安.*劉明英[\s\S]*趙雲.*張氏.*趙平/);
      assert.equal(await modal.locator('.event-births li').count(),2);
      assert.equal(await page.evaluate(()=>window.oilTest.snapshot().total),1);
     }
     assert.deepEqual(state.image,[2172,724]);
     if(width>760&&height>520)assert(state.ratioError<0.1&&state.frameBorder<=6,JSON.stringify({key,...state}));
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
