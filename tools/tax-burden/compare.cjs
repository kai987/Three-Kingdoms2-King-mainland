'use strict';
const fs=require('node:fs'), assert=require('node:assert/strict');
const assess=require('./model.js');
const root='docs/production-trade/tax-burden/';
const out='build/tax-burden/';
const read=n=>JSON.parse(fs.readFileSync(root+n+'.json'));
const cfg=read('plan'), rev=read('revision'), rows=read('openings');
assert.equal(rows.length,rev.checks.matches);
const log=[], runs={};
for(const r of rows) {
  const a=assess(cfg,r);
  for(const land of cfg.levies) for(const hidden of cfg.hidden) for(const h of rev.reserveHistory) {
    const b=assess.delta(cfg,rev,r,a,land,hidden,h);
    const incoming=Math.min(r.grain,r.room);
    assert.equal(incoming+b.previous,b.incoming+b.reserve+b.outside);
    assert(b.incoming>=0 && b.incoming<=r.room && b.reserve>=0 && b.loan<=b.previous);
    assert(b.loan<=b.requested && (h || !b.loan));
    assert(b.quota<=Math.max(0,incoming-r.home-r.estate));
    if(land===100 && !hidden) {
      assert.equal(b.flow,a.oldNet);
      assert.equal(b.incoming,incoming);
    }
    const key=[r.date,land,hidden,h].join('/');
    const sum=runs[key]??={n:0,oldIn:0,incoming:0,outside:0,rebate:0,loan:0,deficit:0,oldDeficit:0};
    sum.n++;
    sum.oldIn+=incoming;
    for (const k of ['incoming','outside','rebate','loan']) sum[k]+=b[k];
    sum.deficit+=Number(b.flow<0);
    sum.oldDeficit+=Number(a.oldNet<0);
    if(!log.length) log.push(['date','key','land','hidden','history',...Object.keys(b)].join('\t'));
    log.push([r.date,r.key,land,hidden,h,...Object.values(b)].join('\t'));
  }
}
fs.writeFileSync(out+'revision.tsv',log.join('\n')+'\n');
fs.writeFileSync(out+'comparison.json',JSON.stringify({cases:log.length-1,runs},null,2)+'\n');
console.log('B',log.length-1);
for (const l of cfg.levies) console.log('234-02',l,runs['234-02/'+l+'/0/'+Number(l===125)]);
