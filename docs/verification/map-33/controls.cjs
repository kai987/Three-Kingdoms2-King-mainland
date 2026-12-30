const {chromium,devices}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const url='http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/#red-fleet';
const dir='build/m33/';
fs.mkdirSync(dir,{recursive:true});
async function run(browser,mobile){
 const device=mobile?'touch':'desktop';
 const page=await browser.newPage({...devices[mobile?'iPhone 13':'Desktop Chrome'],...(!mobile&&{viewport:{width:1440,height:900}}),reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto(url);
 await page.locator('#game-loading-start').click({timeout:165000});
 assert.equal(await page.isChecked('#full-world'),false);
 await page.locator('input[name=faction][value=wei]').check();
 await page.evaluate(()=>document.fonts.ready);
 const click=id=>mobile?page.locator(id).tap():page.locator(id).click();
 const wash=page.locator('#map-realm-colour');
 const opacity=()=>page.locator('.realm-tints').evaluate(g=>+getComputedStyle(g).opacity);
 async function toggle(on){
  assert.equal(await wash.count(),1);
  const box=await page.getAttribute('#world-map','viewBox');
  const game=await page.evaluate(()=>JSON.stringify(view.game));
  await click('#map-realm-colour');
  assert.equal(await page.getAttribute('#world-map','viewBox'),box);
  assert.equal(await page.evaluate(()=>JSON.stringify(view.game)),game);
  assert.equal(await wash.getAttribute('aria-pressed'),String(on));
  assert.equal((await opacity())>0,on);
 }
 await toggle(false);
 // Find a real unobscured painted territory, then use the pointer, not
 // dispatchEvent, so an invisible overlay swallowing a click fails here.
 await page.locator('#world-map').scrollIntoViewIfNeeded();
 const hit=await page.locator('#world-map').evaluate(svg=>{
  const rect=svg.getBoundingClientRect();
  for(let y=rect.top+6;y<rect.bottom;y+=9)for(let x=rect.left+6;x<rect.right;x+=9){
   const el=document.elementFromPoint(x,y);
   if(el?.matches('[data-territory].selectable-realm:not(.selected-realm)'))return [x,y,el.dataset.faction];
  }
 });
 assert.ok(hit);
 if(mobile)await page.touchscreen.tap(hit[0],hit[1]);else await page.mouse.click(hit[0],hit[1]);
 await page.waitForSelector('input[name=faction][value="'+hit[2]+'"]:checked',{state:'attached',timeout:5000});
 assert.equal(await opacity(),0);
 await page.locator('input[name=faction][value=wei]').check();
 console.log(device,'selected through transparent fill',hit[2]);
 async function check(stage){
  await click('#all-map');
  const before=await page.evaluate(()=>JSON.stringify(view.game));
  await click('#map-closeup');
  assert.equal(await opacity(),0);
  await toggle(true);
  await toggle(false);
  const row=await page.locator('#world-map').evaluate(async svg=>{
   const box=svg.getBoundingClientRect(),dock=document.querySelector('#map-dock');
   const images=Array.from(svg.querySelectorAll('#map-detail image'));
   for(const node of images){const pic=new Image();pic.src=node.getAttribute('href');await pic.decode()}
   const city=svg.querySelector('.city-hit.selected .city-hit-area')?.getBoundingClientRect();
   const trunk=svg.querySelector('path.trail-ink');
   const curved=[...svg.querySelectorAll('path.road-line')].filter(p=>getComputedStyle(p).d.includes('Q')).length;
   const sizes=new Set([...svg.querySelectorAll('.fort-pivot')].map(p=>p.style.getPropertyValue('--miniature')));
   const skins=svg.querySelectorAll('#map-landscape>image').length;
   return {curved,steps:sizes.size,skins,trunk:getComputedStyle(trunk).display!=='none'&&getComputedStyle(trunk).d.includes('Q'),
    zoom:+svg.dataset.zoom,projection:svg.dataset.projection,range:svg.dataset.range,
    width:box.width,height:box.height,tiles:images.map(n=>n.dataset.tile),
    city:svg.querySelector('.city-hit.selected')?.dataset.city,
    inFrame:!!city&&city.left<box.right&&city.right>box.left&&city.top<box.bottom&&city.bottom>box.top,
    dockOverflow:dock.scrollWidth-dock.clientWidth};
  });
  console.log(JSON.stringify({device,stage,...row}));
  await page.locator('#map-dock').scrollIntoViewIfNeeded();
  await page.screenshot({path:dir+device+'-'+stage+'.png'});
  assert(row.trunk&&row.curved>0&&row.steps>4&&row.skins===0);
  assert(row.zoom>4&&row.zoom<=24&&row.inFrame);
  assert(row.tiles.length&&row.tiles.every(id=>id.startsWith(row.projection+'-')));
  assert(row.dockOverflow<=1);
  assert.equal(await page.evaluate(b=>JSON.stringify(view.game)===b,before),true);
  await click('#region');
  assert.equal(await page.getAttribute('#world-map','data-zoom'),'3');
  await click('#all-map');
  assert.equal(await page.getAttribute('#world-map','data-zoom'),'1');
  assert.equal(await page.locator('path.trail-ink').isVisible(),false);
  assert.equal(await page.locator('use.road-line').first().isVisible(),true);
 }
 await check('opening');
 await click('#map-projection');
 await page.waitForSelector('#world-map[data-projection=laea]');
 await check('lambert');
 await click('#map-projection');
 await page.waitForSelector('#world-map[data-projection=eqc]');
 await click('#begin');
 await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'),null,{timeout:90000});
 await page.waitForTimeout(1800);
 for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
 await page.locator('#city-jump').selectOption('yingchuan');
 await check('campaign');
 assert.deepEqual(errors,[]);
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const results=await Promise.allSettled([run(browser,false),run(browser,true)]);
  for(const r of results)if(r.status==='rejected'){console.error(r.reason);process.exitCode=1}
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
