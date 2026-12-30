'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const url=process.argv[2]||'http://127.0.0.1:8976/Three-Kingdoms2-King-mainland/';
const path='build/court-rulers/';
async function test(browser,mobile){
 const page=await browser.newPage({viewport:mobile?{width:390,height:844}:{width:1600,height:900},locale:mobile?"ja-JP":"zh-TW",hasTouch:mobile,reducedMotion:mobile?'reduce':'no-preference'});
 const errors=[];
 page.on('pageerror',e=>errors.push(String(e)));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.status()+' '+r.url());});
 const snap=async name=>page.screenshot({path:path+(mobile?'mobile':'desktop')+'-'+name+'.png'});
 await page.goto(url+'#if',{waitUntil:'domcontentloaded'});
 await page.locator('#game-loading-start').waitFor({timeout:160000});
 const caption=page.locator('.loading-cover-scenario');
 console.log(mobile?'mobile':'desktop',await caption.textContent(),errors);
 await page.waitForTimeout(1700);
 await snap('title');
 if(!mobile){
  const years=['197','201','209','210','212','235'];
  const index=years.indexOf((await caption.textContent()).slice(0,3));
  assert(index>=0);
  for (const year of [...years.slice(index+1),...years,'197']){
   await page.waitForFunction(year=>document.querySelector('.loading-cover-scenario').textContent.startsWith(year),year,{timeout:48000});
   console.log(await caption.textContent());
  }
 }else{
  await page.waitForTimeout(5000);
  assert.match(await caption.textContent(),/197.*呂布/);
 }
 await page.locator('#game-loading-start').click();
 await page.waitForTimeout(750);
 const read=()=>page.evaluate(()=>[document.querySelector('#scenario')?.value,document.querySelector('input[name=faction]:checked')?.value,document.querySelector('.setup-ruler-portrait img')?.getAttribute('src'),document.querySelector('#scenario-cover img')?.src]);
 console.log(await read(),errors);
 await snap('setup');
 assert.deepEqual((await read()).slice(0,2),['mainland197-07','lubu']);
 for(const key of ['197-07','201-05','209-06','210-11','212-06','235-01']){
  const id='mainland'+key;
  const chapter=page.locator('[data-chapter="'+id+'"]');
  assert((await chapter.locator('img').getAttribute('src')).endsWith('/'+key+'.webp'));
  await chapter.evaluate(el=>el.click());
  await page.waitForFunction(id=>document.querySelector('#scenario').value===id,id);
  await page.locator('.setup-ruler-portrait img').evaluate(img=>img.decode());
  const data=await read();
  assert(data[2].includes('/court/rulers/')&&data[3].endsWith('/'+key+'.webp'),JSON.stringify(data));
 }
 console.log('six chapter banners and leader images OK');
 if(!mobile){
  await page.locator('#scenario-cover').evaluate(el=>el.click());
  assert.equal(await page.locator('.scenario-art-full').evaluate(async img=>{await img.decode();return img.naturalWidth;}),3840);
  await page.locator('#dialog [data-cancel]').first().click();
  await page.locator('#full-world').evaluate(el=>{if(!el.checked)el.click();});
  await page.locator('input[name=faction][value=realm_yamatai]').evaluate(el=>el.click());
  await page.locator('.setup-ruler-portrait img[src*="world-yamatai-chief"]').evaluate(img=>img.decode());
  await snap('world');
  console.log('4K enlargement and Yamatai world chief OK');
 }
 assert.deepEqual(errors,[]);
 await page.close();
}
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{await Promise.all([test(b,false),test(b,true)]);}finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
