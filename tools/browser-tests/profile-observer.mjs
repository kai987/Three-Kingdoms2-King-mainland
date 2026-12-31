// Read-only measurements in an isolated local Chromium profile. The optional
// timing hooks exist only in this test worker, never in a published build.
import {chromium} from 'playwright';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';

const detailed = process.argv[2] === '--decisions';
const touch = process.env.TK2_PROFILE_TOUCH === '1' ?
  {viewport:{width:390,height:844},hasTouch:true,isMobile:true,deviceScaleFactor:2} : undefined;
const decisionNames = ['aiDiplomacy', 'aiOffense', 'aiReinforce', 'aiTransport', 'aiEconomy', 'aiPersonnel', 'aiDomestic', 'aiSettlement', 'aiOther'];
const [url, turnsArg, ...files] = process.argv.slice(detailed ? 3 : 2);
if (!url || !['127.0.0.1', 'localhost'].includes(new URL(url).hostname) || !files.length)
  throw Error('Usage: node tools/browser-tests/profile-observer.mjs [--decisions] LOCAL_URL TURNS OBSERVER_SAVE ...');
const turns = Number(turnsArg);
if (!Number.isSafeInteger(turns) || turns < 1) throw Error('A positive turn count is required');

const hooks = `
from time import perf_counter
from functools import wraps
from collections import Counter
from remake import campaign, strategic_ai, ai_core
from remake.session import CampaignSession
_totals = Counter()
_depth = Counter()
def _measure(obj, name, label, predicate=None):
    original = getattr(obj, name)
    @wraps(original)
    def timed(*args, **kwargs):
        if predicate and not predicate(*args, **kwargs):
            return original(*args, **kwargs)
        start = perf_counter()
        _depth[label] += 1
        try:
            return original(*args, **kwargs)
        finally:
            _depth[label] -= 1
            if not _depth[label]:
                _totals[label] += (perf_counter() - start) * 1000
    setattr(obj, name, timed)
_measure(campaign, 'deepcopy', 'copy', lambda obj: isinstance(obj, campaign.CampaignState))
_measure(campaign.Campaign, 'validate', 'validation')
_measure(strategic_ai, 'run', 'strategicAI')
_measure(ai_core, 'routes', 'routes')
_measure(campaign.Campaign, '_travel_path', 'routes')
_measure(campaign.Campaign, 'view', 'view')
_measure(CampaignSession, '_decorate_view', 'view')
` + (detailed ? await readFile(new URL('./decision-hooks.py', import.meta.url), 'utf8') + '\ninstall_decision_hooks(_totals)' : '');
const browser = await chromium.launch({channel:'chromium'});
try {
 for (const file of files) {
  const bytes = await readFile(file);
  const receipts = [];
  const viewHashes = [];
  let samples;
  const controlTimes=[];
  // An independent uninstrumented replay checks every committed save digest.
  for (const measured of [true, false]) {
   const context = await browser.newContext(touch);
   const page = await context.newPage();
   if (measured) await context.route('**/browser-engine-worker.js*', async route => {
    const response = await route.fetch();
    const js = await response.text();
    const marker = 'booting=false;self.postMessage({type:\'ready\'';
    if (!js.includes(marker)) throw Error('Worker startup boundary changed');
    const install = 'py.runPython('+JSON.stringify(hooks)+');'+
     'self.takeTurnTimings=()=>{const raw=py.runPython("json.dumps(_totals)");py.runPython("_totals.clear()");return JSON.parse(raw);};';
    await route.fulfill({response, body:js.replace(marker, install + marker)});
   });
   await page.goto(url);
   await page.locator('#game-loading-start').click({timeout:180000});
   await page.waitForFunction(()=>typeof view!=='undefined' && view && !busy);
   if (!await page.evaluate(save=>loadSave(save), bytes.toString('utf8'))) throw Error('Save rejected');
   await page.locator('#observer-speed').selectOption('instant');
   const worker = page.workers().find(w=>w.url().includes('browser-engine-worker.js'));
   if (!worker) throw Error('Expected the standalone game worker');
   if (measured) {
    await worker.evaluate(()=>self.takeTurnTimings());
    await page.evaluate(()=>{
     window.turnTimings = {};
     function timed(fn, name) {
      return function(...args){
       const start = performance.now();
       const finish = ()=>{turnTimings[name]=(turnTimings[name]||0)+performance.now()-start;};
       const result=fn.apply(this,args);
       if(result instanceof Promise)return result.finally(finish);
       finish();return result;
      };
     }
     render=timed(render,'render');
     renderMap=timed(renderMap,'map');
     const req=request;
     request=function(path,...args){
      return path==='/api/command'?timed(req,'commandRequest')(path,...args):req(path,...args);
     };
     localAutosave.checkpoint=timed(localAutosave.checkpoint,'autosave');
    });
    samples=[];
   }
   for(let index=0; index<turns; index++){
    const row=await page.evaluate(async()=>{
     window.turnTimings={};
     const {turn,year,month,day}=view.game;
     const start=performance.now();
     if (!await command('observe_turn') || view.game.turn!==turn+1) throw Error('Observer turn did not commit at '+turn);
     return {turn,year,month,day,total:performance.now()-start,...window.turnTimings};
    });
    if(measured)Object.assign(row,await worker.evaluate(()=>self.takeTurnTimings()));
    const {hash,viewHash}=await page.evaluate(async detailed=>{
     const hash=(await request('/api/save')).checksum;
     if(!detailed)return {hash};
     const sorted=JSON.stringify(view,(_,value)=>value && typeof value==='object' && !Array.isArray(value)
       ? Object.fromEntries(Object.keys(value).sort().map(key=>[key,value[key]])) : value);
     const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(sorted));
     return {hash,viewHash:Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('')};
    },detailed);
    if(!hash || (!measured && (receipts[index]!==hash || (detailed && viewHashes[index]!==viewHash))))
     throw Error('Replay mismatch at '+row.turn);
    if(measured){receipts.push(hash);viewHashes.push(viewHash);samples.push(row);}
    else controlTimes.push(row.total);
    // Exclude the QA save/read from the next turn.
    if(measured)await worker.evaluate(()=>self.takeTurnTimings());
   }
   await context.close();
  }
  const summary={};
  for(const key of ['total','commandRequest','strategicAI','routes','copy','validation','view','render','map','autosave',...(detailed ? decisionNames : [])]){
   const values=samples.map(row=>row[key] ?? (decisionNames.includes(key) ? 0 : undefined)).filter(Number.isFinite).sort((a,b)=>a-b);
   if(values.length)summary[key]={count:values.length,p50:values[Math.ceil(.50*values.length)-1],p95:values[Math.ceil(.95*values.length)-1]};
  }
  console.log(JSON.stringify({browser:browser.version(),touch,save_sha256:createHash('sha256').update(bytes).digest('hex'),
    parity_turns:receipts.length,summary,samples,...(detailed ? {control_ms:controlTimes,save_checksums:receipts,view_checksums:viewHashes} : {})},null,0));
 }
} finally {await browser.close();}
