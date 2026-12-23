'use strict';
const {run,begin,frame,assert}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const atlas='http://127.0.0.1:'+(process.env.GIS_PORT||8968)+'/?world=1#national/20810/20810';
const dst='build/m426/';
async function visit(browser,mobile){
 const p=await browser.newPage({viewport:mobile?{width:844,height:390}:{width:1400,height:860},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce'});
 const errors=[],device=mobile?'touch':'desktop';
 p.on('pageerror',e=>{console.error(e.stack);errors.push(e.message)});
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await p.addInitScript(()=>{localStorage.setItem('three-kingdoms-language','zh-Hant');localStorage.setItem('three-kingdoms-realm-colour','off')});
 const shot=async name=>{await p.waitForTimeout(710);await p.screenshot({path:dst+device+'-'+name+'.png'})};
 await p.goto(atlas);
 await p.waitForSelector('#quick423');
 assert.equal(await p.locator('#tile option').count(),49);
 for(const key of ['shule','yamatai','madurai','yediao','nanjun','iki@129.78846,33.75']){
  await p.selectOption('#item',key);await p.locator('#locate').click();
  await p.waitForTimeout(150);
  assert((await p.locator('#record').innerText()).length>20);
 }
 await shot('atlas');
 console.log(device,await p.locator('#summary').innerText(),errors);
 await p.goto(url+'?map4=426#red-fleet');
 await p.locator('#game-loading-start').click({timeout:160000});
 await p.waitForSelector('#world-map[data-gis="426"] #map-detail image',{timeout:15000});
 await shot('preview');
 await begin(p);
 const report=await p.evaluate(()=>{
  const rows=[...document.querySelectorAll('#world-map .city-hit')],g=GameMapRegistration;
  const v=GameGISData.dates[g.epoch];
  const openings=view.catalog,active=new Set(rows.map(n=>n.dataset.city));
  const routes=[...openings.sea_routes,...openings.river_routes];
  const portIds=new Set([...document.querySelectorAll('[data-landing]')].map(x=>x.dataset.landing));
  const unknown=routes.filter(r=>!GameGISData.voyages.some(t=>t.id===(r.canal&&r.canal!=='hai'?'historical_canal_'+r.canal:r.id))).map(r=>r.id);
  const misses=routes.filter(r=>active.has(r.from)&&active.has(r.to)&&!r.canal&&!r.availability&&!r.closures).filter(r=>{
   const v=GameGISData.voyages.find(t=>t.id===r.id);
   return v&&!v.stops.every(k=>portIds.has(k));
  }).map(r=>r.id);
  return {cities:rows.length,ports:portIds.size,missing:misses,unknown,wharves:openings.transport_infrastructure.nodes.filter(n=>!g.wharf(n).harbour).map(n=>n.anchor),
   mismatch:rows.filter(n=>String(v.sites[n.dataset.city]?.[0])!==String(g.position({id:n.dataset.city}))).length,
   source:[...document.querySelectorAll('.fort-art')].map(n=>n.getAttribute('href')),
   sample:rows[0].dataset.roadTown,first:openings.river_routes[0].draw.map(t=>t.points[0]),canals:document.querySelectorAll('[data-work-channel]').length};
 });
 console.log(device,JSON.stringify(report));
 assert.deepEqual(report.unknown,[]);
 assert.deepEqual(report.missing,[]);
 assert.deepEqual(report.wharves,[]);
 assert.equal(report.cities,196);
 assert.equal(report.mismatch,0);
 assert(report.source.length===4&&report.source.every(h=>h.includes('map-426/')));
 const saved=await p.evaluate(()=>{window.priorSurvey=GameMapRegistration;return JSON.stringify(view.game)});
 for(const key of ['madurai','iki','bohai','hanzhong','nanjun']){
  await p.evaluate(k=>mapNavigation.focus(...GameMapRegistration.position({id:k}),24),key);
  if(mobile)await p.locator('#world-map').evaluate(el=>el.scrollIntoView({block:'center'}));
  await p.evaluate(frame);await shot(key);
  const state=await p.evaluate(k=>{
   const svg=document.querySelector('#world-map'),c=GameMapRegistration.position({id:k});
   const {x,y}=new DOMPoint(...c).matrixTransform(svg.getScreenCTM());
   return [x,y,document.elementFromPoint(x,y)?.closest('.city-hit')?.dataset.city,[...svg.querySelectorAll('#map-detail image')].map(i=>i.getAttribute('href'))];
  },key);
  assert(state[3].length&&state[3].every(s=>s.includes('map-426/eqc')));
  console.log(device,key,state[2]);
  assert.equal(state[2],key);
  if(key==='nanjun')await p[mobile?'touchscreen':'mouse'][mobile?'tap':'click'](...state.slice(0,2));
 }
 assert.equal(await p.evaluate(()=>window.priorSurvey===GameMapRegistration),true);
 assert.equal(await p.evaluate(()=>JSON.stringify(view.game)===null?null:JSON.stringify(view.game)),saved);

 await p.waitForTimeout(400);
 console.log(device,'selected',await p.evaluate(()=>selectedCity));
 assert.equal(await p.evaluate(()=>selectedCity),'nanjun');
 const before=await p.evaluate(()=>view.game.turn);
 for(let i=0;i<45;i++){
  await p.waitForFunction(()=>!busy,null,{timeout:60000});
  const state=await p.evaluate(()=>[view.game.phase,view.game.turn]);
  if(state[1]===before+1&&state[0]==='city')break;
  const selector={city:'#end-turn',ai:'#run-ai',arrivals:'#process-arrivals',battle:'#retreat',result:'#settle'}[state[0]];
  if(await p.locator('#event-dialog').isVisible()){
   await p.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  }else{
   assert(selector,state[0]);
   await p.evaluate(s=>{
    const button=document.querySelector('#battle-place-confirm,#siege-withdraw,#siege-form,#battle-decline-support')||document.querySelector(s);
    if(!button)throw Error(s+' missing '+[...document.querySelectorAll('#inspector button')].map(b=>b.id));
    button.click();
    document.querySelector('#confirm-retreat')?.click();
   },selector);
  }
  await p.waitForTimeout(370);
 }
 assert.equal(await p.evaluate(()=>view.game.turn),before+1);
 console.log(device,'turn',await p.evaluate(()=>view.game.day),'errors',errors);
 assert.deepEqual(errors,[]);
 await p.close();
}
run(async b=>{for(const m of [false,true])await visit(b,m)}).catch(e=>{console.error(e);process.exitCode=1});
