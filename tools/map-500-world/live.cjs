'use strict';
const {run,begin,frame,assert}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const areas={jiangling:[1066,586],mobei:[848,42],ganges:[353,719],steppe:[791,76],plain:[255,718],han:[937,517],passes:[416,433],campa:[395,737],jiangxia:[1102.658,575],luan:[1213,305],ziwu:[932,497]};
async function visit(browser,mobile){
 const p=await browser.newPage({viewport:mobile?{width:844,height:390}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce'});
 const errors=[],device=mobile?'touch':'desktop';
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await p.addInitScript(()=>{localStorage.setItem('three-kingdoms-language','zh-Hant');localStorage.setItem('three-kingdoms-realm-colour','off')});
 async function open(name){
  await p.goto(url+(name?'?map5='+name:'')+'#red-fleet');
  await p.locator('#game-loading-start').click({timeout:160000});
  await p.waitForSelector('#world-map[data-gis="426"]',{state:'attached'});
 }
 async function ready(){
  await p.evaluate(frame);
  await p.waitForFunction(()=>{
   const images=[...document.querySelectorAll('#world-map #map-detail image')];
   const version=document.querySelector('script[data-gis]').dataset.gis;
   return images.length>0&&images.every(el=>el.dataset.ready==='1'&&el.getAttribute('href').endsWith('?v='+version));
  },null,{timeout:20000});
  await p.waitForTimeout(350);
 }
 async function shot(key){
  if(mobile)await p.locator('#world-map').evaluate(el=>el.scrollIntoView({block:'center'}));
  await ready();
  const state=await p.evaluate(()=>[mapCamera.x,mapCamera.y,mapCamera.zoom,[...document.querySelectorAll('#world-map #map-detail image')].map(n=>n.dataset.tile)]);
  console.log(device,key,JSON.stringify(state));
  await p.screenshot({path:(process.env.SHOTS||'build/m50w/shots')+'/'+device+'-'+key+'.jpg',type:'jpeg',quality:91});
  return state;
 }
 if(!mobile){
  await open();
  const src=await p.locator('#world-map > image').first().getAttribute('href');
  assert.match(src,/map-426\/world\.webp\?v=[a-f0-9]{64}/);
  console.log('Default map',src);
  for(const key of ['mobei','ganges','steppe','plain','han','passes','campa','jiangxia','luan','ziwu']){
   await open(key);
   const state=await shot('entry-'+key);
   assert.deepEqual(state.slice(0,2),areas[key]);
  }
 }
 await open('jiangling');
 const entry=await shot('entry-jiangling');
 assert.deepEqual(entry.slice(0,2),areas.jiangling);
 await begin(p);
 const previous=await p.evaluate(()=>{
  window.testRegistration=GameMapRegistration;
  return [JSON.stringify(view.game),document.querySelectorAll('#world-map .city-hit').length];
 });
 assert.equal(previous[1],196);
 await p.evaluate(()=>mapNavigation.reset());
 await p.evaluate(frame);
 await p.waitForFunction(()=>mapCamera.zoom<2);
 for(const [name,xy] of Object.entries({...areas,coast:[1290,430],ridge:[580,576],join:[1092,600]})){
  await p.evaluate(point=>mapNavigation.focus(...point,24),xy);
  const camera=await shot(name);
  assert.deepEqual(camera.slice(0,2),xy);
  if(name==='join')assert.equal(camera[3].length,4);
 }
 const box=await p.locator('#world-map').boundingBox();
 const x=box.x+box.width*.5,y=box.y+box.height*.5;
 console.log(device,'pan centre',x,y);
 assert(await p.evaluate(([x,y])=>!!document.elementFromPoint(x,y)?.closest('#world-map'),[x,y]));
 const initial=await p.evaluate(()=>mapCamera.x);
 if(mobile){
  const session=await p.context().newCDPSession(p);
  await session.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
  for(let i=1;i<=8;i++)await session.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:x-8*i,y}]});
  await session.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
 }else{
  await p.mouse.move(x,y);await p.mouse.down();await p.mouse.move(x-70,y,{steps:8});await p.mouse.up();
 }
 await p.evaluate(frame);
 assert(Math.abs((await p.evaluate(()=>mapCamera.x))-initial)>.25);
 await p.evaluate(()=>mapNavigation.focus(...GameMapRegistration.position({id:'nanjun'}),24));
 await ready();
 await p.waitForTimeout(450);
 const point=await p.evaluate(()=>{
  const svg=document.querySelector('#world-map');
  const {x,y}=new DOMPoint(...GameMapRegistration.position({id:'nanjun'})).matrixTransform(svg.getScreenCTM());
  return [x,y,document.elementFromPoint(x,y)?.closest('.city-hit')?.dataset.city];
 });
 assert.equal(point[2],'nanjun');
 if(mobile)await p.touchscreen.tap(...point.slice(0,2));else await p.mouse.click(...point.slice(0,2));
 await p.waitForFunction(()=>selectedCity==='nanjun');
 assert.equal(await p.evaluate(()=>window.testRegistration===GameMapRegistration),true);
 assert.equal(await p.evaluate(()=>JSON.stringify(view.game)),previous[0]);
 console.log(device,'196 cities, pan, zoom, Jiangling hit, identical state and registration');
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
