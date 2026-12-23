// Capture the live campaign at the same close-up camera positions.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const early=process.argv.includes('--early');
const b='build/m324/',base=process.argv.includes('--base'),side=base?'before':'after';
const hash=v=>require('node:crypto').createHash('sha256').update(JSON.stringify(v)).digest('hex');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1620,height:1020},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(!r.ok()&&r.url().includes('assets/map-'))errors.push(r.url())});
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+(base?Number(process.env.BASE_PORT||8947):Number(process.env.TEST_BOARD_PORT||8947))+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  await page.locator('#scenario').selectOption(early?'mainland184-02':'mainland208-10');
  if(early)await page.locator('input[name=faction]:enabled').first().check();
  else await page.locator('input[name=faction][value=wei]').check();
  const map=page.locator('#world-map');
  const check=async centre=>{
    const bounds=await map.evaluate(svg=>svg.getBoundingClientRect().width/svg.viewBox.baseVal.width);
    const zoom=await page.evaluate(()=>mapCamera.zoom);
    const paths=[];
    for(const target of [.95,1.8,3.2,.95]){
     await page.evaluate(([c,z])=>mapNavigation.focus(...c,z),[centre,zoom*target/bounds]);
     await page.waitForTimeout(350);
     const state=await map.evaluate(svg=>({
       range:svg.dataset.range,proj:svg.dataset.projection,
       decks:svg.querySelector('.bridge-trails .span-boards')?.getAttribute('d'),
       visible:getComputedStyle(svg.querySelector('.bridge-trails')).display,
       old:getComputedStyle(svg.querySelector('.bridge-register')).display,
       base:svg.querySelectorAll('.bridge-roads').length,
       d:getComputedStyle(svg.querySelector('#map-land-geometry')).d,
       display:getComputedStyle(svg.querySelector('use.road-line')).display,
       road:[...svg.querySelectorAll('path.road-line[data-trail]')].map(el=>getComputedStyle(el).d),
       images:svg.querySelectorAll('.bridge-trails').length}));
     assert.equal(state.images,1);
     assert(state.d.includes('Q')&&!state.d.includes('NaN'));
     assert.notEqual(state.display,'none');
     assert.match(state.decks,/^M/);
     assert.equal(state.old,'none');
     assert.equal(state.base,0);
     assert(state.road.some(d=>d.includes('Q')));
     assert.notEqual(state.visible,'none');
     paths.push([state.range,hash(state.d),hash(state.road),hash(state.decks)]);
    }
    console.log('camera',paths.map(p=>p[0]),paths[0].slice(1));
    assert.deepEqual(paths.map(p=>p[0]),['atlas','regional','local','atlas']);
    assert.equal(new Set(paths.map(p=>p.slice(1).join())).size,1);
  };
  if(!base&&!early){
   await page.locator('#full-world').uncheck();
   await page.locator('#map-projection').click();
   await page.waitForTimeout(450);
   assert.equal(await map.getAttribute('data-projection'),'laea');
   await page.evaluate(()=>mapNavigation.focus(679,455,12));
   await page.waitForTimeout(500);
   await check([679,455]);
   await page.locator('#all-map').click();
   await page.locator('#map-projection').click();
  }
  await page.locator('#full-world').check();
  await page.locator('#begin').click();
  await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
  await page.waitForTimeout(1700);
  for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)
   await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  const colour=page.locator('#map-realm-colour');
  if(await colour.getAttribute('aria-pressed')==='true')await colour.click();
  if(!base&&!early){
   const ties=await map.evaluate(svg=>{
    const chart=GameMapRegistration;
    return {
     transfers:chart.path('M964 199L995 187')+'|'+chart.path('M995 187L1017 177'),
     signs:svg.querySelectorAll('[data-map-wharf]').length,
     berths:view.catalog.transport_infrastructure.nodes.map(n=>chart.wharf(n).berth)
    };
   });
   assert(ties.transfers.includes('L1203.9 375.6|M1203.9 375.6L1205.7'));
   assert.equal(ties.signs,ties.berths.length);
   assert.equal(ties.signs,6);
   console.log('Live berths',ties.berths);
   for(const [key,district,seat] of [['yingchuan','潁川','陽翟'],['danyang','丹陽','宛陵']]){
    const marker=map.locator(`.city-hit[data-city="${key}"]`);
    assert((await marker.getAttribute('aria-label')).startsWith(district),key+' district');
    assert((await marker.locator('title').textContent()).includes(seat),key+' seat');
   }
  }
  const geometry=await map.evaluate(svg=>{
   const values=(sel,attrs)=>Array.from(svg.querySelectorAll(sel),el=>attrs.map(a=>el.getAttribute(a)));
   return {cities:values('.city-hit-area',['x','y','width','height','transform']),
    roads:values('#map-land-geometry,path.road-underlay',['d']),
    water:values('.river-lane,.coastal-lane,[data-work-channel]',['d','data-river-route','data-coastal-route','data-work-channel']),
    bridges:values('[data-river-bridge]>path:first-child',['d'])};
  });
  const shape=Object.fromEntries(Object.entries(geometry).map(([k,v])=>[k,[v.length,hash(v)]]));
  if(!early)assert.equal(shape.cities[0],196);
  const leaders=await map.locator('.fort-leaders circle').count();
  console.log('leaders',leaders);
  assert.equal(leaders,0);
  await page.addStyleTag({content:"#world-map #map-names{display:none!important}"});
  for(const [id,x,y] of [['langya', 1207, 442], ['youbeiping', 1180, 307], ['mathura', 146.771, 676.383], ['shujun', 835.351, 582.723], ['wusun', 155.385, 228.548], ['yidu', 1022.848, 588.262], ['xiangdong', 1051.887, 690.554], ['runan', 1119.05, 521.411], ['qichun', 1135.283, 588.585], ['linhe', 1031.662, 772.366], ['nanjun', 1044.815, 588.003], ['hongnong', 1013.899, 460.557], ['ruyin', 1129.777, 502.079]]){
   await page.mouse.move(2,2);
   await page.evaluate(([x,y])=>mapNavigation.focus(x,y,46),[x,y]);
   await page.waitForTimeout(600);
   await map.evaluate(svg=>Promise.all([...svg.querySelectorAll('#map-detail image')].map(n=>{
    const img=new Image();img.src=n.getAttribute('href');return img.decode();
   })));
   if(!base){
    await page.waitForFunction(()=>!document.querySelector('#roadside-detail[data-pending]'));
    const count=await map.locator('#roadside-detail image').count();
    console.log(id,count,'patches');

   }
   await map.screenshot({path:b+id+'-'+side+'.png'});
  }
  if(!base&&!early){
   await check([924,490]);
  }
  fs.writeFileSync(b+(early?'early-':'')+side+'.json',JSON.stringify(geometry));
  console.log(side,shape,errors);
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
