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
 const coastal=await page.isVisible('[data-id="bohai-sea"]');
 const survey=await page.isVisible('#review-link');
 const xinhe=await page.isVisible('#xinhe-link');
 if(process.env.REQUIRE_420)assert(xinhe);
 if(xinhe){
  await click('#xinhe-link');await go('xinhe');
  assert.match(await page.innerText('#record'),/东接渤海至辽西航线/);
  const modes=new Set();
  for(const mode of ['old','new','both']){
   await click('[data-phase="'+mode+'"]');await settle();
   assert.equal(await page.evaluate(()=>pins.filter(p=>p[1]==='xinhe').length),mode==='old'?0:2);
   assert(await page.evaluate(()=>['yuyang','youbeiping'].every(id=>pins.some(p=>p[1]===id&&p[5]))));
   modes.add(await page.evaluate(()=>canvas.toDataURL().length));
  }
  assert.equal(modes.size,3);
  for(const [name,id] of [['渔阳新河港','yuyang'],['右北平港','youbeiping']]){
   await click('#related button:has-text("'+name+'")');await go(id);
   assert(await page.evaluate(()=>hits.some(h=>h[4]==='xinhe')));
   await click('#related button:has-text("新河联运全线")');await go('xinhe');
  }
  await click('#related button:has-text("渤海至辽西")');await go('voyage-107');
  await click('[data-id="yan"]');await go('yan');
 }
 if(process.env.REQUIRE_419)assert(survey);
 if(survey){
  await click('#review-link');await go('crossings');
  assert.equal(await page.locator('#review-list button').count(),31);
  assert.equal(await page.evaluate(()=>pins.filter(p=>p[1].startsWith('ford-')).length),31);
  assert.equal(await page.inputValue('#item'),'crossings');
  await click('#review-list button:has-text("钜鹿东口")');await go('ford-02');
  assert.equal(await page.locator('.review-roads button').count(),3);
  await click('#related button:has-text("下一处")');await go('ford-03');
  await page.fill('#search','界桥');await click('#locate');await go('ford-19');
  assert.match(await page.innerText('#record'),/初平三年/);
  assert.equal(await page.locator('#record a').count(),2);
  const modes=new Set();
  for(const mode of ['old','new','both']){
   await click('[data-phase="'+mode+'"]');await settle();
   modes.add(await page.evaluate(()=>canvas.toDataURL().length));
  }
  assert.equal(modes.size,3);
  await click('.review-roads button:has-text("#19")');await go(encodeURIComponent('julu:qinghe:land'));
  await click('#related button:has-text("考证 · 清河西港")');await go('ford-19');
  await click('.review-roads button:has-text("查看清河西港")');await go('qinghe-west');
  for(const k of ['shared','review']){
   await click('#layer-'+k);await settle();
   assert(await page.evaluate(k=>layers[k],k));
   await click('#layer-'+k);
  }
  await click('[data-id="yan"]');await go('yan');
 }
 if(process.env.REQUIRE_418)assert(coastal);
 if(coastal){
  await click('[data-id="city-leling"]');await go('city-leling');
  assert.match(await page.innerText('#record'),/213 年 1 月/);
  assert.equal(await page.locator('#related button').count(),2);
  for(const enabled of [false,true]){
   await click('#layer-later');await settle();
   assert.equal(await page.evaluate(()=>pins.some(p=>p[1]==='city-leling')),enabled);
  }
  await click('#related button:has-text("济南")');await go(encodeURIComponent('jinan:leling:land'));
  assert.match(await page.innerText('#record'),/共用济南港接路与拟议北岸接点/);
  assert.match(await page.innerText('#record'),/过水 2 处，待核 1 处/);
  for(const mode of ['old','new','both']){
   await click('[data-phase="'+mode+'"]');await settle();
   assert.equal(await page.evaluate(()=>pins.some(p=>p[4]==='拟议北岸接点')),mode!=='old');
  }
  for(const target of ['过水待核','拟议渡线']){
   await click('#related button:has-text("'+target+'")');await settle();
  }
  await click('#related button:has-text("乐陵")');await go('city-leling');
  await click('#related button:has-text("平原")');await go(encodeURIComponent('pingyuan:leling:land'));
  assert.match(await page.innerText('#record'),/全程走陆路，无需过水/);
  for(const [id,key,label] of [['baima','dongjun:wei:land','白马津'],['cangting','dongping:pingyuan:land','仓亭津']]){
   await click('[data-id="'+id+'"]');await go(id);
   await page.locator('#related button').filter({hasText:id==='baima'?'魏郡':'平原'}).first().click();
   await go(encodeURIComponent(key));
   assert((await page.innerText('#record')).includes('经'+label+'及两岸接路'));
  }
  await click('[data-id="bohai-sea"]');await go('bohai-sea');
  assert.match(await page.innerText('#record'),/渤海内河港 → 渤海海港 → 外海航线/);
  assert.equal(await page.locator('#related details button').count(),17);
  for(const mode of ['old','new','both']){
   await click('[data-phase="'+mode+'"]');await settle();
   const labels=await page.evaluate(()=>pins.map(p=>p[4]));
   assert.equal(labels.includes('旧海港'),mode!=='new');
   assert.equal(labels.includes('外海汇入点'),mode!=='old');
   assert.equal(labels.includes('渤海海港'),mode!=='old');
  }
  await click('#related button:has-text("渤海内河港")');await go('bohai');
  await click('#related button:has-text("渤海海港")');await go('bohai-sea');
  await click('#related summary');await click('#related button:has-text("辽东")');await go('voyage-125');
  await click('[data-id="yan"]');await go('yan');
 }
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
 assert.equal(count,xinhe?695:survey?694:coastal?662:647);
 await click('#files summary');
 const links=await page.locator('#links a').evaluateAll(as=>as.map(a=>a.href));
 assert.equal(links.length,xinhe?20:survey?19:coastal?18:revised?16:15);
 for(const link of links)assert.equal((await page.request.head(link)).status(),200,link);
 if(revised){
  const fresh=page.waitForEvent('download');
  await click('[download="connections.geojson"]');
  assert.deepEqual(fs.readFileSync(await (await fresh).path()),fs.readFileSync('build/m417/public/connections.geojson'));
  console.log('three ferries, six heads, toggle, mouth comparison, voyage link and GeoJSON OK');
 }
 if(xinhe){
  const fresh=page.waitForEvent('download');
  await click('[download="xinhe.geojson"]');
  assert.deepEqual(fs.readFileSync(await (await fresh).path()),fs.readFileSync('build/m420/public/xinhe.geojson'));
  console.log('Xinhe west and sea joins, port links, phases and GeoJSON OK');
 }
 if(survey){
  const next=page.waitForEvent('download');
  await click('[download="survey419.geojson"]');
  assert.deepEqual(fs.readFileSync(await (await next).path()),fs.readFileSync('build/m419/public/survey419.geojson'));
  console.log('31 crossing records, Jieqiao search, related routes, shared layer, phases and GeoJSON OK');
 }
 if(coastal){
  const roads=page.waitForEvent('download');
  await click('[download="roads.geojson"]');
  assert.deepEqual(fs.readFileSync(await (await roads).path()),fs.readFileSync('build/m418/public/roads.geojson'));
  console.log('Leling both roads, dated layer, pending crossing and proposed landing and GeoJSON OK');
  const link=page.waitForEvent('download');
  await click('[download="bohai.geojson"]');
  assert.deepEqual(fs.readFileSync(await (await link).path()),fs.readFileSync('build/m418/public/bohai.geojson'));
  console.log('Bohai two piers, old/new/both, 17 explorations and GeoJSON OK');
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
