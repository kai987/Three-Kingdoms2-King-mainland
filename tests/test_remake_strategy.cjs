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
