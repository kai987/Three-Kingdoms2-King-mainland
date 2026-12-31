'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const url=new URL(process.argv[2]||'http://127.0.0.1:18966/');
const out=process.argv[3]||'build/realm67';
const baseline='7d58a80a375581bfae1c51c44c87ed78dff02f95';
assert.equal(url.hostname,'127.0.0.1');
fs.mkdirSync(out,{recursive:true});
(async()=>{
 const b=await chromium.launch(),errors=[],results=[];
 try{
  for(const prior of [true,false]){
   const stage=prior?'before':'after';
   const page=await b.newPage({viewport:{width:1840,height:1150},reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   if(prior){
    const body=require('node:child_process').execFileSync('git',['show',baseline+':game/map-realms.js']);
    await page.route('**/map-realms.js*',route=>route.fulfill({body,contentType:'text/javascript'}));
   }
   await page.goto(new URL('#oil',url).href);
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.locator('#full-world').evaluate(el=>{if(!el.checked)el.click()});
   await page.locator('[data-chapter="mainland279-11"]').evaluate(el=>el.click());
   await page.waitForFunction(()=>setupPreview?.id==='mainland279-11'&&setupPreview.full_world);
   await page.evaluate(()=>{cityLabels='none';renderMap()});
   for(const mobile of [false,true]){
    if(mobile){
     await page.setViewportSize({width:844,height:390});
     await page.locator('#map-fullscreen').click();
    }
    await page.evaluate(m=>mapNavigation.focus(988,510,m?2.2:2.15),mobile);
    await page.evaluate(()=>document.fonts.ready.then(()=>true));
    await page.waitForTimeout(1100);
    const data=await page.evaluate(()=>{
     const s=document.querySelector('#world-map');
     const signs=[...s.querySelectorAll('.realm-title')].sort((a,b)=>b.dataset.realmArea-a.dataset.realmArea);
     const item=n=>[n.textContent,+n.getAttribute('font-size'),+n.getAttribute('x'),+n.getAttribute('y'),+n.getBoundingClientRect().width.toFixed(2)];
     return {view:s.getAttribute('viewBox'),range:s.dataset.range,leaders:signs.slice(0,3).map(item)};
    });
    assert.equal(data.leaders[0][1],prior?36:60);
    assert.equal(data.leaders[1][1],30);
    assert(data.leaders[0][4]>0);
    if(!prior)assert.equal(data.view,results[+mobile].view);
    results.push({stage,mobile,...data});
    console.log(stage,mobile,data.leaders[0]);
    await page.locator('#world-map').screenshot({path:out+'/'+stage+(mobile?'-mobile':'')+'.jpg',quality:95});
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(out+'/views.json',JSON.stringify(results,null,2)+'\n');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
