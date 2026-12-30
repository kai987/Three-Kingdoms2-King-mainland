'use strict';
const assert=require('node:assert/strict');
const grain=require('../game/map-grain.js');
const {create,toolbar}=require('../game/map-topics.js');
const cities=Object.fromEntries([0,29,30,89,90,300].map((grain,i)=>['c'+i,{grain,owner:i<3?'wei':'wu'}]));
cities.empty={owner:'neutral',grain:0};
cities.missing={owner:'wei'};
const teams=[
 {owner:'wei',target:'c0',cargo:{grain:15}},
 {owner:'wei',target:'c0',cargo:{grain:8},delivery_done:true},
 {owner:'wei',target:'c0',cargo:{grain:100},status:'returning'},
 {owner:'wei',target:'c0',cargo:{grain:200},target_march:1},
 {owner:'wu',target:'c3',cargo:{grain:40}},
 {owner:'wei',target:'c0',cargo:{grain:11}}
];
let scans=0,loads=0;
const game={player:'wei',cities,extension:{logistics:{convoys:teams}}};
const active=Object.keys(cities).map(id=>({id,name:id}));
const catalog={
 city_grain_balance:Object.fromEntries(active.slice(0,6).map(({id},i)=>[id,{upkeep:15,civilian:10,production:i*10,net:i*10-25}])),
 city_agriculture:Object.fromEntries(active.slice(0,5).map(({id},i)=>[id,{net_grain:i*10-30,wage_grain:5}])),
 military_logistics:{c5:{wage_grain:5}},
 map_regional:{cities:{c0:{crop:13,carry:5,total_crop:68},c1:{crop:30}}},
 map_chronicle:[{active:true,crop:55,cities:{c0:{},c1:{},c4:{}}},{active:false,crop:75,cities:{c3:{}}}],
 facilities:{cities:{c0:{granary:{capacity:100}},c4:{granary:{capacity:80}}}},
 logistics:{convoys:{*[Symbol.iterator](){loads++;yield* teams;}}}
};
const saved=JSON.stringify({game,catalog});
const context={game,catalog,active:{*[Symbol.iterator](){scans++;yield* active;}}};
const report=grain.prepare(context);
assert.deepEqual([scans,loads],[1,1]);
assert.deepEqual(report.rows.map(r=>r.days),[0,29,30,89,90,300,null,null]);
assert.deepEqual(report.rows.map(r=>r.risk),['urgent','urgent','low','low','safe','safe','none','none']);
assert.deepEqual(report.rows.map(r=>r.crop),[68,55,0,0,55,0,0,0]);
assert.equal(report.rows[0].carry,5);
assert.equal(report.rows[0].inbound,26);
assert.equal(report.rows[3].inbound,0);
assert.equal(report.rows[4].capacity,80);
assert.equal(report.rows[0].stock,0);
assert.equal(report.rows[2].net,-10);
assert.equal(report.rows[5].net,20);
assert.equal(grain.display(-3456,'net'),'-3,456');
assert.equal(grain.display(3000,'net'),'+3,000');
assert.equal(grain.display(null,'days'),'—');
assert.equal(grain.values(report,'days').has('empty'),false);
for(const metric of ['days','stock','net','production']){
 const {rows,groups}=grain.select(report,'wei','loss',metric);
 assert.equal(groups.all.length,4);
 assert.equal(groups.low.length,3);
 assert.equal(groups.crop.length,2);
 assert.equal(rows.length,3);
 assert.equal(rows[0].id,['stock','production'].includes(metric)?'c2':'c0');
}
assert.deepEqual([scans,loads],[1,1]);
assert.equal(grain.prepare({...context,game:{...game,player:'observer'}}).rows[3].inbound,40);
assert.equal(grain.prepare({...context,catalog:{logistics:{convoys:[]}}}).rows[0].inbound,0);
assert.equal(grain.prepare({...context,catalog:{}}).rows[0].inbound,26);
assert.equal(JSON.stringify({game,catalog}),saved);
const topics=create(),span={},trigger={setAttribute(){},querySelector:()=>span};
const buttons=Object.fromEntries([...toolbar('zh-Hant').matchAll(/data-topic="(\w+)"/g)].map(([,topic])=>
 [topic,{dataset:{topic},querySelector:()=>({}),setAttribute(){}}]));
