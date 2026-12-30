'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const api=require('../game/siege-ui.js');
const land=require('../game/battle-land.js');
const log=[],noop=()=>{};
const g=new Proxy({createLinearGradient:()=>({addColorStop:noop}),createRadialGradient:()=>({addColorStop:noop}),
 globalAlpha:1,canvas:{},drawImage:(...args)=>log.push(args[0]),fillText:x=>log.push(x)},{
 get:(o,k)=>k in o?o[k]:noop
});
let builds=0;
const window={innerWidth:960,GameBattleLand:{...land,sheet(){builds++;return g;}}};
for(const mod of ['companies','encounter','castle']){
 const file=require.resolve('../game/battle-'+mod+'.js');
 vm.runInNewContext(fs.readFileSync(file,'utf8'),{window},{filename:file});
}
const E=window.GameBattleEncounter,A=window.GameBattleCastle;
function piece(id,kind,x,y){
 return {id,kind,x,y,side:id.startsWith('a')?'attackers':'defenders',troops:kind==='general'?0:100,health:100,withdrawn:false};
}
const units=[piece('a0','general',1,3),piece('a1','archer',3,3),piece('a2','infantry',4,4),piece('a3','cavalry',4,6),piece('d1','infantry',8,3),piece('d0','general',13,5)];
const row={schema:'tk2-siege-v1',mode:'field',actor:1,target:2,stage:'orders',round:1,units,
 ground:{attackers:[2,false],defenders:[0,false]},piece_orders:{attackers:{a0:'advance',a1:'advance',a2:'advance',a3:'advance'}},
 orders:{attackers:Object.fromEntries(api.KINDS.map(k=>[k,'advance']))}};
const battle={id:'test',attacker:'shu',defender:'wei',attackers:[{id:1}],defenders:[{id:2}],extended:{siege:row},log:[]};
const view={game:{battle,phase:'battle',player:'shu'}},sent=[];
const ui=api.create({getView:()=>view,refresh:noop,command:async(k,args)=>{sent.push([k,args]);return true;}});
const button={},quick={},advance={},close={};
function choose(value){
 button.dataset={companyPlan:value};
 ui.bind({querySelector:()=>null,querySelectorAll:k=>k==='[data-company-plan]'?[button]:[]});
 button.onclick();
}
const [x,y]=E.project(3,3);
for(const width of [364,708]){
 const scale=width/496;
 assert.equal(E.pick(row,'attackers',x*scale/scale,(y-5)*scale/scale),'a1');
 assert.equal(E.pick(row,'defenders',x,y),null);
}
assert.equal(E.sight(row,units[1],'advance').some(t=>t.target),false);
assert.deepEqual(Array.from(E.sight(row,units[1],'volley').filter(t=>t.target),t=>t.x),[8]);
units[2].x=6;units[2].y=3;
assert.equal(E.sight(row,units[1],'volley').some(t=>t.target),false);
units[2].x=4;units[2].y=4;
const opts={battle,leaders:{attackers:'劉',defenders:'曹'},own:'attackers',castle:A.paint};
const art={valley:{},basin:{},works:{},companies:{},terrain:{}};
const before=JSON.stringify(view);
choose('line');
assert.deepEqual(ui.state().pieceOrders,{a0:'wait',a1:'volley',a2:'brace',a3:'pursue'});
ui.pick('a1');
assert.match(ui.quick(),/data-company-command/);
assert.match(ui.controls(),/列槍/);
opts.orders=ui.state().pieceOrders;opts.selected='a1';
E.paint(g,art,row,opts);
const first=builds;
E.paint(g,art,row,opts);
assert.equal(builds,first);
assert.ok(log.includes('射'));
assert.equal(JSON.stringify(view),before);
assert.equal(sent.length,0);
ui.reset();
row.mode='siege';row.fort=2;
row.works={fort:'defenders',capacity:12,gate:12,engine:'stone',moat:true,opened:false,grade:2};
choose('gate');
const draft=ui.state().pieceOrders;
assert.deepEqual(draft,{a0:'wait',a1:'volley',a2:'engineer',a3:'engineer'});
ui.pick('a1');
assert.match(ui.quick(),/value="engineer" disabled/);
ui.bindQuick({querySelector:k=>({'[data-company-command]':quick,'[data-company-step]':advance,'[data-company-close]':close})[k]});
quick.value='wait';quick.onchange();
assert.equal(ui.state().pieceOrders.a1,'wait');
for(const mirrored of [true,false])for(const engine of ['ram','stone','ladder']){
 const w={...row.works,engine,fort:mirrored?'attackers':'defenders'};
 E.paint(g,art,{...row,works:w},{...opts,mirrored,orders:draft});
 A.gateStrike(g,w,mirrored,.3);A.gateStrike(g,w,mirrored,.74);
 E.paint(g,art,{...row,works:{...w,gate:0,opened:true}},{...opts,mirrored});
}
assert.ok(log.includes('城門 12 / 12'));
assert.ok(log.includes('兩翼已通'));
(async()=>{
 await advance.onclick();
 assert.deepEqual(sent.map(r=>r[0]),['siege_orders','siege_step']);
 assert.deepEqual(sent[0][1].piece_orders,{...draft,a1:'wait'});
 row.works.opened=true;
 assert.equal(ui.state().pieceOrders.a2,'advance');
 assert.doesNotMatch(ui.controls(),/value="engineer"/);
 console.log('Company controls, two projection scales, sight blockers, field reuse, six castle layouts, quick orders and gate transition passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
