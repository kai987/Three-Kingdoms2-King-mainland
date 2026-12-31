'use strict';
const assert=require('node:assert/strict');
global.window=global;
global.GameMapMilitary=require('../game/map-military.js');
const strategy=require('../game/strategy.js');
const {model,sortRows,listing,planFor}=require('../game/realm-management.js');
const people=[0,2,'clerk-000042'];
const city=(id,owner,officer_ids=[])=>({id,owner,gold:120,grain:80,roster:{officer_ids}});
const stats=Object.fromEntries(people.map((key,i)=>[key,{alive:true,age:[8,20,36][i],profile:{leadership:i||null}}]));
const c={
 names:{0:'甲',2:'乙','clerk-000042':'丙'},
 civil_staff:{people:[{id:people[2]}],cities:{}},
 treasury:{cities:{a:{can_manage:true,governor:0,governor_candidates:people}}},
 city_development:{cities:{a:{eligible_actors:people,actor_quotes:{
  0:{develop_land:{gain_max:1,gold_max:45,eligible:true}},
  2:{develop_land:{gain_max:8,gold_max:240,eligible:true}},
  'clerk-000042':{develop_land:{gain_max:3,gold_max:60,eligible:true}}
 }}}},
 facilities:{cities:{a:{can_act:true,eligible_actors:[0],develop:{can_develop:true,from_town:1,to_town:2,gold:100,grain:80},
  recovery:{can_rebuild:true,repair:4,gold:20},prevention_quotes:{0:{can_prevent:true,gain_max:3,gold_max:65}}}}},
 mineral_sites:[{id:'x',remaining:null,level:1,running:true,city:'a'},{city:'b'}]
};
const v={revision:3,game:{turn:10,phase:'city',player:'wei',cities:{a:city('a','wei',people),b:city('b','wu'),c:city('c','wei')},officers:stats,
 extension:{payroll:{shortfalls:{0:{owner:'wei',gold:6,gold_paid:4,grain:10,grain_paid:1},2:{owner:'wu',gold:60}}}}},catalog:c};
const report={cities:{},columns:[],council:{construction:[{key:'x',city:'a',phase:'ready',blocks:[]},{city:'b'}]}};
const api={name:k=>c.names[k],city:id=>id};
const data=model(v,report,api);
assert.deepEqual(data.works.map(r=>r.city),['a','c']);
assert.deepEqual(data.officers.map(r=>r.person),people);
assert.equal(data.officers[0].leadership,null);
assert.equal(data.officers[0].appoint,false);
assert.equal(data.officers[2].appoint,true);
assert.equal(data.finance[0].arrears,2);assert.equal(data.finance[0].owed,9);
assert.equal(data.mines.length,1);assert.equal(data.mines[0].status,'開採中');
assert.deepEqual(sortRows(data.officers,'age',true).map(r=>r.person),people.slice().reverse());
assert.equal(sortRows(data.officers,'leadership').at(-1).person,0);
assert.equal(listing(data.officers,'officers',{field:'age',search:'a  丙'})[0].person,people[2]);
assert.equal(listing(data.officers,'officers',{search:'戊'}).length,0);
assert.equal(planFor(v,'a','develop_land').actor,people[2]);
assert.equal(planFor(v,'a','develop_town').actor,0);
assert.equal(planFor(v,'a','rebuild_city').gain,4);
assert.equal(planFor(v,'a','improve_prevention').price,65);
const next=structuredClone(v);next.revision++;next.game.cities.a.gold=48;
assert.equal(planFor(next,'a','develop_land').actor,0);
assert.equal(planFor(next,'a','develop_town'),null);
next.game.cities.a.owner='wu';
assert.equal(planFor(next,'a','develop_land'),null);
assert.equal(model(next,report,api).officers.length,0);
(async()=>{
 let reads=0;
 const read=async url=>{
  reads++;return {...report,revision:Number(url.split('=').at(-1))};
 };
 await Promise.all([strategy.readReport(v,read),strategy.readReport(v,read)]);
 assert.equal(reads,1);
 assert.equal(strategy.workQuote(v,'x').city,'a');
 await strategy.readReport(next,read);assert.equal(reads,2);
 await strategy.readReport({...next,catalog:{...next.catalog}},read);assert.equal(reads,3);
 console.log('Realm ledger: typed IDs, city ownership, payroll, fallback plans, sorting and shared revision reads passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
