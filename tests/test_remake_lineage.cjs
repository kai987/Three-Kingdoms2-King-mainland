'use strict';
const assert=require('node:assert/strict');
require('../game/lineage-data.js');
const {graph,layout,load}=require('../game/lineage');
const pid=n=>'san14-candidate-'+String(n).padStart(4,'0');
const data=GameLineageData;
const index=graph(data,{},null);
const get=n=>index.people.get(pid(n));
assert(get(521).up.has('@曹嵩'));
assert(get(673).up.has('@陳紀（潁川）'));
assert(!get(673).up.has(pid(670))); // Governor serving Yuan Shu, a namesake.
assert(get(631).down.has(pid(634))&&!get(631).down.has(pid(635)));
assert.equal(get(431).up.get(pid(440))[0].kind,'a');
assert.equal(get(431).up.get(pid(432))[0].kind,'p');
assert(!index.sides(get(431)).siblings.has(pid(437)));
assert(index.sides(get(526)).siblings.has(pid(523)));
assert(layout(index,pid(952)).nodes.some(n=>n.id==='@劉雄'&&n.row===-2));
assert(layout(index,pid(345)).nodes.some(n=>n.id==='@司馬鈞'&&n.row===-6));
assert.equal(get(162).mates.get(pid(825))[0].source,'L');
for(const key of index.people.keys()){
 const {nodes,links}=layout(index,key);
 assert.equal(new Set(nodes.map(n=>n.id)).size,nodes.length,key);
 assert.equal(new Set(nodes.map(n=>[n.x,n.y].join())).size,nodes.length);
 for(const n of nodes){
  assert(index.people.has(n.id));
  for(const d of ['up','down'])if(n.group==='center'||n.group===d){
   for(const target of index.people.get(n.id)[d].keys()){
    assert(nodes.some(item=>item.id===target),n.id+' => '+target);
   }
  }
 }
 assert(links.every(e=>e.from!==e.to));
}

(async()=>{
 const pool={couples:[
  {parents:[7,11],start:2100,ended:{month:2130,reason:'separate'}},
  {parents:[7,'clerk-000001'],start:2150,secondary:false},
  {parents:[7,11],start:2190,secondary:true},
  {parents:['clerk-000002',13],start:2390}
 ],children:{'clerk-000002':{birth:2110,pair:0},'clerk-000003':{birth:2160,pair:1},'clerk-000004':{birth:2400,pair:3}}};
 const catalog={library:[{id:7,person_id:pid(521),name:'曹操'},{id:11,person_id:pid(816),name:'卞氏'},
  {id:13,person_id:pid(941),name:'劉諶'}]};
 const game={officers:{7:{person_id:pid(521),alive:true},11:{person_id:pid(816),alive:false},
  'clerk-000002':{person_id:'clerk-000002',alive:true}},
  extension:{households:pool,civil_staff:{people:{'clerk-000002':{name:'曹甲'}}}}};
 const v={revision:10,catalog,game};
 const before=JSON.stringify(v);
 let reads=0;
 const request=async path=>{
  assert.equal(path,'/api/lineage?revision='+v.revision);
  reads++;
  return {revision:v.revision,people:{'clerk-000001':{name:'乙'},'clerk-000003':{name:'丙'},'clerk-000004':{name:'丁'}}};
 };
 const [g,repeat]=await Promise.all([load(v,null,request),load(v,null,request)]);
 assert.equal(reads,1);
 assert.equal(repeat,g);
 const father=g.people.get(pid(521)),son=g.people.get('clerk-000002');
 assert.equal(father.mates.get(pid(816)).length,3); // one historical and two in the game
 assert.equal(son.name,'曹甲');
 assert.deepEqual([...son.up.keys()],[pid(521),pid(816)]);
 assert(g.sides(son).siblings.has('clerk-000003'));
 const tree=layout(g,father.key);
 assert(tree.nodes.some(n=>n.id==='clerk-000004'&&n.row===2));
 assert.equal(tree.nodes.filter(n=>n.id===pid(816)).length,1);
 assert.equal(JSON.stringify(v),before);
 const preview=await load(v,{year:184},request);
 assert(!preview.people.has('clerk-000002'));
 assert.equal(preview.people.get(pid(521)).mates.get(pid(816)).length,1);
 assert.equal(reads,1);
 v.revision++;
 const next=await load(v,null,request);
 assert.notEqual(next,g);
 assert.equal(reads,2);
 const res={...v};
 await assert.rejects(load(res,null,async()=>({revision:1})),/Stale/);
 await load(res,null,request);
 assert.equal(reads,3);
 const plain=await load({revision:0,game:{},catalog},null,request);
 assert(plain.people.get(pid(521)).down.has(pid(526)));
 assert.equal(reads,3);
 console.log('Passed',index.people.size,'root traversals,',data.edges.length,'links, mixed historical and campaign records, cache and preview isolation.');
})().catch(e=>{console.error(e);process.exitCode=1;});
