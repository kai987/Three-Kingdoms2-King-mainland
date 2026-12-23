'use strict';
const {start,run,begin,frame,assert,out,fs}=require('./browser.cjs');
const camera=p=>p.evaluate(()=>mapNavigation.snapshot());
const byId=(p,id)=>p.evaluate(id=>document.getElementById(id).click(),id);
async function check(p,mobile){
 const name=mobile?'touch':'desktop';
 const shot=t=>p.screenshot({path:out+name+'-'+t+'.png',scale:'css'});
 await p.evaluate(frame);await shot('opening');
 await begin(p);await p.evaluate(frame);
 await p.locator('#world-map').scrollIntoViewIfNeeded();
 const map=p.locator('#world-map');
 const full=()=>p.waitForSelector('#world-map[data-d22=full] canvas',{state:'attached',timeout:7000});
 await full();await shot('board');
 const log={name,timings:[]};
 const board=await p.evaluate(()=>JSON.stringify(view.game));
 const snap=await camera(p);
 for(const id of ['map-version','map-version','map-art','map-art','map-roads','map-roads','map-realm-colour','map-realm-colour']){
  await byId(p,id);await p.evaluate(frame);
  assert.deepEqual(await camera(p),snap);
  if(id==='map-art'&&await map.getAttribute('data-map-art')!==null)await shot('art');
 }
 assert.equal(await map.locator('[data-painted-town]').count(),28);
 const box=await map.boundingBox();
 const x=box.x+box.width/2,y=Math.min(box.y+box.height*.5,p.viewportSize().height-66);
 const startCam=await camera(p);
 await p.evaluate(()=>{
  window.gesture=[];
  for(const name of ['pointerdown','pointermove','pointerup','pointercancel','lostpointercapture'])
   window.addEventListener(name,e=>window.gesture.push([e.type,e.clientX,e.clientY]),{capture:true});
 });
 const cdp=await p.context().newCDPSession(p);
 const touch=(type,touchPoints=[])=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints});
 const pinch=(type,r)=>touch(type,[{id:1,x:x-r,y},{id:2,x:x+r,y}]);
 console.log(name,box,'pointer',x,y);
 if(mobile){
  await touch('touchStart',[{x,y}]);
  for(let i=1;i<=8;i++)await touch('touchMove',[{x:x+8*i,y:y+2*i}]);
 }else{
  await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x+64,y+16,{steps:8});
 }
 await p.evaluate(frame);
 log.moving=await map.evaluate(n=>[n.style.transform,n.getBoundingClientRect().x,n.getBoundingClientRect().y,n.getBoundingClientRect().width]);
 log.gesture=await p.evaluate(()=>window.gesture);
 assert(Math.abs(log.moving[1]-box.x-64)<.1);
 assert(Math.abs(log.moving[2]-box.y-16)<.1);
 await shot('moving');
 if(mobile)await touch('touchEnd');else await p.mouse.up();
 await p.evaluate(frame);await shot('settled');
 const moved=await camera(p);
 assert(moved.x<startCam.x);
 assert.equal(await map.evaluate(el=>el.style.transform),'');
 assert.equal(await p.locator('#dialog').isVisible(),false);
 if(mobile){
  await pinch('touchStart',80);for(let i=1;i<=6;i++)await pinch('touchMove',80-4*i);await touch('touchEnd');
 }else{await p.mouse.wheel(0,110);await p.waitForTimeout(300)}
 await p.evaluate(frame);assert((await camera(p)).zoom<moved.zoom);
 await p.evaluate(()=>mapNavigation.focus(1170,375,12));await p.evaluate(frame);
 assert.equal(await map.getAttribute('data-d22'),'edge');await shot('edge');
 await byId(p,'all-map');assert.equal(await map.getAttribute('data-d22'),null);
 await byId(p,'map-d22');await full();
 assert.equal(await p.evaluate(before=>JSON.stringify(view.game)===before,board),true);
 for(const topic of ['grain','people','disaster','army','realm']){
  await p.evaluate(topic=>document.querySelector('#map-topics [data-topic='+topic+']').click(),topic);
  await p.waitForFunction(topic=>document.querySelector('#stage').dataset.topic===topic,topic,{timeout:5000});
 }
 const stats=await p.evaluate(()=>GameMapCanvas.stats());assert.equal(stats.paints,1);assert.equal(stats.decodes,1);
 console.log('topics, controls, dragging, zoom and model OK',stats);
 for(const [version,id] of [['4.0','jinan'],['3.26','pingyuan'],['3.26','jinan'],['4.0','pingyuan']]){
  if(await p.locator('#map-version').textContent()!==version)await byId(p,'map-version');
  await p.evaluate(id=>{
   const [,,x,y]=document.querySelector('[data-city='+id+']').dataset.roadTown.split(' ').map(Number);
   mapNavigation.focus(x,y,22);
  },id);
  await p.evaluate(frame);
  if(mobile)await p.evaluate(()=>{const m=document.querySelector('#world-map').getBoundingClientRect();window.scrollBy(0,m.y+m.height/2-innerHeight/2)});
  await p.waitForTimeout(300);
  const target=await p.evaluate(()=>{
   const s=document.querySelector('#world-map'),r=s.getBoundingClientRect();
   const x=r.x+r.width*.5,y=r.y+r.height*.5;
   return {x,y,hit:document.elementFromPoint(x,y)?.closest('[data-city]')?.dataset.city};
  });
  assert.equal(target.hit,id);
  await p.evaluate(()=>{
   window.firstFeedback=null;
   document.addEventListener('click',()=>{
    const begin=performance.now();
    requestAnimationFrame(()=>{window.firstFeedback=performance.now()-begin;});
   },{capture:true,once:true});
  });
  if(mobile)await p.touchscreen.tap(target.x,target.y);else await p.mouse.click(target.x,target.y);
  await p.waitForSelector('.city-information[data-inspected-city='+id+']',{timeout:6000});
  await p.waitForFunction(()=>window.firstFeedback!==null);
  log.timings.push({version,id,ms:await p.evaluate(()=>window.firstFeedback)});
  assert(await p.evaluate(id=>document.querySelector('#city-jump').value===id&&
    document.querySelector('.city-hit.selected').dataset.city===id&&selectedCity===id,id));
  await p.keyboard.press('Escape');await p.waitForSelector('#dialog',{state:'hidden'});
 }
 if(mobile){
  await p.setViewportSize({width:390,height:844});await p.waitForTimeout(650);
  await map.scrollIntoViewIfNeeded();
  await shot('portrait');assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const controls=await p.evaluate(()=>[...document.querySelectorAll('.map-study button,.projection-tools button:not([hidden])')].map(n=>[n.id,n.getBoundingClientRect().toJSON()]));
  assert(controls.every(([,r])=>r.x>=0&&r.right<=390&&r.top>=0&&r.bottom<=844));
  console.log('portrait controls',controls.map(([k,r])=>[k,r.x,r.y,r.width]));
 }
 assert(await p.evaluate(before=>JSON.stringify(view.game)===before,board));
 const pt=await p.evaluate(()=>document.querySelector('[data-city=pingyuan]').dataset.roadTown.split(' ').slice(0,2).map(Number));
 await byId(p,'region');
 const home=await camera(p);
 console.log(name,home,pt,log.timings);
 assert(Math.hypot(home.x-pt[0],home.y-pt[1])<.01);
 log.stats=await p.evaluate(()=>GameMapCanvas.stats());
 assert.equal(log.stats.paints,1);
 assert.equal(log.stats.decodes,1);
 console.log(log);fs.writeFileSync(out+name+'-qa.json',JSON.stringify(log,null,1)+'\n');
 await cdp.detach();p.check();await p.close();
}
run(async b=>{
 for(const mobile of [false,true]){
  const p=await start(b,mobile);
  try{await check(p,mobile)}catch(e){await p.screenshot({path:out+'error.png',scale:'css'});throw e;}
 }
 for(const mode of ['missing','plain']){
  const p=await start(b,false,mode);
  await p.evaluate(()=>mapNavigation.focus(1169,378,22));
  await p.waitForSelector('#map-detail image[data-ready]',{state:'attached',timeout:7000});
  assert.equal(await p.locator('#world-map[data-d22]').count(),0);
  if(mode==='plain')assert.equal(await p.locator('#map-version').count(),0);
  await p.locator('#scenario').selectOption('mainland190-01');
  assert.equal(await p.locator('#map-version').count(),0);
  console.log(mode,'fallback and scenario switch OK');
  p.check();await p.close();
 }
}).catch(e=>{console.error(e);process.exitCode=1});
