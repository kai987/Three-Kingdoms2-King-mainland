'use strict';
const assert=require('node:assert/strict');
const {fronts}=require('../game/strategy.js');
const team={target:'jiangxia',grain:300,held:true};
const column={path:['chaisang','jiangxia'],elapsed:3,legs:[{days:12}]};
const grain={rows:[{id:'jiangxia',stock:80}],teams:[team,{...team,delivered:true},{...team,returning:true}]};
const army={cities:{jiangxia:{active:600}},columns:[column]};
const first=fronts(grain,army).get('jiangxia');
assert.equal(first.stock,80);
assert.equal(first.arrivals.length,2);
assert.equal(first.arrivals[0].days,9);
assert.equal(first.arrivals[1].halted,true);
team.held=false;
column.waiting=true;
const next=fronts(grain,army).get('jiangxia');
assert.equal(next.arrivals[0].days,null);
assert.equal(next.arrivals[1].halted,false);
assert.equal(grain.rows[0].arrivals,undefined);
console.log('Map 5.25: one projection, blocked, delivered, returning, fresh orders and marching days passed');

const {panels:{navy}}=require('../game/strategy.js');
const fleet={captain:1,hull:'tower',owner:'shu',hp:100,mission:'',order:'volley',formation:'line'};
const ctx={id:'jiangxia',city:id=>id,name:String,t:(tc,ja)=>tc,
 game:{player:'shu',cities:{jiangxia:{},nanjun:{owner:'wei'}},
  extension:{battle_rules_version:536,strategy_council:{fleets:{jiangxia:fleet}}}},
 catalog:{council:{hulls:{tower:[0,1,2,3,'river']},ports:{jiangxia:[{id:'run',mode:'river',target:'nanjun',hostile:true,
  weather:{wind:1,flow:-1,storm:0}}]}}}};
const host={querySelector:s=>({value:{'[name=job]':'blockade|run','[name=formation]':'wedge','[name=order]':'fire'}[s]})};
const snapshot=JSON.stringify(ctx);
assert.match(navy.render(ctx),/順風 · 逆流/);
assert.deepEqual(navy.order(ctx,'sail',host),{action:'sail',mission:'blockade',route:'run',formation:'wedge',order:'fire'});
assert.equal(JSON.stringify(ctx),snapshot);
fleet.mission='blockade';fleet.target='nanjun';fleet.remaining=1;
assert.match(navy.render(ctx),/更換部署/);
assert.deepEqual(navy.order(ctx,'maneuver',host),{action:'maneuver',formation:'wedge',order:'fire'});
ctx.game.extension.strategy_council.water_battles=[{turn:1,source:'jiangxia',owner:'shu',target:'nanjun',won:true,
 weather:{wind:1,flow:1,storm:0},formation:'linked',order:'board',stages:[2,1,0],taken:3}];
assert.match(navy.render(ctx),/我方船損 3/);
delete ctx.game.extension.battle_rules_version;
assert.doesNotMatch(navy.render(ctx),/水戰部署|我方船損/);
console.log('Map 5.36 naval orders, changes en route, phase report and old campaign controls passed');

// An enlisted child's stable ID must survive both selects, including leading zeroes.
{
 const {panels}=require('../game/strategy.js');
 const person='clerk-000047';
 const state={id:'a',catalog:{council:{ports:{a:[{id:'river',turns:2,target:'b'}]},hulls:{barge:[0,0,2200,16]}}},
  game:{extension:{operational_rules:{stage:24},strategy_council:{
   industry:{stage:8},fleets:{f1:{base:'a',hull:'barge'}}}}}};
 const values={policy:'guard',leader:person,commander:person,grain:'200',reserve:'0',
               lane0:'escort|river',cargo0:'137'};
 const controls={querySelector:s=>({value:values[s.split('"')[1]]}),
                 querySelectorAll:()=>[{value:'a'}]};
 assert.equal(panels.district.order(state,'district',controls).leader,person);
 const el={dataset:{ref:'f1'}};
 assert.equal(panels.navy.order(state,'captain',controls,el).actor,person);
 values.commander='520';
 assert.equal(panels.navy.order(state,'captain',controls,el).actor,520);
 assert.deepEqual(panels.navy.order(state,'sail',controls,el),
  {action:'industry',op:'ship',task:'sail',fleet:'f1',route:'river',mission:'escort',amount:137,shipment:{target:'b',provisions:32}});
 values.lane0='patrol|river';
 assert.equal('amount' in panels.navy.order(state,'sail',controls,el),false);
}

