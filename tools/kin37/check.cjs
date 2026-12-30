'use strict';
const assert=require('node:assert/strict');
const [catalog,game]=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
require('../../game/lineage-data');
const {graph,layout}=require('../../game/lineage');
const g=graph(GameLineageData,catalog,game);
const named=new Map(GameLineageData.people);
const unmatched=[];
const known=new Set();
for(const p of catalog.library){
 const key=p.person_id;
 assert(!known.has(key),key);
 known.add(key);
 assert.equal(g.slots.get(String(p.id)).key,key);
 if(named.has(key))assert.equal(p.name,named.get(key));
 else unmatched.push(key);
 const tree=layout(g,key), coords=new Set();
 assert.equal(tree.origin.id,key);
 for(const n of tree.nodes){
  assert(Number.isFinite(n.x+n.y)&&g.people.get(n.id).name,n.id);
  assert(!coords.has(n.x+','+n.y));
  coords.add(n.x+','+n.y);
 }
}
for(const [id,o] of Object.entries(game.officers))assert.equal(g.slots.get(id).key,o.person_id);
console.log(JSON.stringify({officers:known.size,linked:known.size-unmatched.length,active:Object.keys(game.officers).length,unmatched}));
