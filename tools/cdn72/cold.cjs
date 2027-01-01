'use strict';
// A fresh context per sample. Count completed HTTP response headers before
// Start, including dedicated Worker subrequests. Exclude SW-synthesised copies.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const [out,base,optimized]=process.argv.slice(2);
const rows=[],errors=[];
async function trial(browser,width,height,dpr,arm,repeat){
 const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:dpr,
  reducedMotion:'reduce',isMobile:dpr===3,hasTouch:dpr===3});
 const assets=[],port={base,optimized}[arm];
 assert.match(port,/^\d+$/);
 page.on('pageerror',err=>errors.push(err.message));
 page.context().on('response',r=>{
  const url=new URL(r.url());
  if(r.status()>=400)errors.push([url.pathname,r.status()]);
  if(r.fromServiceWorker()||!url.protocol.startsWith('http'))return;
  const len=r.headers()['content-length'];
  assets.push([url.pathname.split('mainland/').pop(),Number(len??0),len===undefined]);
 });
 await page.goto('http://127.0.0.1:'+port+'/Three-Kingdoms2-King-mainland/');
 const enabledMs=await (await page.waitForFunction(()=>document.querySelector('#game-loading-start:enabled')&&performance.now(),null,{timeout:90000})).jsonValue();
 const cold=assets.slice();
 await page.locator('#game-loading-start').click();
 const visible=await (await page.waitForFunction(()=>{
  const map=document.querySelector('#world-map[data-gis]'),hits=map?.querySelectorAll('.city-hit').length;
  return hits&&document.querySelector('#game-loading-cover')?.hidden!==false&&
   {mapMs:performance.now(),hits};
 },null,{timeout:60000})).jsonValue();
 const row={width,height,dpr,arm,repeat,enabledMs,...visible,bytes:cold.reduce((s,x)=>s+x[1],0),cold};
 rows.push(row);console.log(width,arm,repeat,enabledMs,visible.mapMs,visible.hits,row.bytes,cold.filter(x=>x[2]).length);
 await page.close();
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const device of [[2560,1440,1.5],[440,956,3]]){
   for(let i=0;i<3;i++)for(const arm of i%2?['optimized','base']:['base','optimized'])await trial(browser,...device,arm,i);
  }
  assert.deepEqual(errors,[]);
  assert.equal(new Set(rows.map(x=>x.hits)).size,1);
 }finally{
  fs.writeFileSync(out,JSON.stringify({version:browser.version(),errors,rows})+'\n');
  await browser.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1});
