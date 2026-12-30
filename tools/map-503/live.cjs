'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {begin,assert,frame}=require('../../docs/verification/map-400/browser.cjs');
const root='http://127.0.0.1:'+(process.env.GAME_PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='build/m503/';
async function visit(browser,mobile){
 const device=mobile?'mobile':'desktop',errors=[];
 const p=await browser.newPage({viewport:mobile?{width:844,height:390}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce'});
 p.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
 await p.addInitScript(()=>{localStorage.setItem('three-kingdoms-language','zh-Hant');localStorage.setItem('three-kingdoms-realm-colour','on')});
 await p.goto(root+'#red-fleet');
 await p.click('#game-loading-start',{timeout:160000});
 await p.locator('#scenario').selectOption('mainland208-10');
 async function inspect(label){
  await p.evaluate(frame);
  await p.waitForSelector('#realm-border',{state:'attached',timeout:10000});
  const info=await p.evaluate(()=>{
   const rim=document.querySelector('#realm-areas .realm-rim'),border=document.querySelector('#realm-border');
   return {parts:border.getAttribute('d').split('M').length-1,length:Math.round(border.getTotalLength()),rim:rim.checkVisibility({opacityProperty:true}),colour:getComputedStyle(document.querySelector('.realm-tints')).opacity,ref:rim.getAttribute('href'),bounds:document.querySelector('#world-map').getAttribute('viewBox')};
  });
  console.log(device,label,JSON.stringify(info));
  await p.waitForTimeout(750);
  await p.screenshot({path:out+device+'-'+label+'.jpg',quality:91});
  assert.equal(info.ref,'#realm-border');assert(info.length>0&&info.rim);
  return info;
 }
 for(const wide of [false,true]){
  await p.locator('#full-world').evaluate((el,v)=>{if(el.checked!==v)el.click()},wide);
  await inspect(wide?'full':'regional');
 }
 await begin(p);
 await p.evaluate(()=>mapNavigation.focus(1095,493,3));
 const normal=await inspect('game');
 await p.locator('#map-realm-colour').click({timeout:4000});
 const plain=await inspect('plain');
 assert.equal(plain.colour,'0');assert.equal(plain.length,normal.length);assert.notEqual(normal.colour,'0');
 assert.deepEqual(errors,[]);
 await p.close();
}
(async()=>{const b=await chromium.launch();try{for(const m of [false,true])await visit(b,m)}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
