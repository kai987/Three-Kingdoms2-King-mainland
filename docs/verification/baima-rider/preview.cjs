const assert=require('node:assert/strict');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const url=process.env.TEST_URL||'http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/';
const out='build/baima-revision';
async function check(browser,lang,width,height){
 const page=await browser.newPage({viewport:{width,height}});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(language=>{
  localStorage.setItem('three-kingdoms-language',language);
  const schedule=window.setTimeout;
  window.setTimeout=function(fn,delay,...args){
   if(String(fn).includes('advanceScene')){window.nextPainting=fn;return -1}
   return schedule.call(window,fn,delay,...args);
  };
 },lang);
 await page.goto(url);
 const start=page.locator('#game-loading-start');
 await start.waitFor({timeout:180000});
 for(let i=0;i<11;i++){
  await page.waitForFunction(()=>!!window.nextPainting);
  await page.evaluate(()=>{const fn=window.nextPainting;window.nextPainting=null;fn()});
  await page.waitForFunction(()=>!!window.nextPainting);
  await page.evaluate(()=>document.querySelectorAll('.history-slide').forEach(n=>n.getAnimations().forEach(a=>a.finish())));
 }
 async function dimensions(selector){
  return page.locator(selector).first().evaluate(async n=>{await n.decode();return [n.naturalWidth,n.naturalHeight]});
 }
 assert.deepEqual(await dimensions('.history-slide[src$="/history/baima.webp"]'),[1672,941]);
 const title=await page.locator('.loading-cover-scenario').innerText();
 assert.match(title,/白馬/);
 await page.screenshot({path:out+'/menu-'+width+'.png'});
 await start.click();
 assert.equal(await page.locator('#scenario').inputValue(),'mainland200-01');
 assert.equal(await page.locator('input[name=faction]:checked').inputValue(),'wei');
 await page.locator('[data-art="baima"]').click();
 assert.deepEqual(await dimensions('.scenario-art-full[src$="/4k/baima.webp"]'),[3840,2160]);
 await page.screenshot({path:out+'/gallery-'+width+'.png'});
 assert.deepEqual(errors,[]);
 console.log(lang,width,height,title,'1672x941 -> mainland200-01/wei -> 3840x2160 OK');
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  await check(browser,'zh-Hant',1672,941);
  await check(browser,'ja',390,844);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
