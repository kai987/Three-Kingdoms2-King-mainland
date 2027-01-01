// Use the unmodified game save, installed locally only. No save contents are archived.
const pw=require('../browser-tests/node_modules/playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const [arm,client]=process.argv.slice(2),root='build/kin83/',stem=root+arm+'-'+client,errors=[],requests=[],rows=[];
const save=fs.readFileSync(process.env.SAVE||root+'save.json','utf8');
(async()=>{
 const phone=client==='touch'||client==='large';
 const engine=client==='webkit'?'webkit':'chromium';
 const b=await pw[engine].launch(engine==='chromium'?{channel:engine}:{}),metrics={version:b.version(),rows,errors,requests};
 try{
 const p=await b.newPage(phone?{viewport:client==="large"?{width:430,height:932}:{width:390,height:844},deviceScaleFactor:3,hasTouch:true,isMobile:true}:client==="4k"?{viewport:{width:1920,height:1080},deviceScaleFactor:2}:{viewport:{width:1728,height:900},deviceScaleFactor:1.5});
 p.on('response',r=>{if(r.status()>=400&&r.url().includes('/map-426/'))errors.push(String(r.status())+' '+r.url().split('/map-426/')[1].split('?')[0]);});
 p.on('pageerror',e=>errors.push(e.message.slice(0,180)));
 p.setDefaultTimeout(90000);
 await p.route('**/assets/map-426/**',async route=>{
  if(/(world|expanded)\.webp/.test(route.request().url()))await new Promise(resolve=>setTimeout(resolve,290));
  await route.continue();
 });
 p.on('request',r=>{if(r.url().includes('/map-426/'))requests.push(r.url().split('/map-426/')[1].split('?')[0]);});
 await p.addInitScript(()=>{
  const ready=new WeakSet();
  const set=SVGImageElement.prototype.setAttribute;
  SVGImageElement.prototype.setAttribute=function(key,val){
   if(key==='href'&&this.hasAttribute('data-atlas')){
    ready.delete(this);
    this.addEventListener('load',()=>ready.add(this),{once:true});
   }
   return set.call(this,key,val);
  };
  window.hasBase=svg=>[...svg.querySelectorAll(':scope > image[data-atlas]')].some(el=>ready.has(el));
 });
 await p.goto('http://127.0.0.1:19192/'+arm+'/');
 await p.locator('#game-loading-start:enabled').click();
 await p.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 assert(await p.evaluate(s=>loadSave(s),save));
 metrics.initial=await p.evaluate(async()=>({turn:view.game.turn,year:view.game.year,checksum:(await request('/api/save')).checksum}));
 assert.equal(metrics.initial.turn,34);
 await p.waitForTimeout(1300);
 await p.evaluate(()=>{
  window.records=[];window.raf=[];
  const frame=()=>{
   raf.push(performance.now());const svg=document.getElementById('world-map');
   const source=svg.querySelector(':scope > image[data-atlas]'),gpu=svg.querySelector('[data-gpu-layer=terrain]');
   const viewport=svg.viewBox.baseVal;
   let clipped=false;
   if(gpu){
    const m=gpu.getCTM()&&svg.getCTM().inverse().multiply(gpu.getCTM());
    if(m)clipped=m.e>viewport.x+.1||m.f>viewport.y+.1||m.e+m.a*gpu.width.baseVal.value<viewport.x+viewport.width-.1||m.f+m.d*gpu.height.baseVal.value<viewport.y+viewport.height-.1;
   }
   records.push([svg.dataset.zoom,source?.href.baseVal.split('/map-426/').at(-1).split('?')[0],gpu?1:0,clipped?1:0,
    !!source&&!gpu&&source.hasAttribute('data-gpu-source'),svg.querySelectorAll('#map-detail [data-ready]').length,hasBase(svg)]);
   window.monitor=requestAnimationFrame(frame);
  };
  frame();
 });
 if(phone)await p.locator('#map-fullscreen').click();
 for(const z of [1,2,3,4,5,8,12,16,24,32,12,6,3,2,1,3]){
  await p.evaluate(z=>mapNavigation.focus(885,468,z),z);
  await p.waitForTimeout([1,3,8,32].includes(z)?480:135);
  rows.push(await p.evaluate(()=>records.at(-1)));
  if(!phone&&[3,8,32].includes(z))await p.locator('.map-viewport').screenshot({path:stem+'-'+rows.length+'.png',scale:'css'});
 }
 // Exercise genuine compositor motion after the fixed camera sequence.
 metrics.gestureStart=await p.evaluate(()=>records.length);
 const rect=await p.locator('.map-viewport').boundingBox();
 const x=rect.x+rect.width*.52,y=rect.y+rect.height*.52;
 metrics.runs=[];
 const session=phone?await p.context().newCDPSession(p):null;
 const send=(type,r)=>session.send('Input.dispatchTouchEvent',{type,touchPoints:r?[{id:1,x:x-r,y},{id:2,x:x+r,y}]:[]});
 for(let repeat=0;repeat<3;repeat++){
  await p.evaluate(()=>mapNavigation.focus(885,468,3));
  await p.waitForTimeout(800);
  for(const mode of ['drag','zoom']){
   await p.mouse.move(x,y);
   await p.evaluate(()=>raf.length=0);
   if(mode==='drag'){
    if(phone)await session.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{id:1,x,y}]});
    else await p.mouse.down();
    for(let i=1;i<=55;i++){
     const u=x+Math.sin(i*2*Math.PI/55)*88,v=y+Math.sin(i*4*Math.PI/55)*43;
     if(phone)await session.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{id:1,x:u,y:v}]});
     else await p.mouse.move(u,v);
    }
    if(phone)await send('touchEnd');else await p.mouse.up();
   }else if(phone){
    await send('touchStart',32);
    for(let i=1;i<=48;i++)await send('touchMove',Math.round(69-37*Math.cos(i*Math.PI/12)));
    await send('touchEnd');
   }else for(let i=0;i<48;i++)await p.mouse.wheel(0,i%24<12?-60:60);
   const samples=await p.evaluate(()=>{window.t0=performance.now();return raf.slice(1).map((v,i)=>+(v-raf[i]).toFixed(2))});
   const settled=await p.evaluate(()=>new Promise(resolve=>{
    let stable=0,last='';
    function poll(){
     const svg=document.getElementById('world-map'),key=svg.getAttribute('viewBox')+svg.querySelectorAll('#map-detail [data-ready]').length;
     stable=last===key&&hasBase(svg)&&!svg.querySelector('#map-detail image:not([data-ready])')?stable+1:0;
     last=key;
     if(stable>=5&&performance.now()-t0>250||performance.now()-t0>3500)resolve([Math.round(performance.now()-t0),stable,svg.dataset.zoom]);else requestAnimationFrame(poll);
    }
    poll();
   }));
   metrics.runs.push({mode,repeat,samples,settled});
   await p.waitForTimeout(350);
  }
 }
 if(session)await session.detach();
 metrics.frames=await p.evaluate(()=>{cancelAnimationFrame(monitor);return records});
 metrics.end=await p.evaluate(async()=>({zoom:mapCamera.zoom,checksum:(await request('/api/save')).checksum,gpu:document.querySelector('#world-map').dataset.gpu}));
 assert.equal(metrics.end.checksum,metrics.initial.checksum);
 console.log(arm,client,metrics.end,metrics.frames.length,metrics.frames.filter(r=>r[3]||r[4]).length,errors,'no loaded plate',metrics.frames.filter(r=>!r[6]).length);
 assert.deepEqual(errors,[]);
 assert(metrics.frames.length>metrics.gestureStart);
 if(arm==='new')assert(!metrics.frames.some(r=>r[3]||r[4]||!r[6]));
 }finally{fs.writeFileSync(stem+'.json',JSON.stringify(metrics));await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
