'use strict';
const {run,assert}=require('../../docs/verification/map-400/browser.cjs');
const path='http://127.0.0.1:8977/map506/';
run(async b=>{
 for(const small of [false,true]){
  const page=await b.newPage({viewport:small?{width:390,height:780}:{width:1416,height:880},isMobile:small,hasTouch:small});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  await page.goto(path);
  const wait=async()=>{
   await page.waitForTimeout(280);
   await page.waitForSelector('canvas[data-ready=true]');
  };
  const shot=name=>page.screenshot({path:'build/m506/shots/'+name+'.jpg',quality:92});
  await wait();
  await shot(small?'phone':'compare');
  await page.selectOption('#area','珠崖');await wait();
  await page.getByText('秋',{exact:true}).first().click();await wait();
  await page.click('#one');await wait();
  await page.click('#cities');await shot(small?'camp-touch':'camp');await page.click('#gallery button');
  await page.click('#save');
  assert.equal(await page.locator('#files [download]').count(),4);
  await page.click('#download button');
  if(!small){
   await page.click('#fit');await wait();await shot('world');
   await page.selectOption('#area','漠北');await wait();
   await page.click('nav button:last-child');await wait();await shot('steppe');
   await page.selectOption('#area','恒河平原');await wait();await shot('plain');
  }
  assert.deepEqual(errors,[]);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  console.log(small?'phone':'desktop','painted, switched, resized and viewed gallery. No request or script errors.');
  await page.close();
 }
}).catch(e=>{console.error(e);process.exitCode=1});
