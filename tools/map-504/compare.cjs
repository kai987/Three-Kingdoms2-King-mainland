'use strict';
const {run,assert}=require('../../docs/verification/map-400/browser.cjs');
const {pathToFileURL}=require('node:url');
run(async browser=>{
 for(const width of [1360,390]){
  const p=await browser.newPage({viewport:{width,height:940}});
  const errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  await p.goto(process.env.COMPARE_URL||pathToFileURL('docs/verification/map-504/index.html').href);
  const controls=p.locator('nav button');
  assert.equal(await controls.count(),6);
  for(const button of await controls.all()){
   await button.click();
   const key=await button.getAttribute('data-key');
   await p.locator('img').evaluateAll(images=>Promise.all(images.map(i=>i.decode())));
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.equal(await button.getAttribute('aria-pressed'),'true');
   assert((await p.locator('#play').getAttribute('href')).endsWith('?map5='+key+'#red-fleet'));
   assert.deepEqual(await p.locator('#scene img').evaluateAll(img=>img.map(i=>i.naturalWidth)),[1360,1360]);
  }
  for(const [k,v] of [['Home','0%'],['End','100%']]){
   await p.locator('input').press(k);
   assert.equal(await p.locator('#scene').evaluate(el=>el.style.getPropertyValue('--where')),v);
  }
  assert.deepEqual(errors,[]);
  console.log(width,'six matched pairs, zoom links and range extremes checked');
  await p.close();
 }
}).catch(e=>{console.error(e);process.exitCode=1});
