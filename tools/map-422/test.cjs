'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const data=process.env.REQUIRE_424?require('../../build/m424/public/water208.json'):require('../../build/m422/public/water208.json');
const root='http://127.0.0.1:'+(process.env.PORT||18982)+'/';
async function test(browser,touch){
 const device=touch?'mobile':'desktop';
 const page=await browser.newPage({viewport:touch?{width:390,height:844}:{width:1370,height:855},isMobile:touch,hasTouch:touch});
 page.setDefaultTimeout(12000);
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 const click=s=>touch?page.locator(s).first().tap():page.locator(s).first().click();
 const loaded=()=>page.waitForSelector('#loading',{state:'hidden'});
 await page.goto(root+'#hydro/zhang');await loaded();
 assert.equal(await page.locator('#item option').count(),data.items.length+1);
 assert.equal(await page.locator('#tile option').count(),29);
 const check=async text=>assert((await page.innerText('#record')).includes(text),text);
 await check('昌亭');await check('二丈');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await page.waitForTimeout(400);
 await page.screenshot({path:'build/m422/'+device+'.png'});
 await click('#record summary');
 assert.equal(await page.locator('button[data-anchor]').count(),8);
 await click('button[data-anchor="4"]');
 assert(await page.evaluate(()=>z>=12));
 await click('#layer-uncertain');await click('#layer-proxy');
 await click('[data-mode=both]');await click('#locate');
 assert(await page.evaluate(()=>document.querySelector('#legend-old')!==null));
 await click('#examples [data-site=hutuo]');await check('饶阳南');
 await check('缺测');
 await click('#layer-variant');await click('#layer-city');
 await click('[data-mode=old]');await click('[data-mode=new]');
 for(const base of ['grade','form','relief','height'])await click('[data-base='+base+']');
 await click('#layer-city');await click('#layer-width');
 await page.locator('#search').fill('雲夢');
 await page.locator('#item').selectOption('yunmeng');
 await check('季节性');await click('#examples [data-site=delta]');await check('淤进');
 await page.locator('#tile').selectOption('D2-2');
 await click('#home');await check('全国古水系');
 await page.locator('#item').selectOption('zhang');
 await page.waitForTimeout(250);
 const [x,y]=await page.evaluate(()=>screen([(115.52-72)*26,(50-37.54)*30]));
 const r=await page.locator('canvas').boundingBox();
 if(touch)await page.touchscreen.tap(x+r.x,y+r.y);else await page.mouse.click(x+r.x,y+r.y);
 await check('昌亭');
 assert.equal(await page.evaluate(()=>{
  const el=document.querySelector('#item');
  for(const item of [...el.options].slice(1)){
   el.value=item.value;el.dispatchEvent(new Event('change'));
   if(!document.querySelector('#record h2')?.textContent.includes(item.textContent)||!document.querySelector('#record .source'))return item.value;
  }
  return 'ok';
 }),'ok');
 for(const ext of ['geojson','json','gpkg'])assert.equal((await page.request.head(root+'water208.'+ext)).status(),200);
 assert.equal((await page.request.head(root+'asia.zip')).status(),404);
 await click('a[href="#national"]');await page.waitForSelector('#epoch');
 await click('.hydro-link');await page.waitForSelector('#layer-width');
 await loaded();await check('全国古水系');
 assert.deepEqual(errors,[]);await page.close();
 console.log(device,data.items.length,'records, anchors, three modes, search, overlays, terrain, downloads and return OK');
}
(async()=>{
 const browser=await chromium.launch();
 try{await test(browser,false);await test(browser,true)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
