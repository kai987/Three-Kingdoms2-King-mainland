'use strict';
// A multi-frame gesture complements the single burst in tools/gl61/map.cjs.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const [out,...urls]=process.argv.slice(2);
assert.equal(urls.length,2);
const rows=[],errors=[];
async function scene(mobile,arm){
 const url=new URL(urls[arm]);
 assert.equal(url.hostname,'127.0.0.1');
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:920},
   isMobile:mobile,hasTouch:mobile,deviceScaleFactor:mobile?2:1,reducedMotion:'reduce'});
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url.href);
  await page.locator('#game-loading-start:enabled').click({timeout:90000});
  await page.waitForFunction(()=>mapNavigation&&document.querySelector('#world-map[data-gis]'));
  await page.evaluate(async()=>{await document.fonts.ready;mapNavigation.focus(1051,470,14);});
  await page.waitForSelector('#world-map [data-gpu-layer="terrain"]',{state:'attached',timeout:20000});
  const cdp=await page.context().newCDPSession(page);
  await cdp.send('Performance.enable');
  const cpu=async()=>(await cdp.send('Performance.getMetrics')).metrics.find(m=>m.name==='TaskDuration').value;
  async function run(round){
   await page.bringToFront();
   await page.evaluate(()=>mapNavigation.focus(1051,470,14));
   await page.waitForTimeout(1100);
   const t=await cpu();
   const data=await page.evaluate(async touch=>{
    const s=document.querySelector('#world-map'),b=s.getBoundingClientRect();
    const x=b.left+b.width/2,y=b.top+b.height/2;
    const frame=()=>new Promise(requestAnimationFrame);
    const pinch=(kind,id,r)=>s.dispatchEvent(new PointerEvent(kind,{pointerType:'touch',pointerId:id,
     bubbles:true,cancelable:true,button:0,buttons:kind==='pointerup'?0:1,clientX:x+(id===1?-r:r),clientY:y}));
    let writes=0;
    const monitor=new MutationObserver(list=>writes+=list.length);
    monitor.observe(s,{attributeFilter:['viewBox']});
    const start=mapNavigation.snapshot(),times=[];
    if(touch){pinch('pointerdown',1,60);pinch('pointerdown',2,60);}
    let prev=await frame();
    for(let i=1;i<=16;i++){
     if(touch){pinch('pointermove',1,60+i);pinch('pointermove',2,60+i);}
     else s.dispatchEvent(new WheelEvent('wheel',{deltaY:-6,bubbles:true,cancelable:true,clientX:x,clientY:y}));
     const next=await frame();times.push(next-prev);prev=next;
    }
    if(touch){pinch('pointerup',1,76);pinch('pointerup',2,76);}
    await new Promise(resolve=>setTimeout(resolve,500));
    monitor.disconnect();
    return {start,times,writes,end:mapNavigation.snapshot(),view:s.getAttribute('viewBox'),
      settled:!s.closest('.map-pan').style.transform&&!s.classList.contains('dragging'),
      tiles:[...s.querySelectorAll('#map-detail image')].map(el=>el.getAttribute('href'))};
   },mobile);
   const ms=((await cpu())-t)*1000;
   rows.push({mobile,arm,round,ms,...data});
   console.log(mobile,arm,round,data.writes,ms.toFixed(2));
   assert(data.settled&&data.end.zoom>data.start.zoom&&data.tiles.length);
   assert(data.tiles.every(p=>p.includes('/mid/')===!!arm));
  }
  return {browser,run};
 }catch(e){await browser.close();throw e}
}
(async()=>{
 for(const mobile of [false,true]){
  const scenes=[];
  try{
   for(const arm of [0,1])scenes.push(await scene(mobile,arm));
   for(let i=0;i<3;i++)for(const j of i%2?[1,0]:[0,1])await scenes[j].run(i);
   const group=rows.filter(r=>r.mobile===mobile);
   for(const row of group){
    assert.equal(row.view,group[0].view);
    assert.deepEqual(row.end,group[0].end);
   }
  }finally{for(const item of scenes)await item.browser.close()}
 }
 assert.deepEqual(errors,[]);
})().catch(e=>{console.error(e);process.exitCode=1})
 .finally(()=>fs.writeFileSync(out,JSON.stringify({rows,errors},null,2)+'\n'));
