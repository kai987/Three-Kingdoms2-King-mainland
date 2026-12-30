'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
require('../../game/lineage-data');
const {graph,layout}=require('../../game/lineage');
const rows=fs.readFileSync('build/kin38/inputs.jsonl','utf8').trim().split('\n');
assert.equal(rows.length,60);
let total=0,absent=0,kin=0,branches=0,children=0;
const output=[];
for(const row of rows){
 const {officers,library,...sample}=JSON.parse(row);
 const game={officers:Object.fromEntries(Object.entries(officers).map(([id,person_id])=>[id,{person_id}]))};
 const live=graph(GameLineageData,{library},game);
 const history=graph(GameLineageData,{library},null);
 const expected=new Set(Object.values(officers));
 assert.deepEqual(new Set(live.people.keys()),expected);
 let linked=0;
 for(const p of library){
  assert.equal(history.slots.get(String(p.id)).key,p.person_id);
  assert.equal(live.people.has(p.person_id),expected.has(p.person_id));
  if(!expected.has(p.person_id))continue;
  assert.equal(live.slots.get(String(p.id)).key,p.person_id);
  assert.equal(live.people.get(p.person_id).mates.size,0);
  const tree=layout(live,p.person_id);
  for(const n of tree.nodes){
   assert(expected.has(n.id)&&live.people.get(n.id).name,n.id);
   assert(Number.isFinite(n.x+n.y));
  }
  assert.equal(new Set(tree.nodes.map(n=>n.id)).size,tree.nodes.length);
  let limit=-Infinity;
  for(const g of tree.groups){
   branches++;
   assert(g.x-g.width/2>limit);
   limit=g.x+g.width/2;
   for(const n of g.children){
    children++;
    assert(g.x-g.width/2<n.x&&n.x<limit);
    assert(tree.links.some(e=>e.from===g.head&&e.to===n));
    if(g.parent){
     assert(expected.has(g.parent.key));
     const child=live.people.get(n.id);
     assert.equal(g.parent.key,live.people.get(p.person_id).gender==='female'?child.father:child.mother);
     assert.equal(g.kind,'p');
    }
   }
  }
  for(const key of tree.collateral.keys())assert(expected.has(key));
  if(tree.nodes.length>1||tree.collateral.size>0)linked++;
 }
 total+=expected.size;absent+=library.length-expected.size;kin+=linked;
 output.push({...sample,actors:expected.size,excluded:library.length-expected.size,linked});
}
fs.writeFileSync('build/kin38/openings.json',JSON.stringify(output,null,2)+'\n');
console.log({openings:rows.length,total,absent,kin,branches,children});
