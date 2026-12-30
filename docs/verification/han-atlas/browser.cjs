'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const out='build/han-atlas';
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
  await page.goto(process.argv[2]||'http://127.0.0.1:8943/site/');
  await $('#begin').waitFor({state:'attached',timeout:180000});
  if(await $('#game-loading-start').count())await $('#game-loading-start').click({timeout:180000});
  await $('#scenario').selectOption('mainland184-02');
  const han=$('input[name=faction][value=han]');
  await han.waitFor({state:'attached'});
  await $('#full-world').check();
  await han.check();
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
  await shot('han');
  await $('#map-realm-colour').click();
  assert.equal((await colour())[0],'0');
  await $('#map-realm-colour').click();
  assert.deepEqual(await colour(),live);
  await tab('resources');
  await shot('resources');
  await $('#topic-index').click();
  const marks=$('[data-commerce-city]'),rows=$('.commerce-body [data-locate]');
  for(const [key,count] of Object.entries({all:207,iron:46,salt:7,minerals:53,oxen:63,horses:46})){
   await $('#commerce-filter').selectOption(key);
   assert.equal(await marks.count(),count,key);
   assert(await marks.evaluateAll(nodes=>nodes.every(node=>node.tagName==='path'&&node.getAttribute('d').length>0)));
   assert.equal(await rows.count(),count,key);
  }
  await $('#commerce-filter').selectOption('minerals');
  await shot('filter');
  await page.keyboard.press('Escape');
  await shot('minerals');
  await $('#topic-index').click();
  await $('.commerce-body [data-locate=shujun]').click();
  assert.equal(await $('#city-jump').inputValue(),'shujun');
  await shot('salt');
  await tab('trade');
  const own=await page.evaluate(()=>Object.keys(view.catalog.regional_market.cities));
  console.log('markets',own.length);
  assert(own.length>0);
  assert.deepEqual((await marks.evaluateAll(nodes=>nodes.map(n=>n.dataset.commerceCity))).sort(),own.sort());
  await $('#topic-index').click();
  for(const filter of ['transit','border','supply']){
   await $('#commerce-filter').selectOption(filter);
   assert.equal(await rows.count(),0);
  }
  await $('#commerce-filter').selectOption('stock');
  assert.equal(await rows.count(),own.length);
  await shot('market');
  await page.keyboard.press('Escape');
  await $('#utility-menu summary').click();
  await $('#language').selectOption('ja');
  await page.keyboard.press('Escape');
  await tab('resources');
  await $('#topic-index').click();
  assert.equal(await $('#topic-title').textContent(),'物産・鉱産');
  await $('#commerce-filter').selectOption('iron');
  assert.equal(await rows.count(),46);
  await page.keyboard.press('Escape');
  await shot('iron-ja');
  await $('#map-fullscreen').click();
  await $('#map-tray').waitFor({state:'visible'});
  await $('#topic-index').click();
  await $('#commerce-filter').selectOption('minerals');
  await page.keyboard.press('Escape');
  await shot('minerals-ja-full');
  const checkBar=()=>$('#map-topics').evaluate(el=>[el.clientWidth,el.scrollWidth,
   ...[...el.querySelectorAll('button')].filter(b=>b.scrollWidth>b.clientWidth+1).map(b=>b.textContent)]);
  const full=await checkBar();
  assert(full[0]>=full[1]-1&&full.length===2,JSON.stringify(full));
  await $('#map-tray [data-map-panel=exit]').click();
  await tab('realm');
  assert.deepEqual(await colour(),live);
  assert.equal((await saved())===before,true,'view operations changed campaign');
  await tab('resources');
  const sizes=[];
  for(const width of [1536,1024,768,390,360]){
   await page.setViewportSize({width,height:900});
   const bounds=await checkBar();
   console.log(width,bounds);sizes.push([width,...bounds]);
   assert(bounds[1]<=bounds[0]+1&&bounds.length===2);
   if(width===390){
    await $('#topic-index').click();
    await $('#commerce-filter').selectOption('salt');
    await shot('mobile-ja');
    assert.equal(await rows.count(),7);
    await page.keyboard.press('Escape');
   }
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(out+'/browser.json',JSON.stringify({preview,live,names,own,sizes,full,errors},null,2)+'\n');
 }catch(e){await shot('failure');throw e;}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
