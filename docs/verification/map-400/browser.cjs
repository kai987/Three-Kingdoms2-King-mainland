'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const url='http://127.0.0.1:'+(process.env.PORT||8960)+'/Three-Kingdoms2-King-mainland/';
const out=process.env.OUT||'build/m400/';
const frame=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())));
async function start(browser,mobile=false,mode='sample'){
 const page=await browser.newPage({viewport:mobile?{width:844,height:390}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile,deviceScaleFactor:mobile?2:1,reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
 page.check=()=>assert.deepEqual(errors,[]);
 await page.addInitScript(()=>{localStorage.setItem('three-kingdoms-language','zh-Hant');localStorage.setItem('three-kingdoms-realm-colour','off')});
 if(mode==='missing')await page.route('**/assets/map-d22.png*',r=>r.abort());
 await page.goto(url+(mode==='plain'?'':'?map4=d22')+'#red-fleet');
 await page.locator('#game-loading-start').click({timeout:160000});
 if(mode==='plain'){
  await page.locator('#scenario').selectOption('mainland208-10');
  await page.locator('#full-world').check();
 }else{
  await page.waitForSelector('#map-version',{state:'attached',timeout:10000});
  if(mode==='missing')await page.waitForFunction(()=>document.querySelector('#map-version').disabled);
  else await page.waitForSelector('#world-map[data-d22] canvas',{state:'attached',timeout:15000});
 }
 return page;
}
async function begin(page){
 await page.evaluate(()=>{
  document.querySelector('input[name=faction][value=wei]').click();
  document.querySelector('#seed').value='20810';document.querySelector('#begin').click();
 });
 await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
 await page.waitForTimeout(1100);
 for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)
   await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
 await page.evaluate(()=>mapNavigation.focus(1169,378,22));
 await page.evaluate(frame);
 assert.deepEqual(await page.evaluate(()=>[view.catalog.scenario_id,view.game.player,view.game.year,view.game.month]),['mainland208-10','wei',208,10]);
}
async function run(fn){
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({channel:'chromium'});
 try{await fn(browser)}finally{await browser.close()}
}
module.exports={start,run,begin,frame,assert,out,fs};
