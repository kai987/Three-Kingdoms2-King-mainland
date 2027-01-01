// Replay an observer save in a disposable browser profile. The worker runs
// locally. Reject all non-GET/HEAD requests, including any network writes.
'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),zlib=require('node:zlib'),assert=require('node:assert/strict');
const base='https://kai987.github.io/Three-Kingdoms2-King-mainland/';
const sha=process.argv[2],root='docs/verification/engine80/';
const manifest=JSON.parse(fs.readFileSync('game/wasm/manifest.json'));
const save=zlib.gunzipSync(fs.readFileSync(root+'turn99.json.gz')).toString();
assert.match(sha,/^[a-f0-9]{40}$/);
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const mode of ['desktop','touch','iphone']){
   const sample=JSON.parse(fs.readFileSync(root+'paired-99-'+mode+'.json'));
   const page=await browser.newPage(sample.options),errors=[];
   page.setDefaultTimeout(120000);
   page.on('pageerror',e=>errors.push(e.message));
   await page.context().route('**/*',r=>['GET','HEAD'].includes(r.request().method())?r.continue():r.abort());
   await page.goto(base+'?v='+sha,{waitUntil:'domcontentloaded'});
   await page.locator('#game-loading-start:enabled').click();
   await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
   assert.equal(await page.locator('html').getAttribute('data-game-build'),sha);
   const engine=await page.evaluate(async()=>await (await fetch('runtime/engine-manifest.json?t='+Date.now())).json());
   assert.equal(engine.ai_wasm_sha256,manifest.sha256);
   assert.equal(engine.build_commit,sha);
   assert(await page.evaluate(s=>loadSave(s),save));
   await page.locator('#observer-speed').selectOption('instant');
   const result=await page.evaluate(async()=>{
    if(!await command('observe_turn'))throw Error('Observer command rejected');
    const before=(await request('/api/save')).checksum;
    // Match the file export and import limit in game/app.js. The expanded
    // diagnostic representation can be larger than the upload limit.
    const exported=await request('/api/save?compact=1',undefined,{text:true});
    if(new Blob([exported]).size>2*1024*1024)throw Error('Export exceeds import limit');
    if(!await loadSave(exported))throw Error('Reload failed');
    return {turn:view.game.turn,before,save:(await request('/api/save')).checksum};
   });
   assert.equal(result.turn,100);
   assert.equal(result.before,sample.rows[0].control.save);
   assert.equal(result.save,sample.rows[0].control.save);
   assert.deepEqual(errors,[]);
   console.log(mode,sha,result,errors);
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
