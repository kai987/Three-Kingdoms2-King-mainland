'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const {execFileSync}=require('node:child_process');
const out='build/m559/atlas/',baseline='61c13579ccd3890d369edf191dc6fe558aa6452f';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce',locale:'zh-TW'});
 const url='http://127.0.0.1:8631/#map5=border',gis='http://127.0.0.1:8632/map559/';
 const el=q=>page.locator(q),errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 async function capture(name,x,y,z){
  await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
  await page.waitForTimeout(600);
  await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready),null,{timeout:24000});
  await page.screenshot({path:out+name+'.jpg',quality:90});
 }
 async function scene(before){
  await page.goto(url);
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:17000});
  if(await el('#map-fullscreen').isVisible())await el('#map-fullscreen').click({timeout:5000});
  await capture(before?'old-wei':'wei',1080,480,2.25);
  const info=await page.evaluate(()=>[GameMapRegistration.epoch,...[...document.querySelectorAll('.realm-title')].filter(t=>['wei','realm_taxila','wu','liu_zhang'].includes(t.dataset.realmTitle)).map(t=>[t.textContent,+t.getAttribute('font-size'),t.dataset.realmArea])]);
  console.log(before?'base':'candidate',JSON.stringify(info));
  await capture(before?'old-yilou':'yilou',1529,221,23);
  await capture(before?'old-shanyin':'shanyin',1258,590,24);
  await capture(before?'old-myanmar':'myanmar',620,1021,12);
  if(before)return;
  assert.equal(info[0],20810);
  assert(info.slice(1).some(t=>t[0].includes('曹操')));
  assert.equal(info.slice(1).filter(t=>/貴霜|贵霜/.test(t[0])).length,2);
  await capture('narrow',660,925,2.35);
  const narrow=await el('text.realm-title[writing-mode=vertical-rl]').evaluateAll(ts=>ts.map(t=>[t.textContent,t.getBBox().height>t.getBBox().width]));
  console.log('vertical',narrow);
  assert(narrow.some(([s,ok])=>s.includes('驃')&&ok));
  await capture('dunxun',696,1185,24);
  assert.equal(await el('[data-islet^=dunxun]').count(),1);
  await capture('kushan',95,580,3);
  await el('#map-districts').click({timeout:4000});
  await capture('district',1258,590,24);
  assert.equal(await el('[data-district-hit]').count(),211);
  await el('#map-districts').click({timeout:4000});
  await page.keyboard.press('Escape');
  await page.waitForTimeout(300);
  await page.evaluate(()=>{document.querySelector('#seed').value='2026';document.querySelector('#begin').click();});
  await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:50000});
  await page.waitForTimeout(550);
  if(await el('[data-event-skip]').isVisible())await el('[data-event-skip]').click();
  if(await el('#map-fullscreen').isVisible())await el('#map-fullscreen').click({timeout:5000});
  for(const [name,x,y,z] of [['campaign',1080,480,2.25],['luoyang',1050,470,19],['liaokou',1316,261,20],['peninsula',1280,380,15],['phone',1258,590,24]]){
   if(name==='phone')await page.setViewportSize({width:390,height:844});
   await capture(name,x,y,z);
   const actual=await page.evaluate(()=>{
    const nodes=[...document.querySelectorAll('#realm-areas [data-territory]')];
    const ids=nodes.map(p=>p.dataset.territory),owners=nodes.map(p=>p.dataset.faction);
    const mesh=GameSurveyView.districts(GameMapSurvey,GameMapRegistration.epoch,ids);
    const {internal,frontier}=GameMapRealms.outlines(mesh,owners);
    const sorted=d=>d.split('M').sort().join('M');
    return [ids.length,sorted(document.querySelector('#realm-border').getAttribute('d'))===sorted(internal+frontier),document.querySelectorAll('[data-realm-title=wei]').length];
   });
   console.log(name,actual);assert.deepEqual(actual,[211,true,1]);
  }
 }
 try{
  const mask=/\/((map-realms|map-gis|map-survey-view|map-people|app)\.js|(style|court)\.css)(\?.*)?$/;
  await page.route(mask,r=>r.fulfill({contentType:new URL(r.request().url()).pathname.endsWith('.css')?'text/css':'text/javascript',body:execFileSync('git',['show',baseline+':game'+new URL(r.request().url()).pathname])}));
  await scene(true);
  await page.unroute(mask);
  await page.goto('about:blank');
  await scene(false);
  await page.setViewportSize({width:1230,height:850});
  await page.goto(gis+'#yilou');
  await page.waitForFunction(()=>typeof snapshot==='object'&&snapshot?.titles?.length);
  assert.equal(await el('#epoch option').count(),30);
  for(const [place,date,n] of [['yilou',20810,211],['shanyin',18402,199],['irrawaddy',20810,211],['dunxun',27911,228]]){
   await el('#epoch').selectOption(String(date));
   await page.goto(gis+'#'+place);await page.waitForTimeout(350);
   const record=await page.evaluate(()=>[snapshot.fills.length,document.querySelector('#place').value,snapshot.titles.length]);
   console.log('GIS',date,record);
   assert.equal(record[0],n);
   await page.screenshot({path:out+'gis-'+place+'.jpg',quality:88});
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
