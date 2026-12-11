# Supplemental fixture reproduction

Two short checks qualify the scope of the measured July results. These diagnostics are outside the performance schedule.

## Ordinary transport from the original July state

Save the following Python block as build/native-recovery/ordinary.py. Use measure.mjs on the unmodified control and the frozen candidate with the same July input and this file as the diagnostic, one restore per build. The fixture filters only Goguryeo's follow-up provider stream to ordinary quotes. Actual qualification, ranking and payment execute normally. Compare the two resulting saves and order ledgers, allowing only the native marker and timing to differ.

```python
from functools import wraps
from remake import transport_candidates as bids,transport_coordination as tc
from remake import command_books
try:from remake import resident_recovery as rr
except ImportError:rr=None

class RecoveryProfile:
    def __init__(self):
        self.reset()
        original=tc._run_recovery
        @wraps(original)
        def phase(g,s,o,p):
            self.active=o=='goguryeo' and p=='followup'
            try:return original(g,s,o,p)
            finally:self.active=False
        tc._run_recovery=phase
        quotes=bids.Pass._city_offer_page
        @wraps(quotes)
        def ordinary(op,*args,**kw):
            for row in quotes(op,*args,**kw):
                if not self.active or row.channel=='ordinary':yield row
        bids.Pass._city_offer_page=ordinary
        payment=tc._commit
        @wraps(payment)
        def paid(g,s,row):
            if not self.active:return payment(g,s,row)
            c=s.cities[row.source]
            before=[c.grain,c.gold,command_books.remaining(s,c.owner)]
            ctx=rr.active() if rr else None
            if ctx is not None:ctx.verify(row,ctx.pending)
            answer=payment(g,s,row)
            self.rows.append(dict(channel=row.channel,source=row.source,target=row.target,escort=row.escorts,
                                  load=row.load,rations=row.rations,native=ctx is not None,before=before,
                                  after=[c.grain,c.gold,command_books.remaining(s,c.owner)],outcome=answer))
            return answer
        tc._commit=paid

    def reset(self):
        self.rows=[]
        self.active=False
    def finish(self):
        assert self.rows and all(r['channel']=='ordinary' and r['outcome'][0] for r in self.rows)
        return dict(orders=self.rows)
```

## New-campaign identity

Save the following diagnostic as build/native-recovery/switch-id.cjs and run it with Node from the repository root, with the two exports served on 18666 and 18667. Adjust the July input path to the verified local file. This fresh-campaign diagnostic enabled request failure logging after a supplemental Start timeout. Its clocks do not enter screen.json. The first pass preserves the browser-generated ID; the second fixes only the 16-byte campaign identifier at the public command. Both compare the actual saved game.

```javascript
const {chromium}=require('../../tools/browser-tests/node_modules/playwright');
const fs=require('fs');
(async()=>{
 const out={};
 for(const [name,port] of [['control',18666],['candidate',18667]]){
  const browser=await chromium.launch({channel:'chromium'});
  try{
   const p=await browser.newPage();
   p.on('requestfailed',r=>console.error(name,'requestfailed',new URL(r.url()).pathname,r.failure()?.errorText));
   p.on('pageerror',e=>console.error(name,'pageerror',e.message));
   await p.route('**/*',r=>r.continue());
   await p.goto('http://127.0.0.1:'+port+'/');
   await p.locator('#game-loading-start').click({timeout:60000});await p.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
   if(!await p.evaluate(s=>loadSave(s),fs.readFileSync('build/bench/base/prior/prior/old/735.json','utf8')))throw Error('load');
   out[name]=await p.evaluate(async()=>{
    const result={};
    for(const fixed of [false,true]){
     const next={faction:'observer',seed:850502,scenario:'mainland184-02'};
     const original=crypto.getRandomValues, override=Object.hasOwn(crypto,'getRandomValues');
     try{
      if(fixed)crypto.getRandomValues=function(a){if(a instanceof Uint8Array&&a.length===16){a.fill(0x53);return a;}return original.call(this,a);};
      if(!await command('new',next))throw Error('new');
     }finally{if(fixed){if(override)crypto.getRandomValues=original;else delete crypto.getRandomValues;}}
     const s=await request('/api/save'),{checksum,...data}=s;
     if(fixed && data.state.extension.campaign_id!=='53'.repeat(16))throw Error('ID not fixed');
     delete data.state.extension.campaign_id;
     const sorted=JSON.stringify(data,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
     result[fixed?'fixed':'generated']={checksum,rng:data.state.rng,normalized:Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(sorted))),x=>x.toString(16).padStart(2,'0')).join('')};
    }
    return result;
   });
  }finally{await browser.close();}
 }
 if(out.control.generated.normalized!==out.candidate.generated.normalized||out.control.fixed.checksum!==out.candidate.fixed.checksum)throw Error('scenario mismatch');
 fs.writeFileSync('docs/benchmarks/observer-native-faction-recovery/scenario-identity.json',JSON.stringify(out,null,2)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
```

## Reconstructed browser views

Use the previous architecture harness with the frozen candidate export, the verified July save and the arguments A timing. Match hydrated-views.json against ../observer-runtime-architecture/timing-736-1-A.json by restore position for turn, view, save, rng and byte_count. The public command computes the digest after complete view reconstruction and render. These diagnostic times are excluded from the retention screen.
