'use strict';
const fs=require('node:fs'), assert=require('node:assert/strict');
const assess=require('./model.js');
const base='docs/production-trade/tax-burden/';
const out='build/tax-burden/';
fs.mkdirSync(out,{recursive:true});
const read=name=>fs.readFileSync(base+name+'.json','utf8');
const cfg=JSON.parse(read('plan')), rows=JSON.parse(read('openings'));
const inputs=['land','household','cap','request','hidden','cloth'];
const cases=new Map();
function add(...p) {
  const v=[100,100,0,0,0,0];
  p.forEach((n,i)=>{v[i]=n;});
  cases.set(v.join('/'),v);
}
add();
for (const n of cfg.levies) {add(n);add(100,n);}
for (const n of cfg.hidden) add(100,100,0,0,n);
for (const n of cfg.clothOffered) add(100,100,0,0,0,n);
for (const n of cfg.serviceCaps) {
  for (const count of cfg.orders) add(100,100,n,count);
  for (const l of cfg.levies) add(l,l,n,600);
}
const log=[['date','key',...inputs,...Object.keys(assess(cfg,rows[0]))].join('\t')];
const totals={}, owners={};
function collect(dst,key,c,q) {
  const a=dst[key]??={cities:0,oldGold:0,gold:0,oldIn:0,newIn:0,oldDeficit:0,deficit:0,kept:0};
  a.cities++;
  a.oldGold+=c.house+c.market;
  a.gold+=q.cash;
  a.oldIn+=Math.min(c.grain,c.room);
  a.newIn+=q.estateIn+q.rent;
  a.oldDeficit+=Number(q.oldNet<0);
  a.deficit+=Number(q.net<0);
  a.kept+=q.kept;
}
for (const c of rows) {
  const r=assess(cfg,c);
  collect(totals,c.date,c,r);
  collect(owners,c.date+'/'+c.owner,c,r);
  const before=JSON.stringify(c);
  for(const args of cases.values()){
    const q=assess(cfg,c,...args);
    assert.equal(q.family+q.kept+q.rent+c.estate,c.grain);
    assert.equal(q.cash+q.silk*c.silk,q.due+c.market);
    assert.equal(q.service+q.hired+q.gap,args[3]);
    assert(q.service+q.hired<=c.free && q.expense<=Math.max(0,c.cash-c.wages));
    assert(q.rent+q.estateIn<=c.room && q.family<=c.home);
    for (const [k,v] of Object.entries(q)) assert(Number.isSafeInteger(v) && (v>=0 || ['oldNet','net','balance'].includes(k)));
    log.push([c.date,c.key,...args,...Object.values(q)].join('\t'));
  }
  assert.equal(before,JSON.stringify(c));
}
function flagged(a, pct) {
  return Math.abs(a.oldIn-a.newIn)*100>pct*a.oldIn;
}
const worldAlerts=Object.keys(totals).filter(k=>flagged(totals[k],cfg.review.grainPct) ||
    Math.abs(totals[k].oldGold-totals[k].gold)*100>cfg.review.goldPct*totals[k].oldGold ||
    totals[k].deficit-totals[k].oldDeficit>cfg.review.extraDeficitCities);
const ownerAlerts=Object.keys(owners).filter(k=>flagged(owners[k],cfg.review.factionPct));
const report={openings:rows.length,combinations:cases.size,checks:log.length-1,totals,worldAlerts,
              ownerCount:Object.keys(owners).length,ownerFlags:ownerAlerts.length,ownerAlerts,owners};
fs.writeFileSync(out+'cases.tsv',log.join('\n')+'\n');
fs.writeFileSync(out+'report.json',JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify({...report,ownerAlerts:undefined,owners:undefined}));
