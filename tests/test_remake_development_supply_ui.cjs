'use strict';
const assert=require('node:assert/strict');
globalThis.GameMarchSupply=require('../game/march-supply.js');
const supply=require('../game/battle-supply.js'),development=require('../game/city-development.js');
const view={catalog:{battle_supply_rules:{denominator:1000,officer_units:100,budget_days:30,limit:100000000}},game:{officers:{1:{troops:999},2:{troops:300}},cities:{home:{owner:'shu',grain:1000},stop:{owner:'shu'}}}};
const route={days:30,path:['home','stop','enemy'],routes:[{days:10},{days:20}]};
const before=JSON.stringify(view),q=supply.departure(view,view.game.cities.home,[1],route);
assert.equal(q.march_grain,11);assert.equal(q.battle_grain,33);assert.equal(q.total_grain,44);assert.equal(q.days_supported,30);
assert.equal(supply.departure(view,view.game.cities.home,[1],route,1e12).battle_grain,989);
assert.equal(supply.departure(view,view.game.cities.home,[1],route,-1).battle_grain,0);
assert.equal(supply.departure(view,{...view.game.cities.home,grain:12},[1],route).battle_grain,1);
assert.equal(JSON.stringify(view),before,'Draft estimates preserve campaign data');
const current=structuredClone(view);
current.catalog.battle_supply_rules.denominator=100;
const currentSource=current.game.cities.home;
assert.deepEqual(supply.departure(current,currentSource,[1],route),{
 march_grain:110,battle_grain:330,battle_grain_default:330,battle_grain_max:890,
 total_grain:440,daily_grain:11,days_supported:30,
});
assert.equal(supply.departure(current,{...currentSource,grain:120},[1],route).battle_grain,10);
assert.equal(development.summary(view,'home'),'');
view.catalog.city_development={cities:{home:{land:150,industry:150,population:50000,governance:70,eligible_actors:[1],actor_quotes:{1:{develop_land:{gold_min:18,gold_max:26,gain_min:17,gain_max:42,governance_gain_min:1,governance_gain_max:2,eligible:true}}}}}};
assert(development.summary(view,'home').includes('150'));assert(development.summary(view,'home').includes('data-l10n-native="ja"'));
assert(development.summary(view,'home','ja').includes('統治度'));
assert(!development.summary(view,'home','ja').includes(' / 1999999'));
assert.equal(development.quote(view,'home',2,'develop_land'),null,'Never invent a quote for a missing actor');
const listeners=new Map(),elements=new Map();let busy=false,preview=false,submitted=0,resolve;
view.revision=1;view.catalog.scenario_id='test';view.catalog.names={1:'<bad>'};Object.assign(view.game,{player:'shu',seed:7,turn:1,phase:'city'});view.game.cities.home.gold=100;
globalThis.document={addEventListener:(k,f)=>listeners.set(k,f),removeEventListener:k=>listeners.delete(k)};
globalThis.GameFacilities=require('../game/facilities.js');globalThis.GameCommandBooks={can:()=>true,html:()=>'<p>1</p>'};
const dialog={open:false,html:'',querySelector(selector){if(selector==='[data-development-dialog]')return this.html.includes('data-development-dialog')?{}:null;return elements.get(selector)||null;}};
const i18n={locale:'zh-Hant',t:v=>v,apply(){}};
const ui=development.create({getView:()=>view,cityName:()=> '成都',dialog,i18n,isBusy:()=>busy,isPreview:()=>preview,
 openDialog(title,body,footer){dialog.open=true;dialog.html=body+footer;elements.clear();for(const match of dialog.html.matchAll(/id="([^"]+)"/g))elements.set('#'+match[1],{disabled:false});},
 command:async()=>{submitted++;return new Promise(done=>{resolve=done;});}});
(async()=>{
 ui.open('home');assert(dialog.html.includes('&lt;bad&gt;'));assert(!dialog.html.includes('<bad>'));
 const handler=elements.get('#development-confirm').onclick;
 for(const state of ['busy','preview','phase','owner','funds','actor']){
  busy=state==='busy';preview=state==='preview';view.game.phase=state==='phase'?'ai':'city';view.game.cities.home.owner=state==='owner'?'wei':'shu';view.game.cities.home.gold=state==='funds'?0:100;view.catalog.city_development.cities.home.eligible_actors=state==='actor'?[]:[1];
  await handler();assert.equal(submitted,0,state+' blocks stale UI submissions');
 }
 busy=preview=false;view.game.phase='city';view.game.cities.home.owner='shu';view.game.cities.home.gold=100;view.catalog.city_development.cities.home.eligible_actors=[1];
 ui.open('home');const click=elements.get('#development-confirm').onclick,pending=click();await click();assert.equal(submitted,1,'Double clicks cannot submit twice');
 dialog.open=false;resolve(true);await pending;assert.equal(dialog.open,false,'Async completion never reopens a closed modal');
 ui.open('home');const stale=elements.get('#development-confirm').onclick;view.game.turn++;await stale();assert.equal(submitted,1,'An old turn cannot submit');
 ui.dispose();assert(!listeners.has('game-language-change'));
 console.log('development and battle supply UI: segmented quotes, clamp/max, pure reads, bilingual stats, escaped labels, actor quotes, stale and pending guards passed');
})().catch(error=>{console.error(error);process.exitCode=1;});

{
 const grain={land_stage:1,population_multiplier:1,land_multiplier:1,
  farming:{natural:1015,total:1042,kind:'military',level:1,active:true,office:'軍屯主將',
   officer:'<馬騰>',example:'piling',duty:{garrison:1500,workers:1200,relief:300,alarm:false}}};
 const display=development.agriculture(grain);
 assert.match(display,/data-agriculture-workers>1200/);
 assert.match(display,/data-agriculture-relief>300/);
 assert.match(display,/陳表與吳郡都尉顧承/);
 assert.match(display,/新都都尉の陳表/);
 assert.ok(!display.includes('<馬騰>'));
 assert.match(display,/軍屯主将/);
 const lease=development.agriculture({...grain,farming:{natural:1015,total:1033,kind:'civil_private',
  level:2,active:true,office:'典農校尉',teams:20,tenths:5,example:'loulan',
  split:{ordinary:5640,harvest:205,public:102,retained:103}}});
 for(const text of ['楼蘭の西域長史','樓蘭的西域長史','data-agriculture-tenants>20屯 · 1000人',
    'data-agriculture-share>50% · 50%','data-agriculture-public>102','data-agriculture-retained>103']){
  assert.ok(lease.includes(text),text);
 }
 assert.ok(!lease.includes('data-agriculture-workers'));
 const ox=development.agriculture({...grain,farming:{natural:1000,total:1000,
  oxen:{district:'nanzhong',local:18,total:20,sources:[['<外城>',2]]}}});
 assert.match(ox,/李恢在南中/);
 assert.match(ox,/官牛の供給力 20/);
 assert.match(ox,/&lt;外城&gt; 2/);
 assert.ok(!ox.includes('<外城>'));
 grain.farming.duty={garrison:1500,workers:300,relief:1200,alarm:true};
 assert.match(development.agriculture(grain),/迎撃<\/dt><dd data-agriculture-relief>1200/);
}
