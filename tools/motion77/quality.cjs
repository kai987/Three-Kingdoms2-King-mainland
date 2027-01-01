// Compare final, fully presented layers and measure pan displacement inside the live viewport.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const [output,base,optimized]=process.argv.slice(2);
const rows=[];
async function run(browser,width,height,dpr,arm){
 const mobile=width<1000,errors=[];
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce',isMobile:mobile,hasTouch:mobile,deviceScaleFactor:dpr});
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>{
  window.batches=[];
  const post=Worker.prototype.postMessage;
  Worker.prototype.postMessage=function(m,...rest){
   if(m?.layers)window.batches.push([m.reuseVectors,m.terrainOnly,m.layers.map(l=>l.name)]);
   return post.call(this,m,...rest);
  };
 });
 const port=arm?optimized:base;
 assert.match(port,/^\d+$/);
 await page.goto('http://127.0.0.1:'+port+'/');
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 await page.locator('#map-fullscreen').click();
 await page.evaluate(()=>document.fonts.ready.then(()=>true));
 await page.waitForTimeout(550);
 const svg=page.locator('#world-map');
 const snapshots=[];
 for(const z of [19,20]){
  await page.evaluate(z=>mapNavigation.focus(1051,470,z),z);
  await page.waitForFunction(()=>document.querySelector('#map-detail[data-gpu-source]')&&
   !document.querySelector('#map-detail image:not([data-ready])')&&document.querySelector('[data-gpu-layer=terrain] canvas'));
  await page.waitForTimeout(900);
  snapshots.push(await svg.evaluate(async svg=>{
   const layers=[];
   for(const node of svg.querySelectorAll('[data-gpu-layer]')){
    const canvas=node.querySelector('canvas');
    const hash=await crypto.subtle.digest('SHA-256',await (await new Promise(r=>canvas.toBlob(r))).arrayBuffer());
    layers.push([node.dataset.gpuLayer,canvas.width,canvas.height,Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')]);
   }
   return {box:svg.getAttribute('viewBox'),hits:svg.querySelectorAll('.city-hit').length,layers,
    tiles:[...svg.querySelectorAll('#map-detail image')].map(n=>n.getAttribute('href')).sort()};
  }));
 }
 const result=await svg.evaluate(async svg=>{
  const view=svg.closest('.map-viewport'),bounds=svg.getBoundingClientRect();
  const frame=()=>new Promise(requestAnimationFrame);
  const fire=(type,x,y)=>svg.dispatchEvent(new PointerEvent('pointer'+type,{bubbles:true,cancelable:true,pointerId:99,
   pointerType:navigator.maxTouchPoints?'touch':'mouse',clientX:bounds.left+bounds.width/2+x,clientY:bounds.top+bounds.height/2+y}));
  const positions=[];
  fire('down',0,0);
  for(const [u,v] of [[.4,.23],[-.4,-.23],[.1,.1]]){
   const x=Math.round(u*bounds.width),y=Math.round(v*bounds.height);
   fire('move',x,y);await frame();
   const rect=svg.getBoundingClientRect();
   positions.push([x,y,rect.x-bounds.x,rect.y-bounds.y,view.hasAttribute('data-scroll-drag')]);
  }
  fire('up',...positions.at(-1).slice(0,2));await frame();
  return {positions,scroll:[view.scrollLeft,view.scrollTop],batches,final:mapNavigation.snapshot()};
 });
 rows.push({width,arm,errors,snapshots,...result});
 console.log(width,arm,result.positions,result.batches.map(b=>b[0]));
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const args of [[402,874,3],[1920,1080,1]])for(const arm of [0,1])await run(browser,...args,arm);
  for(const r of rows){
   assert.deepEqual(r.errors,[]);assert.deepEqual(r.scroll,[0,0]);
   for(const [x,y,a,b,native] of r.positions){
    assert.ok(Math.abs(x-a)<=1&&Math.abs(y-b)<=1);
    assert.equal(native,!!r.arm);
   }
   if(r.arm){
    const old=rows.find(o=>!o.arm&&o.width===r.width);
    assert.deepEqual(r.final,old.final);
    assert.deepEqual(r.snapshots,old.snapshots);
    assert(r.batches.some(([reuse])=>reuse));
   }
  }
 }finally{fs.writeFileSync(output,JSON.stringify(rows,null,2)+'\n');await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
