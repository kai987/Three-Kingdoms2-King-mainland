// The game paints the terrain + canal layers at specific work dates. Suppress
// labels and other layers so the banks remain visible under city markers.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const out='build/m39/stages/';
const width=760,height=456;
async function record(browser,base){
 const page=await browser.newPage({viewport:{width:1400,height:920},reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 page.on('response',r=>{if(!r.ok()&&r.url().includes('/assets/map-'))errors.push(r.url())});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto('http://127.0.0.1:'+(base?8951:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
 await page.locator('#game-loading-start').click({timeout:165000});
 await page.locator('#scenario').selectOption('mainland249-01');
 await page.waitForFunction(()=>document.querySelectorAll('#world-map [data-work-channel]').length===14);
 const info=await page.evaluate(({width,height})=>{
  const svg=document.querySelector('#world-map');
  if(svg.dataset.projection!=='eqc')throw Error('Unexpected projection');
  const rows=Object.entries(GameCanalData).map(([id,w])=>{
   const path=svg.querySelector('[data-work-channel="'+id+'"]');
   const b=path.getBBox(),cx=b.x+b.width/2,cy=b.y+b.height/2;
   const size=Math.ceil(Math.max(51,b.width+16,(b.height+14)*width/height));
   const value=[cx-size/2,cy-size*height/width/2,size,size*height/width].map(v=>+v.toFixed(3));
   return {id,key:id.slice('historical_canal_'.length),box:value,name:w.name,cut:!!w.course.length,start:w.start,opens:w.opens};
  });
  document.body.insertAdjacentHTML('beforeend','<svg id="test-bed" data-projection="eqc" style="display:block;position:fixed;inset:0;z-index:2147483647;background:#08211c" width="'+width+'" height="'+height+'"></svg>');
  return rows;
 },{width,height});
 const rows=base?info:JSON.parse(fs.readFileSync(out+'locations.json'));
 if(base)fs.writeFileSync(out+'locations.json',JSON.stringify(rows,null,2)+'\n');
 for(const row of rows){
  const [y,m]=row.start;
  const dates=base?{old:row.opens}:{before:m===1?[y-1,12]:[y,m-1],work:row.start,new:row.opens};
  for(const [phase,date] of Object.entries(dates)){
   const state=await page.evaluate(async({row,date})=>{
    const svg=document.querySelector('#test-bed');
    svg.setAttribute('viewBox',row.box.join(' '));
    const layer=GameCanals.layer(setupPreview.river_routes,{year:date[0],month:date[1],day:1},smoothMapPath);
    svg.innerHTML='<g id="map-detail"></g>'+layer;
    GameMapLandscape.detail(svg,16);
    await Promise.all([...svg.querySelectorAll('image')].map(node=>{
     const img=new Image();img.src=node.getAttribute('href');return img.decode();
    }));
    const selected=svg.querySelector('[data-work-channel="'+row.id+'"]');
    return {state:selected?.getAttribute('class')||'',tiles:svg.querySelectorAll('#map-detail image').length,
      art:!!svg.querySelector('[data-canal="'+row.id+'"]')};
   },{row,date});
   assert(state.tiles>0);
   assert.equal(state.state,phase==='before'?'':phase==='work'?'excavation':row.cut?'canal-bed':'canal-dredged',row.key);
   assert.equal(state.art,phase==='new'&&row.cut);
   await page.locator('#test-bed').screenshot({path:out+row.key+'-'+phase+'.png',timeout:6000});
  }
  console.log(base?'baseline':'three dates',row.key,row.box.join(' '));
 }
 assert.deepEqual(errors,[]);
 await page.close();
}
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({channel:'chromium'});
 try{await record(browser,true);await record(browser,false)}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
