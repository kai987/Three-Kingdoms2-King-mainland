// Capture both setup boards for every selectable opening, using real game assets.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const side=process.argv[2] || 'current';
const [port,dir]={raw:[8952,'build/m311/before/'],base:[8951,'build/m312/before/'],current:[8947,'build/m312/current/']}[side];
fs.mkdirSync(dir,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1620,height:1020},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:'+port+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  const ids=await page.locator('#scenario option').evaluateAll(os=>os.map(o=>o.value));
  console.log('options',ids.join(','));
  for(const id of ids){
   await page.locator('#scenario').selectOption(id);
   for(const world of [false,true]){
    await page.locator('#full-world').setChecked(world);
    const data=await page.locator('#world-map').evaluate(svg=>{
     const read=(sel,key='d')=>[...svg.querySelectorAll(sel)].map(n=>n.getAttribute(key));
     return {roads:read('#map-land-geometry,path.road-underlay'),
      bridges:read('[data-river-bridge]>path:first-child'),
      arrows:read('[data-oneway] .road-line'),water:read('.river-lane,.coastal-lane,[data-work-channel]'),
      cities:setupPreview.map_cities.map(c=>[c.id,cityPoint(c)]),projection:svg.dataset.projection};
    });
    assert.deepEqual(errors,[]);
    const name=id+'-'+(+world);
    fs.writeFileSync(dir+name+'.json',JSON.stringify(data));
    console.log(name,data.cities.length,data.roads.length,data.bridges.length);
   }
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
