// Run from the repository root against the locally built static site.
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs'),assert=require('node:assert/strict');
const hash=value=>require('node:crypto').createHash('sha256').update(JSON.stringify(value)).digest('hex');
const target='build/m30/';
fs.mkdirSync(target,{recursive:true});
async function capture(browser,baseline){
 const page=await browser.newPage({viewport:{width:1800,height:1060},reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 if(baseline){
  // Same packaged scenario and viewport. Restore the previous presentation and
  // bitmaps only, without writing to the working tree or modifying save data.
  for(const name of ['app.js','map-landscape.js','court.css','assets/map-wide.webp','assets/map-regions.webp']){
   const body=execFileSync('git',['show','7f3b3c89:game/'+name],{maxBuffer:20000000});
   await page.route('**/'+name+'?*',route=>route.fulfill({body,contentType:name.endsWith('css')?'text/css':name.endsWith('js')?'application/javascript':'image/webp'}));
  }
 }
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto(process.env.MAP_URL||'http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/#red-fleet');
 await page.locator('#game-loading-start').click({timeout:165000});
 await page.locator('input[name=faction][value=wei]').check();
 await page.mouse.move(5,5);
 await page.evaluate(()=>document.fonts.ready);
 const rows={};
 async function save(name){
  const map=page.locator('#world-map');
  await page.mouse.move(5,5);
  await page.waitForTimeout(550);
  const data=await map.evaluate(async svg=>{
   const values=(selector,attrs)=>Array.from(svg.querySelectorAll(selector),el=>attrs.map(attr=>el.getAttribute(attr)));
   const tiles=values('#map-detail image',['data-tile','href']);
   for(const [,url] of tiles){const pic=new Image();pic.src=url;await pic.decode()}
   return {box:svg.getAttribute('viewBox'),tiles:tiles.map(t=>t[0]),shipping:svg.querySelectorAll('#merchant-shipping>use').length,
    cities:Array.from(svg.querySelectorAll('.city-hit'),c=>[c.dataset.city,c.dataset.owner,...['x','y','width','height','transform'].map(k=>c.querySelector('.city-hit-area').getAttribute(k))]),
    roads:values('#map-land-geometry,path.road-underlay',['d']),
    water:values('.river-lane,.coastal-lane,[data-work-channel]',['d']),
    bridges:values('[data-river-bridge]>path:first-child',['d'])};
  });
  const {box,tiles,shipping,...layers}=data;
  rows[name]={box,tiles,shipping,geometry:Object.fromEntries(Object.entries(layers).map(([k,v])=>[k,[v.length,hash(v)]]))};
  if(name!=='grand'&&!baseline)assert(tiles.length>0);
  else assert.equal(tiles.length,0);
  const suffix=baseline?'before':'after';
  await page.screenshot({path:target+name+'-'+suffix+'.png'});
  if(!baseline)await map.screenshot({path:target+name+'-map.png'});
 }
 await save('grand');
 await page.locator('#full-world').check();
 await page.locator('#begin').click();
 await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
 await page.waitForTimeout(1950);
 for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
 for(const [name,city,x,y,z] of [['xu','yingchuan',1085,479,16],['yang','nanjun',1095.5,605,15.78]]){
  await page.setViewportSize({width:1800,height:name==='xu'?1250:1140});
  await page.waitForTimeout(400);
  await page.locator('#city-jump').selectOption(city);
  await page.evaluate(([x,y,z])=>{document.activeElement.blur();mapNavigation.focus(x,y,z)},[x,y,z]);
  await save(name);
 }
 if(!baseline){
  const pan=await page.evaluate(()=>{
   const before=JSON.stringify(view.game);
   const tiles=()=>[...document.querySelectorAll('#map-detail image')];
   mapNavigation.focus(936,600,16);
   const a=tiles();
   mapNavigation.focus(937,601,16);
   const same=a.every((node,i)=>node===tiles()[i]);
   mapNavigation.focus(937,601,1);
   return [a.map(el=>el.dataset.tile),same,tiles().length,JSON.stringify(view.game)===before];
  });
  assert.deepEqual(pan.slice(1),[true,0,true]);
  assert.deepEqual(pan[0].sort(),['eqc-2-1','eqc-2-2','eqc-3-1','eqc-3-2']);
  rows.pan=pan;
 }
 assert.deepEqual(errors,[]);
 await page.close();
 return rows;
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const before=await capture(browser,true),after=await capture(browser,false);
  for(const k of ['grand','xu','yang']){
   assert.deepEqual(before[k].geometry,after[k].geometry);
   assert.equal(before[k].box,after[k].box);
  }
  fs.writeFileSync(target+'captures.json',JSON.stringify({before,after},null,2)+'\n');
  console.log('All three viewports matched. City targets, roads, water and bridge paths unchanged.');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
