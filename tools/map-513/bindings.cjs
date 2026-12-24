'use strict';
// Exercise every desktop/mobile opening and compare the actual selectable
// identities with the four coronation illustrations. Do not infer an identity
// from a localized name, hero string or faction alone.
const fs=require('fs'),assert=require('node:assert/strict');
require('../../game/court-rulers.js');
const art=require('../../game/portraits.js').create();
const ids=new Map([[520,'0521'],[951,'0952'],[552,'0553'],[31,'0032']]);
const expected=['198-03 yuan_shu 0032','221-07 shu 0952','234-02 wu 0553','235-01 wu 0553','238-01 wu 0553','249-01 wu 0553'];
const actual=[],log=['chapter\tfaction\tperson\tyear\tmonth\timperial'];
let chapters=0;
for(const group of ['campaigns','supplements']){
 const dir='../../game/data/';
 for(const name of require(dir+group+'/index.json').catalogs){
  const r=require(dir+name),date={year:r.start_year,month:r.start_month};
  chapters++;
  for(const f of Object.values(r.factions)){
   const key=ids.get(r.faction_rulers[f.id]);
   if(!key)continue;
   const person='san14-candidate-'+key;
   const row={...f,ruler_person_id:person};
   const imperial=art.imperial(row,date);
   const label=r.id.slice('mainland'.length)+' '+f.id+' '+key;
   assert.equal(imperial,expected.includes(label),label);
   if(imperial)actual.push(label);
   log.push([r.id,f.id,person,date.year,date.month,+imperial].join('\t'));
  }
 }
}
assert.equal(chapters,30);assert.deepEqual(actual,expected);
console.log(chapters,'openings',log.length-1,'dated identities',actual.length,'imperial');
const report='docs/verification/map-513/reigns.tsv',data=log.join('\n')+'\n';
if(process.env.VERIFY_ART)assert.equal(fs.readFileSync(report,'utf8'),data);
else fs.writeFileSync(report,data);
