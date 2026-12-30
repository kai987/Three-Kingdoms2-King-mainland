/* Node-only projection checks. No emulator, timers, random draws or DOM needed. */
'use strict';
const assert=require('node:assert/strict');
const {project,visible,layerKeys}=require('../game/map-disasters.js');
const period={year:190,month:6,day:1,turn:16};
const active=new Set(['a','b','c','d']);
const row=(kind,id,details,when={})=>({...period,...when,city_ids:[id],kind,details});
const game={...period,extension:{events:{items:[
 row('quake_damage','a',{causes:['fire'],loss:{grain:500}},{month:5,day:21,turn:15}),
 row('city_disaster','b',{disaster:'drought',grain:22,gold:3,reserves:8},{turn:15}),
 row('city_disaster','d',{disaster:'flood',grain:12}),
 row('earthquake','a',{towns:[['a',7]],losses:[{secondary:'landslide',grain_loss:99,
  population_loss:100,damage_added:3}],recovery:[['a',3,100]]}),
 row('quake_damage','a',{causes:['lake','slide'],degree:7,offset:{grain:99,damage:3,people:100},
  loss:{grain:1499,displaced:100,wall:9,damage:4},staff:{injured:2}}),
 row('quake_damage','off-board',{causes:['tsunami'],loss:{grain:100}})
]}}};
const r={wall:91,waiting:200,dead:0,damage:7,timers:{lake:2,water:3},moved:{}};
const catalog={map_lakes:{a:'c'},facilities:{cities:{a:{damage:7,recovery:r}}},
 map_road_status:[{kind:'closed',source:'a',target:'c'},{kind:'ziwu',source:'b',target:'a'}]};
const before=JSON.stringify([game,catalog]);
let scans=0;
const counted=items=>({*entries(){scans++;yield* items.entries();},*[Symbol.iterator](){scans++;yield* items;}});
const rows=project({...game,extension:{events:{items:counted(game.extension.events.items)}}},
 {...catalog,map_road_status:counted(catalog.map_road_status)},active);
const get=(id,source=rows)=>source.find(r=>r.id===id);
const shown=(id,off=['history'],source=rows)=>visible(source,new Set(off)).find(e=>e.row.id===id)?.types||[];
assert.equal(scans,2);
assert.equal(rows.length,4);
assert.deepEqual(get('a').now.loss,{grain:1598,displaced:200,wall:9,damage:7,facilities:7,injured:2});
assert.deepEqual(get('a').now.causes,['quake','slide','lake']);
assert.equal(get('a').past[0].loss.grain,500);
assert.deepEqual(get('a').roads,[0]);
assert.deepEqual(get('c').warnings,[{key:'downstream',turns:2,target:'a'}]);
assert.equal(get('c').now,undefined);
assert.equal(shown('c')[0].phase,'risk');
assert.deepEqual(shown('b').map(t=>t.key),['drought']);
assert.deepEqual(shown('d').map(t=>t.key),['flood']);
assert.equal(shown('a').find(t=>t.key==='illness').warning,'water');
assert(!shown('a').some(t=>['fire','history'].includes(t.key)));
for(const layer of layerKeys)assert(visible(rows,new Set([layer])).every(e=>e.types.every(t=>t.key!==layer)));
assert.equal(visible(rows,new Set(layerKeys)).length,0);
assert.equal(scans,2);
assert.equal(JSON.stringify([game,catalog]),before);

// Rebuild, rehouse and remove a closure within one turn. New quotes replace
// the current badges, while the signed loss remains visible for the period.
Object.assign(r,{wall:100,waiting:0,damage:0,timers:{embers:1},moved:{b:200}});
catalog.facilities.cities.a.damage=0;catalog.map_lakes={};catalog.map_road_status=[];
const repaired=project(game,catalog,active);
assert.equal(get('a',repaired).state.wall,100);
assert.deepEqual(get('a',repaired).now.loss,get('a').now.loss);
assert.deepEqual(shown('a',['history'],repaired).map(t=>t.key).sort(),['lake','quake','slide']);
assert(!get('c',repaired));
const next=project({...game,day:11,turn:17},catalog,active);
assert.equal(visible(next,new Set(['history'])).length,0);
assert.equal(shown('a',[],next)[0].phase,'past');
assert.equal(get('a',next).past.length,2);

// A retained downstream warning must not imply a realised loss or a
// continuing outbreak. Expired reports are not needed for current timers.
const bare={...game,extension:{}};
Object.assign(r,{timers:{water:1},wall:94});
const live=project(bare,catalog,active);
assert.equal(shown('a',['history'],live)[0].phase,'risk');
assert.equal(shown('a',['history','illness'],live)[0].key,'wall');
const illness=project({...game,extension:{events:{items:[row('quake_damage','a',
 {causes:['illness'],loss:{dead:100},degree:0})]}}},catalog,active);
assert.equal(shown('a',['history'],illness)[0].phase,'now');
assert.equal(get('a',illness).now.loss.dead,100);
assert.deepEqual(project(bare,{},active),[]);
for(const hits of [{snow:1,dust:2},{dust:2,snow:1}]){
 const weather=project(bare,{map_regional:{cities:{a:{hits},b:{hits:{},watch:true}}}},active);
 assert.equal(shown('a',[],weather)[0].key,'dust');
 assert.equal(shown('a',['dust'],weather)[0].key,'snow');
 assert.equal(shown('b',[],weather)[0].warning,'crowding');
 assert.equal(shown('b',[],weather)[0].phase,'risk');
 assert.equal(visible(weather,new Set(['locust','snow','dust'])).length,0);
}
const linked=project(bare,{map_regional:{linked:true,cities:{
 a:{hits:{flood:3},links:['typhoon'],carry:5},b:{hits:{drought:2}},c:{hits:{},carry:12}
}}},active);
assert.deepEqual(shown('a',[],linked).map(t=>t.key),['flood','carry']);
assert.equal(shown('b',[],linked)[0].key,'drought');
assert.equal(shown('c',[],linked)[0].key,'carry');
assert.equal(visible(linked,new Set(['drought','flood','carry'])).length,0);
const snapshot={map_chronicle:[{episode:'swarm',active:true,cities:{a:{people:0}}}],
 map_regional:{cities:{a:{hits:{},watch:true}}}};
const recorded=project(bare,snapshot,active);
assert.deepEqual(shown('a',[],recorded).map(t=>t.key),['chronicle']);
assert.equal(snapshot.map_regional.cities.a.watch,true);
assert.equal(visible(recorded,new Set(['chronicle'])).length,0);
snapshot.map_chronicle[0].active=false;
assert.equal(shown('a',['locust'],project(bare,snapshot,active))[0].key,'history');
const failed=project(bare,{map_regional:{compound:true,cities:{a:{hits:{hail:3},total_crop:100},
 b:{hits:{},total_crop:100},c:{hits:{snow:1,dust:2},total_crop:4}}}},active);
assert.deepEqual(shown('a',[],failed).map(t=>t.key),['cropFailure','hail']);
assert.equal(shown('b',[],failed)[0].key,'cropFailure');
assert.equal(shown('c',[],failed)[0].key,'dust');
assert.equal(shown('a',['cropFailure'],failed)[0].key,'hail');
assert.equal(shown('b',['cropFailure'],failed).length,0);
console.log('Map 1.2–1.8: layers, receipts, live warnings, repairs and stable multi-hazard markers passed');
