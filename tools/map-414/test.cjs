'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const dir='build/m414/';
async function audit(browser,touch){
 const page=await browser.newPage({viewport:touch?{width:390,height:844}:{width:1400,height:900},hasTouch:touch,isMobile:touch,deviceScaleFactor:touch?1:2});
 const errors=[],requests={};
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('response',res=>{
  if(res.status()>=400)errors.push(res.url());
  if(/\.(bin|json)$/.test(res.url()))requests[res.url()]=(requests[res.url()]||0)+1;
 });
 const click=async q=>touch?page.locator(q).tap():page.locator(q).click();
 const settle=async()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
 await page.goto('http://127.0.0.1:'+(process.env.PORT||8966)+'/#han');
 for(const key of ['han','d22']){
  const n=key==='han'?4:15;
  if(key==='d22')await click('[data-zone=d22]');
  await page.waitForSelector('[data-zone='+key+'][aria-pressed=true]');
  await settle();
  const options=page.locator('#route option');
  assert.equal(await options.count(),n);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:dir+key+(touch?'-mobile':'-terrain')+'.png',fullPage:true});
  const initial=await page.evaluate(()=>({zoom,labels:labels.length,source:data[mode].width,id:selected.id}));
  assert.equal(initial.source,1248);assert(initial.labels>=5);
  await click('#focus');await settle();
  assert(await page.evaluate(()=>zoom>1));
  await click('#home');await settle();
  await click('#grade');await click('#plus');await settle();
  assert(await page.evaluate(z=>zoom>z&&mode==='grade',initial.zoom));
  await click('#compare');await click('#home');await settle();
  await page.evaluate(()=>window.scrollTo(0,0));await settle();
  const [px,py]=await page.evaluate(()=>screen(toGrid(selected.points.at(-1))));
  const box=await page.locator('#chart').boundingBox();
  if(touch)await page.touchscreen.tap(box.x+px,box.y+py);else await page.mouse.click(box.x+px,box.y+py);
  await settle();
  assert(await page.evaluate(i=>portMode&&selected.id===i.id&&zoom>i.zoom,initial),'select port on '+key);
  await click('#home');await settle();
  const [x,y]=await page.evaluate(()=>screen(toGrid(data.towns[selected.from].xy)));
  const rect=await page.locator('#chart').boundingBox();
  if(touch)await page.touchscreen.tap(rect.x+x,rect.y+y);else await page.mouse.click(rect.x+x,rect.y+y);
  assert(await page.evaluate(()=>!!filter));
  await click('#home');
  for(let i=0;i<n;i++){
   await page.selectOption('#route',{index:i});
   assert(await page.evaluate(i=>selected===data.ports[i]&&selected.profile.length===120&&zoom>1&&$('km').textContent===selected.km+' km',i));
  }
  await click('#home');await click('#height');await click('#compare');
  await click('#ports');await settle();
  assert.equal(await options.count(),key==='han'?7:49);
  assert(await page.evaluate(()=>!portMode&&!$('ports').checked));
  await click('#quays');await settle();
  assert.equal(await options.count(),n);
  await click('#intercity');await settle();
  assert(await page.evaluate(()=>!portMode&&$('ports').checked));
  await click('#quays');
  await page.selectOption('#route',{index:key==='han'?2:13});await settle();
  await page.screenshot({path:dir+key+(touch?'-mobile':'-desktop')+'-detail.png',fullPage:true});
  const file=page.waitForEvent('download');
  await click('#export');
  const result=await file;
  assert.equal(result.suggestedFilename(),key+'.geojson');
  assert.deepEqual(fs.readFileSync(await result.path()),fs.readFileSync(dir+'public/'+key+'.geojson'));
  console.log(touch?'touch':'desktop',key,n,'port approaches, profile and GeoJSON OK');
 }
 await click('[data-zone=han]');await settle();
 assert.equal(Object.keys(requests).length,4);assert(Object.values(requests).every(n=>n===1));
 assert.deepEqual(errors,[]);
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{await audit(browser,false);await audit(browser,true)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
