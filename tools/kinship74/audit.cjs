'use strict';
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {execFileSync}=require('node:child_process');
const {runInNewContext}=require('node:vm');
const current=require('../../game/lineage');
require('../../game/lineage-data');
const baseline='7aad3bdf47935b0fdc322fbe6d82db3b0edaf4d4';
const old=runInNewContext(execFileSync('git',['show',baseline+':game/lineage.js'],{encoding:'utf8'})+';GameLineage');
function inspect(api,game){
 const index=api.graph(GameLineageData,{},game);
 const cases=[];
 for(const [key,p] of index.people){
  if(p.gender!=='male'||p.mates.size<2)continue;
  const tree=api.layout(index,key);
  const wives=[...tree.nodes].filter(n=>n.group==='mates').sort((a,b)=>a.x-b.x);
  const ranks=wives.map(n=>{
   const tie=p.mates.get(n.id).at(-1);
   return tie.row?.ended?2:tie.row?.secondary||tie.rank==='side'?1:0;
  });
  const bad=ranks.some((x,i)=>i&&ranks[i-1]>x);
  if(api===current){
   assert.equal(bad,false,key);
   assert.equal(wives.length,p.mates.size,key);
   assert.equal(new Set(tree.nodes.map(n=>n.id)).size,tree.nodes.length);
   for(const g of tree.groups){
    for(const n of g.children){
     assert(tree.links.some(link=>link.from===g.head&&link.to===n));
     if(g.parent)assert.equal(index.people.get(n.id).mother,g.parent.key);
    }
   }
  }
  cases.push({key,bad,mates:wives.map(n=>n.id).sort()});
 }
 return cases;
}
const samples=readFileSync('build/kinship74/rosters.jsonl','utf8').trim().split('\n').map(s=>JSON.parse(s));
assert.equal(samples.length,60);
console.log('opening\tfull\tfamilies\tbefore_inverted\tafter_inverted\tcorrected');
for(const game of [null,...samples]){
 const original=JSON.stringify(game);
 const a=inspect(old,game),b=inspect(current,game);
 const same=rows=>rows.map(({key,mates})=>[key,mates]);
 assert.deepEqual(same(a),same(b));
 assert.equal(JSON.stringify(game),original);
 console.log([game?.opening||'history',game?.full??'-',b.length,a.filter(x=>x.bad).length,
  b.filter(x=>x.bad).length,a.filter(x=>x.bad).map(x=>x.key).join(',')||'-'].join('\t'));
}
