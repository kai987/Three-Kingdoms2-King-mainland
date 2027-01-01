'use strict';
const assert=require('node:assert/strict');
const diplomacy=require('../game/diplomacy.js');
const orders=require('../game/order-confirm.js');
const exchange=require('../game/diplomatic-exchange.js');
function luminance(rgb){
 return .05+rgb.reduce((sum,v,i)=>sum+[.2126,.7152,.0722][i]*(v<=10?v/3294.6:((v/255+.055)/1.055)**2.4),0);
}
const rgb=n=>exchange.rateColor(n).match(/\d+/g).map(Number);
for(let n=0;n<=100;n++){
 const color=rgb(n);
 assert(luminance([248,235,200])/luminance(color)>=4.5);
 if(n<50)assert(color[0]>color[1]);
 if(n>50)assert(color[1]>color[0]);
 if(n<49||n>51)assert(luminance(color)<luminance(rgb(n<50?n+1:n-1)));
}

assert.deepEqual([0,10,15,19,20].map(n=>exchange.chance(n,n-19)),[0,0,50,90,100]);
assert.equal(exchange.chance(10,-5),25);
const land={a:{points:100,gold:120,grain:30,treasure:1},b:{points:40,gold:200,grain:60,treasure:2}};
assert.deepEqual(exchange.available(land,'a',{cities:[]},100),{gold:20,grain:30,treasure:1});
assert.deepEqual(exchange.available(land,'a',{cities:['a'],pool:true},100),{gold:200,grain:60,treasure:2});
assert.deepEqual(exchange.available(land,'a',{cities:[],pool:true},100),{gold:220,grain:90,treasure:3});
const guide=n=>exchange.guide(s=>s,n,{gold:20,grain:1000,treasure_points:5},land,[]);
assert.match(guide(100),/至少 1 城/);
assert.doesNotMatch(guide(101),/至少/);

