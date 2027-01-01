const {webkit,devices}=require('../browser-tests/node_modules/playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
// Synthetic pointer events on a WebKit mobile viewport.
const arm=process.argv[2];
assert(['old','new','trial'].includes(arm));
(async()=>{
 const b=await webkit.launch();
 try {
  const p=await b.newPage({...devices['iPhone 13'],reducedMotion:'reduce'}),errors=[];
  p.on('pageerror',e=>errors.push(e.message.slice(0,100)));
  p.setDefaultTimeout(100000);
  if(arm==='trial')await p.route('**/map-navigation.js*',async route=>{
   const r=await route.fetch(),src=await r.text();
   const body=src.replace('const preview=svg.dataset.gpu&&','const preview=(svg.dataset.gpu||pinch)&&');
   if(body===src)throw Error('No trial code applied');
   console.log('gesture trial');
   await route.fulfill({response:r,body});
  });
  await p.goto('http://127.0.0.1:19192/'+(arm==='old'?'old':'new')+'/');
  await p.locator('#game-loading-start:enabled').click();
  await p.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  assert(await p.evaluate(s=>loadSave(s),fs.readFileSync(process.env.SAVE||'build/kin83/save.json','utf8')));
  await p.locator('#map-fullscreen').click();
  await p.evaluate(()=>mapNavigation.focus(885,468,3));
  await p.waitForTimeout(1400);
  const result=await p.evaluate// Synthetic pointer events on a WebKit mobile viewport.
const arm=process.argv[2];
assert(['old','new','trial'].includes(arm));
(async()=>{
   const map=document.querySelector('#world-map'),v=map.getBoundingClientRect(),x=v.left+.5*v.width,y=v.top+.5*v.height;
   let prev,dt=[],bad=0,miss=0,zooms=[];
   const send=(kind,id,r)=>map.dispatchEvent(new PointerEvent('pointer'+kind,{bubbles:true,cancelable:true,pointerId:id,pointerType:'touch',isPrimary:id===1,buttons:kind==='up'?0:1,clientX:x+r,clientY:y}));
   const step=()=>new Promise(f=>requestAnimationFrame(t=>{
    if(prev)dt.push(t-prev);prev=t;
    const box=map.viewBox.baseVal;
    if(!map.querySelector('image[data-atlas]'))miss++;
    for(const e of map.querySelectorAll('[data-gpu-layer]')){
      const m=map.getCTM().inverse().multiply(e.getCTM());
      if(m.e>box.x+.2||m.f>box.y+.2||m.e+e.width.baseVal.value*m.a<box.x+box.width-.2||m.f+e.height.baseVal.value*m.d<box.y+box.height-.2)bad++;
    }
    zooms.push(Number(mapCamera.zoom));f();
   }));
   for(let q=0;q<3;q++){
    prev=null;
    send('down',1,-30);send('down',2,30);
    for(let i=1;i<=32;i++){
     let r=30+36*(1-Math.cos(i*Math.PI/16));
     send('move',1,-r);send('move',2,r);await step();
    }
    send('up',2,30);send('up',1,-30);await step();await new Promise(f=>setTimeout(f,700));
   }
   return {dt,bad,miss,min:Math.min(...zooms),max:Math.max(...zooms),end:mapCamera.zoom,gpu:map.dataset.gpu,checksum:(await request('/api/save')).checksum};
  });
  fs.writeFileSync('build/kin83/ios-'+arm+'.json',JSON.stringify({result,errors}));
  assert.equal(result.bad+result.miss+errors.length,0);if(arm!=='trial')assert(result.max>9);
  assert.equal(result.checksum,'ab472f5d460be12b66d57c3a45b4d8fc185067638950c2debfecd21bf21bd767');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
