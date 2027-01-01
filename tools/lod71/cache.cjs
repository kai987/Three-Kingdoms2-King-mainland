'use strict';
// The stock subpath test server disables all HTTP caching. Give only the
// map fixtures a zero freshness lifetime. Count actual origin bodies and
// clear Chromium's HTTP cache before revisiting in a new tab.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),http=require('node:http'),assert=require('node:assert/strict');
const plan=require('../../docs/verification/lod71/plan.json');
const port=Number(process.argv[2]),out=process.argv[3],prefix='/Three-Kingdoms2-King-mainland/';
const visits=[],errors=[];
let current;
const server=http.createServer((req,res)=>{
 const record=current;
 const upstream=http.get({host:'127.0.0.1',port,path:req.url},r=>{
  const headers={...r.headers};
  if(req.url.includes('/assets/map-426/')&&req.url.includes('.webp')&&record){
   headers['cache-control']='public, max-age=0, must-revalidate';
   const file=req.url.split('/map-426/')[1].split('?')[0];
   if(/(?:^|\/)(?:eqc-.*|expanded|world)\.webp$/.test(file)){
    const result={file,status:r.statusCode,bytes:0};
    record.origin.push(result);
    r.on('data',data=>{result.bytes+=data.length});
    r.on('end',()=>{result.complete=r.complete});
   }
  }
  res.writeHead(r.statusCode,headers);r.pipe(res);
 });
 upstream.on('error',e=>{errors.push(e.message);res.destroy()});
});
async function visit(context,scene,mode){
 const page=await context.newPage();
 const visit=current={scene,mode,origin:[],rows:[],workerHits:0};
 visits.push(visit);
 page.setDefaultTimeout(90000);
 page.on('pageerror',e=>errors.push(e.message.slice(0,200)));
 page.on('response',r=>{
  if(r.status()>=400)errors.push([new URL(r.url()).pathname,r.status()]);
  if(r.fromServiceWorker()&&r.url().includes('/map-426/'))visit.workerHits++;
 });
 if(mode==='warm'){
  const client=await context.newCDPSession(page);await client.send('Network.clearBrowserCache');await client.detach();
 }
 await page.goto('http://127.0.0.1:'+server.address().port+prefix);
 await page.locator('#game-loading-start:enabled').click();
 await page.waitForFunction(()=>typeof mapNavigation!=="undefined"&&mapNavigation&&document.querySelector('#world-map[data-gis]'));
 if(mode!=='disabled')await page.waitForFunction(()=>!!navigator.serviceWorker.controller,null,{timeout:16000});
 await page.locator('#map-fullscreen').click();
 await page.waitForTimeout(600);
 const steps=mode==='disabled'?[4,8,12,24,32,1]:plan.zoom;
 for(const z of steps){
  const state=await page.evaluate(async([x,y,z])=>{
   const s=document.querySelector('#world-map'),d=s.querySelector('#map-detail');
   const old=s.querySelector('[data-gpu-layer=terrain] canvas'),start=performance.now();
   mapNavigation.focus(x,y,z);
   while(!s.dataset.gpu||Number(s.dataset.zoom)!==z||d.querySelector('image:not([data-ready])')||
     d.children.length&&!d.hasAttribute('data-direct')&&(!d.hasAttribute('data-gpu-source')||s.querySelector('[data-gpu-layer=terrain] canvas')===old)){
    if(performance.now()-start>24000)throw Error('incomplete zoom '+z);
    await new Promise(requestAnimationFrame);
   }
   return {z,view:s.getAttribute('viewBox'),cities:s.querySelectorAll('.city-hit').length,tiles:[...d.children].map(n=>n.getAttribute('href').split('?')[0]).sort()};
  },[...plan.focus,z]);
  assert.ok(state.cities>0);
  if(z===32)assert.ok(state.tiles.length&&state.tiles.every(s=>/map-426\/(?:winter\/)?eqc-/.test(s)));
  visit.rows.push(state);
  await page.waitForTimeout(state.tiles.length?110:430);
 }
 await page.waitForTimeout(550);
 visit.stored=await page.evaluate(async()=>{
  const names=(await caches.keys()).filter(k=>k.startsWith('tk2-map-'));
  if(!names.length)return [];
  const keys=await (await caches.open(names[0])).keys();
  return keys.map(r=>[new URL(r.url).pathname.split('/').at(-1),+new URL(r.url).searchParams.get('bytes')]);
 });
 visit.bytes=visit.origin.reduce((n,r)=>n+r.bytes,0);
 assert.ok(visit.origin.every(r=>r.complete&&r.status===200));
 console.log(scene,mode,visit.bytes,visit.origin.length,visit.workerHits,visit.stored.length);
 await page.close();
 return visit;
}
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const scene of [1,6,1]){
   const [width,height,dpr]=plan.viewports[scene],disabled=visits.length===4;
   const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:dpr,hasTouch:width<1000,
    isMobile:width<1000,reducedMotion:'reduce',serviceWorkers:disabled?'block':'allow'});
   if(disabled){
    const check=await visit(context,scene,'disabled');assert.equal(check.stored.length,0);
   }else{
    const a=await visit(context,scene,'cold'),b=await visit(context,scene,'warm');
    assert.deepEqual(a.rows,b.rows);
    assert.ok(a.bytes>0&&b.bytes<=a.bytes*.1&&b.workerHits>0);
    assert.ok(b.stored.length<=160&&b.stored.reduce((n,x)=>n+x[1],0)<=96*1024*1024);
   }
   await context.close();
  }
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(out,JSON.stringify({version:browser.version(),visits,errors},null,2)+'\n');
  await browser.close();server.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1});
