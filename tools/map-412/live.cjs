'use strict';
const {run,begin,frame,fs,assert}=require('../../docs/verification/map-400/browser.cjs');
const hash=s=>require('crypto').createHash('sha256').update(JSON.stringify(s)).digest('hex');
const expected=require('../../docs/verification/map-401/after.json').regular;
const dir='build/m412/';
const root='http://127.0.0.1:'+(process.env.PORT||8964)+'/Three-Kingdoms2-King-mainland/';
async function check(browser,mode,mobile){
 const p=await browser.newPage({viewport:mobile?{width:844,height:390}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile,deviceScaleFactor:1,reducedMotion:'reduce'});
 const errors=[];
 p.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await p.addInitScript(()=>{localStorage.setItem('three-kingdoms-language','zh-Hant');localStorage.setItem('three-kingdoms-realm-colour','off')});
 await p.goto(root+'?map4='+mode+'#red-fleet');
 await p.locator('#game-loading-start').click({timeout:160000});
 await p.waitForSelector('#delta-view');
 const shot=async key=>{await p.waitForTimeout(450);await p.screenshot({path:dir+key+'.png'})};
 const name=mode+(mobile?'touch':'desk');
 await shot(name+'-start');
 if(mode==='412'){
  await p.locator('#delta-view').selectOption({label:'新河'});
  await shot(name+'-xin');
  await p.locator('#delta-ports')[mobile?'tap':'click']({timeout:4000});
  assert.equal(await p.locator('#delta-ports').getAttribute('aria-pressed'),'false');
  await p.locator('#delta-ports').click();
  await p.locator('#delta-view').selectOption({label:'白馬'});
  await shot(name+'-bai');
 }
 await begin(p);
 const snapshot=()=>p.evaluate(()=>{
  const rows=[...document.querySelectorAll('.city-hit[data-road-town]')];
  return {towns:rows.map(n=>[n.dataset.city,n.dataset.roadTown,n.querySelector('.map-fort')?.dataset.tier||null]),
   hit:rows.map(n=>[n.dataset.city,n.querySelector('.city-hit-area').outerHTML,n.querySelector('.city-hit-area').parentNode.getAttribute('transform')]),
   fit:rows.map(n=>[n.dataset.city,n.dataset.roadTown,n.querySelector('.fort-pivot')?.parentNode.getAttribute('transform')]),
   mode:!!document.querySelector('#d22-412'),ports:[...document.querySelectorAll('[data-landing]')].map(n=>n.dataset.landing).sort(),
   ferries:[...document.querySelectorAll('[data-ferry]')].map(n=>n.dataset.ferry).sort(),
   graph:[view.catalog.sea_routes,view.catalog.river_routes,view.catalog.map_presentation.expansion_connections,view.game]};
 });
 const snap=await snapshot();
 fs.writeFileSync(dir+name+".json",JSON.stringify(snap.graph,null,1));
 assert.deepEqual(snap.towns,expected.points);
 assert.equal(hash(snap.fit),expected.coords);
 assert.equal(snap.mode,mode==='412');
 if(snap.mode){
  assert.deepEqual(snap.ferries,['baima','cangting','yanjin']);
  await p.evaluate(ports=>window.auditPorts=ports,require("../../build/m410/public/network.json").ports);
  const counts=await p.evaluate(()=>{
   const mask=GameD22.banks(()=>false),s={ports:0,spurs:0,dry:0,wetSpurs:0};
   for(const {id,p} of window.auditPorts){
    const berth=GameMapRegistration.harbourRoad(id);
    const icon=document.querySelector('[data-landing="'+id+'"]');
    const road=document.querySelector('[data-harbour-road="'+id+'"] .road-line');
    if(!road||!icon)throw Error('missing '+id);
    const {x,y}=road.getPointAtLength(road.getTotalLength());
    if(Math.hypot(x-berth.position[0],y-berth.position[1])>.002||!mask(x,y))throw Error('quay '+id);
    s.ports++;
   }
   for(const el of document.querySelectorAll('[data-ferry] .road-line,.river-lane,.coastal-lane,[data-work-channel]')){
    const spur=!!el.closest('[data-ferry]');
    if(spur)s.spurs+=el.getAttribute('d').split('M').length-1;
    const box=el.getBBox();
    if(box.x>1248||box.y>450||box.x+box.width<1092||box.y+box.height<300)continue;
    const len=el.getTotalLength();
    for(let i=0;i<len;i+=.039){
     const {x,y}=el.getPointAtLength(i);
     if(x<1092||x>=1248||y<300||y>=450)continue;
     if(spur&&mask(x,y))s.wetSpurs++;else if(!spur&&!mask(x,y))s.dry++;
    }
   }
   return s;
  });

  assert.deepEqual(counts,{ports:15,spurs:6,dry:0,wetSpurs:0});
  await p.evaluate(()=>{
   window.redraws=0;
   const old=GameD22.landings;
   GameD22.landings=(...args)=>{redraws++;return old(...args)};
  });
  for(const label of ['倉亭','清河','河口','魯','琅邪']){
   await p.locator('#delta-view').selectOption({label});
   await p.evaluate(frame);
   if(!mobile)await shot(name+label);
  }
  assert.equal(await p.evaluate(()=>redraws),0);
  assert.equal(hash((await snapshot()).graph),hash(snap.graph));
 }
 assert.deepEqual(errors,[]);
 await p.close();
 // Independent launches assign a new campaign identity. Compare the complete
 // state within a session above and omit only that nonce across sessions.
 assert.match(snap.graph[3].extension.campaign_id,/^[a-f0-9]{32}$/);
 delete snap.graph[3].extension.campaign_id;
 return {towns:snap.towns.length,hit:hash(snap.hit),ports:hash(snap.ports),graph:hash(snap.graph)};
}
run(async browser=>{
 const [control,current,touch]=await Promise.all([check(browser,'326',false),check(browser,'412',false),check(browser,'412',true)]);
 assert.deepEqual(current,control);
 console.log('paired',JSON.stringify(current));

 assert.equal(touch.graph,control.graph);
 console.log('desktop and touch',touch.towns,'towns, 15 ports, 6 dry ferry spurs, 0 dry water samples, camera replans 0');
}).catch(e=>{console.error(e);process.exitCode=1});
