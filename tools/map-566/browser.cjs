'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const dir='docs/verification/map-566/';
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
  await page.goto('http://127.0.0.1:8666/#map5=border');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map[data-full-world]').waitFor({timeout:30000});
  for(const [year,locale,primary] of [[208,'ja','arsacid'],[249,'zh-Hant','sasan']]){
   const id=await page.evaluate(y=>view.catalog.scenarios.find(s=>s.year===y).id,year);
   await el('#scenario').selectOption(id,{force:true});
   await page.waitForFunction(y=>Math.floor(GameMapRegistration.epoch/100)===y&&!busy,year);
   await el('#language').selectOption(locale,{force:true});
   await page.waitForFunction(lang=>document.documentElement.lang===lang&&!busy,locale);
   for(const k of ['khwarazm','dayuan','kangju','sogd',primary]){
    const city=k===primary?'merv':k;
    await page.evaluate(k=>setPreviewFaction('realm_'+k),k);
    const portrait=el('.setup-ruler-portrait img');
    await portrait.evaluate(e=>e.decode());
    const src=await portrait.getAttribute('src');
    assert(src.includes('world-'+k+'-chief.webp'),src);
    const target=el('.city-hit[data-city='+city+'][data-owner=realm_'+k+']');
    assert.equal(await target.locator('.fort-walls').getAttribute('href'),'#town-'+k+'-normal');
    const title=await el('.setup-ruler-portrait + * strong').first().textContent();
    console.log(year,k,title,await target.getAttribute('aria-label'));
    if(k===primary)await frame(k,-246,351,13);
   }
   await el('#map-fullscreen').click({timeout:5000});
   await frame('oases-'+year,-142,310,6.8);
   const names=await page.evaluate(()=>Array.from(document.querySelectorAll('[data-realm-title]'))
    .filter(e=>/realm_(sogd|dayuan|kangju|arsacid|sasan|khwarazm)$/.test(e.dataset.realmTitle)).map(e=>e.textContent));
   console.log('titles',names);
   assert.deepEqual(names.sort(),(year===208?['パルティア','ホラズム','ソグド諸都市','大宛','康居']:
      ['薩珊波斯','花剌子模','粟特城邦','大宛','康居']).sort());
   await el('#map-tray [data-map-panel=exit]').click({timeout:5000});
  }
  await el('#begin').click();
  await page.waitForFunction(()=>!busy&&!setupPreview&&view.game?.cities?.merv?.owner==='realm_sasan');
  await page.waitForTimeout(450);
  console.log('live owner',await el('.city-hit[data-city=merv]').getAttribute('data-owner'));
  assert.equal(await el('.city-hit[data-city=merv] .fort-walls').getAttribute('href'),'#town-sasan-normal');
  assert.deepEqual(errors,[]);
 }catch(e){
  await page.screenshot({path:'build/m566/debug.jpg',quality:75});console.log(errors.slice(0,3));throw e;
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
