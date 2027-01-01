'use strict';
// Measure the real SVG and UI, including style/layout/paint work after input.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {map:{repeats:repeat,zooms}}=require('../../docs/verification/gl61/plan.json');
const drag={refreshes:process.argv.includes('--sustained')?120:36,repeats:repeat};
const out=process.argv[2]||'build/gl61/map.json';
const url=new URL(process.argv[3]==='verify'?'http://127.0.0.1/':process.argv[3]||'http://127.0.0.1:18962/');
assert.ok(['localhost','127.0.0.1'].includes(url.hostname));
const quantile=(a,q)=>[...a].sort((x,y)=>x-y)[Math.ceil(a.length*q)-1];
const errors=[],rows=[];
const phones=process.argv.includes('--phones')?require('../../docs/verification/lod69/interaction-plan.json').phones:{};
const monitors=process.argv.includes('--uhd')?
 Object.fromEntries(require('../../docs/verification/lod71/plan.json').viewports.slice(0,3).map(([w,h,d])=>[w,[h,d]])):{};
const widths=Object.keys(monitors).length?Object.keys(monitors).map(Number):[1440,390,...Object.keys(phones).map(Number)];
async function setup(browser,width,arm){
 const [height,dpr]=monitors[width]||phones[width]||(width===390?[844,2]:[920,1]);
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce',hasTouch:width<1000,isMobile:width<1000,deviceScaleFactor:dpr});
 page.on('pageerror',e=>errors.push(e.message));
 const link=arm==='base'?new URL(process.argv[4]||'http://127.0.0.1:18964/'):url;
 assert.ok(['localhost','127.0.0.1'].includes(link.hostname));
 await page.goto(link.href);
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 if(await page.locator('#cancel-setup').isVisible())await page.locator('#cancel-setup').click();
 await page.locator('#map-interface').waitFor({timeout:90000});
 await page.locator('#world-map [data-territory]').first().waitFor({state:'attached'});
 if(monitors[width]||phones[width]){
  await page.locator('#map-fullscreen').click();
  await page.waitForTimeout(400);
 }
 await page.evaluate(async()=>{await document.fonts.ready;mapNavigation.focus(1051,470,19);});
 await ready(page,arm);
 const checks=[];
 for(const zoom of zooms){
  await page.evaluate(z=>mapNavigation.focus(1051,470,z),zoom);
  await ready(page,arm);
  checks.push(await page.evaluate(()=>{
   const svg=document.querySelector('#world-map'),rect=svg.getBoundingClientRect();
   return {camera:mapNavigation.snapshot(),box:svg.getAttribute('viewBox'),dpr:devicePixelRatio,
    layers:[...svg.querySelectorAll('[data-gpu-layer]')].map(e=>e.dataset.gpuLayer),
    off:svg.querySelectorAll('[data-off-map]').length,cities:svg.querySelectorAll('[data-city]').length,
    client:[rect.width,rect.height]};
  }));
 }
 await page.evaluate(()=>mapNavigation.focus(1051,470,19));await ready(page,arm);
 const cdp=await page.context().newCDPSession(page);
 await cdp.send('Performance.enable');
 const sample=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
 return {page,arm,sample,checks};
}
async function ready(page,arm){
 if(arm==='optimized')await page.waitForFunction(()=>{
  const s=document.querySelector('#world-map');
  return s?.querySelector('[data-gpu-layer=border]')&&
   (!s.querySelector('#map-detail image')||s.querySelector('#map-detail[data-direct]:not(:has(image:not([data-ready])))')||s.querySelector('[data-gpu-layer=terrain]'));
 },null,{timeout:15000});
 await page.waitForTimeout(350);
}
async function measure({page,arm,sample,checks},width,round){
 const before=await sample();
 const stats=await page.evaluate(async({width,n})=>{
  const svg=document.querySelector('#world-map');
  const surface=svg.closest('.map-pan')||svg;
  const {x,y,width:w,height:h}=svg.getBoundingClientRect();
  const marks=svg.querySelectorAll('use.fort-walls,use[data-landing],use[data-port-kind]').length;
  const start=mapNavigation.snapshot(),origin=svg.getAttribute('viewBox');
  const type=width<1000?'touch':'mouse';
  const fire=(kind,u,v)=>svg.dispatchEvent(new PointerEvent(kind,{pointerType:type,pointerId:13,
   bubbles:true,cancelable:true,button:0,buttons:kind==='pointerup'?0:1,
   clientX:x+w*(.37+u),clientY:y+h*(.4+v)}));
  const frame=()=>new Promise(requestAnimationFrame);
  let writes=0,transforms=0;
  const monitor=new MutationObserver(items=>writes+=items.length);
  monitor.observe(svg,{attributes:true,attributeFilter:['viewBox']});
  const times=[],inputs=[];
  let t=await frame();
  fire('pointerdown',0,0);
  for(let i=0;i<n;i++){
   const a=performance.now();
   for(let j=1;j<=3;j++){
    const f=(i+j/3)/n;
    fire('pointermove',.42*f,.12*Math.sin(f*Math.PI*2));
   }
   inputs.push(performance.now()-a);
   const next=await frame();
   times.push(next-t);t=next;
   if(surface.style.transform)transforms++;
  }
  fire('pointerup',.42,0);
  await frame();await frame();
  const dragWrites=writes;
  const startZoom=mapNavigation.snapshot();
  if(type==='mouse'){
   for(let i=0;i<6;i++)svg.dispatchEvent(new WheelEvent('wheel',{deltaY:5,bubbles:true,cancelable:true,
     clientX:x+w*.5,clientY:y+h*.5}));
  }else{
   const second=kind=>svg.dispatchEvent(new PointerEvent(kind,{pointerId:14,pointerType:'touch',
     bubbles:true,cancelable:true,clientX:x+w*.7,clientY:y+h*.4}));
   fire('pointerdown',0,0);second('pointerdown');
   for(let i=1;i<=6;i++)fire('pointermove',.005*i,0);
   second('pointerup');fire('pointerup',.03,0);
  }
  await frame();await frame();
  const zoom=mapNavigation.snapshot(),zoomWrites=writes-dragWrites;
  const zoomBox=svg.getAttribute('viewBox');
  monitor.disconnect();
  mapNavigation.focus(startZoom.x,startZoom.y,startZoom.zoom);
  await frame();
  return {size:[x,y,w,h],start,origin,marks,writes:dragWrites,zoom,zoomBox,zoomWrites,transforms,times,inputs,
   end:mapNavigation.snapshot(),box:svg.getAttribute('viewBox'),settled:!surface.style.transform&&
    !svg.classList.contains('dragging')&&!svg.closest('.map-viewport').classList.contains('moving')};
 },{width,n:drag.refreshes});
 const after=await sample();
 const taskMs=(after.TaskDuration-before.TaskDuration)*1000;
 const row={arm,width,round,checks,taskMs,p95:quantile(stats.times,.95),elapsed:stats.times.reduce((x,y)=>x+y),...stats};
 rows.push(row);
 console.log(width,arm,round,'ms',taskMs.toFixed(1),'writes',stats.writes,'transforms',stats.transforms,'p95',row.p95.toFixed(1));
 assert.ok(row.settled&&row.end.x!==row.start.x&&row.start.zoom===row.end.zoom);
 if(arm==='optimized')assert.ok(row.transforms>0&&row.writes<drag.refreshes);
 await page.evaluate(()=>mapNavigation.focus(1051,470,19));
 await ready(page,arm);
}
function verify(rows){
 const results=[];
 for(const width of widths){
  const data=rows.filter(r=>r.width===width);
  const groups=['base','optimized'].map(k=>data.filter(r=>r.arm===k));
  const median=field=>groups.map(group=>quantile(group.map(r=>r[field]),.5));
  for(const group of groups)assert.equal(group.length,drag.repeats);
  for(const row of data)for(const key of ['start','end','origin','box','size','marks','settled','zoomBox','zoom'])
   assert.deepEqual(row[key],data[0][key],width+' '+key);
  for(const row of data){
   assert.equal(row.checks.length,zooms.length);
   for(const [i,check] of row.checks.entries()){
    for(const k of ['camera','box','cities','dpr','client'])assert.deepEqual(check[k],data[0].checks[i][k]);
    if(row.arm==='optimized'&&zooms[i]===19)assert.ok(check.off>0&&check.layers.includes('terrain'));
   }
  }
  const task=median('taskMs');
  results.push({width,task,reductionPct:(1-task[1]/task[0])*100,writes:median('writes'),zoomWrites:median('zoomWrites'),p95:median('p95'),elapsed:median('elapsed'),fps:median('elapsed').map(t=>1000*drag.refreshes/t)});
 }
 return results;
}
(async()=>{
 if(process.argv[3]==='verify'){
  const doc=JSON.parse(fs.readFileSync(out));
  assert.deepEqual(verify(doc.rows),doc.summary);
  assert.ok(doc.summary.every(r=>r.p95[1]<=r.p95[0]+17&&r.zoomWrites[1]<=r.zoomWrites[0]));assert.deepEqual(doc.errors,[]);
  console.log(doc.summary);return;
 }
 const browser=await chromium.launch({channel:'chromium'});
 // Separate texture pools: loading a second 6K atlas in another tab can
 // evict decoded data from the first tab, skewing every alternating pass.
 const other=await chromium.launch({channel:'chromium'});
 const doc={version:browser.version(),rows,errors};
 try{
  for(const width of widths){
   const pages=[await setup(browser,width,'base'),await setup(other,width,'optimized')];
   for(let i=0;i<drag.repeats;i++){
    for(const scene of (i%2?[...pages].reverse():pages)){
     await scene.page.bringToFront();
     // Reactivating a hidden tab may have evicted resources from the compositor.
     await scene.page.waitForFunction(()=>document.visibilityState==='visible');
     await scene.page.waitForTimeout(1200);
     await measure(scene,width,i);
    }
   }
   for(const p of pages)await p.page.close();
  }
  doc.summary=verify(rows);console.log(doc.summary);
  assert.deepEqual(errors,[]);
  assert.ok(doc.summary.every(r=>r.p95[1]<=r.p95[0]+17&&r.zoomWrites[1]<=r.zoomWrites[0]));
 }finally{fs.writeFileSync(out,JSON.stringify(doc,null,2)+'\n');await browser.close();await other.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
