/* Verify the shipped UI categorizes runtime entry, not an opening placement plan. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),{spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'),source=fs.readFileSync(path.join(root,'game/app.js'),'utf8');
const options=[],choices=[],listeners=[];
const context={GameI18n:{locale:'zh-Hant',t:value=>value},document:{addEventListener:(...row)=>listeners.push(row),querySelectorAll:selector=>selector.includes('data-library-choice')?choices:options}};
vm.createContext(context);
vm.runInContext(source.match(/^const escapeHtml=.*$/m)[0]+'\nglobalThis.escapeHtml=escapeHtml;',context);
vm.runInContext(source.slice(source.indexOf('// Classify actual runtime entry'),source.indexOf('function personStatus(p)')),context);
// The status feeds both the text sort key and an escaped table cell.
context.cityName=()=> '鄴';
context.view={game:{year:204}};
context.missionAway=plan=>!!plan;
context.battlePlain=(tc,ja)=>context.GameI18n.locale==='ja'?ja:tc;
vm.runInContext(source.slice(source.indexOf('function personStatus(p)'),source.indexOf('const libraryColumns=')),context);
for(const [person,tc,ja] of [
 [{year_state:'uncommissioned'},'未入仕 · 鄴','未仕官 · 鄴'],
 [{prisoner:{city:'wei'}},'俘虜 · 鄴','捕虜 · 鄴'],
 [{retirement_reason:'whereabouts_unknown'},'下落不明','消息不明'],
 [{era_assignment:{appearance_plan:true}},'出使中','使節として派遣中']
]){
 for(const [language,label] of [['ja',ja],['zh-Hant',tc]]){
  context.GameI18n.locale=language;
  assert.equal(context.personStatus({missing:[],...person}),label);
 }
}
const status=p=>context.libraryEntryStatus({missing:[],alive:null,year_state:'available',...p});
assert.equal(status({alive:true,faction:'wei',year_state:'dead',era_assignment:{status:'pending_history'}}),'serving');
assert.equal(status({alive:true,faction:null,location:'henan',era_assignment:{status:'serving'}}),'free');
const prisoner={alive:true,faction:null,prisoner:{city:'henan'},missing:[]};
assert.equal(status(prisoner),'captive');
assert(!context.libraryFilterMatches(prisoner,'free'));
assert(!context.libraryFilterMatches(prisoner,'unentered'));
assert.equal(status({alive:false,faction:'wei',era_assignment:{status:'serving'}}),'retired');
assert.equal(status({year_state:'not_born',era_assignment:{status:'pending_history'}}),'not_born');
assert.equal(status({year_state:'not_appeared',era_assignment:{status:'serving'}}),'not_appeared');
assert.equal(status({year_state:'death_year_review'}),'death_review');
assert.equal(status({year_state:'death_year_review',era_assignment:{status:'pending_capacity',death_year_resolved:true}}),'pending_capacity');
assert.equal(status({era_assignment:{status:'serving',city:'henan',faction:'wei'}}),'unentered');
assert.equal(status({era_assignment:{status:'free',city:'henan'}}),'unentered');
assert(context.libraryPlacementFilter({missing:['virtue'],alive:null,year_state:'available'},'entry:unentered'));
assert.equal(listeners[0][0],'game-language-change');
choices.push({dataset:{libraryChoice:'own',l10nNative:'zh-Hant'},textContent:''});
const menu=context.libraryEntryOptions('wei');
assert.deepEqual([...menu.matchAll(/value="([^"]+)"/g)].map(row=>row[1]),['own','serving','free','uncommissioned','unentered','retired']);
for(const removed of ['ready','rated','default60','available','missing','pending_history','pending_capacity','pending_faction'])assert(!menu.includes(`value="${removed}"`));
assert(context.libraryEntryOptions().includes('disabled'));assert(!menu.includes('disabled'));
const serving={missing:[],alive:true,faction:'wei',year_state:'available'},free={...serving,faction:null},enemy={...serving,faction:'wu'},future={...serving,alive:null,year_state:'not_born'};
assert(context.libraryFilterMatches(serving,'own','wei'));assert(!context.libraryFilterMatches(enemy,'own','wei'));assert(!context.libraryFilterMatches(free,'own','wei'));assert(!context.libraryFilterMatches(future,'own','wei'));assert(!context.libraryFilterMatches(serving,'own',null));
assert(context.libraryFilterMatches(enemy,'serving'));assert(context.libraryFilterMatches(free,'free'));assert(context.libraryFilterMatches(future,'unentered'));assert(!context.libraryFilterMatches(future,'free'));assert(!context.libraryFilterMatches(serving,'retired'));
options.push({dataset:{libraryEntry:'pending_history',l10nNative:'zh-Hant'},textContent:''});
context.GameI18n.locale='ja';context.refreshLibraryEntryLabels();
assert.equal(options[0].textContent,'所属未確定');assert.equal(choices[0].textContent,'自勢力の武将');assert.equal(options[0].dataset.l10nNative,'ja');
context.GameI18n.locale='zh-Hant';context.refreshLibraryEntryLabels();assert.equal(options[0].textContent,'歸屬待考');assert.equal(choices[0].textContent,'我方勢力武將');
context.sourceEvidence=(tc,ja)=>tc+ja;
vm.runInContext(source.slice(source.indexOf('function virtueDescription('),source.indexOf('function showPerson(')),context);
const charisma=context.virtueDescription({virtue:94,virtue_design:{status:'san14_charisma'}});
assert(charisma.includes('德94 · 《三国志14》魅力转换'));assert(charisma.includes('徳94は『三国志14』の魅力'));assert(!charisma.includes('ROM'));
const fallback=context.virtueDescription({virtue:60,virtue_design:{status:'configured_default'}});
assert(fallback.includes('没有可对应的《三国志14》魅力资料'));assert(fallback.includes('対応する『三国志14』の魅力資料がない'));assert(!fallback.includes('四维'));
assert(context.virtueDescription({virtue:86,virtue_design:{status:'verified_original'}}).includes('来源资料尚未载入'),'A retained old ROM record must not silently claim current virtue provenance');
context.GameOfficerChoices=require('../game/officer-choice.js');context.isRuler=id=>id===7;
const person={id:7,person_id:'source-person',health_max:80,affinity:0,initialization:{health:66,default_loyalty:80,source_loyalty:{value:98,display:'98',source_faction_label:'袁紹',faction_ids:['yuan_shao']}}};
const before=JSON.stringify(person),initial=context.initialStatDescription(person,{health:52,loyalty:100});
assert.equal(JSON.stringify(person),before,'Rendering source metadata must not reset current or initial stats');
for(const value of ['data-locale-only="zh-Hant"','data-locale-only="ja"','data-initial-health="66"','data-health-maximum="80"','data-current-health>52<','data-current-loyalty>--<','data-source-loyalty>98<','袁紹'])assert(initial.includes(value),value);
assert(initial.includes('不代表原版最大體力'));assert(initial.includes('原作の最大体力を表す値ではありません'));
assert(initial.includes('同勢力移動及讀檔不會重置'));assert(initial.includes('同勢力内の移動とロードでは体力・忠誠を初期化しません'));
assert(context.initialStatDescription({...person,id:8},{health:52,loyalty:100}).includes('data-current-loyalty>100<'),'Ordinary loyalty100 must stay numeric');
const legacy=context.initialStatDescription({...person,health_max:93,initialization:null},null);
assert(legacy.includes('data-initial-health="93"')&&legacy.includes('採本作初始值93'));
const defaultInitial=context.initialStatDescription({...person,initialization:{health:80,default_loyalty:80,source_loyalty:null}},null);
assert(defaultInitial.includes('採本作初始值80'));assert(defaultInitial.includes('本作の初期値80'));assert(!defaultInitial.includes('data-current-health'));assert(!defaultInitial.includes('data-source-loyalty'));
const escaped=context.initialStatDescription({...person,person_id:'"><img src=x>',initialization:{...person.initialization,source_loyalty:{...person.initialization.source_loyalty,display:'<script>bad</script>',source_faction_label:'"><img src=x>'}}},null);
assert(!escaped.includes('<script>'));assert(!escaped.includes('<img'));assert(escaped.includes('&lt;script&gt;'));assert(escaped.includes('&quot;&gt;&lt;img'));
const python=spawnSync(process.env.PYTHON||'python3',['-B','-c',`
import json,sys
from copy import deepcopy
from pathlib import Path
sys.path.insert(0,'source')
from remake.campaign import Campaign,Catalog
from remake.officers import appearance_values
rows=[]
for date,side in [('217-07','wu'),('191-10','wei'),('201-05','wei')]:
    game=Campaign(Catalog(Path('game/data/campaigns')/(date+'.json')))
    game.state=game._new(side,2026)
    game.validate(game.state)
    rows.append(dict(date=date,library=game._expanded_catalog_view(game.state)['library'],leaders=game.state.extension['leaders']))
later=Campaign(Catalog(Path('game/data/campaigns/238-01.json')))
later.state=later._new('gongsun',2026)
later.validate(later.state)
wang=later.state.officers[1044]
initial=later.catalog.by_id[1044]['initialization']
profile=later.catalog.profiles[1044]
contexts={key:appearance_values(profile,initial,faction_id=owner)['loyalty']
          for key,owner in [('free',None),('gongsun','gongsun'),('yuan_shao','yuan_shao')]}
explicit=deepcopy(initial)
explicit['source_loyalty']['faction_ids']=['gongsun']
rows[0]['wang_jian']=dict(person_id=wang.person_id,health=wang.health,loyalty=wang.loyalty,
    weapon_id=wang.weapon_id,armor_id=wang.armor_id,health_max=wang.profile.health_max,context_loyalty=contexts,
    explicit_match=appearance_values(profile,explicit,faction_id='gongsun')['loyalty'],
    explicit_other=appearance_values(profile,explicit,faction_id='wei')['loyalty'],
    ruler=appearance_values(profile,initial,faction_id='gongsun',is_ruler=True)['loyalty'])
print(json.dumps(rows,ensure_ascii=False))
`],{cwd:root,encoding:'utf8',maxBuffer:16*1024*1024,env:{...process.env,MARCH_CORE_BACKEND:'python',PYTHONDONTWRITEBYTECODE:'1'}});
if(python.status!==0)throw new Error(python.stderr||'Runtime fixture generation failed');
const rows=JSON.parse(python.stdout);
for(const row of rows){
 const before=JSON.stringify(row.library),counts=JSON.parse(JSON.stringify(context.libraryEntryCounts(row.library)));
 assert.equal(Object.values(counts).reduce((a,b)=>a+b,0),1083,'Every identity must be counted exactly once');
 assert.equal(JSON.stringify(row.library),before,'Classification must not mutate the library');
 const serving=row.library.filter(p=>p.alive===true&&p.faction!==null).length,free=row.library.filter(p=>p.alive===true&&p.faction===null&&p.year_state!=='uncommissioned').length;
 const waiting=row.library.filter(p=>p.year_state==='uncommissioned');
 assert.equal(counts.uncommissioned,waiting.length);
 for(const p of waiting){
  assert(context.libraryFilterMatches(p,'uncommissioned'));
  assert(!context.libraryFilterMatches(p,'free'));assert(!context.libraryFilterMatches(p,'unentered'));
  assert.equal(p.debut,p.birth+13);assert.equal(p.service,p.birth+15);
 }
 assert.equal(counts.serving,serving);assert.equal(counts.free,free);
 const [year,month]=row.date.split('-').map(Number),summary=context.libraryEntrySummary(row.library,{year,month});
 assert(summary.includes('data-locale-only="zh-Hant"'));assert(summary.includes('data-locale-only="ja"'));assert(summary.includes(`已登場 ${serving+free+waiting.length}／總庫 1083`));
 assert.equal(counts.pending_history,0);assert.equal(counts.pending_capacity,0);assert.equal(counts.pending_faction,0);
 const wang=row.library.find(p=>p.person_id==='historical-wang-jian-liaodong');
 assert.equal(wang.id,1044);assert.equal(wang.health_max,80);assert.equal(wang.initialization.health,42);
 assert.equal(wang.initialization.source_loyalty.value,59);
 assert.equal(wang.initialization.source_loyalty.source_row_id,'cnblogs-line-0229');
 assert.deepEqual(wang.initialization.source_loyalty.faction_ids,[],'袁紹右側空城 is a location hint, never a faction loyalty context');
 const wangHasAppeared=row.date!=='191-10';
 assert.equal(wang.year_state,wangHasAppeared?'available':'not_appeared');
 assert.equal(wang.alive,wangHasAppeared?true:null);
 assert.equal(wang.era_assignment.appearance_plan.status,wangHasAppeared?'free':'future_free');
 assert.deepEqual(wang.era_assignment.appearance_plan.start,[200,1]);
 assert.equal(context.libraryFilterMatches(wang,'unentered'),!wangHasAppeared);
 assert.equal(context.libraryFilterMatches(wang,'free'),wangHasAppeared);
 assert(!context.libraryFilterMatches(wang,'serving'));assert(!context.libraryFilterMatches(wang,'own','gongsun'));
 const xiu=row.library.find(p=>p.person_id==='historical-gongsun-xiu');
 assert.equal(xiu.id,1047);assert.equal(xiu.year_state,'not_born');
 assert(context.libraryFilterMatches(xiu,'unentered'));assert(!context.libraryFilterMatches(xiu,'free'));
 if(row.date==='217-07'){
  assert.equal(counts.serving,375);assert.equal(counts.free,67);
  for(const pid of ['historical-xue-yong','historical-yuan-chen','historical-liu-yan-shu']){
   const retainer=row.library.find(p=>p.person_id===pid);
   assert.equal(context.libraryEntryStatus(retainer),'serving');
   assert(context.libraryFilterMatches(retainer,'own','shu'));
  }
  const current=row.wang_jian;
  assert.equal(current.person_id,'historical-wang-jian-liaodong');
  assert.equal(current.health,42);assert.equal(current.health_max,80);
  assert.equal(current.weapon_id,1);assert.equal(current.armor_id,0,'Source0229 starts with 飛剣／綸巾');
  assert.equal(current.loyalty,80);assert.deepEqual(current.context_loyalty,{free:0,gongsun:80,yuan_shao:80});
  assert.equal(current.explicit_match,59);assert.equal(current.explicit_other,80);assert.equal(current.ruler,100);
  const healthText=context.initialStatDescription(wang,current);
  assert(healthText.includes('data-initial-health="42"'));assert(healthText.includes('data-current-health>42<'));
  assert(healthText.includes('data-current-loyalty>80<'));assert(healthText.includes('data-source-loyalty>59<'));
  const sun=row.library.find(p=>p.person_id==='historical-sun-kang');
  assert.equal(sun.alive,true);assert.equal(sun.faction,'wei');assert(context.libraryFilterMatches(sun,'serving'));
  const kang=row.library.find(p=>p.person_id==='san14-candidate-0264');
  const gong=row.library.find(p=>p.person_id==='san14-candidate-0263');
  const zhao=row.library.find(p=>p.person_id==='san14-candidate-0654');
  assert.equal(kang.id,263);assert.equal(kang.alive,true);assert.equal(kang.year_state,'available');assert.equal(kang.faction,'gongsun');
  assert.equal(row.leaders.gongsun,kang.id);assert.equal(context.libraryEntryStatus(kang),'serving');
  assert(context.libraryFilterMatches(kang,'own','gongsun'));assert(!context.libraryFilterMatches(kang,'free'));
  assert(!context.libraryFilterMatches(kang,'unentered'));
  assert.equal(gong.id,262);assert.equal(gong.alive,true);assert.equal(gong.faction,'gongsun');
  assert.notEqual(row.leaders.gongsun,gong.id);
  assert.equal(zhao.id,653);assert.equal(zhao.alive,true);assert.equal(zhao.year_state,'available');assert.equal(zhao.faction,null);assert.equal(zhao.location,'guiyang');
  assert.equal(context.libraryEntryStatus(zhao),'free');assert(context.libraryFilterMatches(zhao,'free'));
  assert(!context.libraryFilterMatches(zhao,'own','shu'));assert(!context.libraryFilterMatches(zhao,'serving'));
  assert(!context.libraryFilterMatches(zhao,'unentered'));
 }
 if(row.date==='191-10'){
  assert.equal(counts.serving,315);assert.equal(counts.free,106);
  const zhaoChong=row.library.find(p=>p.person_id==='historical-zhao-chong');
  assert.equal(zhaoChong.id,1031);assert.equal(zhaoChong.faction,'zhang_miao');assert.equal(zhaoChong.alive,true);
  assert(context.libraryFilterMatches(zhaoChong,'own','zhang_miao'));
  const sun=row.library.find(p=>p.person_id==='historical-sun-kang');
  assert.equal(sun.year_state,'available');assert.equal(sun.alive,true);
  assert.equal(sun.era_assignment.appearance_plan.status,'free');
  assert.deepEqual(sun.era_assignment.appearance_plan.start,[170,1]);
  assert(context.libraryFilterMatches(sun,'free'));assert(!context.libraryFilterMatches(sun,'serving'));
 }
 if(row.date==='201-05'){
  assert.equal(counts.serving,308);assert.equal(counts.free,136);
  const xiahou=row.library.find(p=>p.person_id==='historical-xiahou-bo');
  assert.equal(xiahou.alive,null);
  assert(!context.libraryFilterMatches(xiahou,'serving'));
  const zhaoChong=row.library.find(p=>p.person_id==='historical-zhao-chong');
  assert.equal(zhaoChong.alive,true);assert.equal(zhaoChong.faction,null);assert.equal(zhaoChong.location,'chenliu');
  assert(context.libraryFilterMatches(zhaoChong,'free'));assert(!context.libraryFilterMatches(zhaoChong,'own','zhang_miao'));
  assert.equal(row.library.filter(p=>context.libraryPlacementFilter(p,'entry:pending_capacity')).length,0);
 }
}
assert(context.libraryEntrySummary([],null).includes('尚未開始戰役'));
console.log('library entry: disjoint actual-roster counts, chronology/pending filters, planned-placement exclusion, locale refresh, and 3 real campaigns passed');
