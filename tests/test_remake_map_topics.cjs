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
const local=project('grain',data);
assert.deepEqual([...local.values],[['a',0],['b',20]]);
assert.deepEqual(local.routes.map(r=>r.delivered),[true,false]);
assert.deepEqual(local.routes[0].path,['a','b']);
assert.equal(teamScans,1);
assert.deepEqual(project('grain',{...data,catalog:{},game:{...game,player:'observer'}}).routes.map(r=>r.target),['b','b','a']);
assert.equal(teamScans,2);
assert.equal(project('grain',{...data,catalog:{logistics:{convoys:[]}}}).routes.length,0);
assert.equal(teamScans,2);assert.equal(cityScans,5);
assert.equal(JSON.stringify({game,teams}),raw);

const topics=create(),span={},trigger={setAttribute(k,v){this[k]=v;},querySelector:()=>span};
const buttons=Object.fromEntries([...toolbar('zh-Hant').matchAll(/data-topic="(\w+)"/g)].map(([,topic])=>{
 const label={};
 return [topic,{dataset:{topic},querySelector:()=>label,setAttribute(k,v){this[k]=v;}}];
}));
assert.deepEqual(Object.keys(buttons),['realm','army','grain','people','trade','resources','disaster']);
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
select('grain');assert.equal(topics.label('b','乙'),'乙 20');
select('realm');assert.equal(topics.label('b','乙'),'乙');
assert.equal(draws,5);
topics.reset();topics.refresh(render);
assert.equal(stage.dataset.topic,'realm');
assert.equal(topics.label('a','甲'),'甲');
console.log('Map 2.0: columns, single scans, convoy ownership, duplicate suppression, read-only state, cached labels, locale and reset passed');

// One shared physical/market report per snapshot. Public goods are visible for
// every active city. Prices, cargo and contracts respect the current seat.
{
 const commerce=require('../game/map-commerce.js');
 const products={
  a:{product:'tools',raw:['iron'],crafts:['catapult'],horses:0},
  b:{product:'salt',raw:['salt'],crafts:[],horses:1,pony:true,oxen:true},
  c:{product:'horses',raw:['hide'],crafts:[],horses:3,oxen:true}
 };
 const orders=[
  {owner:'wei',status:'dispatched',source:'a',target:'b',convoy:4,purchased:400},
  {owner:'wu',status:'dispatched',source:'c',target:'b',convoy:6,purchased:50},
  {owner:'wei',status:'delivered',source:'a',target:'b',convoy:8,purchased:100}
 ];
 const prices={a:{buy:16,sell:12,stock:0},b:{buy:18,sell:14,stock:2000},c:{buy:13,sell:10,stock:40}};
 const caravan={seller:'wei',buyer:'wu',target:'c',source:'a',node:'b',step:1,
  amount:2,legs:[{city:'b'},{city:'c'}],reason:'storm'};
 const cargo={node:'a',from:'a',to:'c',good:'silk',amount:2,step:0,legs:[{city:'b'},{city:'c'}]};
 const ext={agriculture:{freight:{contracts:[caravan],markets:{bc:{b:'wei',c:'wu'},stale:{a:'wu',b:'wei'}}}},
  strategy_council:{industry:{orders:[
   {seller:'wei',buyer:'wu',private:{retail:35},cargo:[cargo,{...cargo,step:2}]},
   {seller:'wu',buyer:'shu',cargo:[cargo]}]}}};
 const state={player:'wei',cities:{a:{owner:'wei'},b:{owner:'wei'},c:{owner:'wu'}},extension:ext};
 const team={id:4,owner:'wei',target:'b',regional:{cargo:340},cargo:{grain:500},
  journeys:[{source:'a',quote:{path:['a','b']}}]};
 const snapshot={local_products:products,regional_market:{cities:prices,orders},logistics:{convoys:[team]}};
 const sites=Object.keys(products).map(id=>({id}));
 let reads=0;
 const ctx={active:sites,game:state,catalog:snapshot,realms:{paint(){},districts(){reads++;return {paths:['a','b','c']};}}};
 const input=JSON.stringify(ctx),survey=commerce.prepare(ctx);
 const lens=(topic,key,ja=false)=>commerce.project(survey,topic,key,ja);
 assert.deepEqual([...lens('resources','minerals').values],[['a','鐵材'],['b','鹽']]);
 assert.deepEqual([...lens('resources','iron',true).values],[['a','鉄材']]);
 assert.equal(lens('resources','workshop').values.get('a'),'農具');
 assert.deepEqual([...lens('resources','horses').values],[['b','馱馬 × 1'],['c','軍馬 × 3']]);
 assert.deepEqual([...lens('trade','stock').values],[['a',0],['b',2000]]);
 assert.deepEqual(lens('trade','border').routes,[{from:'b',to:'c'}]);
 const traffic=lens('trade','transit');
 assert.deepEqual(traffic.routes.map(r=>[r.path,r.amount,r.held]),[
  [['a','b'],340,false],[['b','c'],2,true],[['a','b','c'],2,false]]);
 const observed=commerce.prepare({...ctx,game:{...state,player:'observer'}});
 assert.equal(observed.traffic.length,5);
 assert.equal(observed.traffic.filter(r=>r.privateTrade).length,1);
 assert.equal(commerce.project(observed,'trade','buy',false).values.size,3);
 assert.equal(JSON.stringify(ctx),input);
 const panel=create(),host={dataset:{},querySelector:s=>s==='#map-topics'?bar:null};
 const next={...render,...ctx,stage:host};
 reads=0;
 panel.refresh(next);
 assert.equal(reads,0);
 select('trade');
 assert.equal(panel.label('a','甲'),'甲 16');
 select('resources');panel.language('ja');select('trade');
 assert.equal(reads,1);
 prices.a.buy=19;
 panel.refresh({...next,revision:2});
 assert.equal(reads,2);
 assert.equal(panel.label('a','甲'),'甲 19');
 panel.refresh({...next,revision:2,active:sites.slice(0,2)});
 assert.equal(reads,3);
 assert.equal(panel.label('c','丙'),'丙');
 console.log('Commerce: shared district cache, market access, horse classes, mixed freight, ownership, revisions and observer passed');
}

