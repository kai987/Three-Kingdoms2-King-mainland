'use strict';
// Display regression for borders split between land, river and navigable reaches.
// Positions are the 5.56 study windows. The modern map shares its river strokes.
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),path=require('node:path');
const out=process.argv[3]||'build/council-25/map';
const base=new URL(process.argv[2]||'http://127.0.0.1:18826/');
assert.ok(['127.0.0.1','localhost'].includes(base.hostname));
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch();
 const page=await browser.newPage({viewport:{width:1280,height:820},reducedMotion:'reduce'});
 const errors=[],results=[];
 const get=s=>page.locator(s);
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,160));});
 const check=async name=>{
  const result=await page.evaluate(()=>{
   const svg=document.querySelector('#world-map'),areas=svg.querySelector('#realm-areas');
   const nodes=[...areas.querySelectorAll('[data-territory]')];
   const ids=nodes.map(p=>p.dataset.territory),owners=nodes.map(p=>p.dataset.faction);
   const mesh=GameSurveyView.districts(GameMapSurvey,GameMapRegistration.epoch,ids);
   const lines=GameMapRealms.realmStrokes(mesh,owners,GameMapRegistration.gis.riverSections);
   const d=s=>areas.querySelector(s).getAttribute('d');
   const mismatch=nodes.filter((p,i)=>p.getAttribute('d')!==mesh.paths[i]||
    (lines.cities.has(i)?getComputedStyle(p).stroke!=='none'||!p.nextElementSibling.matches('.realm-bank')||
     p.nextElementSibling.getAttribute('d')!==lines.cities.get(i):p.matches('.realm-split')));
   // Independent SVG subpaths may be emitted in a different order.
   const arcs=d=>d.split('M').slice(1).sort().join('M');
   return {cities:nodes.length,split:lines.cities.size,mismatches:mismatch.map(p=>p.dataset.territory),
    shared:lines.covered.length,land:arcs(d('#realm-border'))===arcs(lines.solid),
    river:d('.realm-river:not(.covered)')===lines.river,lanes:d('.realm-river.covered')===lines.covered};
  });
  console.log(name,result);
  results.push({name,...result});
  assert.ok(result.cities>100&&result.split>0&&result.shared>0&&result.land&&result.river&&result.lanes);
  assert.deepEqual(result.mismatches,[]);
  await page.screenshot({path:path.join(out,name+'.jpg'),quality:89});
 };
 try{
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-interface','oil'));
  await page.goto(base.href+'#map5=liaokou');
  await get('#game-loading-start:enabled').click({timeout:90000});
  await get('#world-map [data-territory]').first().waitFor({state:'attached'});
  await check('preview');
  await get('#begin').click();
  await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:65000});
  await page.waitForTimeout(600);
  if(await get('[data-event-skip]').isVisible())await get('[data-event-skip]').click();
  await get('#event-dialog').waitFor({state:'hidden'});
  await get('#map-roads').click();
  assert.equal(await get('#map-roads').getAttribute('aria-pressed'),'true');
  await check('roads');
  await get('#map-roads').click();
  await get('#map-fullscreen').click();
  for(const [name,x,y,z] of [['liao',1314,261,24],['luoyang',1051,470,19],['donglai',1280,380,15],['atlas',1100,410,4],['phone',1050,469,19]]){
   if(name==='phone'){
    await page.evaluate(async()=>{if(document.fullscreenElement)await document.exitFullscreen();});
    await page.waitForFunction(()=>!document.fullscreenElement);
    await page.setViewportSize({width:390,height:844});
    await page.evaluate(()=>window.scrollTo(0,0));
   }
   await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
   await page.waitForTimeout(650);
   await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
   await check(name);
  }
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(path.join(out,'maps.json'),JSON.stringify({results,errors},null,2)+'\n');
  await browser.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
