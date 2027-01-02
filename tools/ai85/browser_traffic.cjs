// This probe is separate from the timers. Count UTF-8 in both directions,
// including jobs split to the auxiliary worker and synchronous retries.
'use strict';
const {chromium} = require('../browser-tests/node_modules/playwright');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {gunzipSync} = require('node:zlib');
const {createHash} = require('node:crypto');

function instrument(js) {
  const start = "py.globals.set('_tk2_ai_call',aiCore.call);";
  const helper = "parallel?batchHelper(aiCore.module):false";
  const ready = "booting=false;self.postMessage({type:'ready'";
  for (const part of [start, helper, ready]) assert(js.includes(part));
  const marker = `
from remake import campaign
_run_ai = campaign.Campaign._ai
def _watch(*a, **kw):
    _record_ai(True)
    try:
        return _run_ai(*a, **kw)
    finally:
        _record_ai(False)
campaign.Campaign._ai = _watch
`;
  return js.replace(start, `
   self.traffic={};
   let enabled=false;
   const meter=new TextEncoder();
   py.globals.set('_record_ai',on=>{enabled=on;});
   const traced=call=>raw=>{
     if(!enabled)return call(raw);
     const op=JSON.parse(raw).op;
     const r=self.traffic[op]??={calls:0,request:0,reply:0};
     const result=call(raw);
     if(!result)return result;
     r.calls++;r.request+=meter.encode(raw).length;
     const count=s=>{r.reply+=meter.encode(s).length;return s;};
     return typeof result==='string'?count(result):result.then(count);
   };
   py.globals.set('_tk2_ai_call',traced(aiCore.call));`)
    .replace(helper, 'parallel?traced(batchHelper(aiCore.module)):false')
    .replace(ready, 'py.runPython('+JSON.stringify(marker)+');'+ready);
}

(async()=>{
  const out = {turns:3, runs:[]};
  for(const start of [99,180]){
    const save=gunzipSync(fs.readFileSync('docs/verification/engine80/turn'+start+'.json.gz'));
    const pair=[];
    for(const build of ['control','new']){
      const browser=await chromium.launch({channel:'chromium'});
      try{
        const page=await browser.newPage({viewport:{width:1440,height:920}});
        page.setDefaultTimeout(90000);
        await page.context().route('**/browser-engine-worker.js*',async route=>{
          const response=await route.fetch();
          await route.fulfill({response,body:instrument(await response.text())});
        });
        await page.goto('http://127.0.0.1:19189/'+build+'/');
        await page.locator('#game-loading-start').click();
        await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
        assert(await page.evaluate(s=>loadSave(s),save.toString()));
        const worker=page.workers().find(w=>w.url().includes('browser-engine-worker.js'));
        const hashes=[];
        for(let i=0;i<out.turns;i++){
          hashes.push(await page.evaluate(async turn=>{
            if(view.game.turn!==turn||!await command('observe_turn')||view.game.turn!==turn+1)
              throw Error('Failed observe turn '+turn);
            return (await request('/api/save')).checksum;
          },start+i));
        }
        const traffic=await worker.evaluate(()=>self.traffic);
        assert(traffic.restore_route_legs.calls>0);
        pair.push(hashes);
        out.runs.push({start,build,version:browser.version(),input:createHash('sha256').update(save).digest('hex'),hashes,traffic});
        fs.writeFileSync(process.argv[2],JSON.stringify(out,null,1)+'\n');
      }finally{await browser.close();}
    }
    assert.deepEqual(...pair);
  }
})().catch(error=>{console.error(error);process.exitCode=1});
