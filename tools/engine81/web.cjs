// Run from the repository root. Two independent Chromium processes each
// keep one focused campaign. Alternate order AB then BA. Never run in parallel.
const {chromium,devices}=require('../browser-tests/node_modules/playwright'),fs=require('node:fs'),assert=require('node:assert/strict');
const path=require('node:path'),crypto=require('node:crypto');
const mode=process.argv[2],nodes=['control','candidate'];
assert.ok(['touch','desktop','iphone'].includes(mode));
const target=Number(process.argv[3]),build=process.argv[5]||'new',count=Number(process.argv[6]||6);
const input=require('node:zlib').gunzipSync(fs.readFileSync('docs/verification/engine80/turn'+target+'.json.gz'));
const record=path.join(process.argv[4],'paired-'+target+'-'+mode+'.json');
const data={mode,save:crypto.createHash('sha256').update(input).digest('hex'),rows:[]};
data.options=mode==='touch'?{viewport:{width:390,height:844},isMobile:true,hasTouch:true,deviceScaleFactor:2}:{viewport:{width:1440,height:920}};
if(mode==='iphone'){
 const {defaultBrowserType,...options}=devices['iPhone 13'];
 data.options={...options,viewport:{width:390,height:844}};
}
const write=()=>fs.writeFileSync(record,JSON.stringify(data,null,1)+'\n');
async function step(page){
 return page.evaluate(async()=>{
  const turn=view.game.turn;
  window.drawMs=0;const t=performance.now();
  if(!await command('observe_turn')||view.game.turn!==turn+1)throw Error('Turn failed');
  const ms=performance.now()-t,drawMs=window.drawMs;
  const save=(await request('/api/save')).checksum;
  const sorted=JSON.stringify(view,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
   Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(sorted));
  return {turn,ms,drawMs,save,view:Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('')};
 });
}
(async()=>{
 const browsers=[],pages={};
 try{
  for(const name of nodes){
   const browser=await chromium.launch({channel:'chromium'});browsers.push(browser);
   data.browser??=browser.version();assert.equal(data.browser,browser.version());
   const page=await browser.newPage(data.options);pages[name]=page;
   page.setDefaultTimeout(90000);
   const signals=data[name]={errors:[],helpers:0};
   page.on('pageerror',e=>signals.errors.push(e.message));
   page.on('console',m=>{if(/SuspendError|Pyodide has suffered a fatal error/.test(m.text()))signals.errors.push(m.text());});
   page.context().on('request',r=>{if(r.url().includes('march-worker.js?v='))signals.helpers++});
   // Time the same AI entry on both release bundles. No runtime overlay
   // is written to disk or included in the public site.
   await page.context().route('**/browser-engine-worker.js*',async route=>{
    const res=await route.fetch();
    let js=await res.text();
    const mark="booting=false;self.postMessage({type:'ready'";
    assert(js.includes(mark));
    const measure=`
from remake import campaign, session
from time import perf_counter as _clock
import json
_elapsed={"ai":0, "viewMs":0}
def instrument(cls,key,metric):
 run=getattr(cls,key)
 def timed(*args,**kwargs):
  start=_clock()
  try: return run(*args,**kwargs)
  finally: _elapsed[metric]+=(_clock()-start)*1000
 setattr(cls,key,timed)
instrument(campaign.Campaign,'_ai','ai')
instrument(campaign.Campaign,'view','viewMs')
instrument(session.CampaignSession,'_campaign_view','viewMs')
`;
    js=js.replace(mark,'py.runPython('+JSON.stringify(measure)+');self.readTimers=()=>{const t=py.runPython("json.dumps(_elapsed)");py.runPython("_elapsed.update(ai=0,viewMs=0)");return JSON.parse(t);};'+mark);
    if(name==='candidate'){
     if(process.env.BLOCK_HELPER==='1'){
      js=js.replace('const fresh=!worker;', "throw Error('Worker unavailable');const fresh=!worker;");
      data.blocked=true;
     }
     js=js.replace('clearTimeout(timer);\n    if(!value)', 'self.helperResults.push(!!value);clearTimeout(timer);\n    if(!value)');
     js='self.helperResults=[];'+js;
    }
    await route.fulfill({response:res,body:js});
   });
   if(build==='phase2')page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(0,350))});
   await page.goto('http://127.0.0.1:19189/'+(name==='candidate'?build:name)+'/');
   await page.locator('#game-loading-start').click();
   await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
   if(!await page.evaluate(save=>loadSave(save),input.toString('utf8')))throw Error('Save rejected');
   const engine=page.workers().find(w=>w.url().includes('browser-engine-worker.js'));
   await engine.evaluate(()=>self.readTimers());
   await page.evaluate(()=>{
    const draw=render;
    render=function(...args){
     const start=performance.now();
     try{return draw.apply(this,args);}
     finally{window.drawMs+=performance.now()-start;}
    };
   });
   await page.locator('#observer-speed').selectOption('instant');
  }
  for(let i=0;i<count;i++){
   const row={index:i};
   data.rows.push(row);
   for(const name of i%2?nodes.slice().reverse():nodes){
    row[name]=await step(pages[name]);write();
    const w=pages[name].workers().find(w=>w.url().includes('browser-engine-worker.js'));
    Object.assign(row[name],await w.evaluate(()=>self.readTimers()));
    if(name==='candidate')row.batches=await w.evaluate(()=>self.helperResults.splice(0));
    write();
   }
   for(const field of ['turn','save','view'])assert.equal(row.control[field],row.candidate[field],field);
   if(i%3===2||i===count-1)console.log(mode,i+1,...nodes.map(k=>Math.round(data.rows.reduce((a,v)=>a+v[k].ms,0)/data.rows.length)));
  }
  for(const name of nodes)assert.deepEqual(data[name].errors,[]);
 }finally{await Promise.all(browsers.map(b=>b.close()));}
})().catch(e=>{console.error(e);process.exitCode=1});