{
 const construction=require('../game/strategy.js').panels.construction;
 const year={hands:600,timber:2,tools:1,fee:45};
 const r={key:'huainan',title:['淮南屯田','淮南屯田'],city:'jiujiang',account:['屯田','屯田'],source:'鄧艾傳',
  phase:'complete',date:[243,1],crew:6000,turns:45,materials:year,fee:900,gold:1400,grain:13500,finish:45,
  effect:'land',water:{area:15,crop:12},gain:55,irrigation:{condition:50,annual:year,due:153,
   quote:{...year,gold:273},reaches:{jiujiang:{area:8,crop:6},hefei:{area:4,crop:3}},can_repair:true}};
 const render=id=>construction.render({id,t:a=>a,city:a=>a,catalog:{council:{construction:[r]}},game:{cities:{[id]:{gold:500,grain:900}}}});
 assert.match(render('jiujiang'),/現有效能.*50%.*可墾上限 \+8%.*data-order="repair:huainan"/);
 assert.match(render('hefei'),/受惠於 jiujiang.*耕地單產 \+3%/);
 assert.doesNotMatch(render('hefei'),/data-order="repair:/);
 assert.deepEqual(construction.order({},'repair:huainan'),{action:'repair_water',project:'huainan'});
 r.irrigation.paid=273;
 assert.match(render('jiujiang'),/修復已付 273 金/);
 assert.doesNotMatch(render('jiujiang'),/data-order="repair:/);
}

// The nine-turn projection supersedes static stock coverage and old shortfalls.
// Ignore foreign granaries and use the larger gap on a tied first deadline.
{
 const {firstShortage}=require('../game/strategy.js');
 const cities={a:{owner:'shu'},b:{owner:'shu'},c:{owner:'wu'},d:{owner:'shu'}};
 const forecast={
  a:{first:1,shortfall:900,demand:{first_uncovered:null,uncovered:0}},
  b:{first:4,shortfall:50},
  c:{first:0,shortfall:5000},
  d:{demand:{first_uncovered:4,uncovered:100}}
 };
 assert.deepEqual(firstShortage(cities,'shu',forecast),{id:'d',first:4,gap:100});
 forecast.b.first=0;
 assert.deepEqual(firstShortage(cities,'shu',forecast),{id:'b',first:0,gap:50});
 assert.equal(firstShortage(cities,'shu',{a:forecast.a}),null);
 assert.equal(firstShortage(cities,'shu',null),null);
}

// The dialog's original city is navigation context only. Keep the original
// identity types, especially a pending clerk paired with a numbered officer.
{
 const family=require('../game/strategy.js').panels.family;
 const values={first:'146',second:'clerk-000007',method:'internal','change-city':'anding',
  'bond-city':'xiapi','bond-a':'146','bond-b':'324'};
 const host={querySelector:s=>({value:values[s.slice(7,-2)]})};
 const ctx={id:'qiao',matches:new Map([['146',{key:146,city:'xiapi'}],['clerk-000007',{key:'clerk-000007',city:'qiao'}]]),
  catalog:{council:{families:{social:{cities:{xiapi:{ids:[146,324]}}}}}}};
 assert.deepEqual(family.order(ctx,'marry',host),{action:'marry',city:'xiapi',first:146,second:'clerk-000007'});
 values.method='seek';
 assert.deepEqual(family.order(ctx,'marry',host),{action:'marry',city:'xiapi',first:146,second:null});
 values.first='';
 assert.equal(family.order(ctx,'marry',host),undefined);
 assert.deepEqual(family.order(ctx,'family_change',host,{dataset:{pair:'3',op:'promote'}}),
  {action:'family_change',city:'anding',pair:3,op:'promote'});
 assert.deepEqual(family.order(ctx,'bond_action',host,{dataset:{op:'visit'}}),
  {action:'bond_action',city:'xiapi',first:146,second:324,op:'visit'});
}

// Recommendations use historical identities in either direction, never current spouse names.
{
 const {expectedTalent,historicalPartners,comparePartners}=require('../game/strategy.js');
 const matches=historicalPartners({people:[['a'],['b'],['c'],['d']],
  edges:[['w',0,1,'W'],['w',0,2,'L'],['p',0,3,'W'],['w',3,0,'H']]});
 assert.deepEqual([...matches.get('a').keys()],['b','d']);
 assert(matches.get('b').has('a'));
 assert(!matches.has('c'));
 assert.equal(historicalPartners(null).size,0);
 assert.equal(expectedTalent(null,85),expectedTalent(85,50));
 assert.equal(expectedTalent(1,1),5300);
 assert.equal(expectedTalent(100,100),166400);
 assert.equal(expectedTalent(30,85),128760);
 assert.equal(expectedTalent(85,85),145070);
 const list=[
  [false,102,50,1],[true,90,50,2],[false,103,50,5],
  [true,91,50,3],[false,102,51,9],[false,102,50,3]
 ].map(([spouse,total,bond,ageGap],id)=>({id,spouse,total,bond,ageGap}));
 assert.deepEqual(list.sort(comparePartners).map(r=>r.id),[3,1,2,4,0,5]);
}

{
 require('../game/lineage-data.js');
 const {historicalPartners,comparePartners}=require('../game/strategy.js');
 const data=globalThis.GameLineageData,index=historicalPartners(data);
 const dated=data.edges.filter(([kind,,,,,start])=>kind==='w'&&start);
 assert.equal(dated.length,63);
 for(const [key,husband,start] of [
  ['qiu','san14-candidate-0526',20601],['liu','san14-candidate-0521',17401],
  ['yuan','san14-candidate-0553',20101],['zhou','san14-candidate-0570',22501],
  ['donggui','historical-han-xian',19701]
 ])assert.equal(index.get('historical-lady-'+key).get(husband),start);
 // Yang Dao remains a historical reference without an active campaign slot.
 assert(!dated.some(([,a,b])=>[a,b].some(i=>data.people[i][0]==='historical-lady-cai')));
 for(const [,a,b,source,,date] of dated){
  assert.notEqual(source,'L');
  const x=data.people[a][0],y=data.people[b][0];
  assert.equal(index.get(x).get(y),date);
  assert.equal(index.get(y).get(x),date);
 }
 const rows=[{spouse:true,start:19607,total:450},{spouse:true,start:19410,total:300},
             {spouse:false,total:490},{spouse:true,total:470}];
 assert.deepEqual(rows.sort(comparePartners).map(p=>p.total),[300,450,470,490]);
}

{
 // Grain is shipped in lots of 100. Do not count a return, a held load, a
 // monthly order, an outgoing caravan or a non-grain shipment as relief.
 const {panels}=require('../game/strategy.js');
 const order=(id,amount,fields={})=>({id,source:'a',target:'b',seller:'x',buyer:'y',
  cargo:[{good:'grain',amount}],...fields});
 const orders=[order(1,30),order(2,13,{private:{}}),order(3,3),order(4,25,{returning:true}),
   order(5,18,{reason:'warehouse',wait:1}),order(6,22,{source:'b',target:'a'}),
   order(7,25,{cargo:[{good:'tea',amount:25}]})];
 const market={version:2};
 const game={cities:{b:{grain:0}},extension:{
  strategy_council:{industry:{orders,market,towns:{b:{auto:true}}}},
  grain_market:{b:{stock:123,capacity:456}},
  food:{stage:1,cities:{b:{meal:{},waste:0}}},taxation:{cities:{b:{flow:{}}}}
 }};
 const catalog={city_food:{b:{poultry:'chicken',normal:[],output:[],loss:[],held:[0,0]}}};
 const show=lang=>panels.food.render({game,catalog,id:'b',t:(...args)=>args[lang],city:k=>k});
 const zh=show(0),ja=show(1);
 assert.match(zh,/備荒在途 · 官倉／民市<\/th><td>3,000／1,300/);
 assert.match(zh,/受阻待運<\/th><td>1,800/);
 assert.match(ja,/備蓄輸送中 · 官倉／市<\/th><td>3,000／1,300/);
 assert.match(zh,/跨境購糧/);
 assert.match(ja,/民間市場へ/);
 market.version=1;
 orders.length=0;
 assert.doesNotMatch(show(0),/備荒在途/);
}
