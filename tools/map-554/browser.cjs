'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require('../browser-tests/node_modules/playwright');
const out='build/m554/';
const banks=new Map(fs.readFileSync('docs/verification/map-554/ports.tsv','utf8').trim().split('\n').slice(1)
 .map(line=>{const a=line.split('\t');return [a[0],a.slice(6,8).map(Number)];}));
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true,args:['--num-raster-threads=1']});
 const errors=[];
 const page=await browser.newPage({viewport:{width:1340,height:880},locale:'ja-JP',reducedMotion:'reduce'});
 const get=s=>page.locator(s);
 page.on('pageerror',err=>errors.push(err.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
 try{
  const survey=process.argv[2]||'http://127.0.0.1:8604/map554/';
  await page.goto(survey+'#bengal');
  await page.waitForFunction(()=>images.expanded?.naturalWidth&&data.ports.length);
  for(const [i,id] of ['bengal','mekong','irrawaddy','patna','luzon'].entries()){
   await page.goto(survey+'#'+id);
   await page.waitForFunction(i=>document.querySelector('#place').selectedIndex===i,i);
  }
  for(const id of ['prior','eco','expanded']){
   await get('[data-layer="'+id+'"]').click();
   await page.waitForFunction(id=>layer===id&&(id==='eco'?eco.length:images[id].naturalWidth),id);
  }
  console.log('GIS 5 locations, 3 layers, registered shore markers',await page.evaluate(()=>data.ports.length));
  await page.goto((process.argv[3]||'http://127.0.0.1:8605/')+'#map5=mekong');
  await get('#game-loading-start:enabled').click({timeout:100000});
  await get('#full-world').setChecked(true);
  await get('#scenario').selectOption('mainland208-10');
  await get('#world-map[data-map-month="10"][data-full-world]').waitFor();
  await get('#map-fullscreen').click();
  let original;
  for(const [name,x,y,z] of [['patna',344.5,730,24],['bengal',440,839,11],['irrawaddy',613,1015,14],
    ['mekong',887,1195,15],['oceo',857,1196,24],['donglai',1252,375,24],['mobile',857,1196,10]]){
   if(name==='mobile')await page.setViewportSize({width:390,height:844});
   await page.evaluate(p=>mapNavigation.focus(...p),[x,y,z]);
   await page.waitForTimeout(350);
   const stats=await get('#world-map').evaluate(svg=>[svg.dataset.zoom,svg.getScreenCTM().a,
    svg.querySelectorAll('#map-detail image').length,svg.querySelector(':scope > image').href.baseVal]);
   console.log(name,...stats);
   assert.equal(+stats[0],z);
   assert(stats[3].endsWith('/expanded.webp'));
   if(z===24||stats[2])await page.waitForFunction(()=>{
    const tiles=[...document.querySelectorAll('#map-detail image')];
    return tiles.length&&tiles.every(t=>t.dataset.ready);
   });
   const ports=await get('#world-map #harbours use[data-landing]').evaluateAll(nodes=>nodes.map(t=>{
    const matrix=t.ownerSVGElement.getScreenCTM().inverse().multiply(t.getScreenCTM());
    return [t.dataset.landing,matrix.e,matrix.f,t.getBBox().width*Math.abs(matrix.a)];
   }));
   assert(ports.length>0);
   for(const [k,a,b,w] of ports){
    const [u,v]=banks.get(k);
    assert(Math.abs(w-2.8)<.001&&Math.hypot(a-u,b-v)<.001,JSON.stringify([k,a,b,w,u,v]));
   }
   const keys=ports.map(p=>p[0]).sort();
   assert.equal(new Set(keys).size,keys.length);
   original??=keys;
   assert.deepEqual(keys,original);
   console.log(name,z,ports.length,'ports, 2.8 wide, aligned');
   await page.waitForTimeout(240);
   await page.screenshot({path:out+name+'.jpg',quality:88});
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
