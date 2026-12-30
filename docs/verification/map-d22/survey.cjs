'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1600,height:960},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:'+(process.env.PORT||8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  await page.locator('#scenario').selectOption('mainland208-10');
  await page.locator('#full-world').check();
  const result=await page.locator('#world-map').evaluate(svg=>{
   GameMapLandscape.prepareRoads(svg,true);
   const read=s=>Array.from(svg.querySelectorAll(s));
   const strokes=n=>n.style.getPropertyValue('--trail').slice(6,-2)||n.getAttribute('d');
   const nearby=([x,y])=>x>1077&&x<1263&&y>285&&y<465;
   const lines=s=>s.split(/(?=M)/).filter(p=>[...p.matchAll(/([\d.]+) ([\d.]+)/g)].some(m=>nearby([+m[1],+m[2]])));
   const towns=read('[data-road-town]').map(n=>{
    const [a,b,x,y]=n.dataset.roadTown.split(' ').map(Number);
    return {id:n.dataset.city,a,b,x,y,tier:n.querySelector('.map-fort')?.dataset.tier};
   }).filter(t=>nearby([t.a,t.b]));
   const roads=read('#map-land-geometry,path.road-underlay').flatMap(n=>lines(strokes(n)).map(d=>({d,port:n.parentNode.dataset.harbourRoad})));
   return {towns,roads,bridges:lines(read('.bridge-trails .span-boards')[0].getAttribute('d')),
    channels:read('[data-work-channel]').flatMap(n=>lines(n.getAttribute('d'))),
    ports:read('[data-landing]').map(n=>({id:n.dataset.landing,kind:n.dataset.portKind,p:GameMapRegistration.harbourRoad(n.dataset.landing).position})).filter(n=>nearby(n.p)),
    patches:read('image[data-canal]').filter(n=>nearby([+n.getAttribute('x'),+n.getAttribute('y')])).map(n=>[n.dataset.canal,...['x','y','width','height'].map(k=>+n.getAttribute(k))]),
    lanes:read('.river-lane,.coastal-lane').flatMap(n=>lines(n.getAttribute('d')))};
  });
  assert.deepEqual(errors,[]);
  fs.writeFileSync('build/d22/map.json',JSON.stringify(result));
  console.log(Object.entries(result).map(([k,v])=>[k,v.length]));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
