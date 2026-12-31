'use strict';
// Check both actual worker submissions and DOM reuse after a gesture settles.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const url=new URL(process.argv[3]||'http://127.0.0.1:18962/');
assert.ok(['localhost','127.0.0.1'].includes(url.hostname));
async function exercise(browser,mobile){
 const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:920},
  reducedMotion:'reduce',hasTouch:mobile,isMobile:mobile,deviceScaleFactor:mobile?2:1});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>{
  window.submitted=[];
  const send=Worker.prototype.postMessage;
  Worker.prototype.postMessage=function(data,...args){
   if(Array.isArray(data?.layers))window.submitted.push(data.layers.map(x=>x.name));
   return send.call(this,data,...args);
  };
 });
 await page.goto(url.href);
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 if(await page.locator('#cancel-setup').isVisible())await page.locator('#cancel-setup').click();
 await page.locator('#world-map [data-territory]').first().waitFor({state:'attached',timeout:90000});
 await page.evaluate(async()=>{await document.fonts.ready;mapNavigation.focus(1051,470,19);});
 await page.waitForSelector('[data-gpu-layer=terrain]',{state:'attached'});
 await page.waitForTimeout(950);
 const result=await page.evaluate(async()=>{
  const svg=document.querySelector('#world-map'),original=mapNavigation.snapshot();
  const layers=[...svg.querySelectorAll('[data-gpu-layer]')];
  const box=svg.getAttribute('viewBox');
  let writes=0;
  new MutationObserver(list=>writes+=list.length).observe(svg,{attributeFilter:['viewBox']});
  const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
  const report=()=>({jobs:submitted.splice(0),writes,same:layers.every(el=>el.isConnected),
   box:svg.getAttribute('viewBox')===box,camera:mapNavigation.snapshot()});
  const back=()=>mapNavigation.focus(original.x,original.y,original.zoom);
  submitted.length=0;
  for(let i=0;i<8;i++)back();
  await wait(500);
  const repeat=report();
  mapNavigation.focus(original.x,original.y,original.zoom*.96);
  await new Promise(requestAnimationFrame);
  back();
  await wait(700);
  const restore=report();
  const {x,y,width,height}=svg.getBoundingClientRect();
  function fire(kind,dx){
   svg.dispatchEvent(new PointerEvent(kind,{pointerType:navigator.maxTouchPoints?'touch':'mouse',pointerId:18,
    bubbles:true,cancelable:true,button:0,buttons:kind==='pointerup'?0:1,
    clientX:x+width*(.32+dx),clientY:y+height*.5}));
  }
  writes=0;
  fire('pointerdown',0);
  fire('pointermove',.42);
  await new Promise(requestAnimationFrame);
  fire('pointerup',.42);
  await wait(1200);
  const pan=report();
  pan.retained=layers.filter(el=>el.isConnected).map(el=>el.dataset.gpuLayer);
  return {original,layers:layers.map(el=>el.dataset.gpuLayer),repeat,restore,pan};
 });
 await page.close();
 console.log(JSON.stringify({mobile,...result,errors}));
 return {mobile,...result,errors};
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const rows=[await exercise(browser,false),await exercise(browser,true)];
  fs.writeFileSync(process.argv[2],JSON.stringify(rows,null,2)+'\n');
  for(const r of rows){
   assert.deepEqual(r.errors,[]);assert.ok(r.layers.includes('border'));
   for(const state of [r.repeat,r.restore]){
    assert.deepEqual(state.camera,r.original);assert.ok(state.box&&state.same);assert.deepEqual(state.jobs,[]);
   }
   assert.equal(r.repeat.writes,0);assert.equal(r.restore.writes,2);
   assert.equal(r.pan.writes,1);assert.ok(!r.pan.box);
   assert.ok(r.pan.jobs.length<=1);assert.ok(r.pan.jobs.every(j=>j.join()==='terrain'));
   assert.deepEqual(r.pan.retained.filter(k=>k!=='terrain'),r.layers.filter(k=>k!=='terrain'));
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
