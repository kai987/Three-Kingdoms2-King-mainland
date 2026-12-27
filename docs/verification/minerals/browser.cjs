'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const core=process.argv.includes('--core');
const out='build/mines';
const fs=require('node:fs');
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 const page=await browser.newPage({locale:'zh-TW',viewport:{width:1536,height:930}});
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 const $=s=>page.locator(s);
 const tab=key=>$('#map-topics [data-topic="'+key+'"]').click();
 const shot=file=>page.screenshot({path:out+'/'+file+'.png',animations:'disabled'});
 const colour=()=>$('#realm-areas .realm-tints').evaluate(el=>{
  const style=getComputedStyle(el);return [style.opacity,style.filter,style.mixBlendMode];
 });
 const title=()=>$('[data-realm-title=han]').allTextContents();
 try{
  await page.goto(process.env.MINES_URL||'http://127.0.0.1:8944/');
  await $('#begin').waitFor({state:'attached',timeout:180000});
  if(await $('#game-loading-start').count())await $('#game-loading-start').click({timeout:180000});
  await $('#scenario').selectOption('mainland184-02');
  const han=$('input[name=faction][value=han]');
  await han.waitFor({state:'attached'});
  await $('#full-world').setChecked(!core);
  await han.check();
  await $('#farm-mode').evaluate(n=>{n.value='12';n.dispatchEvent(new Event('change'));});
  await $('#seed').evaluate(node=>{node.value='18402';});
  const preview=await colour();
  const opening=await title();
  assert(opening.length&&opening.every(n=>n==='漢'));
  assert.equal(await $('.faction-choice:has(input[value=han]) .faction-choice-name').textContent(),'漢');
  await $('#begin').click();

  await $('#map-topics').waitFor({timeout:60000});
  const modal=$('#event-dialog');
  await modal.waitFor({state:'visible'});
  for(let i=0;i<6&&await modal.isVisible();i++){
   for(const key of ['history-back','history-close','skip','next']){
    const b=modal.locator('[data-event-'+key+']');
    if(await b.isVisible()){await b.click();break;}
   }
  }

  await modal.waitFor({state:'hidden',timeout:4000});
  const live=await colour(),names=await title();
  console.log('live',live,names);
  assert.deepEqual(preview,['0.46','saturate(0.82)','color']);
  assert.deepEqual(live,preview);
  assert.deepEqual(names,opening);
  const saved=()=>page.evaluate(()=>JSON.stringify(view.game));
  const before=await saved();
  await tab('resources');
  const pins=$('#mineral-marks [data-mine]'),rows=$('.commerce-body [data-deposit]');
  const filter=key=>$('#commerce-filter').selectOption(key);
  assert.equal(await pins.count(),core?47:58);
  const projection=()=>$('#world-map').getAttribute('data-projection');
  const initial=await projection();
  const checkPoint=()=>page.evaluate(()=>{
   const world={projection:document.querySelector('#world-map').dataset.projection};
   return view.catalog.mineral_sites.every(m=>{
    const g=document.querySelector('[data-mine="'+m.id+'"]');
    const {e,f}=g.transform.baseVal.consolidate().matrix;
    const [x,y]=world.projection==='eqc'?[e,f]:GameMapExtent.fromBase([e,f]);
    return Math.hypot(x-m.pin[0],y-m.pin[1])<.003;
   });
  });
  assert(await checkPoint());
  if(core){
   await $('#map-projection').click();
   await page.waitForFunction(p=>document.querySelector('#world-map').dataset.projection!==p,initial);
   assert(await checkPoint());
   await $('#map-projection').click();
   await page.waitForFunction(p=>document.querySelector('#world-map').dataset.projection===p,initial);
   assert(await checkPoint());
   assert.deepEqual(errors,[]);
   console.log('47 regional sites in EQC and LAEA passed.');
   return;
  }
  await $('#topic-index').click();
  for(const [key,count] of Object.entries({gold_ore:5,silver_ore:6,copper_ore:8,lead_ore:1,tin_ore:1,sea_salt:6,well_salt:4,lake_salt:1,rock_salt:2,iron_ore:24,minerals:58})){
   await filter(key);
   assert.equal(await pins.count(),count,key);
   assert.equal(await rows.count(),count,key);
  }
  assert.equal(await rows.filter({hasText:'遺址附近'}).count(),6);
  assert.equal(await rows.filter({hasText:'區域推定'}).count(),44);
  assert.equal(await rows.filter({hasText:'地質推定'}).count(),8);
  await shot('sites');
  await page.keyboard.press('Escape');
  await shot('atlas');
  await $('#topic-index').click();
  await $('[data-deposit=tie]').click();
  assert.equal(await $('#city-jump').inputValue(),'henan');
  assert.equal(await $('[data-mine=tie][data-selected]').count(),1);
  await shot('entrance');
  assert.equal(await saved(),before);
  await $('#strategy-open').click();
  await $('#strategy [data-tab=industry]').click();
  const act=(op)=>$('#strategy [data-order='+op+'][data-ref=tie]');
  await act('develop_site').click();
  assert.match(await $('#order-confirm-message').innerText(),/鐵生溝.*60/);
  await $('#order-confirm-accept').click();
  await act('pause_site').waitFor();
  assert.match(await $('#strategy .mine-works').innerText(),/1 \/ 1/);
  await shot('production');
  await act('pause_site').click();
  await act('resume_site').waitFor();
  await act('resume_site').click();
  await act('pause_site').waitFor();
  await page.keyboard.press('Escape');
  await $('#utility-menu summary').click();
  await $('#language').selectOption('ja');
  await page.keyboard.press('Escape');
  await tab('resources');
  await $('#topic-index').click();
  await filter('rock_salt');
  assert.equal(await rows.count(),2);
  assert.match(await rows.first().innerText(),/岩塩/);
  await page.setViewportSize({width:440,height:820});
  await shot('salt-ja');
  await page.keyboard.press('Escape');
  await tab('trade');
  assert.equal(await pins.count(),0);
  assert.deepEqual(errors,[]);
  console.log('58 sites, 10 filters, city jump, development, suspension, restart, JA and trade passed.');
 }catch(e){await shot('failure');throw e;}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
