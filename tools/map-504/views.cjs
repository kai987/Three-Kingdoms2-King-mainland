'use strict';
// Capture exactly the same scenario, viewport, camera and layer switches from
// two independently built games. No compositing or mocked geography.
const {run,frame,assert}=require('../../docs/verification/map-400/browser.cjs');
const fs=require('node:fs');
const views={jiangxia:[1102.658,575],campa:[395,737],ziwu:[932,497],luan:[1213,305],plain:[255,718],jiangling:[1066,586]};
const ref=process.argv[2]==='before', port=ref?8993:8976;
const out='build/m504/compare/';
fs.mkdirSync(out,{recursive:true});
run(async browser=>{
 const p=await browser.newPage({viewport:{width:1360,height:960},reducedMotion:'reduce'});
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await p.addInitScript(()=>{
  localStorage.setItem('three-kingdoms-language','zh-Hant');
  localStorage.setItem('three-kingdoms-realm-colour','off');
 });
 await p.goto('http://127.0.0.1:'+port+'/Three-Kingdoms2-King-mainland/?map5=jiangling#red-fleet');
 await p.locator('#game-loading-start').click({timeout:160000});
 await p.waitForSelector('#world-map[data-gis="426"]',{state:'attached'});
 await p.locator('#map-fullscreen').click();
 await p.waitForSelector('body[data-map-screen]');
 await p.waitForTimeout(400);
 for(const [name,xy] of Object.entries(views)){
  await p.evaluate(point=>mapNavigation.focus(...point,24),xy);
  await p.evaluate(frame);
  await p.waitForFunction(()=>{
   const images=[...document.querySelectorAll('#world-map #map-detail image')];
   return images.length&&images.every(el=>el.dataset.ready==='1');
  });
  await p.waitForTimeout(550);
  const state=await p.evaluate(()=>[mapCamera.x,mapCamera.y,mapCamera.zoom]);
  assert.deepEqual(state,[...xy,24]);
  console.log(name,state);
  await p.screenshot({path:out+name+(ref?'-old':'-new')+'.jpg',type:'jpeg',quality:94});
 }
 assert.deepEqual(errors,[]);
 await p.close();
}).catch(e=>{console.error(e);process.exitCode=1});
