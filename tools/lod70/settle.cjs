'use strict';
// Alternate the two builds in separate Chromium processes. Retain every
// sample, including a fast return on an unchanged tile window.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const {viewports}=require('../../docs/verification/lod70/plan.json');
const [out,base='18987',candidate='18988']=process.argv.slice(2);
const samples=[],errors=[],ports=[base,candidate].map(Number);
async function scene(engine,scene,arm){
 const [width,height,dpr]=viewports[scene],mobile=width<1000;
 const page=await engine.newPage({viewport:{width,height},deviceScaleFactor:dpr,hasTouch:mobile,isMobile:mobile,reducedMotion:'reduce'});
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:'+ports[arm]+'/');
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 await page.locator('#map-fullscreen').click();
 await page.evaluate(()=>document.fonts.ready.then(()=>true));
 await page.waitForTimeout(450);
 return page;
}
async function sample(page,scene,arm,round,gesture){
 await page.bringToFront();
 await page.evaluate(()=>mapNavigation.focus(1080,470,19));
 await page.waitForTimeout(950);
 const row=await page.evaluate(async gesture=>{
  const svg=document.querySelector('#world-map'),surface=svg.closest('.map-pan'),detail=svg.querySelector('#map-detail');
  const frame=()=>new Promise(requestAnimationFrame),now=()=>performance.now();
  const canvas=()=>svg.querySelector('[data-gpu-layer=terrain] canvas');
  const paths=()=>[...detail.querySelectorAll('image')].map(i=>i.getAttribute('href')).sort().join('|');
  const ready=()=>!surface.style.transform&&canvas()&&detail.hasAttribute('data-gpu-source')&&!detail.querySelector('image:not([data-ready])');
  const init=now();
  while(!ready()){if(now()-init>12000)throw Error('initial GPU frame unavailable');await frame();}
  const first=canvas(),start=mapNavigation.snapshot(),before=paths(),{x,y,width:w,height:h}=svg.getBoundingClientRect();
  const fire=(kind,id,f)=>svg.dispatchEvent(new PointerEvent('pointer'+kind,{pointerType:w<1000?'touch':'mouse',pointerId:id,
   bubbles:true,cancelable:true,button:0,buttons:kind==='up'?0:1,clientX:x+w*f,clientY:y+h*.5}));
  const frames=[],inputs=[];
  let changes=0,preview=0;
  const watch=new MutationObserver(r=>changes+=r.length);
  watch.observe(svg,{attributes:true,attributeFilter:['viewBox']});
  if(gesture==='pan')fire('down',1,.28);
  if(gesture==='pinch'){fire('down',1,.30);fire('down',2,.70);}
  let t=await frame(),last;
  for(let i=1;i<=12;i++){
   last=now();
   if(gesture==='pan')fire('move',1,.28+.42*i/12);
   if(gesture==='pinch')fire('move',2,.70+.08*i/12);
   if(gesture==='wheel')svg.dispatchEvent(new WheelEvent('wheel',{deltaY:-6,bubbles:true,cancelable:true,clientX:x+w*.5,clientY:y+h*.5}));
   inputs.push(now()-last);
   const next=await frame();frames.push(next-t);t=next;
   if(surface.style.transform)preview++;
  }
  if(gesture!=='wheel'){
   last=now();
   if(gesture==='pinch')fire('up',2,.78);
   fire('up',1,gesture==='pan'?.70:.30);
  }
  const end=mapNavigation.snapshot();
  // A frame rendered for the first wheel tick can arrive while the
  // pointer is still moving. Its overscan has the wrong world width.
  const targetWidth=w+2*Math.ceil(w*.5*devicePixelRatio)/devicePixelRatio;
  let presentedWidth,interimWidth;
  while(true){
   await frame();
   if(ready()&&Number(svg.dataset.zoom)===end.zoom&&(canvas()!==first||gesture==='pan'&&paths()===before)){
    presentedWidth=canvas().parentElement.getBoundingClientRect().width;
    if(Math.abs(presentedWidth-targetWidth)<1.5)break;
    interimWidth??=presentedWidth;
   }
   if(now()-last>15000)throw Error('terrain did not settle after '+gesture);
  }
  const ms=now()-last;
  watch.disconnect();
  return {start,end,targetWidth,presentedWidth,interimWidth,box:svg.getAttribute('viewBox'),changes,preview,ms,frames,inputs,refreshed:first!==canvas(),changedTiles:paths()!==before,
    cities:svg.querySelectorAll('.city-hit').length,size:[w,h]};
 },gesture);
 samples.push({scene,arm,round,gesture,...row});
 console.log(scene,arm,round,gesture,row.ms.toFixed(1),row.changes,row.preview,row.refreshed);
 assert.ok(row.refreshed&&row.cities>0&&row.changes>0);
}
(async()=>{
 const engines=[await chromium.launch({channel:'chromium'}),await chromium.launch({channel:'chromium'})];
 try{
  for(const i of [1,5]){
   const pages=[await scene(engines[0],i,0),await scene(engines[1],i,1)];
   for(let r=0;r<3;r++)for(const arm of r%2?[1,0]:[0,1]){
    for(const g of ['pan',i===1?'wheel':'pinch'])await sample(pages[arm],i,arm,r,g);
   }
   for(const page of pages)await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(out,JSON.stringify({version:engines[0].version(),samples,errors},null,2)+'\n');
  for(const engine of engines)await engine.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1});
