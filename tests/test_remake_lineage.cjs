'use strict';
const assert=require('node:assert/strict');
require('../game/lineage-data.js');
const {graph,layout,load,role}=require('../game/lineage');
const pid=n=>'san14-candidate-'+String(n).padStart(4,'0');
const data=GameLineageData;
const index=graph(data,{},null);
for(const [key,,,ratings] of data.people){
 if(!ratings)continue;
 const stats=index.people.get(key).stats;
 assert.equal(stats[0],ratings[0]??50);
 assert.equal(stats.length,5);
 assert(stats.every(Number.isInteger),key);
}
const get=n=>index.people.get(pid(n));
// Wives retain the same rank label with and without shared children.
globalThis.GameI18n={locale:'zh-Hant'};
for(const parentBranch of [true,false]){
 const wife=(fields={},alive=true)=>role({
  group:'mates',parentBranch,ties:[{row:{parents:[7,11],...fields}}]
 },{alive},{slot:'7'});
 assert.equal(wife(),'正妻');
 assert.equal(wife({secondary:true}),'側室');
 assert.equal(wife({promoted:2200,secondary:false}),'正妻');
 assert.equal(wife({kind:'treaty'}),'正妻');
 assert.equal(wife({kind:'treaty',secondary:true}),'側室');
 assert.equal(wife({ended:{reason:'repudiate'}}),'前妻');
 assert.equal(wife({ended:{reason:'dismiss'},secondary:true}),'前側室');
 assert.equal(wife({},false),'已故正妻');
 assert.equal(wife({secondary:true},false),'已故側室');
 assert.equal(role({group:'mates',parentBranch,ties:[{source:'R'}]}, {}, {}),'配偶');
 globalThis.GameI18n.locale='ja';
 assert.equal(wife({kind:'treaty'}),'正室');
 assert.equal(wife({secondary:true}),'側室');
 globalThis.GameI18n.locale='zh-Hant';
}
for(const [kind,a,b,source,rank] of data.edges){
 if(kind!=='w'||source==='L')continue;
 const [husband,wife]=[a,b].map(i=>index.people.get(data.people[i][0])).sort((a,b)=>a.gender==='male'?-1:1);
 assert.equal(husband.gender,'male');
 assert.equal(wife.gender,'female');
 assert(['side','wife','promoted'].includes(rank));
 const card=(a,b)=>role({group:'mates',ties:a.mates.get(b.key)},b,a);
 assert.equal(card(husband,wife),rank==='side'?'側室':'正妻');
 assert.equal(card(wife,husband),'丈夫');
}
assert.equal(get(819).mates.get('@龐子夏')[0].rank,'wife');
assert.equal(get(521).mates.get(pid(164))[0].rank,'side');
assert.equal(get(521).mates.get(pid(816))[0].rank,'promoted');
assert.equal(get(952).mates.get(pid(163))[0].rank,'side');
assert.equal(get(553).mates.get(pid(841))[0].rank,'side');
{
 const ids=[557,584,379,411,176];
 const library=ids.map(n=>({id:n-1,person_id:pid(n),name:get(n).name}));
 const opening_widows=[[556,583,20004],[378,410,21012]].map(([a,b,end])=>({
  parents:[a,b],opening_date:19912,widowed_date:end,secondary:false
 }));
 const book={opening_version:1,couples:[]};
 const game={extension:{households:book},officers:Object.fromEntries([584,411,176].map(n=>
  [n-1,{person_id:pid(n),runtime_id:n-1,alive:true}]))};
 const build=()=>graph(data,{library,opening_widows},game);
 const g=build();
 for(const [a,b] of [[557,584],[379,411]]){
  const husband=g.people.get(pid(a)),wife=g.people.get(pid(b));
  assert.equal(husband.alive,false);
  assert(!g.slots.has(String(a-1)));
  assert.equal(wife.mates.get(pid(a)).length,1);
  assert.equal(husband.mates.get(pid(b)).length,1);
  assert.equal(role({group:'mates',ties:wife.mates.get(pid(a))},husband,wife),'已故丈夫');
  assert.equal(layout(g,wife.key).nodes.filter(n=>n.id===husband.key).length,1);
 }
 assert(g.sides(g.people.get(pid(411))).siblings.has(pid(584)));
 book.couples.push({parents:[175,583],start:211*12+6});
 assert.deepEqual([...build().people.get(pid(584)).mates.keys()],[pid(557),pid(176)]);
 delete game.officers[583];
 assert(!build().people.has(pid(557)));
 assert.equal(get(584).mates.get(pid(557))[0].row,null);
}
{
 const ding='historical-lady-ding';
 const spouses=[...get(521).mates.values()].map(ties=>ties.at(-1).start??Infinity);
 assert(spouses.every((date,i)=>!i||spouses[i-1]<=date));
 const book={social:{edges:{'11|7':{a:7,b:11,kind:'former'}}},couples:[]};
 const state={officers:{7:{person_id:pid(521),runtime_id:7},11:{person_id:ding,runtime_id:11}},
              extension:{households:book}};
 const status=()=>{
  const g=graph(data,{},state);
  const husband=g.people.get(pid(521)),wife=g.people.get(ding);
  return role({group:'mates',ties:husband.mates.get(ding)},wife,husband);
 };
 assert.equal(status(),'前妻');
 book.couples.push({parents:[7,11],start:2500,secondary:false});
 assert.equal(status(),'正妻');
}
{
 // The daughter's given name is traditional. The parentage is attested in Sanguozhi 36.
 const father=pid(147),daughter=pid(157),guanSuo=pid(162);
 function checkPair(tree){
  const girl=tree.people.get(daughter);
  assert.equal(girl.father,father);
  assert.equal(girl.mother,undefined);
  for(const [from,to,group,label] of [[father,daughter,'down','女兒'],[daughter,father,'up','父親']]){
   const nodes=layout(tree,from).nodes.filter(n=>n.id===to);
   assert.equal(nodes.length,1);
   assert.equal(nodes[0].group,group);
   assert.equal(role(nodes[0],tree.people.get(to),tree.people.get(from)),label);
  }
 }
 checkPair(index);
 assert(!get(147).down.has(guanSuo));
 const campaign=(...ids)=>graph(data,{}, {officers:ids.map(person_id=>({person_id}))});
 const family=campaign(father,daughter,guanSuo);
 checkPair(family);
 assert(family.people.get(father).down.has(guanSuo));
 assert(!campaign(father).people.has(daughter));
 assert(!campaign(daughter).people.has(father));
}
delete globalThis.GameI18n;
assert(get(521).up.has('@曹嵩'));
assert(get(673).up.has('@陳紀（潁川）'));
assert(!get(673).up.has(pid(670))); // Governor serving Yuan Shu, a namesake.
assert(get(631).down.has(pid(634))&&!get(631).down.has(pid(635)));
assert.equal(get(431).up.get(pid(440))[0].kind,'a');
assert.equal(get(431).father,pid(432));
const ang=[...index.people.values()].find(p=>p.name==='曹昂');
assert.equal(ang.mother,'historical-lady-liu'); // Ding raised him.
assert.notEqual(ang.mother,'historical-lady-ding');
assert.equal(get(533).mother,'historical-lady-qiu');
assert.equal(index.people.get('historical-lady-qinghe').mother,ang.mother);
assert.equal(index.people.get('@曹鑠').mother,ang.mother);
assert(get(510).up.get('historical-lady-ding').some(t=>t.kind==='f'));
const cai=index.people.get('historical-lady-cai');
assert.equal(cai.father,pid(327));
assert(cai.mates.has('@羊衜（泰山）'));
assert(cai.kin.has(pid(318)));
assert.equal(get(858).mother,cai.key);
assert.equal(get(860).mother,cai.key);
for(const [key,father,husband] of [['yuan',32,pid(553)],['zhou',379,pid(570)],['donggui',734,'historical-han-xian']]){
 const lady=index.people.get('historical-lady-'+key);
 assert.equal(lady.father,pid(father));
 assert(lady.mates.has(husband));
 assert(!index.people.has('@'+lady.name));
}
assert(!index.people.get('historical-lady-zhou').mother);
assert(index.people.has('@虞氏'));
assert.equal(get(431).up.get(pid(432))[0].kind,'p');
assert(!index.sides(get(431)).siblings.has(pid(437)));
assert(index.sides(get(526)).siblings.has(pid(523)));
assert(layout(index,pid(952)).nodes.some(n=>n.id==='@劉雄'&&n.row===-2));
assert(layout(index,pid(345)).nodes.some(n=>n.id==='@司馬鈞'&&n.row===-6));
assert(!get(162).mates.has(pid(825))); // Literary marriage is not historical evidence.
for(const key of index.people.keys()){
 const {nodes,links,siblingGroups}=layout(index,key);
 assert.equal(new Set(nodes.map(n=>n.id)).size,nodes.length,key);
 assert.equal(new Set(nodes.map(n=>[n.x,n.y].join())).size,nodes.length);
 const siblings=nodes.filter(n=>n.group==='siblings');
 const members=siblingGroups.flatMap(g=>g.children);
 if(siblings.length){
  assert.deepEqual(members,[...siblings,nodes[0]].sort((a,b)=>a.x-b.x));
  assert.equal(siblingGroups.filter(g=>g.own).length,1);
  assert(siblingGroups.find(g=>g.own).children.includes(nodes[0]));
  for(let i=1;i<members.length;i++)assert(members[i].x-members[i-1].x>=104);
 }else assert.equal(members.length,0);
 for(const {mother,children} of siblingGroups){
  for(const child of children)assert.equal(index.people.get(child.id).mother,mother?.key);
  if(!mother)assert.equal(children.length,1);
 }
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

// Switch focus across branches. A younger principal wife's child still
// precedes an older secondary wife's child. Twins use recorded birth order.
{
 const ids=['dad','side','wife','young','older','twin2','twin1','early','baby'];
 const officers=Object.fromEntries(ids.map(person_id=>[person_id,{person_id}]));
 const people=ids.map((id,i)=>[id,id,i===1||i===2?'female':'male']);
 const couples=[{parents:['dad','side'],secondary:true,start:2200},{parents:['dad','wife'],start:2210}];
 const children={young:{pair:1,birth:2300,birth_phase:2},older:{pair:1,birth:2288},
  twin2:{pair:1,birth:2300,birth_phase:1,order:2},twin1:{pair:1,birth:2300,birth_phase:1,order:1},
  early:{pair:0,birth:2260},baby:{pair:0,birth:2305}};
 const expected=[['older','twin1','twin2','young'],['early','baby']];
 const index=graph({people,edges:[]},{},{officers,extension:{households:{couples,children}}});
 const dad=layout(index,'dad');
 assert.deepEqual(dad.groups.map(g=>g.head.id),['wife','side']);
 assert.deepEqual(dad.groups.map(g=>g.children.map(n=>n.id)),expected);
 assert(dad.groups[0].head.x<dad.groups[1].head.x);
 for(const id of expected.flat()){
  const {siblingGroups,origin,nodes}=layout(index,id);
  assert.equal(origin.x,0);
  assert.deepEqual(siblingGroups.map(g=>g.children.map(n=>n.id)),expected);
  const own=siblingGroups.find(g=>g.own);
  assert.deepEqual(own.parents.map(n=>n.id),['dad',own.mother.key]);
  assert.deepEqual(siblingGroups.find(g=>!g.own).parents.map(n=>n.id),['dad']);
  assert.equal(nodes.filter(n=>n.id===id).length,1);
  assert.equal(own.parents[0].x+own.parents[1].x,own.children[0].x+own.children.at(-1).x);
 }
}
// The wife's child is born second. The branch moves with the mother,
// even when one marriage has no children or a partner is promoted.
{
 const key=pid(952),side=pid(163),wife=pid(792),other=pid(565);
 const people=[key,side,wife,other,'son','girl'].map(person_id=>[person_id,{person_id}]);
 const officers=Object.fromEntries(people);
 const couples=[{parents:[key,side],secondary:true,start:2300},
  {parents:[key,wife],start:2310},{parents:[key,other],secondary:true,start:2290}];
 function family(children){
  return graph(data,{}, {officers,extension:{households:{couples,children}}});
 }
 const son={pair:0,birth:2320},girl={pair:1,birth:2330};
 const order=(index,id)=>layout(index,id).nodes.filter(n=>n.group==='mates').sort((a,b)=>a.x-b.x).map(n=>n.id);
 for(const children of [{},{son},{girl},{son,girl}]){
  const g=family(children),tree=layout(g,key);
  assert.deepEqual(order(g,key),[wife,other,side]);
  for(const [id,child] of Object.entries(children)){
   const head=tree.groups.find(group=>group.head.id===couples[child.pair].parents[1]).head;
   assert(tree.links.some(e=>e.from===head&&e.to.id===id&&e.to.x===head.x));
  }
 }
 const historical=order(index,key);
 assert(historical.indexOf(wife)<historical.indexOf(side));
 assert.deepEqual([...get(952).mates.keys()].slice(0,2),[side,wife]);
 couples[1].ended={month:2340,reason:'separate'};
 couples[0].secondary=false;
 couples[0].promoted=2341;
 const revised=family({son,girl});
 assert.deepEqual(order(revised,key),[side,other,wife]);
 assert.deepEqual(layout(revised,'girl').siblingGroups.map(g=>g.mother.key),[side,wife]);
 assert.deepEqual(order(index,key),historical);
}
(async()=>{
 const pool={matches:{'clerk-000001':{}},couples:[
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
  return {revision:v.revision,people:{'unregistered':{name:'未登場'},'clerk-000001':{name:'乙'},'clerk-000003':{name:'丙'},'clerk-000004':{name:'丁'}}};
 };
 const [g,repeat]=await Promise.all([load(v,null,request),load(v,null,request)]);
 assert.equal(reads,1);
 assert.equal(repeat,g);
 const father=g.people.get(pid(521)),son=g.people.get('clerk-000002');
 assert.equal(father.mates.get(pid(816)).length,2);
 assert(!father.up.has('@曹嵩'));
 assert(!g.people.has('unregistered'));
 assert(!g.people.has(pid(941))); // Library alone does not mean a character exists.
 assert(!g.people.has(pid(526)));
 assert.equal(father.mates.size,2);
 assert([...father.mates.values()].flat().every(e=>e.source==='game'));
 const history=await load(v,null,request,'history');
 assert.equal(await load(v,null,request,'history'),history);
 assert.equal(await load(v,null,request),g);
 assert.equal(history.people.get(pid(521)).mates.get(pid(816)).length,1);
 assert(history.people.has('@曹嵩'));
 assert(!history.people.has('clerk-000001'));
 assert(!history.people.has('clerk-000002'));
 assert(!history.people.get(pid(816)).live);
 assert.equal(reads,1);
 assert.equal(son.name,'曹甲');
 assert.deepEqual([...son.up.keys()],[pid(521),pid(816)]);
 assert(g.sides(son).siblings.has('clerk-000003'));
 // Remarriage never retroactively changes maternity. The pending child
 // and the enlisted son must both link back to the original birth record.
 const siblingMothers=id=>layout(g,id).siblingGroups.map(group=>[group.mother?.key,group.children.map(n=>n.id)]);
 for(const id of [son.key,'clerk-000003'])assert.deepEqual(siblingMothers(id),
  [['clerk-000001',['clerk-000003']],[pid(816),[son.key]]]);
 const tree=layout(g,father.key);
 assert(tree.nodes.some(n=>n.id==='clerk-000004'&&n.row===2));
 assert.equal(tree.nodes.filter(n=>n.id===pid(816)).length,1);
 const branches=tree.groups.map(group=>[group.head.id,group.children.map(n=>n.id)]);
 assert.deepEqual(branches, [['clerk-000001',['clerk-000003']],[pid(816),['clerk-000002']]]);
 for(const group of tree.groups){
  assert(tree.links.some(e=>e.from===tree.origin&&e.to===group.head));
  for(const child of group.children){
   assert(tree.links.some(e=>e.from===group.head&&e.to===child));
   assert(!tree.links.some(e=>e.from===tree.origin&&e.to===child));
   assert.equal(g.people.get(child.id).mother,group.head.id);
  }
 }
 assert.equal(layout(g,pid(816)).groups[0].head.id,father.key);
 assert.equal(g.people.get('clerk-000004').mother,undefined);
 // A child's campaign marriage can be followed in either direction once both
 // spouses are present. The parent's view need not expand the spouse's clan.
 const extended=structuredClone(game);
 const book=extended.extension.households;
 book.couples[3].parents[1]='clerk-000005';
 book.matches['clerk-000005']={};
 const live=graph(data,catalog,extended,{
  'clerk-000004':{name:'丁'},'clerk-000005':{name:'戊',gender:'female'}
 });
 const group=(focus,key)=>layout(live,focus).nodes.find(n=>n.id===key)?.group;
 assert.equal(group(father.key,son.key),'down');
 assert.equal(group(son.key,father.key),'up');
 assert.equal(group(son.key,pid(816)),'up');
 assert.equal(group(son.key,'clerk-000005'),'mates');
 assert.equal(group('clerk-000005',son.key),'mates');
 assert.equal(group('clerk-000005','clerk-000004'),'down');
 assert.equal(group('clerk-000004',son.key),'up');
 assert.equal(group('clerk-000004','clerk-000005'),'up');
 assert.equal(group(father.key,'clerk-000005'),undefined);
 const updated=structuredClone(game);
 const rows=updated.extension.households.couples;
 rows[1].ended={reason:'separate',month:2200};
 rows[2].secondary=false;rows[2].promoted=2201;
 const revised=graph(data,catalog,updated,{'clerk-000001':{name:'乙',gender:'female'},'clerk-000003':{name:'丙'}});
 assert.equal(revised.people.get('clerk-000003').mother,'clerk-000001');
 assert.equal(revised.people.get('clerk-000002').mother,pid(816));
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
 assert.equal(plain.people.size,0);
 const noBook=graph(data,catalog,{officers:{7:game.officers[7],11:game.officers[11]}});
 assert.equal(noBook.people.size,2);
 assert.equal(noBook.people.get(pid(521)).mates.size,0);
 const family={people:[['a','甲'],['b','乙'],['c','丙']],edges:[['p',0,1,'R'],['p',0,2,'R']]};
 const pair=graph(family,{}, {officers:{11:{person_id:'b'},12:{person_id:'c'}}});
 assert(pair.sides(pair.people.get('b')).siblings.has('c'));
 assert.equal(layout(pair,'b').siblingGroups[0].mother,undefined);
 assert(!pair.people.has('a'));
 assert.equal(reads,3);
 console.log('Passed',index.people.size,'root traversals,',data.edges.length,'links, separate history and campaign records, cache and preview isolation.');
})().catch(e=>{console.error(e);process.exitCode=1;});
