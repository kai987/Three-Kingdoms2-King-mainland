// Capture both setup boards for every selectable opening, using real game assets.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const side=process.argv[2] || 'current';
const [port,dir]={base:[8951,'build/m314/before/'],current:[8947,'build/m314/current/'],first:[8947,'build/m314/first-scan/current/']}[side];
fs.mkdirSync(dir,{recursive:true});
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1620,height:1020},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  if(side==='first')await page.route('**/map-bridge-fit.js*',route=>route.fulfill({
   path:'build/m314/first-scan/map-bridge-fit.js',contentType:'text/javascript'
  }));
  await page.goto('http://127.0.0.1:'+port+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  const ids=await page.locator('#scenario option').evaluateAll(os=>os.map(o=>o.value));
  console.log('options',ids.join(','));
  for(const projection of ['eqc','laea']){
   if(projection==='laea'){
    await page.locator('#full-world').uncheck();
    await page.locator('#map-projection').click();
    await page.locator('#world-map[data-projection="laea"]').waitFor();
   }
   for(const id of ids){
   await page.locator('#scenario').selectOption(id);
   for(const world of (projection==='eqc'?[false,true]:[false])){
    await page.locator('#full-world').setChecked(world);
    const data=await page.locator('#world-map').evaluate(svg=>{
     const read=(sel,key='d')=>[...svg.querySelectorAll(sel)].map(n=>n.getAttribute(key));
     GameMapLandscape.prepareRoads(svg,true);
     const drawn=sel=>svg.querySelector(sel)?.getAttribute('d');
     const trunk=svg.querySelector('#map-land-geometry');
     const trails=[drawn('.trail-ink')||trunk?.style.getPropertyValue('--trail').slice(6,-2),...Array.from(svg.querySelectorAll('path.road-underlay'),n=>n.style.getPropertyValue('--trail').slice(6,-2))].filter(Boolean);
     return {trails,atlas:drawn('.bridge-roads .span-boards'),close:drawn('.bridge-trails .span-boards'),ids:read('[data-river-bridge]','data-river-bridge'),roads:read('#map-land-geometry,path.road-underlay'),
      bridges:read('[data-river-bridge]>path:first-child'),
      arrows:read('[data-oneway] .road-line'),water:read('.river-lane,.coastal-lane,[data-work-channel]'),
      cities:setupPreview.map_cities.map(c=>[c.id,cityPoint(c)]),projection:svg.dataset.projection};
    });
    assert.deepEqual(errors,[]);
    assert.equal(data.projection,projection);
    assert(data.trails.length);
    if(side!=='base')assert(!data.atlas&&data.close);
    const name=id+'-'+(projection==='laea'?'laea':+world);
    fs.writeFileSync(dir+name+'.json',JSON.stringify(data));
    console.log(name,data.cities.length,data.roads.length,data.bridges.length);
   }
  }
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
