'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const out='build/terrain-fields';
require('node:fs').mkdirSync(out,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 const page=await browser.newPage({locale:'zh-TW',viewport:{width:1536,height:930}});
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 const $=s=>page.locator(s);
 const tab=key=>$('#map-topics [data-topic="'+key+'"]').click();
 const shot=file=>page.screenshot({path:out+'/'+file+'.png',animations:'disabled'});
 try{
  await page.goto(process.env.PUNJAB_URL||'http://127.0.0.1:8969/');
  await $('#begin').waitFor({state:'attached',timeout:180000});
  if(await $('#game-loading-start').count())await $('#game-loading-start').click({timeout:180000});
  await $('#scenario').selectOption('mainland184-02');
  const han=$('input[name=faction][value=han]');
  await han.waitFor({state:'attached'});
  await $('#full-world').setChecked(true);
  await han.check();
  if(!await $('#farm-mode').isVisible())await $('.setup-options > summary').click();
  await $('#farm-mode').selectOption('12');
  assert.equal(await $('#terrain-march').inputValue(),'gis');assert.equal(await $('#field-area').inputValue(),'off');await $('#field-area').selectOption('on');
  await $('#seed').evaluate(node=>{node.value='18402';});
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
  const proof=await page.evaluate(()=>{
   const key=Object.keys(view.catalog.city_agriculture).find(k=>view.game.cities[k].owner==='han'),a=view.catalog.city_agriculture[key], target=Object.values(view.catalog.travel_quotes).find(x=>x?.routes?.some(r=>r.terrain_time));
   const rendered=GameCityDevelopment.summary(view,key,'zh-Hant')+GameCityDevelopment.agriculture(a);
   const graze=GameCityDevelopment.agriculture(view.catalog.city_agriculture.danhan);
   const mixed=GameCityDevelopment.agriculture(view.catalog.city_agriculture.buyeo);
   return {pasture:graze.includes('data-agriculture-pasture')&&!graze.includes('data-agriculture-area')&&graze.includes('乳肉の月間食糧換算'),
    mixed:mixed.includes('data-agriculture-pasture')&&mixed.includes('data-agriculture-area'),enabled:[view.game.extension.terrain_march,view.game.extension.farmland],fields:a?.fields,
    limit:view.catalog.rules?.city_officer_capacity,projection:rendered.includes('data-agriculture-supported')&&rendered.includes('data-agriculture-area')&&!rendered.includes('9007199254740991'),
    routes:Object.keys(view.catalog.travel_quotes).length,details:!!target&&terrainBreakdown(target).includes('data-terrain-time'),
    overflow:document.body.scrollWidth>innerWidth,example:JSON.stringify(Object.values(view.catalog.travel_quotes)[0])?.slice(0,140)};
  });
  console.log(JSON.stringify(proof));
  assert.deepEqual(proof.enabled,[true,true]);
  assert.ok(proof.fields.area<=proof.fields.limit&&proof.fields.limit<=proof.fields.district);
  assert.ok(proof.pasture&&proof.mixed&&proof.projection&&proof.details&&!proof.overflow);
  assert.deepEqual(errors,[]);
  console.log('184-02 full world, Han, GIS, both panels, no page exceptions or horizontal overflow');
 }catch(e){await shot('failure');throw e;}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
