'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const base=process.argv.includes('--base'),out='build/m326/',side=base?'before':'after';
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1600,height:960},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto('http://127.0.0.1:'+(base?process.env.BASE_PORT||8947:8947)+'/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  await page.locator('#scenario').selectOption('mainland208-10');
  await page.locator('input[name=faction][value=wei]').check();
  await page.locator('#full-world').check();
  await page.locator('#begin').click();
  await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
  await page.waitForTimeout(1400);
  for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++)
   await page.locator('#event-dialog :is([data-event-skip],[data-event-next])').first().click();
  const colour=page.locator('#map-realm-colour');
  if(await colour.getAttribute('aria-pressed')==='true')await colour.click();
  const map=page.locator('#world-map');
  for(const [key,x,y] of [['yangtze',1238,534],['liaodong',1320,287],['badong',978,567],['daifang',1391,350],['pearl',1075,809],['xin',1196,308],['yellow',1124,397]]){
   await page.evaluate(([x,y])=>mapNavigation.focus(x,y,45),[x,y]);
   await page.waitForTimeout(550);
   await map.evaluate(svg=>Promise.all([...svg.querySelectorAll('#map-detail image')].map(n=>{
    const img=new Image();img.src=n.getAttribute('href');return img.decode();
   })));
   await map.screenshot({path:out+key+'-'+side+'.png',scale:'css'});
   console.log(key,await map.evaluate(svg=>['.river-lane','.coastal-lane','[data-harbour-road]','[data-port-kind=sea]','[data-port-kind=river]'].map(s=>svg.querySelectorAll(s).length)));
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
