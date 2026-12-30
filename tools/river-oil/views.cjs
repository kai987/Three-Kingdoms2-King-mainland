'use strict';
// A local, disposable browser profile. No campaigns, saves or commands.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const base=new URL(process.argv[2]||'http://127.0.0.1:18858/');
assert.equal(base.hostname,'127.0.0.1');
const stage=process.argv[3]||'after';
const out=process.argv[4]||'build/river-oil';
(async()=>{
 const browser=await chromium.launch();
 const page=await browser.newPage({viewport:{width:1440,height:920},reducedMotion:'reduce'});
 try{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.goto(new URL('#oil',base).href);
 await page.locator('#game-loading-start:enabled').click({timeout:90000});
 await page.locator('#world-map [data-territory]').first().waitFor({state:'attached'});
 await page.waitForLoadState('networkidle');
 const metrics=await page.evaluate(()=>{
  const css=s=>getComputedStyle(document.querySelector(s));
  return {line:css('label[for=lifespan]').borderLeftWidth,render:css('#oil-relief').imageRendering,
   overflow:document.documentElement.scrollWidth-innerWidth};
 });
 console.log(metrics);
 fs.mkdirSync(out,{recursive:true});
 const shot=async (name,full)=>{
  await page.waitForTimeout(660);
  await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
  await (full?page:page.locator('.map-frame')).screenshot({path:out+'/'+stage+'-'+name+'.jpg',quality:94});
 };
 await shot('atlas',true);
 for(const [id,x,y,z] of [['luoyang',1051,470,19],['shouchun',1180,527,11],['jiaolai',1240,402,11],['pearl',1070,821,11]]){
  await page.evaluate(v=>mapNavigation.focus(...v),[x,y,z]);
  await shot(id,id==='luoyang');
 }
 await page.locator('#map-districts').click();
 for(const [id,x,y] of [['hefei',1178,530],['jiujiang',1178,530],['beihai',1235,399],['donglai',1235,399]]){
  await page.evaluate(([id,x,y])=>{
   mapNavigation.focus(x,y,12);
   const cell=document.querySelector('#district-layer [data-district="'+id+'"]');
   cell.dispatchEvent(new PointerEvent('pointerover',{bubbles:true,pointerType:'mouse'}));
  },[id,x,y]);
  await shot(id,false);
  const area=await page.locator('#district-value').textContent();
  console.log(id,area);
  if(stage==='after')assert.equal(area,{hefei:'10,266',jiujiang:'19,823',beihai:'18,304',donglai:'26,945'}[id]);
 }
 if(stage==='after'){
  assert.equal(metrics.overflow,0);
  assert.equal(metrics.line,'0px');
  assert.equal(metrics.render,'auto');
 }
 assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
