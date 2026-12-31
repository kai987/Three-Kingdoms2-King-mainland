'use strict';
// Measure the real SVG and UI, including style/layout/paint work after input.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),{execFileSync}=require('node:child_process');
const {base:baseline,repeat}=require('../../docs/verification/perf60/plan.json');
const drag={refreshes:36,repeats:repeat};
const out=process.argv[2]||'build/perf60/map.json';
const url=new URL(process.argv[3]==='verify'?'http://127.0.0.1/':process.argv[3]||'http://127.0.0.1:18960/');
assert.ok(['localhost','127.0.0.1'].includes(url.hostname));
const quantile=(a,q)=>[...a].sort((x,y)=>x-y)[Math.ceil(a.length*q)-1];
const errors=[],rows=[];
async function setup(browser,width,arm){
 const page=await browser.newPage({viewport:{width,height:width===390?844:920},reducedMotion:'reduce'});
 page.on('pageerror',e=>errors.push(e.message));
 await page.route(/\/(map-navigation\.js|map-canvas\.js|style\.css|court\.css)(\?|$)/,route=>{
  const file='game'+new URL(route.request().url()).pathname;
  const body=arm==='base'?execFileSync('git',['show',baseline+':'+file]):fs.readFileSync(file);
  return route.fulfill({body,contentType:file.endsWith('.css')?'text/css':'application/javascript'});
 });
 await page.goto(url.href);
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 if(await page.locator('#cancel-setup').isVisible())await page.locator('#cancel-setup').click();
 await page.locator('#map-interface').waitFor({timeout:90000});
 await page.locator('#world-map [data-territory]').first().waitFor({state:'attached'});
 await page.evaluate(async()=>{await document.fonts.ready;mapNavigation.focus(1051,470,19);});
 await page.waitForTimeout(900);
 const cdp=await page.context().newCDPSession(page);
 await cdp.send('Performance.enable');
 const sample=async()=>Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
 return {page,arm,sample};
}
async function measure({page,arm,sample},width,round){
 const before=await sample();
 const stats=await page.evaluate(async({width,n})=>{
  const svg=document.querySelector('#world-map');
  const {x,y,width:w,height:h}=svg.getBoundingClientRect();
  const marks=svg.querySelectorAll('use.fort-walls,use[data-landing],use[data-port-kind]').length;
  const start=mapNavigation.snapshot(),origin=svg.getAttribute('viewBox');
  const type=width===390?'touch':'mouse';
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
   if(svg.style.transform)transforms++;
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
   end:mapNavigation.snapshot(),box:svg.getAttribute('viewBox'),settled:!svg.style.transform&&
    !svg.classList.contains('dragging')&&!svg.parentElement.classList.contains('moving')};
 },{width,n:drag.refreshes});
 const after=await sample();
 const taskMs=(after.TaskDuration-before.TaskDuration)*1000;
 const row={arm,width,round,taskMs,p95:quantile(stats.times,.95),elapsed:stats.times.reduce((x,y)=>x+y),...stats};
 rows.push(row);
 console.log(width,arm,round,'ms',taskMs.toFixed(1),'writes',stats.writes,'transforms',stats.transforms,'p95',row.p95.toFixed(1));
 assert.ok(row.settled&&row.end.x!==row.start.x&&row.start.zoom===row.end.zoom);
 if(arm==='optimized')assert.ok(row.transforms>0&&row.writes<drag.refreshes);
 await page.evaluate(()=>mapNavigation.focus(1051,470,19));
 await page.waitForTimeout(250);
}
function verify(rows){
 const results=[];
 for(const width of [1440,390]){
  const data=rows.filter(r=>r.width===width);
  const groups=['base','optimized'].map(k=>data.filter(r=>r.arm===k));
  const median=field=>groups.map(group=>quantile(group.map(r=>r[field]),.5));
  for(const group of groups)assert.equal(group.length,drag.repeats);
  for(const row of data)for(const key of ['start','end','origin','box','size','marks','settled','zoomBox','zoom'])
   assert.deepEqual(row[key],data[0][key],width+' '+key);
  const task=median('taskMs');
  results.push({width,task,reductionPct:(1-task[1]/task[0])*100,writes:median('writes'),zoomWrites:median('zoomWrites'),p95:median('p95'),elapsed:median('elapsed')});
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
 const doc={version:browser.version(),rows,errors};
 try{
  for(const width of [1440,390]){
   const pages=await Promise.all(['base','optimized'].map(k=>setup(browser,width,k)));
   for(let i=0;i<drag.repeats;i++){
    for(const scene of (i%2?[...pages].reverse():pages)){
     await scene.page.bringToFront();
     await measure(scene,width,i);
    }
   }
   for(const p of pages)await p.page.close();
  }
  doc.summary=verify(rows);console.log(doc.summary);
  assert.deepEqual(errors,[]);
  assert.ok(doc.summary.every(r=>r.p95[1]<=r.p95[0]+17&&r.zoomWrites[1]<=r.zoomWrites[0]));
 }finally{fs.writeFileSync(out,JSON.stringify(doc,null,2)+'\n');await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
