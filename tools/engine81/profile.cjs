'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),zlib=require('node:zlib');
const py=`
from remake import campaign, session, view_transport, browser_runtime, domestic, transport_coordination, faction_economy, facilities, grain_delivery, military_budget, strategy, city_economy, travel, diplomacy_ai
from time import perf_counter as _clock
from collections import defaultdict
from functools import wraps
_stats=defaultdict(lambda:[0,0])
def _measure(obj,key):
 orig=getattr(obj,key)
 label=obj.__name__.split('.')[-1]+'.'+key
 @wraps(orig)
 def _wrapped(*args,**kw):
  t=_clock()
  try: return orig(*args,**kw)
  finally:
   _stats[label][0]+=1
   _stats[label][1]+=round((_clock()-t)*1000000)
 setattr(obj,key,_wrapped)
for _p in (campaign.Campaign,'_ai _complete_turn _observe_turn view validate command'),(session.CampaignSession,'_campaign_view command'),(view_transport.ViewTransport,'pack'),(browser_runtime,'_encode'),(domestic,'finish_faction_turn run_automatic'),(transport_coordination,'run'),(faction_economy,'plan'),(facilities,'view'),(strategy,'settle'),(diplomacy_ai,'orders'),(military_budget,'budgets'),(grain_delivery,'forecast'),(campaign.CampaignState,'fork_for_turn'):
 for _k in _p[1].split(): _measure(_p[0],_k)
`;
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{
 const p=await b.newPage({viewport:{width:1440,height:920}});
 p.setDefaultTimeout(60000);
 p.on('console',m=>{if(m.type()==='error')console.error(m.text().slice(0,300))});
 await p.context().route('**/browser-engine-worker.js*',async r=>{
  const resp=await r.fetch(),js=await resp.text(),mark="booting=false;self.postMessage({type:'ready'";
  await r.fulfill({response:resp,body:js.replace(mark,'self.profile=(src)=>py.runPython(src);'+mark)});
 });
 await p.goto('http://127.0.0.1:19189/'+process.argv[2]+'/');
 await p.locator('#game-loading-start').click();
 await p.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
 const w=p.workers().find(w=>w.url().includes('browser-engine-worker.js'));
 await w.evaluate(src=>self.profile(src),py);
 await p.evaluate(()=>{
  function timed(fn,name){
   return function(...args){
    const start=performance.now();
    const finish=()=>{timings[name]=(timings[name]||0)+performance.now()-start;};
    const result=fn.apply(this,args);
    if(result instanceof Promise)return result.finally(finish);
    finish();return result;
   };
  }
  window.timings={};
  render=timed(render,'render');
  renderMap=timed(renderMap,'map');
  renderObserver=timed(renderObserver,'observer');
  request=timed(request,'request');
  fetch=timed(fetch,'fetch');
  Response.prototype.json=timed(Response.prototype.json,'parse');
  setBusy=timed(setBusy,'busy');
 });
 for(const turn of [99,180]){
  const raw=zlib.gunzipSync(fs.readFileSync('docs/verification/engine80/turn'+turn+'.json.gz')).toString();
  if(!await p.evaluate(s=>loadSave(s),raw))throw Error('load');
  await p.locator('#observer-speed').selectOption('instant');
  for(let i=0;i<3;i++){
   await w.evaluate(()=>self.profile('_stats.clear()'));
   const ui=await p.evaluate(async()=>{window.timings={};const start=performance.now();if(!await command('observe_turn'))throw Error('turn');return {...timings,ms:performance.now()-start}});
   const stats=JSON.parse(await w.evaluate(()=>self.profile('json.dumps(_stats)')));
   console.log(JSON.stringify({turn:turn+i,...ui,stats}));
  }
 }
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
