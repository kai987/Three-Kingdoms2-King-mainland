// Only run on an isolated local server. This starts disposable campaigns.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const port=process.argv[2]||'18947';
const dir='build/kin51/';
async function run(browser,locale,skin,width,height){
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
 const el=s=>page.locator(s),errors=[],result={locale,skin,width,height,errors};
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message);});
 page.setDefaultTimeout(30000);
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
 try{
 await page.goto('http://127.0.0.1:'+port+'/#'+skin);
 await el('#game-loading-start:enabled').click({timeout:90000});
 await el('#scenario').waitFor({timeout:65000});
 const selected=el('#inspector button.court-chapter[aria-pressed=true]').first();
 await selected.waitFor();
 const weight=node=>[node.querySelector('span'),node.querySelector('b')].map(n=>getComputedStyle(n).fontWeight);
 result.scenario=await selected.evaluate(weight);
 assert.deepEqual(result.scenario,['400','400']);
 assert.deepEqual(result.scenario,await el('#inspector button.court-chapter[aria-pressed=false]').first().evaluate(weight));
 const target=el('[data-chapter="mainland200-01"]');
 await target.click();
 await el('[data-chapter="mainland200-01"][aria-pressed=true]').waitFor();
 for(const part of ['::before','::after']){
  assert.doesNotMatch(await target.evaluate((n,p)=>getComputedStyle(n,p).content,part),/✓/);
 }
 const column=el('#inspector.setup-menu .setup-content');
 await page.evaluate(()=>document.fonts.ready);
 const prefix=dir+skin+'-'+width;
 result.frames=[];
 for(const position of [0,0.5,1]){
  const info=await column.evaluate((n,f)=>{
   const css=getComputedStyle(n);
   n.scrollTop=f*(n.scrollHeight-n.clientHeight);
   return [n.clientTop,parseFloat(css.borderBottomWidth),n.scrollTop,n.clientHeight,css.overflowY];
  },position);
  result.frames.push(info);
  const trim=skin==='oil'?6:18;
  assert(info[0]>=trim && info[1]>=trim, JSON.stringify(info));
  if(width>=1000){
   await column.screenshot({path:prefix+'-'+position+'.png',animations:'disabled'});
  }else{
   await column.evaluate((n,pos)=>n.scrollIntoView({block:pos===0?'start':pos===1?'end':'center'}),position);
   await page.screenshot({path:prefix+'-'+position+'.png'});
  }
 }
 if(width>=1000)assert(result.frames[2][2]>0);
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify(result));
 }catch(e){
  await page.screenshot({path:dir+'error.png'});
  console.error(await page.evaluate(()=>[document.querySelector('dialog[open]')?.innerText?.slice(-360),document.querySelector('#notice')?.textContent,view?.game?.phase,view?.catalog?.scenario_id]));
  throw e;
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  await run(browser,'ja','court',1440,900);
  await run(browser,'zh-Hant','oil',1280,720);
  await run(browser,'ja','court',390,844);
  await run(browser,'zh-Hant','oil',390,844);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
