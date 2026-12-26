'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='build/m561/',expected=require('../../'+dir+'expected.json');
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
  await page.goto('http://127.0.0.1:8631/#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  const rows=await page.evaluate(()=>view.catalog.scenarios.map(base=>{
   const opt=expandedPreview(base,view.catalog.world_pack),owner=opt.initial_owners.xiyu;
   const routes=Object.fromEntries(opt.regional_roads.filter(r=>r.id?.includes('xiyu')).map(r=>[r.id,[r.distance_km,r.days]]));
   return {date:base.year*100+base.month,owner,resources:opt.faction_resources[owner],
    count:opt.faction_officers[owner],position:opt.map_cities.find(c=>c.id==='xiyu').position,routes,
    independent:opt.factions.some(f=>f.id==='realm_xiyu'),missing:!opt.factions.some(f=>f.id===owner)};
  }));
  assert.equal(rows.length,30);
  for(const r of rows){
   const e=expected[r.date];
   for(const key of ['owner','resources','count','position','routes'])assert.deepEqual(r[key],e[key],r.date+' '+key);
   assert.equal(r.independent,r.owner==='realm_xiyu');
   assert(!r.missing);
  }
  console.log('30 previews match the live court, resources, officers, position and 120 roads');
  for(const date of [18402,22107,22507,27911,20810,22507]){
   const e=expected[date];
   await el('#scenario').selectOption(e.id,{force:true});
   await page.waitForFunction(d=>GameMapRegistration.epoch===d&&!busy,date);
   const pin=await page.evaluate(()=>[GameMapRegistration.position({id:'xiyu'}),GameMapRegistration.seat('xiyu'),
    document.querySelector('.city-hit[data-city="xiyu"]')?.dataset.owner]);
   assert.deepEqual(pin,[[e.position[0]-2000,e.position[1]].map(v=>+v.toFixed(3)),e.seat,e.owner]);
   console.log(date,JSON.stringify(pin));
   if(date===22107){
    await el('#map-fullscreen').click({timeout:4000});
    await capture('liuzhong');
    await page.keyboard.press('Escape');await page.waitForTimeout(250);
   }
  }
  await page.evaluate(()=>{document.querySelector('#seed').value='561';document.querySelector('#begin').click();});
  await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:55000});
  await page.waitForTimeout(650);
  if(await el('[data-event-skip]').isVisible())await el('[data-event-skip]').click();
  if(await el('#map-fullscreen').isVisible())await el('#map-fullscreen').click({timeout:4000});
  await capture('haitou');
  const marks=await page.evaluate(()=>{
   const map=document.getElementById('world-map'),world=map.getScreenCTM().inverse();
   return [...document.querySelectorAll('[data-headquarters]')].map(node=>{
    const id=node.dataset.headquarters,[x,y]=GameMapRegistration.position({id});
    const pt=new DOMPoint(0,0).matrixTransform(node.querySelector('path').getScreenCTM()).matrixTransform(world);
    return [id,Math.hypot(pt.x-x+11,pt.y-y+11)];
   });
  });
  assert(marks.length&&marks.every(([id,error])=>id!=='xiyu'&&error<.01),JSON.stringify(marks.slice(0,3)));
  console.log('Headquarters badges checked',marks.length);
  assert.equal(await el('.city-hit[data-city=xiyu]').getAttribute('data-owner'),'wei');
  assert.equal(await page.evaluate(()=>view.game.cities.xiyu.owner),'wei');
  for(const [name,x,y,z] of [['overview',775,690,1],['luoyang',1050,470,19],['liaokou',1316,261,20],
                             ['peninsula',1280,380,15],['phone',465.832,284.501,17]]){
   if(name==='phone')await page.setViewportSize({width:390,height:844});
   await capture(name,x,y,z);
   const actual=await page.evaluate(()=>{
    const nodes=[...document.querySelectorAll('#realm-areas [data-territory]')];
    const ids=nodes.map(p=>p.dataset.territory),owners=nodes.map(p=>p.dataset.faction);
    const mesh=GameSurveyView.districts(GameMapSurvey,GameMapRegistration.epoch,ids);
    const {internal,frontier}=GameMapRealms.outlines(mesh,owners);
    const sorted=d=>d.split('M').sort().join('M');
    return [ids.length,sorted(document.querySelector('#realm-border').getAttribute('d'))===sorted(internal+frontier),
            owners[ids.indexOf('xiyu')],document.querySelectorAll('[data-realm-title=realm_xiyu]').length];
   });
   console.log(name,actual);assert.deepEqual(actual,[219,true,'wei',0]);
  }
  await page.setViewportSize({width:1360,height:944});
  await page.goto('http://127.0.0.1:8632/map561/#xiyu');
  await page.waitForFunction(()=>typeof snapshot==='object'&&snapshot?.titles?.length&&images.expanded?.naturalWidth);
  for(const date of [22107,22507]){
   await el('#epoch').selectOption(String(date));
   const e=expected[date],site=await page.evaluate(()=>snapshot.sites.xiyu);
   assert.equal(site[4],e.owner);
   assert(site[2].includes(e.seat));
   assert.deepEqual(site.slice(0,2),[e.position[0]-2000,e.position[1]].map(v=>+v.toFixed(3)));
   await page.waitForTimeout(450);
   await page.screenshot({path:dir+'gis-'+date+'.jpg',quality:89});
  }
  assert.deepEqual(errors,[]);
  console.log('225 campaign and both GIS views passed, no page or HTTP errors');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