{
 const commerce=require('../game/map-commerce.js');
 const local={raw:['iron','timber'],crafts:['bow'],shipwright:true,horses:2,oxen:true,pony:true,product:'iron'};
 const sites=['gold_ore','iron_ore','well_salt'].map((kind,i)=>({kind,id:'id'+i,city:'a',
  pin:[10+i,20],name:['礦','鉱'],remaining:10,capacity:20,level:1,running:true,evidence:'region'}));
 const context={active:[{id:'a'}],game:{player:'han',cities:{a:{owner:'han'}},
  extension:{strategy_council:{industry:{stage:8}}}},catalog:{local_products:{a:local},
  mineral_sites:[...sites,{id:'outer',city:'b',kind:'sea_salt'}]}};
 const input=JSON.stringify(context),report=commerce.prepare(context);
 const filter=k=>commerce.project(report,'resources',k,false);
 assert.deepEqual(report.rows.get('a').local.raw,['timber']);
 assert.equal(filter('minerals').values.size,1);
 assert.deepEqual(filter('minerals').pins,sites);
 assert.deepEqual(filter('ores').pins,sites.slice(0,2));
 assert.deepEqual(filter('salts').pins,[sites[2]]);
 assert.equal(filter('salts').values.get('a'),'井');
 for(const [key,label] of [['herds','馱·牛'],['materials','木'],['crafts','造·連']]){
  assert.equal(filter(key).values.get('a'),label);
  assert.deepEqual(filter(key).pins,[]);
 }
 assert.equal(commerce.project(report,'resources','herds',true).values.get('a'),'駄·牛');
 assert.deepEqual(filter('gold_ore').pins,[sites[0]]);
 assert.deepEqual(filter('rock_salt').pins,[]);
 assert.equal(commerce.project(report,'trade','stock',true).pins.length,0);
 assert.equal(JSON.stringify(context),input);
 console.log('Mineral sites: three separate pins, one district, no hidden hosts or virtual iron');
}

{
 const commerce=require('../game/map-commerce.js');
 const cargo={node:'b',from:'a',to:'c',good:'grain',amount:2,step:1,elapsed:15,days:20,
  legs:[{city:'b',until:10},{city:'c',until:20,route:'bc',mode:'river'}]};
 const series={seller:'wu',buyer:'shu',source:'a',target:'c',amount:1,left:3,next:8,good:'grain'};
 const ctx={active:['a','b','c'].map(id=>({id})),catalog:{},game:{player:'shu',turn:6,
  cities:{a:{owner:'wu'},b:{owner:'shu'},c:{owner:'shu'}},extension:{strategy_council:{industry:{
   contracts:[series,{...series,left:0},{...series,buyer:'wei'}],
   orders:[{seller:'wu',buyer:'shu',reason:'storm',cargo:[cargo,{...cargo,step:2}]}]}}}}};
 const before=JSON.stringify(ctx);
 const report=commerce.prepare(ctx);
 assert.equal(JSON.stringify(ctx),before);
 assert.equal(report.traffic.length,1);
 const [route]=report.traffic;
 assert.deepEqual([route.progress,route.held,route.leg.mode,route.amount],[.5,true,'river',200]);
 assert.deepEqual(report.contracts,[{from:'a',to:'c',good:'grain',amount:100,months:3,due:2,held:false}]);
 cargo.elapsed=19;
 assert.equal(commerce.prepare(ctx).traffic[0].progress,.9);
 console.log('Trade overlay: own outstanding contracts, current leg progress, blocked cargo and grain units verified');
}

{
 const {siteOrder}=require('../game/map-commerce.js');
 const report={rows:new Map(['a','b','c','d'].map(k=>[k,{}]))};
 const game={player:'shu',cities:{a:{owner:'shu'},b:{owner:'shu'},c:{owner:'wu'},d:{owner:'neutral'}}};
 const order=(site,op='buy',n=3,home='a')=>siteOrder(report,game,site,home,'iron_ore',op,'2',n);
 assert.deepEqual(order('c'),['a','buy','iron_ore',{qty:'2',months:'3',peer:'c',origin:'c'}]);
 assert.equal(order('c','sell',12)[3].peer,'c');
 assert.equal(order('a','sell',1)[3].peer,'');
 assert.equal(order('b','buy',6)[3].peer,'b');
 for(const x of [order('b','sell'),order('d'),order('x'),order('c','buy',3,'c'),order('a','buy',9),order('c','move')])
  assert.equal(x,undefined);
 game.player='observer';
 assert.equal(order('c'),undefined);
 console.log('Trade pins: owned, internal, foreign, neutral, invalid terms and observer verified');
}
