'use strict';
const assert=require('node:assert/strict');
const people=require('../game/map-people.js');
const {create}=require('../game/map-topics.js');
const sites=['a','b','c'].map((id,i)=>({id,name:id,x:i*60,y:i*10}));
let cityScans=0,moveScans=0;
const active={*[Symbol.iterator](){cityScans++;yield* sites;}};
const moves={*[Symbol.iterator](){moveScans++;yield {origin:'c',target:'a',people:200};}};
const game={phase:'city',player:'wei',cities:{a:{owner:'wei'},b:{owner:'wu'},c:{owner:'neutral'}}};
const catalog={
 city_development:{cities:{a:{population:52000},b:{population:0},c:{population:300}}},
 city_agriculture:{a:{population_cap:50000},b:{population_cap:50000}},
 map_epidemics:{cities:{a:{level:3,cause:'jianan',origin:null,phases:['peak'],duration:12,remaining:5,
  last:300,lost:600,available:['care','isolate']}},prices:{care:60,isolate:40}},
 facilities:{cities:{a:{eligible_actors:[1],can_act:true,recovery:{waiting:400,moved:{c:4000},
  flight:{transit:{target:'b',people:300}}}}}},
 map_field:{moves},command_books:{factions:{wei:{remaining:1}}}
};
const layers={},trigger={querySelector:()=>({}),setAttribute(){}};
const bar={dataset:{},setAttribute(){},querySelector:()=>trigger,querySelectorAll:()=>[]};
const stage={dataset:{},querySelector:key=>key==='#map-topics'?bar:(layers[key]??={})};
const text=x=>x;
let reads=0;
const context={realms:{paint(){},reset(){},areas(){reads++;return new Map([['a',2500],['b',500],['c',0]]);}},active,game,catalog,stage,escape:text,owner:text,faction:text,position:s=>[s.x,s.y],
 language:'zh-Hant',busy:()=>false,network(){},revision:1};
const before=JSON.stringify({game,catalog});
const report=people.prepare(context);
assert.deepEqual([...people.values(report,'population')],[['a',52000],['b',0],['c',300]]);
assert.deepEqual([...people.values(report,'density')],[['a',20.8],['b',0]]);
assert.deepEqual([...people.values(report,'lost')],[['a',600],['b',0],['c',0]]);
assert.deepEqual([...people.values(report,'density',{filter:'epidemic'})],[['a',20.8]]);
assert.deepEqual([...people.values(report,'population',{scope:'wu'})],[['b',0]]);
assert.equal(report.flows.length,2);
const row=report.byId.get('a');
assert.equal(row.waiting,400);
assert.deepEqual(people.order(context,row,'care'),{action:'care',city:'a',actor:1});
for(const overrides of [{player:'observer'},{player:'wu'},{phase:'battle'}]){
 assert.equal(people.order({...context,game:{...game,...overrides}},row,'care'),null);
}
const settings={scope:'',filter:'all',metric:'population'};
people.paint(context,report,settings);
const flows=layers['#people-flows'].innerHTML;
assert.match(flows,/data-flow="arrived" data-from="c" data-to="a"/);
assert.match(flows,/data-flow="transit" data-from="a" data-to="b"/);
assert.doesNotMatch(flows,/NaN|undefined/);
const marks=layers['#people-marks'].innerHTML;
assert.match(marks,/data-epidemic="3"/);
assert(marks.lastIndexOf('people-ring')<marks.indexOf('data-epidemic'));
people.paint(context,{...report,flows:[report.flows[0],{...report.flows[0],status:'arrived'}]},settings);
const arrows=[...layers['#people-flows'].innerHTML.matchAll(/<path d="([^"]+)"/g)];
assert.equal(arrows.length,2);
assert.notEqual(arrows[0][1],arrows[1][1]);
for(const [filter,count] of [['waiting',1],['epidemic',1],['flow',3],['all',3]]){
 const body=people.list(context,report,{...settings,filter,metric:'density'},text,(tc,ja)=>ja);
 assert.equal((body.match(/data-locate=/g)||[]).length,count);
 assert.match(body,/最盛/);assert.match(body,/20[.]8 人\/km²/);assert.match(body,/2,500 km²/);
 assert.match(body,/people-meter/);
 assert.doesNotMatch(body,/4,000|NaN|undefined/);
}
people.paint(context,report,{...settings,metric:'density'});
assert.match(layers['#people-marks'].innerHTML,/data-density="20.8"/);
assert.equal(reads,1);
assert.equal(JSON.stringify({game,catalog}),before);
assert.deepEqual([cityScans,moveScans],[1,1]);
const topics=create();
topics.refresh(context);
const switchTo=topic=>bar.onclick({target:{closest:()=>({dataset:{topic}})}});
switchTo('people');topics.language('ja');switchTo('realm');switchTo('people');
assert.deepEqual([cityScans,moveScans],[2,2]);
catalog.city_development.cities.a.population=51700;
topics.refresh({...context,revision:2});
assert.equal(topics.label('a','A'),'A 51,700');
assert.deepEqual([cityScans,moveScans],[3,3]);
topics.reset();topics.refresh(context);
assert.equal(topics.label('a','A'),'A');
console.log('Map 2.4 passed. Four measures, both directions, filters, orders, revision reuse and reset.');
