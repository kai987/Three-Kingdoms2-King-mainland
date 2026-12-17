'use strict';
const assert=require('node:assert/strict');
const {project,create,toolbar}=require('../game/map-topics.js');
const cities={a:{grain:0,reserves:1030},b:{grain:20,reserves:0}};
const teams=[
 {owner:'wei',source:'b',target:'b',delivery_done:true,status:'returning',journeys:[{source:'b'},{source:'a'}]},
 {owner:'wei',source:'c',target:'b'},
 {owner:'wu',source:'b',target:'a'}
];
let cityScans=0,teamScans=0;
const active={*[Symbol.iterator](){cityScans++;yield {id:'a'};yield {id:'b'};}};
const convoys={*[Symbol.iterator](){teamScans++;yield* teams;}};
const game={player:'wei',cities,extension:{logistics:{convoys},city_development:{cities:{a:{population:65000}}}}};
const catalog={logistics:{convoys}};
const data={active,game,catalog};
const raw=JSON.stringify({game,teams});
for(const mode of ['realm','disaster'])assert.equal(project(mode,data).values.size,0);
assert.equal(cityScans,0);
// Military reports are fetched on demand, never reconstructed from city reserves.
assert.equal(project('army',data).values.size,0);
assert.deepEqual([...project('grain',data).values],[['a',0],['b',20]]);
assert.deepEqual([...project('people',data).values],[['a',65000]]);
assert.equal(cityScans,2);assert.equal(teamScans,1); // The grain lens totals visible inbound cargo once.
teamScans=0;
const local=project('transport',data);
assert.deepEqual([...local.values],[['b',2]]);
assert.deepEqual(local.routes.map(r=>r.delivered),[true,false]);
assert.deepEqual(local.routes[0],{source:'a',target:'b',returning:true,delivered:true});
assert.equal(teamScans,1);
assert.deepEqual([...project('transport',{...data,catalog:{},game:{...game,player:'observer'}}).values],[['b',2],['a',1]]);
assert.equal(teamScans,2);
assert.equal(project('transport',{...data,catalog:{logistics:{convoys:[]}}}).values.size,0);
assert.equal(teamScans,2);assert.equal(cityScans,2);
assert.equal(JSON.stringify({game,teams}),raw);

const topics=create(),span={},trigger={setAttribute(k,v){this[k]=v;},querySelector:()=>span};
const buttons=Object.fromEntries([...toolbar('zh-Hant').matchAll(/data-topic="(\w+)"/g)].map(([,topic])=>{
 const label={};
 return [topic,{dataset:{topic},querySelector:()=>label,setAttribute(k,v){this[k]=v;}}];
}));
assert.equal(Object.keys(buttons).length,6);
const bar={dataset:{},setAttribute(k,v){this[k]=v;},querySelector:()=>trigger,querySelectorAll:()=>Object.values(buttons)};
const stage={dataset:{},querySelector:()=>bar};
let draws=0,busy=false;
const render={...data,stage,revision:1,language:'zh-Hant',busy:()=>busy,network(){},redraw(){draws++;}};
function select(key){bar.onclick({target:{closest:()=>buttons[key]}});}
cityScans=0;
topics.refresh(render);
busy=true;select('army');busy=false;
assert.equal(stage.dataset.topic,'realm');assert.equal(cityScans,0);
select('grain');select('grain');topics.refresh(render);
assert.equal(topics.label('a','甲'),'甲 0');
assert.equal(cityScans,1);assert.equal(draws,1);
// Same date, same scene, two legal commands. A different city column does
// not invalidate labels, but changing the displayed stock must redraw them.
cities.a.reserves=777;
topics.refresh({...render,revision:2,redraw:null});
assert.equal(cityScans,2);assert.equal(draws,1);
cities.a.grain=12345;
topics.refresh({...render,revision:3,redraw:null});
assert.equal(topics.label('a','甲'),'甲 12,345');
assert.equal(cityScans,3);assert.equal(draws,2);
select('people');assert.equal(topics.label('a','甲'),'甲 65,000');
topics.language('ja');assert.equal(span.textContent,'都市人口');
assert.equal(draws,3);
select('transport');assert.equal(topics.label('b','乙'),'乙 2');
select('realm');assert.equal(topics.label('b','乙'),'乙');
assert.equal(draws,5);
topics.reset();topics.refresh(render);
assert.equal(stage.dataset.topic,'realm');
assert.equal(topics.label('a','甲'),'甲');
console.log('Map 2.0: columns, single scans, convoy ownership, duplicate suppression, read-only state, cached labels, locale and reset passed');
