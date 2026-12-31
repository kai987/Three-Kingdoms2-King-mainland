'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='docs/verification/river-ink/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce',locale:'ja-JP'});
 const el=q=>page.locator(q), errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.stack);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 const frame=async(name,x,y,z)=>{
  await page.evaluate(([x,y,z])=>mapNavigation.focus(x,y,z),[x,y,z]);
  await page.evaluate(()=>document.fonts.ready);
  await page.waitForTimeout(1150);
  await page.screenshot({path:dir+name+'.jpg',quality:91});
 };
 try{
  await page.goto('http://127.0.0.1:8775/#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  const id=await page.evaluate(()=>view.catalog.scenarios.find(s=>s.year===208).id);
  await el('#scenario').selectOption(id,{force:true});
  await page.waitForFunction(()=>Math.floor(GameMapRegistration.epoch/100)===208&&!busy);
  await page.evaluate(()=>setPreviewFaction('realm_mokji'));
  await el('#map-fullscreen').click({timeout:5000});
  await frame('estuary',1259,541,23);
  const inspect=async()=>page.evaluate(()=>{
   const get=q=>document.querySelector(q);
   const stage=get('#stage'),svg=get('#world-map'),frame=get('#stage .map-frame');
   const lane=get('[data-river-reach="1089,406:1145,427"]');
   const shared=get('#realm-areas .realm-river.covered'),dry=get('#realm-border');
   const style=el=>[getComputedStyle(el).display,getComputedStyle(el).strokeDasharray,getComputedStyle(el).vectorEffect];
   return {network:stage.dataset.network,layers:frame?.dataset.layersOff,d22:svg.dataset.d22,
    lane:style(lane),shared:style(shared),sections:GameMapRegistration.gis.riverSections?.size,
    solid:dry.getAttribute('d').length,paired:shared.getAttribute('d').length,
    missing:get('.realm-river').getAttribute('d').length,bank:getComputedStyle(get('.realm-bank')).fill};
  });
  const checkMouth=()=>page.evaluate(()=>{
   const d=sel=>document.querySelector(sel).getAttribute('d');
   const rim=d('#realm-border'),shared=d('#realm-areas .realm-river.covered');
   const a=GameShores.arcs[400];
   const sides=GameShores.riverStrokes[400].map(([i,j,keys])=>{
    const path=[];
    for(let n=i;n<=j;n++)path.push(a[2*n]/32+' '+a[2*n+1]/32);
    return shared.includes('M'+path.join('L'))&&!rim.includes(path.join('L'))&&
     keys.some(key=>document.querySelectorAll('[data-river-reach="'+key+'"]').length===1);
   });
   return sides.length===2&&sides.every(Boolean);
  });
  assert(await checkMouth());
  const normal=await inspect();
  console.log('preview',normal);
  assert(normal.solid&&normal.sections&&normal.paired);
  assert.equal(normal.bank,'none');
  assert.notEqual(normal.shared[0],'none');
  assert.equal(normal.lane[1],'1.2px, 3.4px');
  await page.evaluate(()=>{
   document.querySelector('#stage').dataset.network='true';
   document.querySelector('#stage .map-frame').dataset.layersOff='river';
  });
  const hidden=await inspect();
  assert.equal(hidden.lane[0],'none');
  assert.notEqual(hidden.shared[0],'none');
  assert.deepEqual(hidden.shared.slice(1),['1.2px, 3.4px','non-scaling-stroke']);
  await page.screenshot({path:dir+'hidden.jpg',quality:91});
  await page.evaluate(({network,layers})=>{
   const stage=document.querySelector('#stage'),frame=stage.querySelector('.map-frame');
   if(network==null)delete stage.dataset.network;else stage.dataset.network=network;
   if(layers==null)delete frame.dataset.layersOff;else frame.dataset.layersOff=layers;
   const lane=document.querySelector('[data-river-reach="1089,406:1145,427"]');
   lane.dataset.iceState='2';
  },normal);
  const ice=await inspect();
  assert.equal(ice.lane[1],'1.2px, 5.6px');
  assert.notEqual(ice.shared[0],'none');
  await page.evaluate(()=>delete document.querySelector('[data-river-reach="1089,406:1145,427"]').dataset.iceState);
  await frame('overview',1259,541,6);
  await frame('yalu',1363,297,33);
  await el('#map-tray [data-map-panel=exit]').click({timeout:5000});
  await el('#begin').click();
  await page.waitForFunction(()=>!busy&&!setupPreview&&view.game?.cities?.mokji?.owner==='realm_mokji');
  await el('[data-event-skip]').first().click({timeout:12000});
  await page.waitForTimeout(550);
  await frame('campaign',1259,541,23);
  console.log('campaign',await inspect());
  assert(await checkMouth());
  await page.setViewportSize({width:412,height:860});
  await frame('mobile',1258,541,15);
  await page.setViewportSize({width:1360,height:944});
  assert(await checkMouth());
  await page.goto(require('node:url').pathToFileURL(require('node:path').resolve('tools/shore/index.html')).href);
  await el('#key').waitFor({state:'visible'});
  await el('#epoch').selectOption('20810');
  for(const [region,name] of [['洛陽','luoyang'],['遼東灣','liaodong'],['東萊','donglai'],['全圖','atlas']]){
   await el('#place').selectOption(region);
   await page.screenshot({path:dir+name+'.jpg',quality:87});
  }
  await el('#place').selectOption('廣陵與吳');
  await page.screenshot({path:dir+'survey.jpg',quality:91});
  await el('#route').uncheck();
  await page.screenshot({path:dir+'survey-hidden.jpg',quality:91});
  await el('#place').selectOption('山陰北岸');
  // Exercise the Qiantang mouth with only one change of ownership in
  // this detached inspector. The 208 opening has Wu on both banks.
  await page.evaluate(()=>{ShoreOwners[20810].kuaiji='wei';draw();});
  await el('#route').check();
  await page.screenshot({path:dir+'qiantang-transfer.jpg',quality:91});
  assert.deepEqual(errors,[]);
  console.log('preview, campaign, mobile, survey passed');
 }catch(e){
  await page.screenshot({path:'build/river-ink/debug.jpg',quality:75});console.log(errors.slice(0,3));throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
