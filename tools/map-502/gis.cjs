'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const root='http://127.0.0.1:'+(process.env.GIS_PORT||8968)+'/';
const dest='build/m502/';
async function inspect(browser,mobile){
 const device=mobile?'mobile':'desktop';
 const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1440,height:880},isMobile:mobile,hasTouch:mobile});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 page.setDefaultTimeout(12000);
 const frame=async name=>{
  await page.evaluate(()=>scrollTo(0,0));
  await page.waitForTimeout(500);
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await page.screenshot({path:dest+device+'-'+name+'.jpg',quality:92});
 };
 await page.goto(root+'#hydro/jiang');
 await page.waitForSelector('#layer-baseline');
 const record=()=>page.innerText('#record');
 assert.match(await record(),/图宽 ×1\.5/);
 const surface=()=>page.evaluate(()=>{
  const c=document.querySelector('canvas');
  const data=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
  let n=0;
  for(let i=0;i<data.length;i+=4)if(data[i]===176&&data[i+1]===62&&data[i+2]===21)n++;
  return n;
 });
 await frame('river');
 const broad=await surface();
 await page.check('#layer-baseline');
 await frame('base');
 const narrow=await surface();
 assert(narrow>0&&broad>narrow,[broad,narrow]);
 assert.match(await page.innerText('#guide'),/基准 1 倍/);
 await page.uncheck('#layer-baseline');
 await page.selectOption('#item','luan');
 assert.match(await record(),/濡水/);
 assert.match(await record(),/1\.3 → 1\.95/);
 assert.match(await record(),/1\.6 → 2\.4/);
 await frame('luan');
 await page.selectOption('#item','hun');
 await page.click('#record a[href*="bank-hun"]');
 await page.waitForSelector('#quick423');
 assert.match(await record(),/下游.*×1\.5/);
 assert.match(await page.innerText('header small'),/5\.04/);
 await page.click('#quick423 [data-pick=baima]');
 await page.waitForFunction(()=>document.querySelector('#guide').textContent.includes('精查格网'));
 await page.check('#show-delta');
 await frame('baima');
 assert.match(await record(),/甲岸/);
 await page.goto(root+'?world=1#national/20810/20810/bank-yellow');
 await page.waitForSelector('#quick423');
 assert.match(await record(),/下游.*×1\.5/);
 assert.match(await page.innerText('header small'),/全域/);
 await frame('world');
 console.log(device,'Yangtze pixels (1x,1.5x)',narrow,broad,'Hun → national, Baima, world Yellow River',errors);
 assert.deepEqual(errors,[]);
 await page.close();
}
(async()=>{
 const b=await chromium.launch();
 try {
  for(const file of fs.readdirSync(dest+'public')){
   const r=await fetch(root+file,{method:'HEAD'});
   assert.equal(r.status,200,file);
   assert.equal(Number(r.headers.get('content-length')),fs.statSync(dest+'public/'+file).size);
  }
  for(const mobile of [false,true])await inspect(b,mobile);
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
