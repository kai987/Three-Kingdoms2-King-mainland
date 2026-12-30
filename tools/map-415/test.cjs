'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const b='build/m415/';
async function audit(browser,touch){
 const page=await browser.newPage({viewport:touch?{width:390,height:844}:{width:1400,height:900},hasTouch:touch,isMobile:touch,deviceScaleFactor:1});
 const errors=[],requests={};
 page.on('pageerror',e=>errors.push(e.stack));
 page.on('response',r=>{
  if(r.status()>=400)errors.push(r.url());
  if(/\.(bin|json)$/.test(r.url()))requests[r.url()]=(requests[r.url()]||0)+1;
 });
 const click=q=>touch?page.locator(q).tap():page.locator(q).click();
 const settle=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
 const go=async id=>{
  await page.waitForFunction(id=>window.location.hash==='#'+id&&document.getElementById('load').hidden,id,{timeout:5000});
  await settle();
 };
 async function download(id,name){
  const pending=page.waitForEvent('download');
  await click(id);const file=await pending;
  assert.equal(file.suggestedFilename(),name);
  assert.deepEqual(fs.readFileSync(await file.path()),fs.readFileSync(b+'public/'+name));
 }
 await page.goto('http://127.0.0.1:'+(process.env.PORT||8967)+'/#hanzhong');
 for(const [zone,n,first] of [['han',4,'hanzhong'],['d22',18,'qinghe-west']]){
  if(zone==='d22')await click('[data-zone=d22]');
  await go(first);
  const ids=await page.locator('#route option').evaluateAll(xs=>xs.map(x=>x.value));
  assert.equal(ids.length,n);
  for(const id of ids){
   await page.selectOption('#route',id);await go(id);
   assert(await page.evaluate(id=>selected.id===id&&$('refs').querySelectorAll('a').length===selected.refs.length&&
    $('coords').rows.length===(selected.ends?3:4)&&document.documentElement.scrollWidth<=innerWidth&&
    labels.some(a=>a[0]===id)&&$('area').clientWidth>0,id),id);
   if(['hanzhong','xicheng','qinghe-west','baima'].includes(id)){
    await page.screenshot({path:b+id+(touch?'-mobile':'-desktop')+'.png',fullPage:true});
    for(const mode of ['old','new','both']){
     await click('#'+mode);await settle();
     assert(await page.evaluate(m=>phase===m&&!!data['height'+m],mode));
    }
   }
   if(id==='qinghe-west'){
    const start=await page.evaluate(()=>zoom);
    await click('#waterView');await settle();
    assert(await page.evaluate(z=>zoom<z&&selected.gap.length>1&&selected.water.length===2,start));
    await page.screenshot({path:b+'water'+(touch?'-mobile':'-desktop')+'.png',fullPage:true});
    await click('#focus');await settle();
   }
  }
  await click('#grade');await click('#home');await settle();
  assert(await page.evaluate(()=>mode==='grade'&&zoom===1));
  await page.evaluate(()=>window.scrollTo(0,0));await settle();
  const [x,y]=await page.evaluate(()=>xy(selected.ends?selected.anchor:selected.new.pier.at(-1)));
  const box=await page.locator('#chart').boundingBox();
  if(touch)await page.touchscreen.tap(box.x+x,box.y+y);else await page.mouse.click(box.x+x,box.y+y);
  await settle();assert(await page.evaluate(()=>zoom>1));
  await click('#height');await download('#export',zone+'.geojson');
 }
 await download('#package','survey-208.gpkg');
 await click('[data-site=xicheng]');await go('xicheng');
 assert.equal(Object.keys(requests).length,4);assert(Object.values(requests).every(n=>n===1));
 assert.deepEqual(errors,[]);
 console.log(touch?'touch 390x844':'desktop 1400x900','22 records, phases, water reach, picking, sources, cache, 3 downloads OK');
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{await audit(browser,false);await audit(browser,true)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
