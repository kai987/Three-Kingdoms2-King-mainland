'use strict';
// Supplemental same-focus reversal and orientation checks.
const {chromium}=require('../browser-tests/node_modules/playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const errors=[],rows=[],storage=[];
const {origin,groups}=require('../../game/config/art-delivery.json');
const [out,port]=process.argv.slice(2);
assert.match(port,/^\d+$/);
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const [width,height,dpr] of [[2560,1440,1.5],[440,956,3],[402,874,3]]){
   const blocked=width===402;
   const requests=[];
   const page=await browser.newPage({serviceWorkers:blocked?'block':'allow',viewport:{width,height},deviceScaleFactor:dpr,isMobile:dpr===3,hasTouch:dpr===3,reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push(new URL(r.url()).pathname)});
   page.context().on('request',request=>{
    const url=new URL(request.url());
    if(url.origin!==origin)return;
    const headers=request.headers();
    if(headers.referer||headers.cookie||headers.authorization||request.method()!=='GET')errors.push('Unexpected CDN request '+request.method()+' '+Object.keys(headers).filter(h=>['referer','authorization','cookie'].includes(h)).join(',')+' '+url.pathname);
    if(url.pathname.includes('/assets/map-426/'))requests.push(url.pathname);
   });
   await page.goto('http://127.0.0.1:'+port+'/Three-Kingdoms2-King-mainland/#oil');
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.locator('#map-fullscreen').click();
   await page.waitForTimeout(500);
   for(const rotate of [false,true,false]){
    if(dpr===3)await page.setViewportSize(rotate?{width:height,height:width}:{width,height});
    const row=await page.evaluate(async n=>{
     const f=()=>new Promise(requestAnimationFrame);
     await f();await f();
     const s=document.querySelector('#world-map'),group=s.querySelector('#map-detail');
     const out=[];
     for(const z of [4,6,4,8,16,32,4,2,4]){
      mapNavigation.focus(n?780:1051,n?820:470,z);
      await new Promise(r=>setTimeout(r,500));
      const begin=performance.now();
      const ready=()=>!group.querySelector('image:not([data-ready])')&&s.dataset.gpu&&
       (group.hasAttribute('data-direct')||(!group.children.length&&!s.querySelector('#oil-relief[data-gpu-source]'))?(!group.hasAttribute('data-gpu-source')&&!s.querySelector('[data-gpu-layer=terrain]')):!!s.querySelector('[data-gpu-layer=terrain] canvas')&&group.hasAttribute('data-gpu-source'));
      while(!ready()){
       if(performance.now()-begin>14000)throw Error('Unsettled '+[z,group.hasAttribute('data-direct'),group.children.length,s.dataset.gpu]);
       await f();
      }
      if(group.children.length){
       const ctx=document.createElement('canvas').getContext('2d');
       ctx.drawImage(group.firstElementChild,0,0,1,1);
       ctx.getImageData(0,0,1,1);
      }
      const box=s.viewBox.baseVal,camera=mapNavigation.snapshot();
      const expected=[];
      if(group.children.length){
       for(let j=Math.max(-2,Math.floor(box.y/150));j<Math.min(12,Math.ceil((box.y+box.height)/150));j++)
        for(let i=Math.max(-2,Math.floor(box.x/156));i<Math.min(12,Math.ceil((box.x+box.width)/156));i++)expected.push('eqc-'+i+'-'+j);
      }
      if([...group.children].map(e=>e.dataset.tile).sort().join()!==expected.sort().join())throw Error('Visible grid mismatch at '+z);
      out.push({z,camera,tiles:expected.length,oil:!!s.querySelector('#oil-relief[data-gpu-source]'),direct:group.hasAttribute('data-direct'),hits:s.querySelectorAll('.city-hit').length});
     }
     return out;
    },rotate);
    assert.ok(row.every(r=>r.camera.zoom===r.z&&r.hits===row[0].hits&&r.hits>0));
    assert.deepEqual(row[0],row.at(-1));
    rows.push({width,height,rotate,dpr,row});
    console.log(width,rotate,row.length,row.filter(r=>r.direct).length);
   }
   const keys=await page.evaluate(async()=>{
    const id=(await caches.keys()).find(k=>k.startsWith('tk2-map-'));
    return id?(await (await caches.open(id)).keys()).map(key=>new URL(key.url).pathname.split('/').pop()):[];
   });
   storage.push({width,blocked,keys,requests});
   if(blocked)assert.equal(keys.length,0);
   else assert.ok(keys.length>0&&keys.length<=160);
   assert.ok(requests.length>0&&requests.every(k=>k.startsWith('/v1/'+groups['map-426']+'/assets/map-426/')));
   await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(out,JSON.stringify({rows,storage,errors,version:browser.version()},null,2));
  await browser.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1});