async function test(){
 const view={game:{player:'shu',phase:'city',seed:2026,cities:{chengdu:{}}},catalog:{
  scenario_id:'test',factions:[{id:'wu',name:'孫權'}],diplomacy:{
   max_turns:72,can_command:true,
   cities:[{id:'chengdu',envoys:[{id:1,name:'諸葛亮',intellect:100,virtue:97}],limits:{gold:80,grain:200,treasure:3}}],
   targets:[{id:'wu',stage:'friendly',alliance:{historical:false,turns:8},
    actions:{goodwill:true,alliance:true,return_captives:true,request_attack:true,surrender:true},
    attack_cities:['xiangyang'],captives:[{id:'clerk-000001',name:'丁卓'}]}]
  }
 }};
 const target=view.catalog.diplomacy.targets[0];
 const i18n={locale:'zh-Hant',t:value=>value,apply(){}};
 let current,submissions=[],canSpend=true,release;
 const nodes=new Map(),listeners=new Map(),relations={open:false};
 const document={addEventListener:(event,callback)=>listeners.set(event,callback),
  removeEventListener:event=>listeners.delete(event)};
 const dialog={open:false,scrollTop:0,querySelector(selector){
  if(selector==='[data-diplomacy-dialog]')return current&&this.open?{}:null;
  if(selector==='[data-diplomacy-relations]')return relations;
  return nodes.get(selector.slice(1));
 }};
 const ui=diplomacy.create({document,dialog,i18n,getView:()=>view,
  cityName:id=>({chengdu:'成都',xiangyang:'襄陽'}[id]),
  commandBooks:{can:()=>canSpend,html:()=>'<p>books</p>'},
  openDialog(title,body,actions){
   current={title,body,actions};dialog.open=true;nodes.clear();
   for(const match of (body+actions).matchAll(/id="([^"]+)"([^>]*)>/g)){
    nodes.set(match[1],{disabled:/\bdisabled\b/.test(match[2]),value:'',focus(){}});
   }
  },
  command(kind,payload){submissions.push({kind,payload});return new Promise(resolve=>{release=resolve;});}
 });
 const element=id=>nodes.get('diplomacy-'+id);
 const select=(key,value)=>{const node=element(key);node.value=value;node.onchange();};
 const input=(key,value)=>{const node=element(key);node.value=value;node.oninput();return node;};
 const command=async expected=>{
  const request=element('submit').onclick();
  assert.deepEqual(submissions.at(-1),{kind:'diplomacy',payload:{city:'chengdu',envoy:1,target:'wu',...expected}});
  assert.equal(await element('submit').onclick(),false,'Only one submission while awaiting the engine');
  release(true);
  assert.equal(await request,true);
 };
 const sources=view.catalog.diplomacy.cities;
 const other={...sources[0],id:'xiangyang',available:{gold:6000,grain:100,treasure:7}};
 sources.push(other);
 assert(ui.canOpen());assert(ui.open());
 const stockOrder=()=>current.body.match(/id="diplomacy-city"[^>]*>(.*?)<\/select>/)[1];
 assert.match(stockOrder(),/襄陽 · 資金 6,000.*成都 · 資金 80/);
 select('resource','grain');
 assert.match(stockOrder(),/成都 · 兵糧 200.*襄陽 · 兵糧 100/);
 select('resource','treasure');
 assert.match(stockOrder(),/襄陽 · 寶物 7.*成都 · 寶物 3/);
 select('action','alliance');
 assert(!stockOrder().includes(' · '));
 assert.strictEqual(sources.pop(),other);
 select('action','goodwill');
 select('resource','gold');
 assert.match(current.body,/親善/);assert.match(current.body,/友好/);assert.match(current.body,/剩餘 8 旬/);
 assert.match(current.body,/諸葛亮 · 知 100 · 德 97/);assert.match(current.body,/交涉勢力/);
 select('resource','treasure');assert.equal(input('amount','999').value,'3');
 await command({action:'goodwill',resource:'treasure',amount:3});
 assert.match(current.body,/外交指令已執行/);

 view.catalog.diplomacy.version=2;
 view.catalog.cities=[{id:'chengdu',position:[22,33]},{id:'xiangyang',position:[87,46]}];
 view.game.cities.chengdu.owner='shu';
 view.game.cities.xiangyang={owner:'wu'};
 target.rates={surrender:0,commerce:100,passage:100,renounce:100,truce:100,trade:100,
  request_grain:{xiangyang:0},request_attack:{xiangyang:100}};
 view.catalog.diplomacy.cities[0].envoys[0].chances={50:{alliance:86,return_captives:100,goodwill:67}};
 target.score=50;target.stage='normal';target.agreements={passage:5};
 for(const action of ['passage','truce','commerce','renounce']){
  target.actions[action]=true;
  select('action',action);
  assert.match(current.body,/預計成功率 <strong>100%/);
  assert.match(current.body,/普通 50/);
  assert.match(current.body,/借道 5 旬/);
  assert.equal(current.body.match(/<circle [^>]*><title>/g).length,2);
  assert.equal(current.body.match(/<svg width="12"/g).length,6);
  await command({action});
 }
 select('action','alliance');assert.match(current.body,/預計成功率 <strong>86%/);
 assert.equal(input('duration','200').value,'72');
 await command({action:'alliance',duration:72});
 select('action','return_captives');assert.match(current.body,/丁卓/);
 await command({action:'return_captives',prisoner:'clerk-000001'});
 select('action','request_attack');assert.match(current.body,/襄陽/);
 await command({action:'request_attack',attack_city:'xiangyang'});
 view.catalog.diplomacy.grain_relief={xiangyang:{id:'xiangyang',amount:2400,zero_in:3}};
 target.actions.request_grain=true;
 target.grain_request_number=4;
 target.grain_request_friendly=false;
 assert(ui.open({aidCity:'xiangyang'}));
 assert.match(current.body,/襄陽 · 糧 2400/);
 assert.match(current.body,/預計成功率 <strong>0%.*遭拒絕/);
 assert.match(current.body,/第 4 次求援.*低於友好/);
 await command({action:'request_grain',aid_city:'xiangyang'});
 target.actions.trade=true;
 target.trade=[{city:'chengdu',partner_city:'xiangyang',direction:'buy',resource:'grain',size:1000,rate:11,maximum:4}];
 select('action','trade');
 assert.match(current.actions,/襄陽 · 買入 · 兵糧 1,000 ／ 11 金/);
 for(const lots of ['','1.5','-1','5']){
  input('lots',lots);
  assert(element('submit').disabled);
 }
 input('lots','3');
 assert.match(element('chance').innerHTML,/100%/);
 assert.match(nodes.get('trade-total').textContent,/3,000 ／ 33 金/);
 const purchase={action:'trade',resource:'grain',direction:'buy',batches:3,partner_city:'xiangyang',rate:11};
 assert.match(orders.quote(view,'diplomacy',{...purchase,city:'chengdu',target:'wu'},{
  books:{cost:()=>1},locale:'ja',cityName:key=>key==='chengdu'?'成都':'襄陽'
 }).message,/襄陽 · 購入兵糧 3000 ／ 33 金/);
 await command(purchase);
 assert.match(current.body,/成交.*襄陽.*3,000 ／ 33 金/);
 target.trade=[];
 select('action','trade');
 assert(element('submit').disabled);
 assert.match(current.body,/目前沒有可成交的報價/);
 select('action','surrender');assert.match(current.body,/預計成功率 <strong>0%.*遭拒絕/);await command({action:'surrender'});
 target.actions.surrender=false;
 const submitted=submissions.length;
 assert.equal(await element('submit').onclick(),false,'Recheck target eligibility before writing');
 canSpend=false;target.actions.surrender=true;
 assert.equal(await element('submit').onclick(),false,'Command books remain authoritative');
 assert.equal(submissions.length,submitted);

 i18n.locale='ja';relations.open=true;listeners.get('game-language-change')();
 assert.match(current.body,/残り 8 旬/);assert.match(current.body,/交渉相手/);
 target.alliance={historical:false,turns:null,defensive:true};
 listeners.get('game-language-change')();assert.match(current.body,/共同防衛同盟/);
 i18n.locale='zh-Hant';listeners.get('game-language-change')();assert.match(current.body,/共同防禦同盟/);
 i18n.locale='ja';listeners.get('game-language-change')();
 assert.match(current.actions,/降伏勧告/);assert.equal(relations.open,true);
 assert.match(orders.quote(view,'diplomacy',{city:'chengdu',action:'surrender'},{
  books:{cost:()=>1},locale:'ja',cityName:()=> '成都'
 }).message,/命令書1枚.*降伏勧告/);
 view.game.player='observer';
 assert(!ui.canOpen());assert(!ui.open());assert.equal(await element('submit').onclick(),false);
 ui.dispose();assert.equal(listeners.size,0);
 console.log('diplomacy UI: bilingual stage and alliance, eleven commands including trade and agreements, live eligibility and command-book guards passed');
}
test().catch(error=>{console.error(error);process.exitCode=1;});

// A sworn sibling may be the automatically selected spouse on either side of a treaty.
{
 const front={power:1000,enemies:[]};
 const realm={diplomacy:0,gap:0,war:0,own_front:front,other_front:front};
 const sworn={role:'sworn',standing:2,merit:0},heir={role:'heir',standing:9,merit:0};
 const own=exchange.political(realm,sworn,heir,50,zh=>zh);
 const other=exchange.political(realm,heir,sworn,50,(_,ja)=>ja);
 assert.match(own.line,/君主結義/);assert.equal(own.points,-7);
 assert.match(other.line,/君主の義兄弟/);assert.equal(other.points,7);
}
