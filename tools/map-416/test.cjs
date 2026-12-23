'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const url='http://127.0.0.1:'+(process.env.PORT||8968)+'/';
async function audit(browser,touch){
 const page=await browser.newPage({viewport:touch?{width:390,height:844}:{width:1440,height:900},hasTouch:touch,isMobile:touch});
 page.setDefaultTimeout(10000);
 const errors=[],requests=[];
 page.on('pageerror',e=>errors.push(e.stack));
 page.on('response',r=>{
  if(r.status()>=400)errors.push(r.url());
  if(/\.(bin|json)$/.test(r.url()))requests.push(r.url().split('/').at(-1));
 });
 const click=q=>touch?page.locator(q).tap():page.locator(q).click();
 const settle=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
 const go=async id=>{
  await page.waitForFunction(id=>location.hash==='#'+id&&document.getElementById('loading').hidden,id);
  await settle();
 };
 await page.goto(url+'#yan');await go('yan');
 assert.match(await page.innerText('#record'),/章武.*燕郡/s);
 assert.match(await page.innerText('#record'),/22.9 km/);
 assert.equal(await page.locator('#record a').count(),3);
 assert(await page.evaluate(()=>hits.some(h=>h[4]==='yan'&&h[2]>20)));
 await page.locator('#chart').click({position:{x:123,y:157}});
 assert.match(await page.innerText('#reading'),/坡度/);
 const revised=await page.isVisible('#delta');
 if(process.env.REQUIRE_417)assert(revised);
 if(revised){
  for(const id of ['yanjin','baima','cangting']){
   await click('[data-id="'+id+'"]');await go(id);
   assert.match(await page.innerText('#record'),/渡口两岸接路/);
   assert.equal(await page.locator('#record table:first-of-type tr').count(),2);
   assert.equal(await page.evaluate(()=>pins.filter(p=>p[1]===current.id&&p[2]==='square').length),2);
  }
  await click('#layer-ferry');await settle();
  assert(!await page.evaluate(()=>pins.some(p=>p[1]===current.id&&p[2]==='square')));
  await click('#layer-ferry');
  await click('[data-id="history-mouth"]');await go('history-mouth');
  assert.match(await page.innerText('#record'),/济南至辽东、东莱共用/);
  const frames=new Set();
  for(const phase of ['old','new','both']){
   await click('[data-phase="'+phase+'"]');await settle();
   frames.add(await page.evaluate(()=>canvas.toDataURL().length));
  }
  assert.equal(frames.size,3);
  await click('#related button:has-text("东莱")');await settle();
  assert.match(await page.innerText('#record'),/济南.*东莱/s);
  await click('#related button:has-text("查看黄河口改线")');await go('history-mouth');
  await click('[data-id="yan"]');await go('yan');
 }
 await click('#related button:has-text("渔阳")');await go('voyage-84');
 assert.match(await page.innerText('#record'),/206 年/);
 await click('[data-id="yuyang-north"]');await go('yuyang-north');
 await click('[data-id="qinghe-west"]');await go('qinghe-west');
 await click('#related button:has-text("全段")');await settle();
 await click('[data-id="hanzhong"]');await go('hanzhong');
 for(const phase of ['old','new','both']){
  await click('[data-phase="'+phase+'"]');await settle();
  assert.equal(await page.evaluate(()=>phase),phase);
 }
 for(const key of ['world','both','han','d22']){
  await click('[data-view="'+key+'"]');await go(key);
 }
 for(const k of ['game','form','relief','grade','height']){
  await click('[data-base="'+k+'"]');await settle();
  assert.equal(await page.evaluate(()=>base),k);
 }
 for(const k of ['area','river','coast','historical','legacy','oldPorts','oldLane','gameBridge','gameRoad','otherRoad','otherLane','future','display']){
  await click('#layer-'+k);
 }
 await page.selectOption('#type','history');
 await page.selectOption('#item','history-yellow');await go('history-yellow');
 assert.match(await page.innerText('#record'),/黄河/);
 await page.fill('#search','燕郡港');await click('#locate');await go('yan');
 await click('#plus');await click('#minus');await click('#focus');await settle();
 const count=await page.evaluate(()=>{
  const saved=current;
  for(const e of index.values()){
   if(!e.pts.length||e.pts.some(p=>!Number.isFinite(p[0]+p[1])))throw Error(e.id);
   info(e);
   if(!document.getElementById('record').innerText.trim())throw Error(e.id);
  }
  info(saved);return index.size;
 });
 assert.equal(count,647);
 await click('#files summary');
 const links=await page.locator('#links a').evaluateAll(as=>as.map(a=>a.href));
 assert.equal(links.length,revised?16:15);
 for(const link of links)assert.equal((await page.request.head(link)).status(),200,link);
 if(revised){
  const fresh=page.waitForEvent('download');
  await click('[download="connections.geojson"]');
  assert.deepEqual(fs.readFileSync(await (await fresh).path()),fs.readFileSync('build/m417/public/connections.geojson'));
  console.log('three ferries, six heads, toggle, mouth comparison, voyage link and GeoJSON OK');
 }
 const download=page.waitForEvent('download');
 await click('[download="additions.geojson"]');
 assert.deepEqual(fs.readFileSync(await (await download).path()),fs.readFileSync('build/m416/public/additions.geojson'));
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(requests.sort(),['atlas.json','d22.bin','han.bin','layers.bin']);
 assert.deepEqual(errors,[]);
 console.log(touch?'touch':'desktop','records',count,'views 4 bases 5 phases 3 layers 13 files',links.length,'data requests 4 errors 0');
 await page.close();
}
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{await audit(b,false);await audit(b,true)}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
