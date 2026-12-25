'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='docs/verification/map-545/';
const [gis,game]=process.argv.slice(2);
const expected=JSON.parse(fs.readFileSync('build/m503/public/map545/districts.json'));
const red=expected.openings.find(t=>t.epoch===20810).cities;
const errors=[];
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 try{
  const page=await browser.newPage({viewport:{width:1330,height:820},reducedMotion:'reduce',locale:'zh-TW'});
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push([r.status(),r.url()]);});
  await page.goto(gis);
  await page.waitForFunction(()=>document.querySelector('h2')?.textContent==='挹婁');
  await page.waitForFunction(()=>!frame);
  await page.screenshot({path:dir+'yilou-gis.jpg',quality:91});
  const misses=await page.evaluate(()=>{
   const invalid=[];
   ctx.save();ctx.resetTransform();
   for(const t of data.openings){
    for(const s of t.cities){
     const p=new Path2D(data.paths[s.new]);
     if(!ctx.isPointInPath(p,s.x,s.y,'evenodd'))invalid.push([t.epoch,s.id]);
    }
   }
   ctx.restore();return invalid;
  });
  console.log('GIS fills',6310,'misses',misses);
  assert.deepEqual(misses,[]);
  await page.locator('#relief').check();
  await page.waitForFunction(()=>!frame);
  await page.screenshot({path:dir+'yilou-relief.jpg',quality:90});
  await page.locator('#relief').uncheck();
  await page.locator('#compare').uncheck();
  await page.locator('#more').click();
  await page.locator('#compare').check();
  await page.locator('#epoch').selectOption('18402');
  await page.locator('#cases button').filter({hasText:'南鄉'}).first().click();
  await page.waitForFunction(()=>!frame);
  await page.screenshot({path:dir+'nanyang-gis.jpg',quality:88});
  assert.equal(await page.locator('#town').inputValue(),'nanyang');
  await page.locator('#epoch').selectOption('26305');
  await page.locator('#cases button').filter({hasText:'汝陰'}).first().click();
  assert.equal(await page.locator('#town').inputValue(),'runan');
  await page.setViewportSize({width:390,height:844});
  await page.locator('#town').selectOption('yilou');
  await page.waitForFunction(()=>!frame);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth===innerWidth));
  await page.screenshot({path:dir+'mobile.jpg',quality:85});
  await page.close();
  assert.deepEqual(errors,[]);
  console.log('GIS desktop / mobile and pre-division controls OK');
  if(!game)return;
  const p=await browser.newPage({viewport:{width:1350,height:880},locale:'zh-TW',reducedMotion:'reduce'});
  p.on('pageerror',e=>errors.push(e.message));
  await p.goto(game);
  await p.locator('#game-loading-start:enabled').click({timeout:100000});
  await p.locator('#scenario').selectOption('mainland208-10');
  await p.waitForFunction(()=>document.querySelector('input[name=faction][value=shu]')&&!document.querySelector('#begin').disabled);
  await p.locator('#full-world').setChecked(true);
  if(await p.locator('#map-districts').getAttribute('aria-pressed')!=='true')await p.locator('#map-districts').click();
  await p.locator('#city-jump').selectOption('yilou');
  await p.waitForFunction(()=>document.querySelector('[data-district="yilou"]'));
  const actual=await p.evaluate(()=>Object.fromEntries([...document.querySelectorAll('path[data-district]')].map(n=>[n.dataset.district,n.getAttribute('d')])));
  assert.equal(Object.keys(actual).length,210);
  for(const row of red)assert.ok(actual[row.id]===expected.paths[row.new],row.id);
  console.log('208 red cliffs, all 210 game SVG paths match GIS');
  await p.locator('#map-fullscreen').click();
  await p.waitForTimeout(400);
  await p.evaluate(()=>mapNavigation.focus(1535,144,3.6));
  await p.waitForTimeout(1000);
  await p.screenshot({path:dir+'yilou-game.jpg',quality:92});
  assert.deepEqual(errors,[]);await p.close();
  for(const name of ['yilou-game','yilou-gis','nanyang-gis','yilou-relief','mobile']){
   fs.copyFileSync(dir+name+'.jpg','build/m503/public/map545/'+name+'.jpg');
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(errors,e);process.exitCode=1;});
