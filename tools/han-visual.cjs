'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require('./browser-tests/node_modules/playwright');
const current=require('../gis/map-contract.json').survey.smoothingPercent;
const base=new URL(process.argv[2]||'http://127.0.0.1:18835/');
assert.equal(base.hostname,'127.0.0.1');
const dir='docs/verification/han-autonomy/',build='build/han-autonomy/';
async function run(browser,level,full=true){
 const page=await browser.newPage({viewport:{width:full?1280:390,height:full?940:844},locale:'zh-TW',reducedMotion:'reduce'});
 const el=q=>page.locator(q),errors=[];
 page.setDefaultTimeout(12000);
 page.on('pageerror',e=>{errors.push(e.message);console.log(e.message)});
 page.on('response',r=>{if(r.status()>=400){errors.push(r.status()+' '+r.url());console.log(errors.at(-1))}});
 page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,180))});
 let row;
 if(level!==current)await page.route('**/map-border-curves.js*',route=>route.fulfill({path:build+'curves-'+level+'.js',contentType:'text/javascript'}));
 try{
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto(base.href+'#prefectures');
  await el('#game-loading-start:enabled').click({timeout:90000});
  await el('#world-map').waitFor();
  if(full&&!process.argv.includes("--smoke")){
   if(await el('#map-fullscreen').isVisible())await el('#map-fullscreen').click();
   row={level};
   for(const layer of ['realm','district']){
    if(layer==='district')await el('#map-districts').click();
    await page.evaluate(()=>mapNavigation.focus(775,867,19));
    await page.waitForTimeout(700);
    await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
    row[layer]=await page.evaluate(async layer=>{
     const svg=document.querySelector('#world-map'),attr=layer==='realm'?'realm':'district';
     const raw=[...svg.querySelectorAll('[data-'+attr+'-hit]')].map(p=>[p.getAttribute('data-'+attr+'-hit'),p.getAttribute('d')]);
     const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(raw)));
     return {bounds:svg.getAttribute('viewBox'),hits:raw.length,sha:Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('')};
    },layer);
    assert.ok(row[layer].hits>100);
    await page.screenshot({path:dir+layer+'-'+level+'.jpg',quality:94});
   }
   assert.deepEqual(errors,[]);
   console.log(JSON.stringify(row));
   if(level!==current)return row;
   await el('#map-districts').click();
   await page.reload();
   await el('#game-loading-start:enabled').click({timeout:90000});
  }
  await el('#scenario').selectOption('mainland184-02');
  await el('#full-world').setChecked(full);
  await el('#campaign-rules').click();
  await el('[data-rules-preset=custom]').click();
  for(const q of ['han-autonomy','historical-women'])assert.equal(await el('#'+q).inputValue(),'on');
  if(!full)await el('#farm-mode').selectOption('0');
  await el('#rule-picker footer button').click();
  await el('#rule-picker').waitFor({state:'detached'});
  await page.evaluate(()=>{document.querySelector('#seed').value='2026';document.querySelector('#begin').click()});
  await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:45000});
  await page.waitForTimeout(600);
  if(await el('[data-event-skip]').isVisible())await el('[data-event-skip]').click();
  const counts=await page.evaluate(async()=>{
   const added=view.catalog.library.filter(p=>p.person_id.startsWith('historical-lady-'));
   const sizes=await Promise.all(added.map(async p=>{
    const i=new Image();i.src='assets/officers/'+p.person_id+'.webp';await i.decode();return [i.naturalWidth,i.naturalHeight];
   }));
   return [Object.keys(view.catalog.local_budgets).length,added.length,sizes.filter(([w,h])=>w===274&&h===274).length];
  });
  console.log(full,counts);
  assert.deepEqual(counts,[full?89:90,24,24]);
  await page.evaluate(()=>showCityInformation('shujun'));
  await el('[data-local-budget]').first().waitFor();
  await page.keyboard.press('Escape');
  await page.evaluate(()=>showPerson(1248));
  await page.waitForTimeout(500);
  assert.ok(await page.evaluate(()=>document.body.innerText.includes('董太后')));
  await page.waitForFunction(()=>[...document.images].some(i=>i.src.endsWith('historical-lady-dong.webp')&&i.naturalWidth===274));
  await page.keyboard.press('Escape');
  await page.evaluate(()=>showLibrary({search:'伏壽'}));
  await el('[data-person="1249"]').first().waitFor();
  assert.ok(await page.evaluate(()=>document.body.innerText.includes('180＊')));
  assert.deepEqual(errors,[]);
  return row;
 }catch(e){
  console.error(await page.evaluate(()=>document.body.innerText.slice(-550)));
  await page.screenshot({path:build+'failed.png'});throw e;
 }finally{await page.close()}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 try{
  if(!process.argv.includes('--smoke')){
   const rows=[];
   for(const v of [0,50,75,100])rows.push(await run(browser,v));
   for(const row of rows)for(const key of ['realm','district'])assert.deepEqual(row[key],rows[0][key]);
   fs.writeFileSync(dir+'geometry.json',JSON.stringify(rows,null,2)+'\n');
  }
  if(process.argv.includes('--smoke'))await run(browser,current);
  await run(browser,current,false);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
