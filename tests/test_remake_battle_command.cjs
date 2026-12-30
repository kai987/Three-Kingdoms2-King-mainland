'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const {createJsonClient} = require('../game/march-worker.js');
const ui = require('../game/siege-ui.js');

function expected(a,b) {
 const attack=700+6*(a.leadership??50), defence=700+6*(b.leadership??50);
 const morale=Math.min(110,Math.max(80,100+Math.floor((a.morale-70)/3)));
 let sum=0;
 for(let i=90;i<=110;i++){
  const base=Math.max(1,Math.floor(a.troops*32*3*i/40000));
  const trained=Math.max(1,Math.floor(base*morale*a.spirit/10000));
  const raw=Math.round(trained*attack*(a.counter??1000)/(defence*1000));
  const loss=Math.max(1,Math.min(b.troops,raw));
  sum+=b.guarded?Math.max(1,Math.floor(loss/2)):loss;
 }
 return sum/21;
}
(async()=>{
 const {instance}=await WebAssembly.instantiate(fs.readFileSync('game/wasm/march_core.wasm'),{});
 const call=createJsonClient(instance);
 const unit={troops:911,martial:50,morale:70,spirit:100,guarded:false,stunned:false};
 const request=(a,b)=>call({op:'tactical_candidates',friends:[a],enemies:[b],enemy_rank:[0],damage_percent:32})[0];
 let cases=0;
 for(const leadership of [undefined,1,50,60,96,100]){
  for(const level of [1,50,89,100]) for(const guarded of [false,true]){
   const a={...unit,leadership,guarded,morale:58,spirit:93,martial:98};
   const b={...unit,leadership:level,morale:94,troops:672,counter:1117};
   const result=request(a,b);
   assert.equal(result.out[0],expected(a,b));
   assert.equal(result.incoming[0],expected(b,a));
   assert.deepEqual(request({...a,martial:20},b),result);
   cases++;
  }
 }
 for (const invalid of [{leadership:0},{leadership:101},{counter:1151},{counter:852}])
  assert.throws(()=>request({...unit,...invalid},unit));
 const siege={schema:'tk2-siege-v1',mode:'siege',actor:1,target:2,stage:'formation',units:[],works:{gate:12}};
 const view={game:{battle:{attackers:[{id:1}],defenders:[{id:2}],extended:{siege,support:{}}}},
  catalog:{battle_tactical:{command_panels:{1:{leadership:50,power:1000},2:{leadership:96,power:1276,governor:3,counter:1150,resistance:1300}}}}};
 for(const locale of ['zh-Hant','ja']){
  const game=ui.create({getView:()=>view,name:i=>i===3?'<太守>':'將',i18n:{locale,t:t=>t}});
  const html=game.armies();
  assert(html.includes('100%') && html.includes('127.6%') && html.includes('115%') && html.includes('130%'));
  assert(html.includes('&lt;太守&gt;') && html.includes(locale==='ja'?'反撃':'反擊'));
 }
 console.log('WASM',cases,'pairs, both directions, bounds, martial independence and two governor panel locales passed');
})().catch(err=>{console.error(err);process.exitCode=1;});
