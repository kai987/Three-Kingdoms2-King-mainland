'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='build/m564/';
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const page=await browser.newPage({viewport:{width:1360,height:944},reducedMotion:'reduce',locale:'zh-TW'});
 const el=q=>page.locator(q),errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 async function capture(name,x,y,z){
  await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
  await page.waitForTimeout(650);
  await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready),null,{timeout:24000});
  await page.screenshot({path:dir+name+'.jpg',quality:90});
 }
 async function face(faction,id,label){
  await page.evaluate(f=>setPreviewFaction(f),faction);
  const img=el('.setup-ruler-portrait img');
  await img.evaluate(e=>e.decode());
  const info=await img.evaluate(e=>[e.src.split('/').pop(),e.width,e.height,e.naturalWidth,getComputedStyle(e).objectPosition,e.hasAttribute('data-mian')]);
  console.log(label,...info);
  assert.equal(info[0],'san14-candidate-'+id+'.webp');
  assert(info[5]&&info[4].endsWith(' 0%'));
  await el('.setup-ruler-portrait').screenshot({path:dir+label+'.png'});
 }
 try{
  await page.goto('http://127.0.0.1:8635/#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  for(const date of [22507,22702]){
   const option=await page.evaluate(d=>view.catalog.scenarios.find(s=>s.year*100+s.month===d).id,date);
   await el('#scenario').selectOption(option,{force:true});
   await page.waitForFunction(d=>GameMapRegistration.epoch===d&&!busy,date);
   if(date===22507){
    await face('wei','0526','cao-pi');
    await face('shu','0945','liu-shan');
   }else await face('wei','0501','cao-rui');
  }
  await el('#map-fullscreen').click({timeout:5000});
  await capture('cangwu',1030,798,32);
  await capture('yellow',877,354,6.4);
  const arrow=el('.sailing-direction');
  console.log('directions',await arrow.count());
  assert.equal(await arrow.count(),1);
  const [x,y]=await arrow.evaluate(g=>{const {e,f}=g.lastElementChild.transform.baseVal[0].matrix;return {e,f}}).then(m=>[m.e,m.f]);
  await capture('shuofang',x||913,y||295,28);
  console.log('navigation',await arrow.evaluate(g=>[g.previousElementSibling.dataset.riverRoute,g.children.length,getComputedStyle(g).display,getComputedStyle(g.querySelector('path')).transform]));
  const flags=await arrow.evaluate(g=>{
   const lane=g.previousElementSibling;
   const width=g.querySelector('path').getBoundingClientRect().width;
   const saved=lane.dataset.iceState;
   lane.dataset.iceState='3';
   const closed=getComputedStyle(g).display==='none';
   if(saved===undefined)delete lane.dataset.iceState;
   else lane.dataset.iceState=saved;
   return [lane.dataset.riverRoute,g.children.length,width,closed,getComputedStyle(g).display];
  });
  assert.equal(flags[0],'jincheng:shuofang:river');
  assert.equal(flags[1],11);
  assert(flags[2]>8&&flags[2]<19&&flags[3]&&flags[4]!=='none');
  console.log('visible arrow width, closure and restoration',...flags.slice(2));
  await el('#map-tray [data-map-panel=exit]').click();
  await page.waitForFunction(()=>!document.body.hasAttribute('data-map-screen'));
  await page.setViewportSize({width:390,height:844});
  await page.waitForTimeout(500);
  await face('shu','0945','mobile');
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
