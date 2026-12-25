'use strict';
const {chromium}=require(process.cwd()+'/tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
async function inspect(browser,touch){
 const server=process.argv[2]?null:spawn('python3',['-I','-S','-B','game/serve.py','--port','0'],{stdio:['ignore','pipe','inherit']});
 const url=process.argv[2]||await new Promise((resolve,reject)=>{
  server.once('error',reject);
  server.once('exit',code=>reject(Error('server closed '+code)));
  server.stdout.on('data',bytes=>{
   const match=String(bytes).match(/http:\/\/127\.0\.0\.1:\d+\//);
   if(match)resolve(match[0]);
  });
 });
 const page=await browser.newPage({viewport:touch?{width:390,height:844}:{width:1420,height:920},isMobile:touch,hasTouch:touch,locale:'zh-TW'});
 const errors=[];
 page.setDefaultTimeout(25000);
 page.on('pageerror',err=>{errors.push(err.message);console.error(err.message);});
 page.on('dialog',dialog=>dialog.accept());
 const get=sel=>page.locator(sel);
 async function click(sel){
  if(!await get(sel).isVisible()&&await get('#inspector-toggle').isVisible())await get('#inspector-toggle').click();
  if(touch)await get(sel).tap();else await get(sel).click();
 }
 async function idle(){
  if(await get('#order-confirm-dialog[open]').count())await click('#order-confirm-accept');
  await page.waitForFunction(()=>!document.body.classList.contains('busy'),null,{timeout:150000});
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  for(let i=0;i<20&&await get('#event-dialog').isVisible();i++)
   await click('#event-dialog '+(await get('#event-dialog [data-event-skip]').count()?'[data-event-skip]':'[data-event-next]'));
 }
 try{
  await page.goto(url+'#battle=542');
  await get('#game-loading-start:enabled').waitFor({timeout:180000});
  await click('#game-loading-start');
  await get('#scenario').selectOption('mainland208-10');
  await get('input[name=faction][value=wei]').check();
  const seed=get('#seed');
  await seed.evaluate(n=>{for(;n;n=n.parentElement)if(n.tagName==='DETAILS')n.open=true;});
  await seed.fill('2026');
  assert(await get('#survey-battles').isChecked());
  await click('#begin');await idle();
  console.log('opening',touch?'touch':'desktop');
  await get('#city-jump').selectOption('jiujiang');
  await click('#city-command-tab-army');await click('#depart');
  await get('#city-jump').selectOption('danyang');await click('#continue-map-departure');
  const officers=get('input[name=depart-officer]:enabled');
  for(let i=0;i<10;i++)await officers.nth(i).check();
  await click('#review-departure');await click('#confirm-departure');await idle();
  for(const id of ['end-turn','run-ai','process-arrivals']){await click('#'+id);await idle();}
  const scene=get('[data-battle-scene]');
  await scene.waitFor();
  const id=await scene.getAttribute('data-battlefield-id');
  console.log('field',id);
  assert.match(id,/^gis-\d+$/);
  for(let i=0;i<10;i++){await click('#battle-place-confirm');await idle();}
  await click('[data-battle-speed]');
  assert.match(await get('[data-battle-speed]').innerText(),/2×/);
  const canvas=get('[data-battle-canvas]');
  await page.waitForFunction(()=>document.querySelector("[data-battle-scene]")?.dataset.warfield==='companies');
  console.log('renderer',await scene.getAttribute('data-relief'));
  assert.equal(await scene.getAttribute('data-terrain-builds'),'1');
  const size=await canvas.evaluate(c=>[c.width,c.height,Math.round(c.getBoundingClientRect().width)]);
  assert(size[2]>200);
  console.log('board',size);
  await canvas.screenshot({path:'build/m542/'+(touch?'touch':'desktop')+'.png'});
  for(const scale of [1.8,3,1]){
   await click('[data-field-lens]');
   assert.equal(await scene.getAttribute('data-zoom'),String(scale));
   if(scale===3){
    await canvas.screenshot({path:'build/m542/zoom-'+(touch?'touch':'desktop')+'.png'});
    const r=await canvas.boundingBox();
    const x=r.x+r.width*.52,y=r.y+r.height*.4;
    await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+40,y+21,{steps:4});await page.mouse.up();
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
   }
  }
  assert.equal(await scene.getAttribute('data-terrain-builds'),'1');
  console.log('zoom 1.8 3 pan 1, builds 1');
  await click('#battle-quick');await idle();
  await get('#settle').waitFor({state:'attached'});
  const report=await get('[data-survey-report]').innerText();
  console.log(report);
  assert.match(report,/4276.*388.*3888/);assert.match(report,/6726.*18.*6708/);
  await click('#settle');await idle();
  assert.equal(await get('#settle').count(),0);
  assert.deepEqual(errors,[]);
  console.log('settled');
 }catch(e){
  console.error(await page.evaluate(()=>[document.querySelector('#notice')?.textContent,document.querySelector('#stage')?.innerText.slice(-270)]));
  await page.screenshot({path:'build/m542/failure.png'});
  throw e;
 }finally{await page.close();server?.kill();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{for(const touch of [false,true])await inspect(browser,touch);}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
