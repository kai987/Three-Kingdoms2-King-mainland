'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='build/m563/',expected=require('../../'+dir+'expected.json');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce',locale:'zh-TW'});
 const el=q=>page.locator(q),errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 async function capture(name,x=476,y=251,z=6.4){
  await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
  await page.waitForTimeout(650);
  await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready),null,{timeout:24000});
  await page.screenshot({path:dir+name+'.jpg',quality:90});
 }
 try{
  await page.goto('http://127.0.0.1:8633/#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  const previews=await page.evaluate(()=>view.catalog.scenarios.map(base=>{
   const opt=expandedPreview(base,view.catalog.world_pack);
   const owners=Object.fromEntries(Object.keys(GameIndia.sites).map(k=>[k,opt.initial_owners[k]]));
   const forces=Object.fromEntries(Object.values(owners).map(o=>[o,[opt.factions.find(f=>f.id===o).name,
    opt.faction_officers[o],opt.faction_resources[o]]]));
   const routes=Object.fromEntries(opt.regional_roads.filter(r=>owners[r.from]||owners[r.to])
    .map(r=>[r.id,[r.distance_km,r.days,r.bridge_days,r.peak_m]]));
   return [base.year*100+base.month,{id:base.id,owners,forces,routes}];
  }));
  assert.equal(previews.length,30);
  for(const [date,row] of previews)assert.deepEqual(row,expected[date],String(date));
  console.log('All 30 previews agree with live territories, officer counts, stocks, routes, bridge delays and peaks');
  for(const date of [20810,24901,22507]){
   const e=expected[date];
   await el('#scenario').selectOption(e.id,{force:true});
   await page.waitForFunction(d=>GameMapRegistration.epoch===d&&!busy,date);
   const pins=await page.evaluate(()=>Object.fromEntries(Object.keys(GameIndia.sites).map(k=>[k,
    document.querySelector('.city-hit[data-city="'+k+'"]')?.dataset.owner])));
   assert.deepEqual(pins,e.owners);
   console.log(date,JSON.stringify(pins));
   if(date===20810){
    await el('#map-fullscreen').click({timeout:4000});
    await capture('punjab',79,547,4);
    await capture('satavahana',132,917,4.8);
    await page.keyboard.press('Escape');await page.waitForTimeout(250);
   }
  }
  await page.evaluate(()=>{document.querySelector('#seed').value='563';document.querySelector('#begin').click();});
  await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:55000});
  await page.waitForTimeout(850);
  if(await el('[data-event-skip]').isVisible())await el('[data-event-skip]').click();
  else if(await el('[data-event-next]').isVisible())await el('[data-event-next]').click();
  await el('#event-dialog').waitFor({state:'hidden',timeout:5000});
  if(await el('#map-fullscreen').isVisible())await el('#map-fullscreen').click({timeout:4000});
  await capture('deccan',132,913,4.6);
  await el('[data-realm-title=realm_vijayapuri]').first().waitFor({state:'visible',timeout:4000});
  const marks=await page.evaluate(()=>Object.keys(GameIndia.sites).map(id=>{
   const owner=view.game.cities[id].owner;
   const text=document.querySelector('[data-realm-title="'+owner+'"]');
   return [id,owner,text?.textContent,Number(text?.getAttribute('font-size')),Number(text?.dataset.realmArea)];
  }));
  console.log('Live names, sizes and areas',JSON.stringify(marks));
  for(const [id,owner,name,size,area] of marks){
   assert.equal(owner,expected[22507].owners[id]);
   assert.equal(name,expected[22507].forces[owner][0]);
   assert(name&&size>=8&&size<=50&&area>0);
  }
  const images=await page.evaluate(async()=>{
   const dims=[];
   for(const city of Object.keys(GameIndia.sites))for(const type of ['chief','guard']){
    const id='world-'+city+'-'+type,img=new Image();
    img.src='/assets/officers/'+id+'.webp';
    await img.decode();
    dims.push([img.naturalWidth,img.naturalHeight,OfficerPaintings[id],PortraitFraming[id].length]);
   }
   const img=new Image();
   img.src='/assets/event-scenes/historical-arc-pallava.webp';
   await img.decode();
   return [...dims,[img.naturalWidth,img.naturalHeight]];
  });
  assert.deepEqual(images,[...Array(6).fill([512,512,512,4]),[2172,724]]);
  await page.goto('http://127.0.0.1:8634/map563/#paithan');
  await page.waitForFunction(()=>typeof snapshot==='object'&&snapshot?.titles?.length&&images.expanded?.naturalWidth);
  for(const [date,entry] of Object.entries(expected)){
   await el('#epoch').selectOption(date);
   const row=await page.evaluate(()=>Object.fromEntries(Object.keys(GameIndia.sites)
    .map(k=>[k,snapshot.sites[k][4]])));
   assert.deepEqual(row,entry.owners);
  }
  console.log('Independent GIS page matched all 30 openings');
  assert.deepEqual(errors,[]);
  console.log('Six paintings and Kanchi event decoded, no failed requests or script errors');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
