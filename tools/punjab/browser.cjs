'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const out='build/cross';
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
  await page.goto(process.env.PUNJAB_URL||'http://127.0.0.1:8954/');
  await $('#begin').waitFor({state:'attached',timeout:180000});
  if(await $('#game-loading-start').count())await $('#game-loading-start').click({timeout:180000});
  await $('#scenario').selectOption('mainland184-02');
  const han=$('input[name=faction][value=han]');
  await han.waitFor({state:'attached'});
  await $('#full-world').setChecked(true);
  await han.check();
  if(!await $('#farm-mode').isVisible())await $('.setup-options > summary').click();
  await $('#farm-mode').selectOption('12');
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
  const rev=await page.evaluate(()=>view.revision);
  const select=$('#resource-filter'),list=$('#commerce-filter');
  const panel=$('#map-topic-list');
  const districts={all:207,minerals:59,ores:47,salts:15,fuels:4,fire_well:1,coal:3,lead_ore:2,herds:75,materials:182,crafts:98,
   sea_salt:9,well_salt:3,rock_salt:2,lake_salt:1,iron_ore:24,horses:46,oxen:63,shipwright:15,brocade:3};
  const check=async k=>{
   assert.equal(await select.inputValue(),k);
   const n=await $('#commerce-areas path').count();
   const marks=await $('#mineral-marks [data-mine]').count();
   const actual=await page.evaluate(()=>Array.from(document.querySelectorAll('#mineral-marks [data-mine]'),el=>el.dataset.mine));
   const expected=await page.evaluate(key=>view.catalog.mineral_sites.filter(m=>
    ['minerals','all'].includes(key)||key===m.kind||key===m.associated||
    key==='fuels'&&(m.kind==='coal'||m.id==='huojing')||key==='fire_well'&&m.id==='huojing'||key==='ores'&&m.kind.endsWith('_ore')||
    key==='salts'&&m.kind.endsWith('_salt')).map(m=>m.id),k);
   assert.deepEqual(actual,expected);
   console.log(k,n,marks);
   assert.equal(n,districts[k],k);
  };
  await tab('resources');
  await check('all');
  for(const value of Object.keys(districts).slice(1)){
   await select.selectOption(value);
   await check(value);
  }
  await $('#topic-index').click();
  assert.equal(await list.inputValue(),'brocade');
  for(const [kind,count,sites] of [
   ['silver_ore',10,{kwai:'jinlin',chan:'fuxian'}],
   ['gold_ore',14,{bongmieu:'linyi',romchek:'funan',hanjia:'hanjia',jiameng:'jiameng'}],
   ['lead_ore',3,{guiyang:'guiyang',yangshan:'xinggu'}],
   ['coal',4,{wuan:'zhao',kuchacoal:'qiuci'}],['fire_well',1,{huojing:'shujun'}],
   ['tin_ore',7,{shishi:'xinggu',linhe:'linhe',chen:'guiyang',gannan:'luling',knongay:'funan',bangrin:'dunxun'}]
  ]){
   await list.selectOption(kind);
   assert.equal(await select.inputValue(),kind);
   assert.equal(await panel.locator('[data-deposit]').count(),count);
   for(const [site,city] of Object.entries(sites)){
    const row=panel.locator('[data-deposit="'+site+'"]');
    assert.equal(await row.getAttribute('data-locate'),city);
    await row.click();
    assert.equal(await $('#city-jump').inputValue(),city);
    assert.equal(await $('#mineral-marks [data-mine="'+site+'"][data-selected]').count(),1);
    await $('#topic-index').click();
   }
   console.log(kind,count,Object.keys(sites).join(' '));
  }
  await shot('tin');
  await list.selectOption('salts');
  assert.equal(await panel.locator('[data-deposit]').count(),18);
  await page.keyboard.press('Escape');
  await check('salts');
  const focus=async(x,y,z)=>{
   await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
   await page.waitForTimeout(750);
   await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready),null,{timeout:24000});
  };
  await $('#map-fullscreen').click();
  await select.selectOption('fuels');
  await focus(1080,424,5);
  await shot('fuel');
  await select.selectOption('salts');
  await focus(1080,564,2.1);
  await shot('salt');
  await select.selectOption('ores');
  await focus(819,1106,4);
  await shot('south');
  await select.selectOption('salts');
  await tab('realm');
  await focus(75,551,26);
  const crossings=await page.evaluate(()=>Array.from(document.querySelectorAll('path[data-ferry]')).filter(p=>{
    const {x,y}=p.getPointAtLength(0); return x>30&&x<100&&y>510&&y<575;
  }).map(p=>p.getAttribute('d')));
  console.log('Punjab',crossings.length);
  assert.equal(crossings.length,5);
  await shot('punjab');
  await $('button[data-map-panel=exit]').click();
  await tab('resources');
  await check('salts');
  await $('#utility-menu summary').click();
  await $('#language').selectOption('ja');
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:440,height:820});
  await select.selectOption('ores');
  await check('ores');
  assert.match(await select.locator('option:checked').textContent(),/金属/);
  await focus(1000,550,1.5);
  const bounds=await $('#commerce-key').boundingBox();
  assert(bounds.x>=0&&bounds.x+bounds.width<=441);
  await shot('mobile');
  await tab('trade');
  await tab('resources');
  await check('ores');
  await page.setViewportSize({width:1536,height:930});
  await page.evaluate(()=>openCouncilAt('henan','industry'));
  await $('#strategy [name=plan]').selectOption('iron');
  assert(await $('#strategy [data-coal]').isVisible());
  assert(await $('#strategy [data-order=coal_iron]').isDisabled());
  assert.match(await $('#strategy [data-coal-price]').textContent(),/石炭.*資金1.*10 日.*100 人/);
  assert.match(await $('#strategy [data-worksite=gongcoal]').textContent(),/石炭/);
  await $('#strategy [data-coal]').scrollIntoViewIfNeeded();
  await shot('iron');
  await $('#strategy [name=plan]').selectOption('silver');
  assert(await $('#strategy [data-coal]').isHidden());
  console.log('coal working, iron fuel option and stock lock passed');
  assert.equal(await page.evaluate(()=>view.revision),rev);
  assert.deepEqual(errors,[]);
  console.log('no revision change, page exceptions or overflow');
 }catch(e){await shot('failure');throw e;}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
