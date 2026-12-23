// Capture both setup boards for every selectable opening, using real game assets.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const side=process.argv[2] || 'current';
const [port,dir]={base:[8951,'build/m320/before/'],current:[Number(process.env.TEST_BOARD_PORT||8947),'build/m320/'+(process.env.REVIEW_GROUP||'current')+'/']}[side];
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
     if(side!=='base'){
      assert.equal(await page.evaluate(()=>GameMapRegistration.epoch),+id.match(/(\d{3})-(\d{2})/).slice(1).join(''));
     }
     const data=await page.locator('#world-map').evaluate(svg=>{
      const read=(sel,key='d')=>[...svg.querySelectorAll(sel)].map(n=>n.getAttribute(key));
      GameMapLandscape.prepareRoads(svg,true);
      const drawn=sel=>svg.querySelector(sel)?.getAttribute('d');
      const trunk=svg.querySelector('#map-land-geometry');
      const trails=[drawn('.trail-ink')||trunk?.style.getPropertyValue('--trail').slice(6,-2),...Array.from(svg.querySelectorAll('path.road-underlay'),n=>n.style.getPropertyValue('--trail').slice(6,-2))].filter(Boolean);
      const old=svg.dataset.range;
      const matrix=svg.getScreenCTM().inverse();
      const forms=[...svg.querySelectorAll('.city-hit')].filter(el=>el.querySelector('.fort-walls'));
      const markers={};
      for(const range of ['local','regional','atlas']){
       svg.dataset.range=range;
       for(const el of forms){
        const id=el.dataset.city,wall=el.querySelector('.fort-walls'),flag=el.querySelector('.castle-fill');
        const outline=el.querySelector('.city-outline'),hit=el.querySelector('.city-hit-area');
        const loc=n=>matrix.multiply(n.getScreenCTM());
        const box=outline.getBBox(),mat=loc(outline);
        const x=box.x+box.width/2,y=box.y+box.height/2;
        const mx=mat.a*x+mat.e,my=mat.d*y+mat.f;
        const rect=hit.getBBox(),pick=loc(hit);
        const cx=pick.a*(rect.x+21)+pick.e,cy=pick.d*(rect.y+21)+pick.f;
        if(Math.hypot(cx-mx,cy-my)>1.2||rect.width!==42||rect.height!==42)throw Error('hit mismatch '+id);
        const f=loc(flag);
        const row=markers[id]??={tier:el.querySelector('.map-fort').dataset.tier,p:[+cx.toFixed(3),+cy.toFixed(3)]};
        row[range]=[+loc(wall).a.toFixed(6),+f.a.toFixed(6)];
       }
      }
      svg.dataset.range=old;
      return {markers,trails,atlas:drawn('.bridge-roads .span-boards'),close:drawn('.bridge-trails .span-boards'),ids:read('[data-river-bridge]','data-river-bridge'),roads:read('#map-land-geometry,path.road-underlay'),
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
