// Read the actual population layer, independently of the diagnostic overlays.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const b='build/m310/',base=process.argv.includes('--base'),side=base?'before':'after';
const {repairs}=JSON.parse(fs.readFileSync(b+'audit.json'));
const hash=v=>require('node:crypto').createHash('sha256').update(JSON.stringify(v)).digest('hex');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1620,height:1020},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(!r.ok()&&r.url().includes('assets/map-'))errors.push(r.url())});
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+(base?8951:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  await page.locator('#scenario').selectOption('mainland208-10');
  await page.locator('input[name=faction][value=wei]').check();
  await page.locator('#full-world').check();
  await page.locator('#begin').click();
  await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
  await page.waitForTimeout(1700);
  for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)
   await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  const map=page.locator('#world-map');
  const colour=page.locator('#map-realm-colour');
  if(await colour.getAttribute('aria-pressed')==='true')await colour.click();
  const geometry=await map.evaluate(svg=>{
   const values=(sel,attrs)=>Array.from(svg.querySelectorAll(sel),el=>attrs.map(a=>el.getAttribute(a)));
   return {cities:values('.city-hit-area',['x','y','width','height','transform']),
    roads:values('#map-land-geometry,path.road-underlay',['d']),
    water:values('.river-lane,.coastal-lane,[data-work-channel]',['d','data-river-route','data-coastal-route','data-work-channel']),
    bridges:values('[data-river-bridge]>path:first-child',['d'])};
  });
  const shape=Object.fromEntries(Object.entries(geometry).map(([k,v])=>[k,[v.length,hash(v)]]));
  assert.equal(shape.cities[0],196);
  for(const [id,x,y] of [['okjeo',1444,302],['huangzhong',760,400]]){
   await page.mouse.move(2,2);
   await page.evaluate(([x,y])=>mapNavigation.focus(x,y,16),[x,y]);
   await page.waitForTimeout(500);
   await map.evaluate(svg=>Promise.all([...svg.querySelectorAll('#map-detail image')].map(n=>{
    const img=new Image();img.src=n.getAttribute('href');return img.decode();
   })));
   await map.screenshot({path:b+id+'-'+side+'.png'});
  }
  await page.locator('#map-topics [data-topic=people]').click();
  await page.locator('#topic-index').click();
  const list=page.locator('#map-topic-list');
  const areas=await map.locator('[data-people-district]').evaluateAll(nodes=>Object.fromEntries(nodes.map(n=>[n.dataset.peopleDistrict,+n.dataset.area])));
  assert.equal(Object.keys(areas).length,196);
  await list.locator('[data-people-metric=density]').click();
  for(const r of repairs){
   const row=list.locator('[data-locate="'+r.id+'"]');
   assert.equal(areas[r.id],r[side],r.id);
   const info=await row.innerText();
   assert(info.includes(r[side].toLocaleString('en-US')+' km²'),r.id+' '+info);
   console.log(side,r.id,areas[r.id],(await row.locator('b').innerText()));
  }
  const file=b+'ui-'+side+'.json';
  fs.writeFileSync(file,JSON.stringify({shape,areas},null,2)+'\n');
  if(!base){
   const old=JSON.parse(fs.readFileSync(b+'ui-before.json'));
   assert.deepEqual(shape,old.shape);
   for(const {id,after} of repairs)old.areas[id]=after;
   assert.deepEqual(areas,old.areas);
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
