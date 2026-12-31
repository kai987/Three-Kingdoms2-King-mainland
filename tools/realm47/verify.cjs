'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const management=require('../../game/realm-management.js');
global.GameStrategy=require('../../game/strategy.js');
const dir='build/realm47/';
const plan=require('../../docs/verification/realm47/plan.json');
const samples=[];
for(const index of plan.catalogs){
 const {catalogs}=JSON.parse(fs.readFileSync('game/data/'+index));
 for(const catalog of catalogs)for(const full of plan.modes){
  const key=catalog.split('/').pop().split('.')[0]+'-'+Number(full);
  const [v,report]=JSON.parse(fs.readFileSync(dir+'opening-'+key+'.json'));
  const g=v.game,c=v.catalog;
  const entries=Object.values(g.cities).filter(x=>x.owner===g.player);
  const owned=entries.map(x=>x.id).sort();
  const data=management.model(v,report,{name:i=>c.names[i],city:i=>i});
  const counts={};
  for(const [table,rows] of Object.entries(data)){
   counts[table]=rows.length;
   assert(rows.every(r=>g.cities[r.city].owner===g.player&&r.gold===g.cities[r.city].gold&&r.grain===g.cities[r.city].grain),key+table);
   assert.equal(new Set(rows.map(r=>r.key)).size,rows.length,key+table);
   for(const col of management.tables[table][2].split(' ')){
    const sorted=management.sortRows(rows,col,true);
    for(const [i,r] of sorted.entries()){
     const value=r[col];
     assert(value==null||typeof value==='string'||Number.isFinite(value),key+table+col+JSON.stringify(value));
     if(i&&typeof value==='number')assert(sorted[i-1][col]>=value);
    }
   }
  }
  for(const table of ['finance','grain','development','military','works','staff','trade','market']){
   assert.deepEqual([...new Set(data[table].map(r=>r.city))].sort(),owned,key+table);
  }
  assert.deepEqual(data.officers.map(r=>r.person).sort(),entries.flatMap(x=>x.roster.officer_ids.filter(k=>g.officers[k].alive)).sort());
  assert.equal(data.candidates.length,owned.reduce((n,id)=>n+(c.recruitable?.[id]?.length||0)+(c.persuadable?.[id]?.length||0),0));
  assert.equal(data.works.filter(r=>r.project).length,report.council.construction.filter(r=>owned.includes(r.city)).length);
  assert.equal(data.mines.length,c.mineral_sites.filter(m=>owned.includes(m.city)).length);
  for(const r of data.development)for(const plan of Object.values(r.choices))if(plan){
   assert(plan.city===r.city&&plan.price<=r.gold&&g.cities[r.city].roster.officer_ids.includes(plan.actor));
  }
  samples.push({key,faction:g.player,owned:owned.length,...counts});
 }
}
assert.equal(samples.length,60);
console.log('key,faction,owned,'+Object.keys(management.tables).join(','));
for(const row of samples)console.log(Object.values(row).join(','));
