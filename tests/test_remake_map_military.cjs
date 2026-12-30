'use strict';
const assert=require('node:assert/strict');
const army=require('../game/map-military.js');
const {create,toolbar}=require('../game/map-topics.js');
const sample=(revision,active=51)=>({
 revision,cities:{
  a:{active,reserves:201,rivals:['b','c']},
  b:{active:52,reserves:0,rivals:['a']},
  c:{active:30,reserves:6,rivals:[]}
 },columns:[{kind:'transfer',path:['a','c']},{kind:'return',path:['c','a']},
  {kind:'attack',path:['b','c']},{kind:'attack',path:['a','c']}]
});
const raw=sample(1),copy=structuredClone(raw),data=army.prepare(raw);
assert.deepEqual(data.rows.map(r=>r.risk),['pressure','front','attack']);
assert.deepEqual(army.prepare(sample(1,52)).rows.map(r=>r.risk),['front','front','attack']);
assert.deepEqual([...army.values(data,'reserves').values()],[201,0,6]);
assert.equal(army.values(data,'active').get('a'),51);
assert.deepEqual(raw,copy);
const legs=army.itinerary({path:['a','b','c'],legs:[{id:'ab',days:4},{id:'bc',days:5}],elapsed:5.5});
assert.deepEqual(legs.map(l=>[l.done,l.fraction]),[[true,1],[false,.3]]);
const move={path:['a','b'],legs:[{id:'ab',days:4}],kind:'attack',elapsed:0};
function direction(start){
 let markup;
 const group={querySelector:()=>({getTotalLength:()=>100,getPointAtLength:x=>({x,y:10})}),
  insertAdjacentHTML:(_,s)=>{markup=s;}};
 const stage={querySelector:()=>({children:[group]})};
 army.paint({stage,active:[],escape:x=>x},{rows:[],columns:[move],curves:{ab:{start,d:'M0 10H100'}}},'active');
 return markup;
}
assert.match(direction('a'),/translate\(61 10\) rotate\(0\)/);
assert.match(direction('b'),/translate\(39 10\) rotate\(180\)/);

async function exercise(){
 const pending=[],button={},span={};
 const buttons=Object.fromEntries([...toolbar('zh-Hant').matchAll(/data-topic="(\w+)"/g)].map(([,key])=>
  [key,{dataset:{topic:key},querySelector:()=>({}),setAttribute(){}}]));
 Object.assign(button,{setAttribute(){},querySelector:()=>span});
 const bar={querySelector:()=>button,querySelectorAll:()=>Object.values(buttons),setAttribute(){},dataset:{}};
 const stage={dataset:{},querySelector:selector=>selector==='#map-topics'?bar:null};
 const context={stage,active:[],language:'zh-Hant',game:{},catalog:{},revision:1,busy:()=>false,
  network(){},redraw(){},request:path=>new Promise(resolve=>pending.push({path,resolve}))};
 const topics=create(army),select=key=>bar.onclick({target:{closest:()=>buttons[key]}});
 const flush=()=>new Promise(resolve=>setImmediate(resolve));
 topics.refresh(context);assert.equal(pending.length,0);
 select('army');topics.refresh(context);topics.language('ja');select('realm');select('army');
 assert.equal(pending.length,1);assert.equal(button.disabled,true);
 topics.refresh({...context,revision:2});
 assert.deepEqual(pending.map(p=>p.path),['/api/map-military?revision=1','/api/map-military?revision=2']);
 pending[1].resolve(sample(2,2345));await flush();
 assert.equal(topics.label('a','甲'),'甲 2,345');
 pending[0].resolve(sample(1));await flush();
 assert.equal(topics.label('a','甲'),'甲 2,345');
 select('people');select('army');await flush();assert.equal(pending.length,2);
 assert.equal(button.disabled,false);assert.equal(stage.dataset.army,'ready');
 topics.refresh({...context,revision:3});select('realm');
 pending[2].resolve(sample(3,55));await flush();
 assert.equal(topics.label('a','甲'),'甲');
 assert.equal(stage.dataset.army,undefined);
 topics.reset();topics.refresh(context);select('army');
 assert.equal(pending.length,4);
 const cache=army.create();
 await assert.rejects(cache.read({...context,request:async()=>sample(2)}),/revision mismatch/);
 assert.equal((await cache.read({...context,request:async()=>sample(1)})).revision,1);
 console.log('Map 2.2: pressure, itinerary, reverse arrows, request reuse and late response isolation passed');
}
exercise().catch(error=>{console.error(error);process.exitCode=1;});
