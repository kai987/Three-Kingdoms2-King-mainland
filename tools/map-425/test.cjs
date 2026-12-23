'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const root='http://127.0.0.1:'+(process.env.PORT||18989)+'/';
async function run(browser,mobile){
 const device=mobile?'mobile':'desktop';
 const p=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1360,height:830},isMobile:mobile,hasTouch:mobile});
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 p.setDefaultTimeout(14000);
 const frame=async key=>{
  if(mobile)await p.evaluate(()=>window.scrollTo(0,0));
  await p.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.screenshot({path:'build/m425/'+key+'-'+device+'.png'});
 };
 await p.goto(root+'#hydro/jiang');
 await p.waitForSelector('#layer-baseline');
 const count=()=>p.evaluate(()=>{
  const c=document.querySelector('canvas');
  const px=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  let n=0;
  for(let i=0;i<px.length;i+=4)if(px[i]===176&&px[i+1]===62&&px[i+2]===21)n++;
  return n;
 });
 await frame('wide');
 const wide=await count();
 await p.check('#layer-baseline');await frame('narrow');
 const narrow=await count();
 assert(narrow>0&&wide>narrow*1.5,[wide,narrow]);
 await p.uncheck('#layer-baseline');
 await p.selectOption('#item','hun');
 await p.click('#record a[href*="bank-hun"]');
 await p.waitForSelector('#quick423');
 assert((await p.innerText('#record')).includes('下游'));
 for(const key of ['bohai','zhemin','lingnan','gulf']){
  await p.click('#quick423 [data-pick="coast-'+key+'"]');
  await p.waitForFunction(()=>/精查格网|全图概览/.test(document.querySelector('#guide').textContent));
  await frame(key);
  const current=await p.locator("canvas").screenshot();
  assert((await p.innerText('#record')).includes('共用'));
  await p.check('#show-seaOld');await frame('old-'+key);
  assert(!current.equals(await p.locator("canvas").screenshot()));
  await p.uncheck('#show-seaOld');
  await p.locator('#record [data-pick^="v"]').first().click();
  assert((await p.inputValue('#item')).startsWith('v'));
 }
 assert.deepEqual(errors,[]);
 console.log(device,'river polygons and baseline switch, Hun, four shared corridors, old lines and voyage links OK');
 await p.close();
}
(async()=>{const b=await chromium.launch();try{for(const mobile of [false,true])await run(b,mobile)}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