const bar={dataset:{},setAttribute(){},querySelector:()=>trigger,querySelectorAll:()=>Object.values(buttons)};
const stage={dataset:{},querySelector:sel=>sel==='#map-topics'?bar:null};
const render={...context,stage,revision:1,language:'zh-Hant',busy:()=>false,network(){},request(){throw Error('unexpected request');}};
const select=topic=>bar.onclick({target:{closest:()=>buttons[topic]}});
scans=loads=0;
topics.refresh(render);
assert.deepEqual([scans,loads],[0,0]);
select('grain');topics.language('ja');select('realm');select('grain');
assert.deepEqual([scans,loads],[1,1]);
cities.c0.grain=100;
topics.refresh({...render,revision:2});
assert.equal(topics.label('c0','甲'),'甲 100');
assert.deepEqual([scans,loads],[2,2]);
topics.reset();topics.refresh({...render,revision:2});select('grain');
assert.deepEqual([scans,loads],[3,3]);
console.log('Map 2.3: days, bills, neutral and missing cities, crop carry, convoys, cache invalidation and read-only projection passed');
{
 const convoys=[
  {id:1,source:'c0',target:'c1',cargo:{grain:150},journeys:[{quote:{path:['c0','c2','c1']},supply:{remaining:30}}]},
  {id:2,target:'c1',cargo:{grain:36},status:'waiting'},
  {id:3,target:'c1',cargo:{grain:20},target_march:1},
  {id:4,target:'c1',cargo:{grain:80},delivery_done:true,status:'returning',journeys:[{source:'c3'}]},
  {id:5,target:'c1',cargo:{grain:40},owner:'wu'}
 ].map(r=>({owner:'wei',...r}));
 const local=grain.prepare({...context,game:{...game,player:'wei'},catalog:{logistics:{convoys}}});
 assert.equal(local.rows[1].inbound,186);
 assert.deepEqual(local.teams[0].path,['c0','c2','c1']);
 for(const [traffic,ids] of Object.entries({all:[1,2,3,4],held:[2],grain:[1,2],returning:[4]})){
  assert.deepEqual(grain.visibleTeams(local,{traffic}).map(t=>t.id),ids);
 }
 assert.deepEqual(grain.visibleTeams(local,{scope:'wu'}),[]);
 assert.equal(local.teams.at(-1).source,'c3');
 assert.equal(local.destinations.get('c1'),4);
 const units=[{kind:'convoy',unit:1,owner:'wei',block:{current:false},delay:2},
  {kind:'march',unit:2,owner:'wei',block:{current:true}},
  {kind:'convoy',unit:4,owner:'wei',block:{current:true}}];
 const blocked=grain.prepare({...context,game:{...game,player:'wei'},catalog:{logistics:{convoys},map_field:{units}}});
 assert.deepEqual(grain.visibleTeams(blocked,{traffic:'held'}).map(t=>t.id),[1,2,4]);
 assert.equal(blocked.teams[0].held,false);
 assert.equal(blocked.teams[0].delay,2);
 assert.equal(blocked.teams[1].block,undefined);
 assert.equal(blocked.teams[3].held,true);
 console.log('Unified grain and transport: inbound 186, route, visibility, cargo and filters passed');
}

{
 const farming={cattle_stock:3,kind:'civil',level:2,policy:'許下屯田',active:true};
 const crops=grain.prepare({...context,catalog:{...catalog,city_agriculture:{c0:{farming}}}});
 const layer={},key={},stage={dataset:{},querySelector:s=>({'#grain-marks':layer,'#grain-key':key}[s])};
 for(const [month,color] of [[1,'#b69868'],[4,'#a3cd68'],[9,'#efbb54']]){
  grain.paint({stage,game:{month},escape:String,position:()=>[10,10]},crops,'stock',{});
  assert.match(layer.innerHTML,/data-farm="civil"/);
  assert.match(layer.innerHTML,/data-cattle-stock="3"/);
  assert.match(key.innerHTML,/產牛地/);
  assert.equal(layer.innerHTML.split(color).length-1,2);
  assert.match(layer.innerHTML,/<circle cx="-20"/);
 }
 grain.paint({stage,game,escape:String,position:()=>[10,10]},report,'stock',{});
 assert.doesNotMatch(layer.innerHTML,/data-farm/);
}

// The same grain can be the purchased commodity or the consideration for a swap.
{
 const leg={to:'c0',good:'grain',amount:1},shipment={seller:'wu',buyer:'wei',cargo:[leg]};
 const team={owner:'wei',target:'c0',cargo:{grain:100}};
 const incoming=(orders,convoys=[],player='wei',arm=1)=>grain.prepare({
   active:[{id:'c0'}],catalog:{logistics:{convoys}},
   game:{player,cities,extension:{grain_delivery:arm,strategy_council:{industry:{orders}}}}
 }).rows[0];
 assert.equal(incoming([shipment]).inbound,100);
 assert.equal(incoming([shipment],[team]).inbound,200);
 assert.equal(incoming([shipment],[team],'wei',0).inbound,100);
 assert.equal(incoming([shipment],[],'wu').inbound,0);
 assert.equal(incoming([shipment],[],'observer').inbound,100);
 assert.equal(incoming([{...shipment,returning:true}]).inbound,0);
 assert.equal(incoming([{...shipment,buyer:'wu'}]).inbound,0);
 const barter=incoming([{buyer:'wu',seller:'wei',cargo:[{good:'tools'},leg],reason:'warehouse'}]);
 assert.deepEqual([barter.inbound,barter.commercial,barter.held],[100,100,100]);
}

// Cargo is inbound once. Crew provisions never become a receiving city's stock.
{
 const ship={owner:'wei',base:'port',target:'c0',mission:'escort',cargo:137,provisions:32,remaining:2};
 const receive=(owner='wei',player='wei')=>grain.prepare({active:[{id:'c0'}],catalog:{},
  game:{player,cities:{...cities,port:{owner}},extension:{grain_delivery:2,strategy_council:{
   fleets:{a:ship,b:{...ship,cargo:20,remaining:0},c:{...ship,mission:'patrol'}},
   industry:{orders:[{id:1,buyer:'wei',cargo:[{to:'c0',good:'grain',amount:1}]}]}
  }}}}).rows[0];
 const row=receive();
 assert.deepEqual([row.inbound,row.naval,row.docked,row.commercial],[257,157,20,100]);
 assert.equal(receive('wu').inbound,100);
 assert.equal(receive('wei','wu').inbound,0);
}
