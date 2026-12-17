/* Measure actual campaign label layouts separately from turn timing.
 * Run at repo root with BUILD_DIR and a compact Ma Teng save. */
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const {spawn}=require('node:child_process');
const {once}=require('node:events');
const {readFileSync}=require('node:fs');
const assert=require('node:assert/strict');

async function main(){
 const [build,file]=process.argv.slice(2);
 const save=readFileSync(file,'utf8'),port='18938';
 const server=spawn(process.execPath,['tests/browser_static_server.mjs',build],{
  env:{...process.env,TK2_STATIC_TEST_PORT:port},stdio:['ignore','pipe','inherit']
 });
 let browser;
 try{
  await Promise.race([once(server.stdout,'data'),once(server,'exit').then(()=>{throw Error('server exited');})]);
  browser=await chromium.launch({channel:'chromium'});
  const page=await browser.newPage({viewport:{width:1366,height:855},hasTouch:true});
  const errors=[];
  page.on('pageerror',error=>errors.push(error.message));
  await page.route('https://**/*',route=>route.abort());
  await page.goto(`http://127.0.0.1:${port}/Three-Kingdoms2-King-mainland/`);
  await page.locator('#game-loading-start').click({timeout:120000});
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  const load=async()=>assert(await page.evaluate(raw=>loadSave(raw),save));
  await load();
  await page.evaluate(()=>{
   const layout=layoutCityLabels;
   window.layoutSamples=[];
   layoutCityLabels=(...args)=>{
    const start=performance.now(),labels=layout(...args);
    window.layoutSamples.push([args[5].size,Math.round((performance.now()-start)*10)/10,labels.filter(Boolean).length]);
    return labels;
   };
  });
  for(const topic of ['realm','people','grain']){
   const tab=page.locator('#map-topics [data-topic='+topic+']');
   await tab.click();
   await page.evaluate(()=>window.layoutSamples.length=0);
   await load();
   console.log(topic,'load',await page.evaluate(()=>window.layoutSamples));
   if(topic!=='realm')await tab.click();
   const samples=await page.evaluate(()=>{
    const result=[];
    for(const id of ['anding','wuwei','nanan','wuwei']){
     window.layoutSamples.length=0;
     const started=performance.now(),picker=document.querySelector('#city-jump');
     picker.value=id;
     picker.dispatchEvent(new Event('change'));
     result.push([id,Math.round(performance.now()-started),window.layoutSamples.slice()]);
    }
    return result;
   });
   console.log(topic,JSON.stringify(samples));
  }
  assert.deepEqual(errors,[]);
 }finally{
  await browser?.close();
  if(server.exitCode===null){server.kill('SIGTERM');await once(server,'exit');}
 }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
