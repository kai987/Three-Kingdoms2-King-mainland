'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const dir='build/m548/',errors=[];
const game=process.env.GAME||'http://127.0.0.1:8602/';
const gis=process.env.GIS||'http://127.0.0.1:8610/map548/';
async function shot(p,id){
 await p.waitForTimeout(480);
 await p.screenshot({path:dir+id+'.jpg',quality:92});
}
function monitor(p){
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push([r.status(),r.url()])});
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1','--renderer-process-limit=1']});
 try{
  const viewport={width:1280,height:850};
  let p=await browser.newPage({viewport});
  monitor(p);
  await p.goto(gis);
  await p.waitForFunction(()=>typeof data!=='undefined'&&data&&images.expanded?.naturalWidth);
  await shot(p,'gis');
  await p.selectOption('#place','古吉拉特与卡奇');
  await p.click('[data-layer="eco"]');
  await p.check('#join');
  await shot(p,'ecology');
  const stations=await p.evaluate(()=>[[70.8,22.3],[70.3,23.97],[70.92,26.92],[70.8,21.13],[73.72,20.72]].map(([lon,lat])=>sample((lon-72)*26,(50-lat)*30)));
  console.log('Ecological stations',stations);
  assert.deepEqual(stations,[314,312,318,295,253]);
  await p.click('[data-layer="prior"]');
  await p.waitForFunction(()=>images.prior.naturalWidth>0);
  await shot(p,'prior');
  await p.selectOption('#place','长江中游');
  await p.check('#town');await p.check('#lines');
  await p.click('[data-layer="expanded"]');await shot(p,'network');
  await p.setViewportSize({width:390,height:840});
  await p.selectOption('#place','印度河流域');
  await shot(p,'mobile');
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.close();
  p=await browser.newPage({viewport,reducedMotion:'reduce',locale:'zh-TW'});
  monitor(p);
  await p.addInitScript(()=>localStorage.setItem('three-kingdoms-realm-colour','off'));
  assert((await p.goto(game+'#map5=indus')).ok());
  await p.locator('#game-loading-start:enabled').click({timeout:135000});
  await p.waitForSelector('#world-map[data-rim="510"]',{state:'attached',timeout:30000});
  await p.locator('#map-fullscreen').click();
  await p.waitForTimeout(700);
  const site=await p.evaluate(()=>[mapCamera.x,mapCamera.y,mapCamera.zoom]);
  console.log('entry',site);
  await shot(p,'game-entry');
  assert.equal(site[1],666);
  for(const id of ['gujarat','punjab','kushan','selenga','indus']){
   await p.selectOption('#map-landmark',id);
   await p.waitForTimeout(320);
   const view=await p.evaluate(()=>[mapCamera.x,mapCamera.y,mapCamera.zoom]);
   await shot(p,'game-'+id);
   await p.evaluate(()=>mapNavigation.focus(mapCamera.x,mapCamera.y,24));
   await p.waitForFunction(()=>{const t=[...document.querySelectorAll('#map-detail image')];return t.length&&t.every(a=>a.dataset.ready)},null,{timeout:11000});
   const tiles=await p.evaluate(()=>Array.from(document.querySelectorAll('#map-detail image'),a=>a.getAttribute('href').split('?')[0]));
   console.log(id,view,tiles.join(' '));
   assert(tiles.every(x=>x.includes('assets/map-426/eqc-')));
   await shot(p,'close-'+id);
  }
  assert.deepEqual(errors,[]);
  console.log('No missing browser resources or script errors');
 }finally{await browser.close()}
})().catch(e=>{console.error(errors,e);process.exitCode=1});
