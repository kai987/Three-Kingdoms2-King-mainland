/* Event playback is presentation-only, deduplicated and modal-safe. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {create,validEvent,eventRows,historyRows,campaignKey,groupRows,KINDS,sceneForEvent,sceneAsset}=require('../game/events.js');
const row=(id,kind='recruit_success',extra={})=>({id,kind,year:190,month:1,day:1,turn:1,person_ids:['person-a'],city_ids:['home'],factions:['shu'],details:{},audience:'player',...extra});
const staffRow=(id,kind='staff_candidate',extra={})=>row(id,kind,{person_ids:[],audience:'world',details:{staff_id:'clerk-000001',name:'王安',portrait:'clerk-1',reason:'opening'},...extra});
const supplyRow=(id,kind='march_resupplied',extra={})=>row(id,kind,{details:{unit_kind:'march',unit_id:7,
 grain:kind==='march_resupplied'?20:0,lost:kind==='march_starvation'?3:0,shortage_days:10,
 reason:kind==='march_resupplied'?'city':'shortage'},...extra});
const catalog={scenario_id:'mainland190-01',title:'190年',library:[{id:0,person_id:'person-a',name:'劉備'},{id:1,person_id:'person-b',name:'曹操'}],names:{0:'劉備',1:'曹操'},factions:[{id:'shu',name:'劉備勢力',city:'home'},{id:'wei',name:'曹操勢力',city:'enemy'}],cities:[{id:'home',name:'成都',position:[120,300]},{id:'enemy',name:'長安',position:[600,300]}],world:{x:0,y:0,width:1352,height:1024,background:'/assets/map-navigation.png'},map_presentation:{road_center_corrections:{backgrounds:{'/assets/map-navigation.png':'/assets/map-road-centers.png'}},castle_fill_pixels:[[0,0]],castle_outline_pixels:[[4,4]]},tactics:[{name:'火計'}]};
const view=(items,seed=2026)=>({revision:4,catalog,game:{seed,player:'shu',year:190,month:1,day:1,turn:1,rng:{state:2026,draws:0},officers:{0:{person_id:'person-a'}},extension:{events:{next_id:(items.at(-1)?.id||0)+1,items}}}});
// Historical study receipts retain the old validation path. New receipts
// must match the experience tier, tuition and capped 33% increment.
{
 const study=changes=>row(1,'officer_studied',{details:{actor:'person-a',target:'person-a',
  gold:100,before:84,after:85,bonus:1,tier:7,...changes}});
 for(const changes of [{},{before:30,after:33,bonus:3,gold:160},{before:31,after:35,bonus:4,gold:130},
                       {before:60,after:63,bonus:3,gold:130},{before:61,after:63,bonus:2,gold:100}]){
  const item=study(changes);
  assert.deepEqual(eventRows(view([item])),[item]);
 }
 for(const changes of [{gold:30},{tier:8,gold:110},{after:86},{before:85},{bonus:0},{before:79,bonus:6}]){
  assert.deepEqual(eventRows(view([study(changes)])),[]);
 }
}
// Restoration and prevention keep their original effect limits even above 100 gold.
for(const r of [
 row(1,'city_developed',{details:{actor:'person-a',development:'land',gold:136,cost_factor:40000,
  before:310,after:313,gain:3,gain_scale:10,governance_before:65,governance_after:66}}),
 row(1,'prevention_improved',{details:{actor:'person-a',gold:112,cost_factor:40000,
  gain:12,repair:4,preparedness_before:60,preparedness_after:72,damage_before:4,damage_after:0}})]){
 assert.deepEqual(eventRows(view([r])),[r]);
 for(const change of [{gold:r.details.gold+1},{cost_factor:1},{cost_factor:61801},{development:'industry'}])
  assert.deepEqual(eventRows(view([{...r,details:{...r.details,...change}}])),[]);
}
{
 const r=row(1,'city_developed',{details:{actor:'person-a',development:'land',gold:12,
  before:950,after:950,gain:0,gain_scale:10,governance_before:100,governance_after:100,area_queued:10}});
 assert.deepEqual(eventRows(view([r])),[r]);
 for(const change of [{area_gain:10},{area_queued:0},{area_queued:1.5},{development:'industry'}])
  assert.deepEqual(eventRows(view([{...r,details:{...r.details,...change}}])),[]);
}
// Individual epidemic deaths can leave an uneven population. Ordinary
// development still increases that balance in hundreds, even under v17.
{
 const growth=row(1,'city_developed',{details:{actor:'person-a',development:'population',gold:12,
  before:130437,after:131437,gain:1000,governance_before:50,governance_after:51}});
 const modern=items=>({...view(items),catalog:{...catalog,map_epidemics:{impacts:true}}});
 assert.deepEqual(eventRows(view([growth])),[]);
 assert.deepEqual(eventRows(modern([growth])),[growth]);
 assert.deepEqual(eventRows(modern([{...growth,details:{...growth.details,after:131438,gain:1001}}])),[]);
}
function assertScene(html,id){
 assert(html.includes(`data-event-scene="${id}"`));
 assert(html.includes(`src="${sceneAsset(id)}"`));
 assert.doesNotMatch(html,/event-map|event-facility|event-treasure|event-original-icon/);
}
class Target{
 constructor(){this.events=new Map();}
 addEventListener(name,fn){if(!this.events.has(name))this.events.set(name,new Set());this.events.get(name).add(fn);}
 removeEventListener(name,fn){this.events.get(name)?.delete(fn);}
 emit(name){const event={type:name,preventDefault(){event.defaultPrevented=true;}};for(const fn of this.events.get(name)||[])fn(event);return event;}
}
class Modal extends Target{
 constructor(){super();this.open=false;this.html='';this.shows=0;this.closes=0;this.focuses=0;this.buttons=new Map();this.scrollTop=0;}
 set innerHTML(value){
  this.html=value;this.buttons.clear();
  const controls=['data-event-countdown','data-event-next','data-event-skip','data-event-visit','data-event-history-filter','data-event-history-close','data-event-history-back','data-language-picker'];
  controls.push(...[...value.matchAll(/data-event-history-entry="\d+"/g)].map(match=>match[0]));
  for(const control of controls)if(value.includes(control))this.buttons.set(`[${control}]`,{onclick:null,focus:()=>{this.focuses++;this.focused=control;}});
 }
 get innerHTML(){return this.html;}
 querySelector(selector){return this.buttons.get(selector)||null;}
 showModal(){this.open=true;this.shows++;}
 close(){this.open=false;this.closes++;this.emit('close');}
}
function selectHistory(modal,id){modal.querySelector(`[data-event-history-entry="${id}"]`).onclick();}
function historyFilter(modal,value){modal.querySelector('[data-event-history-filter]').onchange({target:{value}});}
function visibleHistoryIds(modal){return [...modal.innerHTML.matchAll(/data-event-history-entry="(\d+)"/g)].map(match=>Number(match[1]));}
function fixture(items=[],{clock,originalUI,portraits:providedPortraits,onVisit,dialogue}={}){
 const modal=new Modal(),parent=new Target(),doc=new Target(),tasks=[],header={textContent:'',setAttribute(k,v){this[k]=v}},i18n={locale:'zh-Hant',t:value=>value};
 doc.querySelector=selector=>selector==='#event-history'?header:null;parent.open=false;
 let current=view(items),busy=false,preview=false;
 const portraitRequests=[],portraits={entry:id=>id==='person-a'?{path:'/assets/portraits/original/001.png'}:null,html(id,name){portraitRequests.push([id,name]);return `<span data-portrait-person="${id}"><img src="/assets/portraits/original/001.png"></span>`;}};
 const events=create({clock,document:doc,modal,parentDialog:parent,i18n,dialogue,portraits:providedPortraits||portraits,originalUI,onVisit,getView:()=>current,isBusy:()=>busy,isPreview:()=>preview,schedule:fn=>tasks.push(fn)});
 const drain=()=>{let guard=0;while(tasks.length){assert(guard++<20,'No polling loop while modal/busy');tasks.shift()();}};
 return{events,modal,parent,doc,i18n,header,portraitRequests,drain,setView:v=>{current=v;},setBusy:v=>{busy=v;},setPreview:v=>{preview=v;}};
}
(async()=>{
 {
  const birth=(id,father,mother,...children)=>row(id,'child_birth',{person_ids:[],city_ids:[],details:{father,mother,children}});
  const twins=birth(1,'劉備','甘氏','劉安','劉平'),single=birth(3,'趙雲','張氏','趙英');
  const away={...single,id:4,factions:['wei']},later={...single,id:5,turn:2};
  const rows=[twins,row(2),single,away,later],state=view(rows),saved=JSON.stringify(state);
  for(const bad of [{details:{...twins.details,children:[]}}, {details:{...twins.details,father:42}},
   {audience:'world'},{factions:[]},{person_ids:['person-a']}])assert(!validEvent({...twins,...bad}));
  const ui=fixture(rows,{dialogue:require('../game/dialogue.js')});
  ui.parent.open=true;
  ui.events.observe(view(rows.slice(0,2)),{newGame:true});ui.drain();
  ui.events.observe(state);ui.drain();
  assert.deepEqual(ui.events.snapshot().pending,[[1,3],[2],[5]]);
  ui.parent.open=false;ui.parent.emit('close');ui.drain();
  assert.deepEqual(ui.events.snapshot().active,[1,3]);
  assert.equal(ui.modal.shows,1);
  assertScene(ui.modal.innerHTML,'child-birth');
  assert.match(ui.modal.innerHTML,/子女誕生 · 3人[\s\S]*劉備與甘氏的孩子劉安、劉平出生了。[\s\S]*趙雲與張氏的孩子趙英出生了。/);
  ui.i18n.locale='ja';ui.doc.emit('game-language-change');
  assert.match(ui.modal.innerHTML,/劉備と甘氏の間に劉安、劉平が生まれました。/);
  assert.equal(ui.events.snapshot().total,3);
  assert.equal(JSON.stringify(state),saved);
  ui.events.observe(state,{baseline:true});ui.drain();ui.events.observe(state);ui.drain();
  assert(!ui.modal.open);
  assert.equal(historyRows(state).length,5);
  ui.events.dispose();
  const live=fixture();
  live.events.observe(view([twins]),{newGame:true});live.drain();
  live.events.observe(view([twins,single]));live.drain();
  assert.equal(live.modal.shows,1);assert.deepEqual(live.events.snapshot().active,[1,3]);
  assert.deepEqual(live.events.snapshot().pending,[]);live.events.dispose();
  const observer=fixture(),watch=view([twins]);watch.game.player='observer';
  observer.events.observe(watch,{newGame:true});observer.drain();
  assert.equal(observer.modal.shows,0);observer.events.dispose();
  assert.deepEqual(groupRows([row(1,'officer_death'),row(2),row(3,'officer_death')]).map(g=>g.map(e=>e.id)),[[1,3],[2]]);
  assert.equal(groupRows([row(1,'historical_three_visits'),row(2,'historical_three_visits')]).length,2);
 }
 for(const [kind,details,pattern] of [
  ['officer_unrest',{outcome:'warning',loyalty:12,troops:500},/36.*75/],
  ['court_decision',{op:'promote',bond:82},/扶正.*82/]
 ]){
  const item=row(1,kind,{details,audience:'world'});
  assert(validEvent(item));
  assert(!validEvent({...item,details:{}}));
  const local=fixture([item]);
  local.events.observe(view([item]),{newGame:true});local.drain();
  assert.match(local.modal.innerHTML,pattern);
  const foreign={...item,factions:['wei']},remote=fixture([foreign]);
  remote.events.observe(view([foreign]),{newGame:true});remote.drain();
  assert.equal(remote.modal.shows,0);
  assert.equal(historyRows(view([foreign])).length,1);
 }
 assert.equal(sceneForEvent(row(1,'quake_damage',{details:{causes:['shaking']}})),'earthquake');
 assert.equal(sceneForEvent(row(1,'quake_damage',{details:{causes:['tsunami']}})),'tsunami');
 for(const [causes,scene] of [
  [['shaking','fire'],'fire'],[['spread'],'fire'],[['breach'],'flood'],[['outburst'],'flood'],
  [['shaking','tsunami','fire'],'tsunami'],[['slide','debris'],'debris-flow'],
  [['lake','slide'],'quake-lake'],[['backwater'],'quake-lake'],[['drained'],'quake-lake']
 ]){
  for(const keys of [causes,[...causes].reverse()])assert.equal(sceneForEvent(row(1,'quake_damage',{details:{causes:keys}})),scene);
 }
 for(const [secondary,scene] of [['fire','fire'],['flood','flood'],['landslide','landslide'],['debris_flow','debris-flow'],['none','earthquake']]){
  assert.equal(sceneForEvent(row(1,'earthquake',{details:{losses:[{secondary:'none'},{secondary}]}})),scene);
 }
 const chronicled=row(1,'disaster_chronicle',{year:208,month:12,day:1,person_ids:[],city_ids:['nanjun'],factions:[],audience:'world',
  details:{episode:'chibi',people:0,recruits:0,troops:11,crop:0,premium:0}});
 assert(validEvent(chronicled));
 const outbreak={...chronicled,year:217,month:11,
  city_ids:['wei','zhao','julu','anping','qinghe','pingyuan','henei','bohai'],
  details:{...chronicled.details,episode:'jianan',troops:0}};
 for(const [locale,first,region] of [['zh-Hant',/首批波及 8 城/,/江淮、關中與荊州/],['ja',/最初の流行は 8 都市/,/江淮・関中・荊州/]]){
  const ui=fixture(),snapshot=view([outbreak]);
  snapshot.catalog={...catalog,map_epidemics:{dynamic:true}};
  ui.i18n.locale=locale;ui.setView(snapshot);ui.events.observe(snapshot,{newGame:true});ui.drain();
  assert.match(ui.modal.innerHTML,first);
  assert.match(ui.modal.innerHTML,region);
 }
 for(const [event,year,month,labels] of [
  [outbreak,217,11,[/四級大疫.*25%/,/Lv\.4.*25%/]],
  [{...outbreak,city_ids:['henan'],details:{...outbreak.details,episode:'luoyang'}},275,12,[/五級大疫.*50%.*停朝/,/Lv\.5.*50%.*朝会中止/]],
  [chronicled,208,12,[/逃兵 2%.*士氣/,/脱走2%.*士気/]]]){
  for(const [n,locale] of ['zh-Hant','ja'].entries()){
   const ui=fixture(),snapshot=view([{...event,year,month}]);
   snapshot.catalog={...catalog,map_epidemics:{dynamic:true,impacts:true}};
   ui.i18n.locale=locale;ui.setView(snapshot);ui.events.observe(snapshot,{newGame:true});ui.drain();
   assert.match(ui.modal.innerHTML,labels[n]);
  }
 }
 for(const locale of ['zh-Hant','ja']){
  const ui=fixture(),snapshot=view([outbreak]);
  snapshot.catalog={...catalog,map_epidemics:{dynamic:true,impacts:true,seasonal:true}};
  ui.i18n.locale=locale;ui.setView(snapshot);ui.events.observe(snapshot,{newGame:true});ui.drain();
  assert.match(ui.modal.innerHTML,/34.*40%.*魏郡.*南陽.*70%/);
  assert.doesNotMatch(ui.modal.innerHTML,/25%/);
 }
 assert(!validEvent({...chronicled,year:209}));
 assert(!validEvent({...chronicled,details:{...chronicled.details,troops:-1}}));
 for(const locale of ['zh-Hant','ja']){
  for(const branch of ['record','diverge']){
   const historic=branch==='record';
   const event=row(1,'historical_arc_ganlu',{year:260,month:5,day:1,audience:'world',factions:['wei'],
    city_ids:['henan'],person_ids:['san14-candidate-0530','san14-candidate-0348','san14-candidate-0130'],
    details:{branch,gold:historic?0:-50,grain:0,relation:0,morale:historic?-10:4,troops:historic?300:0}});
   assert(validEvent(event));
   const ui=fixture([event]);
   ui.i18n.locale=locale;
   ui.events.observe(view([event]),{newGame:true});ui.drain();
   assertScene(ui.modal.innerHTML,'historical-arc-ganlu');
   const terms=locale==='ja'?['成済',historic?'司馬昭が一時国政を担う':'挙兵を見送る']:['成濟',historic?'司馬昭暫掌魏政':'暫緩討昭'];
   for(const term of terms)assert(ui.modal.innerHTML.includes(term),term);
   ui.events.dispose();
  }
 }
 for(const locale of ['zh-Hant','ja'])for(const branch of ['record','diverge']){
  const historic=branch==='record';
  const event=row(1,'historical_arc_xiyu',{year:222,month:2,day:11,audience:'world',factions:['wei'],
   city_ids:['henan'],person_ids:['san14-candidate-0526'],
   details:{branch,gold:historic?0:-50,grain:0,relation:0,morale:historic?0:4,troops:0}});
  assert(validEvent(event));
  for(const invalid of [{month:3},{year:221},{factions:['shu']},{person_ids:['san14-candidate-0521']},
                        {city_ids:['xiyu']},{details:{...event.details,relation:1}}])assert(!validEvent({...event,...invalid}));
  const ui=fixture([event]);
  ui.i18n.locale=locale;
  ui.events.observe(view([event]),{newGame:true});ui.drain();
  const terms=locale==='ja'?['海頭','亀茲',historic?'西域三国に返使':'駅路を整える']:['海頭','龜茲',historic?'遣使撫勞西域三國':'河西驛路'];
  for(const term of [...terms,'三國志/卷02','後漢書/卷88'])assert(ui.modal.innerHTML.includes(term),term);
  assertScene(ui.modal.innerHTML,'historical-arc-xiyu');
  ui.modal.querySelector('[data-event-next]').onclick();ui.drain();
  assert(ui.events.history());ui.drain();selectHistory(ui.modal,1);
  assertScene(ui.modal.innerHTML,'historical-arc-xiyu');
  ui.events.dispose();
 }
 for(const locale of ['zh-Hant','ja'])for(const side of ['realm_paithan','realm_vijayapuri']){
  const event=row(1,'historical_arc_pallava',{year:300,month:1,day:1,audience:'world',factions:[side],
   city_ids:['vijayapuri'],person_ids:[],details:{branch:'record',gold:0,grain:0,relation:0,morale:0,troops:0}});
  assert(validEvent(event));
  for(const change of [{year:299},{city_ids:['paithan']},{factions:['wei']}])assert(!validEvent({...event,...change}));
  const ui=fixture([event]);
  ui.i18n.locale=locale;
  ui.events.observe(view([event]),{newGame:true});ui.drain();
  assert(ui.modal.innerHTML.includes(locale==='ja'?'パッラヴァ':'帕拉瓦'));
  assertScene(ui.modal.innerHTML,'historical-arc-pallava');
  ui.events.dispose();
 }
 for(const [key,year,month,sides,cities,people,morale,relation] of [
  ['zhuo',184,2,['shu'],['fanyang'],[952,147,656,185],6,0],
  ['zoujing',184,3,['shu','han'],['fanyang','yan'],[952,472],0,10],
  ['guangyang',184,4,['han'],['yan'],[],-6,0],
  ['zhoumu',188,3,['han'],['henan'],[925,932],0,0]
 ])for(const locale of ['zh-Hant','ja'])for(const branch of ['record','diverge']){
  const historic=branch==='record';
  const event=row(1,'historical_arc_'+key,{year,month,day:1,audience:'world',factions:sides,
   city_ids:cities,person_ids:people.map(n=>'san14-candidate-'+String(n).padStart(4,'0')),
   details:{branch,gold:historic?0:-50,grain:0,relation:historic?relation:0,morale:historic?morale:4,troops:0}});
  assert(validEvent(event),key);
  for(const change of [{month:month+1},{year:190},{city_ids:['jingzhao']},{factions:['wei']},
                        {person_ids:['san14-candidate-0521']},{details:{...event.details,troops:1}}]){
   assert(!validEvent({...event,...change}),key);
  }
  const ui=fixture([event],{dialogue:require('../game/dialogue.js')});
  ui.i18n.locale=locale;
  ui.events.observe(view([event]),{newGame:true});ui.drain();
  assertScene(ui.modal.innerHTML,'historical-arc-'+key);
  assert(ui.modal.innerHTML.includes(key==='guangyang'?(locale==='ja'?'広陽':'廣陽'):key==='zhoumu'?'州牧':'涿'));
  ui.events.dispose();
 }
 const {proposals,WORK_SCENES}=require('../game/events.js');
 assert.equal(Object.keys(proposals).length,28);
 for(const [kind,{works:w,title}] of Object.entries(proposals)){
  const event=row(1,kind,{person_ids:[],city_ids:['home'],factions:[],audience:'world',details:{}});
  assert(validEvent(event),kind);
  const scene='works-'+kind.slice('historical_works_'.length);
  assert.equal(sceneForEvent(event),scene);
  for(const locale of ['zh-Hant','ja']){
   const ui=fixture([event],{dialogue:require('../game/dialogue.js')});
   ui.i18n.locale=locale;
   ui.events.observe(view([event]),{newGame:true});ui.drain();
   for(const term of [title[Number(locale==='ja')],w.crew.toLocaleString(),w.gold.toLocaleString(),w.grain.toLocaleString(),
                      'data-estimate="'+kind+'"','data-dialogue-exchange',proposals[kind].sources[0][1]]){
    assert(ui.modal.innerHTML.includes(term),kind+' '+term);
   }
   assertScene(ui.modal.innerHTML,scene);
   assert(ui.modal.innerHTML.includes('data-scene-open'));
   ui.events.dispose();
  }
 }
 const sceneIds=Object.keys(KINDS).filter(k=>k!=='work_completed'&&!Object.hasOwn(proposals,k)&&!Object.hasOwn(GameMapHistory.embassy,k)&&!['quake_damage','disaster_chronicle','regional_disaster'].includes(k)).map(kind=>sceneForEvent(row(1,kind)));
 assert.equal(sceneIds.length,199);
 assert.equal(Object.keys(WORK_SCENES).length,40);
 for(const [project,{city,title,gain}] of Object.entries(WORK_SCENES)){
  const event=row(1,'work_completed',{person_ids:[],city_ids:[city],factions:['shu'],audience:'world',details:{project,gain}});
  assert(validEvent(event),project);
  assert(!validEvent({...event,city_ids:['unknown']}));
  assert(!validEvent({...event,details:{project,gain:gain+1}}));
  sceneIds.push(sceneForEvent(event));
  for(const locale of ['zh-Hant','ja']){
   const ui=fixture([event],{dialogue:require('../game/dialogue.js')});
   ui.i18n.locale=locale;
   ui.events.observe(view([event]),{newGame:true});ui.drain();
   assertScene(ui.modal.innerHTML,'works-'+project);
   if(project==='dujiang')for(const rate of ['+8%','−25%','−30%'])assert(ui.modal.innerHTML.includes(rate));
   assert(!ui.modal.innerHTML.includes('undefined'));
   assert(ui.modal.innerHTML.includes(title[Number(locale==='ja')]));
   ui.events.dispose();
  }
 }
 const workEntries=Object.entries(globalThis.GameCanalData);
 assert.equal(workEntries.length,14);
 for(const [kind,w] of workEntries){
  const [year,month]=w.start;
  const event=row(1,kind,{year,month,person_ids:[],city_ids:['home'],factions:[],audience:'world',details:{}});
  assert(validEvent(event),kind);
  const ui=fixture([event]);
  ui.events.observe(view([event]),{newGame:true});ui.drain();
  assertScene(ui.modal.innerHTML,w.scene);
  for(const term of [w.name,'遊戲估算',w.workers.toLocaleString('en-US'),w.gold.toLocaleString('en-US')]){
   assert(ui.modal.innerHTML.includes(term),kind+' '+term);
  }
  ui.events.dispose();
  const account=(date,day=1)=>GameCanals.account(w,{year:date[0],month:date[1],day});
  assert.equal(account([year-1,12]).status,0);
  assert.deepEqual(account(w.start),{status:1,elapsed:0,spent:0,labor:0});
  assert.equal(account(w.start,11).labor,10*w.workers);
  assert.deepEqual(account(w.opens),{status:2,elapsed:w.months*3,spent:w.gold,labor:w.workers*w.months*30});
 }
 for(const scene of sceneIds)assert.match(scene,/^[a-z-]+$/);
 sceneIds.push(sceneForEvent(row(1,'city_disaster',{details:{disaster:'flood'}})));
 for(const episode of ['sanfu','swarm','famine','chibi','jianan','luoyang']){
  const scene=sceneForEvent({...chronicled,details:{episode}});
  assert.equal(scene,'chronicle-'+episode);
  sceneIds.push(scene);
 }
 for(const hazard of ['dust','typhoon','locust','cold','hail','snow','frost']){
  const details={hazard,counts:[0,1,0],rates:[1,3,6]};
  const report=row(1,'regional_disaster',{details,person_ids:[],audience:'world'});
  assert(validEvent(report,2));
  assert(validEvent({...report,details:{...details,rates:[15,35,65]}},2));
  for(const change of [{counts:[1,2,3]},{rates:[0,2,3]},{rates:[5,15,101]},{hazard:'__proto__'},{counts:[true,0,0]}]){
   assert(!validEvent({...report,details:{...details,...change}},2));
  }
  const scene=sceneForEvent(report);
  assert.equal(scene,'weather-'+hazard);
  sceneIds.push(scene);
  const local=fixture([report]);
  local.events.observe(view([report]),{newGame:true});local.drain();
  assertScene(local.modal.innerHTML,scene);
  assert.match(local.modal.innerHTML,/減產 3%/);
  local.events.dispose();
  const remote=fixture([report]);
  remote.events.observe(view([{...report,factions:['wei']}]),{newGame:true});remote.drain();
  assert(!remote.modal.innerHTML.includes('event-scene'));
  remote.events.dispose();
 }
 for(const cause of ['tsunami','fire','slide','debris','lake','liquefaction','illness']){
  sceneIds.push(sceneForEvent(row(1,'quake_damage',{details:{causes:[cause]}})));
 }
 for(const scene of sceneIds)assert.equal(sceneAsset(scene),'/assets/event-scenes/'+scene+'.webp');
 assert.equal(new Set(sceneIds).size,260,'Each event kind and disaster variant owns a different scene');
 const scenesDir=require('node:path').join(__dirname,'../game/assets/event-scenes');
 assert.deepEqual(fs.readdirSync(scenesDir).filter(name=>name.endsWith('.webp')).sort(),
  sceneIds.map(scene=>scene+'.webp').sort(),'The renderer references every available event art asset exactly once');
 assert.equal(sceneForEvent({kind:'unknown_event'}),undefined);
 for(const [kind,speaks] of [['officer_death',false],['recruit_success',true]]){
  const ui=fixture([],{dialogue:require('../game/dialogue.js')});
  ui.events.observe(view([row(1,kind,{audience:kind==='officer_death'?'world':'player'})]),{newGame:true});ui.drain();
  assert.match(ui.modal.innerHTML,/data-dialogue-exchange/);
  assert(ui.modal.innerHTML.includes(speaks?'<figure class="event-person" hidden>':'<figure class="event-person">'),kind);
  assert.equal(ui.modal.innerHTML.includes('data-dialogue-person="person-a"'),speaks);
  ui.events.dispose();
 }
 for(const [kind,zh,ja] of [['road_interrupted',/地震中斷/,/地震で寸断/],['road_restored',/封路已解除/,/通行止めが解除/]]){
  const details={source:'earthquake',event:'quake-190-11',duration:3,piece:'d7536f2b01c6978a',magnitude:68,intensity:9,radius_km:78,roads:2,towns:[['enemy',6]]};
  const road=row(1,kind,{audience:'world',person_ids:[],city_ids:['home','enemy'],factions:[],details});
  assert(validEvent(road,2));
  for(const invalid of [{duration:0},{duration:4},{piece:'bad'},{source:'flood'},{event:'quake-190-19'},{magnitude:0},{radius_km:0},{towns:[['home',11]]}])
   assert(!validEvent({...road,details:{...details,...invalid}},2));
  for(const [locale,pattern] of [['zh-Hant',zh],['ja',ja]]){
   const ui=fixture();ui.i18n.locale=locale;
   ui.events.observe(view([road]),{newGame:true});ui.drain();
   assertScene(ui.modal.innerHTML,kind.replace('_','-'));
   assert.match(ui.modal.innerHTML,pattern);
   if(kind==='road_interrupted')assert.match(ui.modal.innerHTML,/M6.8.*78.*Ⅸ.*長安 Ⅵ/);
   ui.events.dispose();
  }
 }
 const waveDetails={
  before:{damage:1,gold:810,governance:57,grain:26901,industry:84,land:104,population:9500,preparedness:40,reserves:700,wall:0},
  causes:['tsunami'],degree:6,wave:2,loss:{damage:4,dead:0,displaced:100,gold:11,governance:3,grain:1499,industry:2,land:3,reserves:10,wall:9},
  offset:{damage:1,grain:99,level:0,monthly:'',people:0},relief:{cutoff:false,damage:0,waiting:0},roster:[],
  staff:{health:0,injured:0,troops:0},timers:{port:2,water:3}
 };
 const wave=row(1,'quake_damage',{audience:'world',person_ids:[],city_ids:['enemy'],factions:[],details:waveDetails});
 assert(validEvent(wave,2));
 for(const invalid of [{degree:3},{wave:0},{timers:{port:3}},{causes:['quake']},{causes:['tsunami','tsunami']},
  {loss:{...waveDetails.loss,dead:9500}},{loss:{...waveDetails.loss,wall:101}},{roster:[[true,2]]}]){
  assert(!validEvent({...wave,details:{...waveDetails,...invalid}},2));
 }
 for(const [locale,pattern] of [['zh-Hant',/震後災情.*海嘯.*新增待安置 100.*封港 2 旬/s],['ja',/震災続報.*津波.*新たな避難者 100.*港閉鎖 2 旬/s]]){
  const ui=fixture();ui.i18n.locale=locale;
  ui.events.observe(view([wave]),{newGame:true});ui.drain();
  assertScene(ui.modal.innerHTML,'tsunami');
  assert.match(ui.modal.innerHTML,pattern);
  ui.events.dispose();
 }
 const origin={lon:12101,lat:2443,depth:13,strike:18,major:2840,minor:1671};
 const quakeDetails={event:'belt-190-taiwan-west',belt:['臺灣西部','台湾西部'],origin,magnitude:77,roads:0,towns:[['enemy',7]]};
 const quake=row(1,'earthquake',{audience:'world',person_ids:[],city_ids:['enemy'],factions:[],details:quakeDetails});
 assert(validEvent(quake,2));
 const loss={city:'enemy',stock:39750,residents:25700,preparedness:40,prior_damage:0,level:0,
  secondary:'fire',grain_loss:977,population_loss:100,damage_added:5};
 const damage={...quake,details:{...quakeDetails,losses:[loss]}};
 assert(validEvent(damage,2));
 const displaced={...damage,details:{...damage.details,recovery:[['enemy',5,100]]}};
 assert(validEvent(displaced,2));
 const parent={event:quakeDetails.event,magnitude:77,delay:3};
 const repeatLoss={...loss,prior_damage:3,unrepaired:3,extra_damage:1};
 const repeat={...displaced,turn:4,month:2,details:{...displaced.details,aftershock:parent,
  event:parent.event+'-after-3',magnitude:60,losses:[repeatLoss]}};
 assert(validEvent(repeat,2));
 const cross={...repeat,month:1,details:{...repeat.details,event:'belt-189-taiwan-west-after-3',
  aftershock:{...parent,event:'belt-189-taiwan-west'}}};
 assert(validEvent(cross,2));
 assert(!validEvent({...cross,turn:3},2));
 for(const delta of [{aftershock:null},{aftershock:{...parent,delay:1}},{aftershock:{...parent,magnitude:60}},
   {aftershock:{...parent,event:'belt-190-heluo'}},{event:parent.event},{losses:[loss]},
   {losses:[{...repeatLoss,extra_damage:2}]},{losses:[{...repeatLoss,unrepaired:4}]}]){
  assert(!validEvent({...repeat,details:{...repeat.details,...delta}},2));
 }
 const weak={...repeat,details:{...repeat.details,towns:[['enemy',6]],recovery:[['enemy',1,0]],
  losses:[{...repeatLoss,secondary:'none',damage_added:2,population_loss:0}]}};
 assert(validEvent(weak,2));
 for(const [locale,pattern] of [['zh-Hant',/餘震速報.*主震 M7\.7 後第 3 旬.*設施災損 \+5.*追加 1/s],
                               ['ja',/余震速報.*本震 M7\.7 から 3 旬後.*施設被害 \+5.*追加被害 1/s]]){
  const ui=fixture();ui.i18n.locale=locale;ui.events.observe(view([repeat]),{newGame:true});ui.drain();
  assert.match(ui.modal.innerHTML,pattern);ui.events.dispose();
 }
 for(const recovery of [null,[],[null],[['home',5,100]],[['enemy',6,100]],[['enemy',5,200]],[['enemy',5,100,0]]]){
  assert(!validEvent({...damage,details:{...damage.details,recovery}},2));
 }
 assert(!validEvent({...quake,details:{...quakeDetails,recovery:displaced.details.recovery}},2));
 for(const [locale,pattern] of [['zh-Hant',/待安置 100.*民居受損/],['ja',/要受け入れ 100.*家屋被害/]]){
  const ui=fixture();ui.i18n.locale=locale;ui.events.observe(view([displaced]),{newGame:true});ui.drain();
  assert.match(ui.modal.innerHTML,pattern);
  assert.doesNotMatch(ui.modal.innerHTML,/人口流失|人口流出/);
  ui.events.dispose();
 }
 for(const losses of [null,[],[null],[loss,loss],...[{stock:1},{city:'home'},{level:4},{prior_damage:48},
     {population_loss:1},{population_loss:30000},{secondary:'invented'},{secondary:'constructor'}].map(change=>[{...loss,...change}])]){
  assert(!validEvent({...quake,details:{...quakeDetails,losses}},2));
 }
 for(const [locale,pattern] of [['zh-Hant',/長安 Ⅶ.*火災.*設施災損 \+5.*倉糧 −977.*人口流失 100/],
                               ['ja',/長安 Ⅶ.*火災.*施設被害 \+5.*兵糧 −977.*人口流出 100/]]){
  const ui=fixture();ui.i18n.locale=locale;ui.events.observe(view([damage]),{newGame:true});ui.drain();
  assert.match(ui.modal.innerHTML,pattern);ui.events.dispose();
 }
 for(const invalid of [{event:'belt-191-background'},{magnitude:81},{roads:-1},{towns:[]},{towns:[['home',7]]},
    {origin:{...origin,depth:0}},{origin:{...origin,minor:4000}},{belt:['臺灣西部']}])
  assert(!validEvent({...quake,details:{...quakeDetails,...invalid}},2));
 for(const [locale,pattern] of [['zh-Hant',/臺灣西部.*M7\.7.*長安 Ⅶ.*陸路未/],['ja',/台湾西部.*M7\.7.*長安 Ⅶ.*通行止めはありません/]]){
  const ui=fixture();ui.i18n.locale=locale;
  ui.events.observe(view([quake]),{newGame:true});ui.drain();
  assertScene(ui.modal.innerHTML,'earthquake');
  assert.match(ui.modal.innerHTML,pattern);
  ui.events.dispose();
 }
 const clear={...quake,city_ids:[],details:{...quakeDetails,towns:[],origin:{...origin,major:0,minor:0}}};
 assert(validEvent(clear,2));
 const clearUi=fixture();clearUi.events.observe(view([clear]),{newGame:true});clearUi.drain();
 assert.match(clearUi.modal.innerHTML,/地表未達烈度 Ⅵ/);clearUi.events.dispose();
 const restored=row(1,'road_restored',{audience:'world',person_ids:[],city_ids:['home','enemy'],factions:[],
  details:{source:'earthquake',event:'belt-190-songma',duration:1,piece:'d7536f2b01c6978a',magnitude:64,intensity:7,radius_km:58,roads:2,towns:[['home',7]]}});
 assert(validEvent({...restored,details:{...restored.details,event:'belt-189-songma-after-9'}},2));
 assert(!validEvent({...restored,details:{...restored.details,event:'belt-189-songma-after-0'}},2));
 assert(validEvent(restored,2));assert(!validEvent({...restored,kind:'road_interrupted'},2));
 const harvestRow=row(1,'city_harvest',{month:10,person_ids:[],city_ids:['home','enemy'],details:{bonuses:[148,225]}});
 assert(validEvent(harvestRow,2));
 assert(!validEvent({...harvestRow,details:{bonuses:[148]}},2));
 assert(!validEvent({...harvestRow,month:9},2));
 const harvest=fixture();
 harvest.events.observe(view([harvestRow]),{newGame:true});harvest.drain();
 assertScene(harvest.modal.innerHTML,'city-harvest');
 assert.match(harvest.modal.innerHTML,/共入庫 373 糧/);
 assert.match(harvest.modal.innerHTML,/<th scope="row">成都<\/th><td>\+148<\/td>/);
 assert.match(harvest.modal.innerHTML,/<th scope="row">長安<\/th><td>\+225<\/td>/);
 harvest.events.dispose();
 for(const [kind,details,scene] of [
  ['city_disaster',{disaster:'flood'},'flood'],
  ['city_disaster',{disaster:'drought'},'drought'],
  ['city_developed',{development:'industry'},'city-developed'],
  ['city_developed',{development:'land'},'city-developed'],
  ['march_weather',{risks:[{kind:'monsoon_storm'}]},'march-weather'],
  ['march_weather',{risks:'monsoon_storm'},'march-weather'],
  ['officer_death',{},'memorial'],
  ['historical_memorial',{},'historical-memorial'],
  ['historical_longyou_response',{},'historical-longyou-response'],
  ['historical_three_visits_second',{},'longzhong-second'],
  ['historical_longzhong',{},'longzhong-study']
 ])assert.equal(sceneForEvent(row(1,kind,{details})),scene);
 for(const scenario of ['mainland190-01','mainland200-01','mainland207-09','mainland208-10']){
  const opening=fixture(),state=view([row(1,'campaign_start')]);state.catalog={...catalog,scenario_id:scenario};
  opening.events.observe(state,{newGame:true});opening.drain();
  assertScene(opening.modal.innerHTML,'campaign-start');opening.events.dispose();
 }
 const dongcheon='historical-goguryeo-dongcheon';
 const expedition=fixture();
 const expeditionView=view([row(1,'historical_goguryeo_expedition',{year:244,month:1,audience:'world',
  factions:['wei','goguryeo'],city_ids:['xuantu','guonei'],
  person_ids:['san14-candidate-0152','san14-candidate-0046',dongcheon]})]);
 expedition.events.observe(expeditionView,{newGame:true});expedition.drain();
 for(const language of ['zh-Hant','ja']){
  expedition.i18n.locale=language;expedition.doc.emit('game-language-change');
  assert.match(expedition.modal.innerHTML,/憂位居（東川王）/);
  assert.equal(expedition.modal.innerHTML.split('憂位居（東川王）').length,2);
  assert.match(expedition.modal.innerHTML,/憂位居(?:於|は)247年/);
 }
 expedition.events.dispose();
 const liuBei='san14-candidate-0952',zhugeLiang='san14-candidate-0440';
 const recommendation=row(1,'historical_three_visits',{year:207,month:9,audience:'world',factions:['shu','liu_biao'],
  person_ids:[liuBei,'san14-candidate-0446',zhugeLiang],city_ids:['yiyang','xiangyang']});
 const firstVisit=row(2,'historical_three_visits_first',{year:207,month:9,
  person_ids:[liuBei,zhugeLiang],city_ids:['yiyang','xiangyang']});
 for(const kind of ['historical_three_visits_first','historical_three_visits_second','historical_longzhong']){
  const visit={...firstVisit,kind};
  assert(validEvent(visit));
  assert(validEvent({...visit,city_ids:['xiangyang']}));
  for(const invalid of [{city_ids:['yiyang']},{city_ids:['xiangyang','xiangyang']},
   {person_ids:[zhugeLiang,liuBei]},{factions:['wei']},{details:{unexpected:true}},{audience:'world'}]){
   assert(!validEvent({...visit,...invalid}));
  }
 }
 const beforeVisit=view([recommendation]);
 beforeVisit.catalog={...catalog,three_visits:{next_visit:1,can_visit:true}};
 const beforeBytes=JSON.stringify(beforeVisit);
 const afterVisit=view([recommendation,firstVisit]);
 afterVisit.catalog={...catalog,three_visits:{next_visit:2,can_visit:false}};
 let visits=0;
 const visiting=fixture([],{portraits:{entry:()=>true,html:id=>`<span data-portrait-person="${id}"></span>`},async onVisit(number){
  assert.equal(number,1);visits++;
  visiting.setView(afterVisit);visiting.events.observe(afterVisit);
  return true;
 }});
 visiting.setView(beforeVisit);visiting.events.observe(beforeVisit,{newGame:true});visiting.drain();
 assertScene(visiting.modal.innerHTML,'longzhong-road');
 const button=visiting.modal.querySelector('[data-event-visit]');
 await Promise.all([button.onclick(),button.onclick()]);
 visiting.drain();assert.equal(visits,1);assert.equal(JSON.stringify(beforeVisit),beforeBytes);
 assert(visiting.modal.innerHTML.includes('data-event-kind="historical_three_visits_first"'));
 assertScene(visiting.modal.innerHTML,'longzhong-first');
 assert(!visiting.modal.innerHTML.includes(`data-portrait-person="${zhugeLiang}"`));
 assert(!visiting.modal.querySelector('[data-event-visit]'));
 visiting.modal.querySelector('[data-event-next]').onclick();
 visiting.setView(beforeVisit);assert(visiting.events.history());visiting.drain();
 selectHistory(visiting.modal,1);
 assert(!visiting.modal.querySelector('[data-event-visit]'),'Event history cannot submit visits');
 visiting.events.dispose();
 const alliance=row(1,'diplomacy_result',{factions:['shu','wei'],
  details:{action:'alliance',success:true,score:65,duration:72}});
 assert(validEvent(alliance));
 assert(!validEvent({...alliance,details:{...alliance.details,duration:73}}));
 const diplomacy=fixture([alliance]);
 diplomacy.events.observe(view([alliance]),{newGame:true});diplomacy.drain();
 assert(diplomacy.modal.innerHTML.includes('72旬同盟'));
 diplomacy.i18n.locale='ja';diplomacy.doc.emit('game-language-change');
 assert(diplomacy.modal.innerHTML.includes('72旬の同盟'));
 const returnOrder=row(1,'diplomacy_result',{audience:'world',factions:['shu','wei'],
  person_ids:['person-a','person-b'],details:{action:'return_captives',success:true,score:55,duration:0}});
 const observerView=view([returnOrder]);observerView.game.player='observer';
 const observerDiplomacy=fixture();
 observerDiplomacy.setView(observerView);
 observerDiplomacy.events.observe(observerView,{newGame:true});observerDiplomacy.drain();
 assert(!observerDiplomacy.modal.open,'Routine AI diplomacy does not interrupt observation');
 assert(observerDiplomacy.events.history());observerDiplomacy.drain();
 assert(!observerDiplomacy.modal.innerHTML.includes('<option value="own"'));
 selectHistory(observerDiplomacy.modal,1);
 assert(observerDiplomacy.modal.innerHTML.includes('將曹操交還劉備勢力'));
 observerDiplomacy.i18n.locale='ja';observerDiplomacy.doc.emit('game-language-change');
 assert(observerDiplomacy.modal.innerHTML.includes('曹操を劉備勢力に返還'));
 observerDiplomacy.events.dispose();
 const runanBase={year:200,month:7,audience:'world',factions:['yuan_shao','shu','wei'],city_ids:['runan']};
 for(const [kind,people,zh,ja] of [
  ['first_mission',['san14-candidate-0035',liuBei],'袁紹初遣劉備','劉備を汝南へ派遣'],
  ['cao_ren',['san14-candidate-0518',liuBei],'曹仁擊退劉備','劉備を退ける'],
  ['second_mission',[liuBei,'san14-candidate-0035'],'袁紹再遣劉備','劉備再び汝南へ']
 ]){
  const event=row(1,'historical_runan_'+kind,{...runanBase,person_ids:people});
  assert(validEvent(event));
  const popup=fixture(),v=view([event]);
  popup.setView(v);popup.events.observe(v,{newGame:true});popup.drain();
  assertScene(popup.modal.innerHTML,'historical-runan-'+kind.replaceAll('_','-'));
  assert(popup.modal.innerHTML.includes(zh));
  popup.i18n.locale='ja';popup.doc.emit('game-language-change');
  assert(popup.modal.innerHTML.includes(ja));
  popup.events.dispose();
 }
 const runanRows=[
  row(1,'historical_runan_uprising',{...runanBase,person_ids:['san14-candidate-0958','san14-candidate-0035',liuBei]}),
  row(2,'historical_runan_liu_pi_joins',{...runanBase,person_ids:[liuBei,'san14-candidate-0958'],details:{troops:500,deployed:true}}),
  row(3,'historical_runan_gong_du_joins',{...runanBase,person_ids:[liuBei,'san14-candidate-0208'],details:{troops:630,deployed:false}}),
  row(4,'historical_runan_cai_yang_defeated',{...runanBase,month:8,factions:['wei','shu','yuan_shao'],
   person_ids:[liuBei,'san14-candidate-0208','historical-cai-yang-runan']}),
  row(5,'historical_runan_cao_expedition',{...runanBase,year:201,month:9,factions:['wei','shu','yuan_shao'],
   person_ids:['san14-candidate-0521',liuBei,'san14-candidate-0208']}),
  row(6,'historical_runan_liu_biao_refuge',{...runanBase,year:201,month:9,factions:['shu','liu_biao','wei'],
   city_ids:['runan','yiyang'],person_ids:[liuBei,'san14-candidate-0953','san14-candidate-0208'],details:{dispersed:600}})
 ];
 for(const event of runanRows)assert(validEvent(event));
 for(const bad of [{troops:499,deployed:true},{troops:500,deployed:'true'},{troops:500}])
  assert(!validEvent({...runanRows[1],details:bad}));
 for(const bad of [{dispersed:-1},{dispersed:'600'},{}])
  assert(!validEvent({...runanRows.at(-1),details:bad}));
 const plotView=view(runanRows),plot=fixture();
 plotView.game={...plotView.game,player:'observer'};
 plot.setView(plotView);plot.events.observe(plotView,{newGame:true});plot.drain();
 assertScene(plot.modal.innerHTML,'historical-runan-uprising');
 assert.match(plot.modal.innerHTML,/劉辟響應袁紹/);
 plot.modal.querySelector('[data-event-next]').onclick();plot.drain();
 assertScene(plot.modal.innerHTML,'historical-runan-liu-pi-joins');
 assert.match(plot.modal.innerHTML,/500 人/);
 plot.i18n.locale='ja';plot.doc.emit('game-language-change');
 assert.match(plot.modal.innerHTML,/劉備と劉辟が合流/);
 plot.modal.querySelector('[data-event-next]').onclick();plot.drain();
 assertScene(plot.modal.innerHTML,'historical-runan-gong-du-joins');
 assert.match(plot.modal.innerHTML,/龔都が合流/);
 for(const [scene,title] of [
  ['cai-yang-defeated',/蔡陽軍を撃破/],['cao-expedition',/曹操、汝南へ親征/],['liu-biao-refuge',/劉表のもとへ/]
 ]){
  plot.modal.querySelector('[data-event-next]').onclick();plot.drain();
  assertScene(plot.modal.innerHTML,'historical-runan-'+scene);
  assert.match(plot.modal.innerHTML,title);
 }
 assert.match(plot.modal.innerHTML,/散った兵は 600 人/);
 plot.i18n.locale='zh-Hant';plot.doc.emit('game-language-change');
 assert.match(plot.modal.innerHTML,/龔都自此下落不明/);
 assert.match(plot.modal.innerHTML,/離散兵士 600 人/);
 plot.events.dispose();
 const campaignRows=[
  row(1,'historical_guandu',{audience:'world',factions:['wei','yuan_shao']}),
  row(2,'historical_sun_liu_alliance',{audience:'world',factions:['wu','shu']}),
  row(3,'historical_cao_southern_campaign',{audience:'world',factions:['wei','wu','shu']}),
  row(4,'historical_tongguan',{audience:'world',factions:['wei','ma_teng','han_sui'],person_ids:['cao-cao','ma-chao','han-sui']}),
  row(5,'historical_sun_liu_alliance_ended',{audience:'world',factions:['shu','wu'],person_ids:['person-a','sun-quan']}),
  row(6,'historical_yiling',{audience:'world',factions:['shu','wu'],person_ids:['person-a','sun-quan']})
 ];
 for(const event of campaignRows){
  assert(validEvent(event));
  for(const patch of [{audience:'player'},{details:{result:'victory'}},{city_ids:[]},{city_ids:['home','home']},
   {person_ids:[]},{person_ids:[' person-a']},{factions:event.factions.slice(1)}])assert(!validEvent({...event,...patch}));
 }
 for(const event of campaignRows.slice(3)){
  assert(!validEvent({...event,person_ids:event.person_ids.slice(1)}));
  assert(!validEvent({...event,person_ids:[...event.person_ids,'other']}));
 }
 {
  let now=0;
  const pending=new Map();
  const clock={performance:{now:()=>now},setTimeout(fn,delay){pending.set(fn,now+delay);return fn;},clearTimeout(fn){pending.delete(fn);}};
  function elapse(ms){
   now+=ms;
   for(const [fn,at] of [...pending])if(at<=now){pending.delete(fn);fn();}
  }
  const f=fixture([],{clock}),v=view(campaignRows.slice(0,2));
  v.game.player='observer';
  f.setView(v);f.parent.open=true;f.events.observe(v,{newGame:true});f.drain();
  elapse(12000);assert.equal(pending.size,0);
  f.parent.open=false;f.parent.emit('close');f.drain();
  const label=()=>f.modal.querySelector('[data-event-countdown]')?.textContent;
  assert.equal(label(),'10 秒後下一則');
  elapse(3500);assert.equal(label(),'7 秒後下一則');
  f.i18n.locale='ja';f.doc.emit('game-language-change');
  assert.equal(label(),'7秒後に次へ');assert.equal(pending.size,1);
  elapse(6499);assert.deepEqual(f.events.snapshot().active,[1]);
  elapse(1);assert.deepEqual(f.events.snapshot().active,[2]);
  assert.equal(label(),'10秒後に閉じる');
  elapse(9999);assert(f.modal.open);elapse(1);assert(!f.modal.open);assert.equal(pending.size,0);
  assert(f.events.history());selectHistory(f.modal,1);
  elapse(11000);assert(f.modal.open);assert.equal(label(),undefined);
  f.events.clear();f.events.observe(v,{newGame:true});f.drain();
  elapse(9000);
  const stale=[...pending.keys()][0];
  f.modal.querySelector('[data-event-next]').onclick();stale();elapse(1000);
  assert.equal(label(),'9秒後に閉じる');assert.equal(pending.size,1);
  f.modal.querySelector('[data-event-next]').onclick();assert.equal(pending.size,0);
  f.events.observe(v,{newGame:true});f.drain();f.events.observe(v,{baseline:true});assert.equal(pending.size,0);
  f.events.observe(view(campaignRows),{newGame:true});f.drain();
  assert(f.modal.open);assert.equal(label(),undefined);assert.equal(pending.size,0);
  f.events.observe(v,{newGame:true});f.drain();f.events.dispose();assert.equal(pending.size,0);
 }
 const campaignView=view(campaignRows),campaignBefore=JSON.stringify(campaignView),campaignPlayback=fixture();
 campaignPlayback.setView(campaignView);
 campaignPlayback.events.observe(campaignView,{newGame:true});campaignPlayback.drain();
 assert(campaignPlayback.modal.innerHTML.includes('官渡開戰'),'Distant world event opens the modal');
 assert(campaignPlayback.modal.innerHTML.includes('勝負由交戰結果決定'));
 assert(campaignPlayback.modal.innerHTML.includes('data-portrait-person="person-a"'));
 assertScene(campaignPlayback.modal.innerHTML,'guandu');
 assert(campaignPlayback.modal.innerHTML.includes('alt="官渡平原的兩軍旌旗"'));
 campaignPlayback.i18n.locale='ja';campaignPlayback.doc.emit('game-language-change');
 assert(campaignPlayback.modal.innerHTML.includes('官渡の戦いの開幕'));
 assert(campaignPlayback.modal.innerHTML.includes('alt="官渡の平原に立つ両軍の旗"'));
 campaignPlayback.modal.querySelector('[data-event-next]').onclick();campaignPlayback.drain();
 assert(campaignPlayback.modal.innerHTML.includes('孫権・劉備の同盟'));
 assertScene(campaignPlayback.modal.innerHTML,'historical-sun-liu-alliance');
 assert(campaignPlayback.modal.innerHTML.includes('互いの都市を攻められず'));
 assert(campaignPlayback.modal.innerHTML.includes('荊州の情勢が決裂の条件を満たしたとき'));
 campaignPlayback.modal.querySelector('[data-event-next]').onclick();campaignPlayback.drain();
 assert(campaignPlayback.modal.innerHTML.includes('曹操軍の南征'));
 assertScene(campaignPlayback.modal.innerHTML,'red-cliffs');
 assert(campaignPlayback.modal.innerHTML.includes('自分で出陣を決めます'));
 for(const [title,summary] of [
  ['潼関の戦いの開幕','曹操と馬超・韓遂'],
  ['孫権・劉備の同盟解消','互いに軍事行動を取れる'],
  ['夷陵の戦いの開幕','戦果は交戦の結果で決まります']
 ]){
  campaignPlayback.modal.querySelector('[data-event-next]').onclick();campaignPlayback.drain();
  assert(campaignPlayback.modal.innerHTML.includes(title));
  assert(campaignPlayback.modal.innerHTML.includes(summary));
 }
 campaignPlayback.i18n.locale='zh-Hant';campaignPlayback.doc.emit('game-language-change');
 assert(campaignPlayback.modal.innerHTML.includes('夷陵開戰'));
 campaignPlayback.modal.querySelector('[data-event-next]').onclick();campaignPlayback.drain();
 assert(!campaignPlayback.modal.open);assert.equal(JSON.stringify(campaignView),campaignBefore);
 campaignPlayback.events.dispose();
 {
  const old=row(1,'historical_wu_funan',{year:227,month:2,audience:'world',factions:['wu'],
   city_ids:['nanhai','jiaozhi'],person_ids:['san14-candidate-0553','san14-candidate-0985']});
  const departure=row(2,'historical_wu_southern_mission',{year:227,month:2,factions:['wu'],city_ids:['kuaiji','luzon'],
   person_ids:['historical-zhu-ying-wu','historical-kang-tai-wu'],details:{days:38,storm_days:0}});
  assert.deepEqual(historyRows(view([old])).map(r=>r.id),[1]);
  assert(validEvent({...departure,year:244}));
  assert(!validEvent({...departure,year:227,month:1}));
  assert(!validEvent({...departure,year:230,month:12}));
  assert(!validEvent({...departure,year:244,audience:'world'}));
  const oldStops=['linyi','funan','dunxun','panpan','sidiao','yediao','pyu','shan'];
  const current=['linyi','funan','jinlin','dunxun','panpan','langyaxiu','sidiao','yediao','pyu','shan'];
  assert.deepEqual([...GameMapHistory.itinerary({visited:3})],oldStops);
  assert.deepEqual([...GameMapHistory.itinerary({visited:3,itinerary:'gulf'})],current);
  assert.deepEqual(Object.keys(GameMapHistory.embassy),current.map(k=>'southern_'+k));
  for(const [kind,stop] of Object.entries(GameMapHistory.embassy)){
   const entry={...departure,kind,year:228,audience:'world',city_ids:[],details:{}};
   assert(validEvent(entry));
   assert(!validEvent({...entry,city_ids:['luzon']}));
   assert(!validEvent({...entry,person_ids:[]}));
   assert.equal(sceneForEvent(entry),'wu-southern-mission');
   const playback=fixture(),current=view([entry]);current.game.player='observer';
   playback.events.observe(current,{newGame:true});playback.drain();
   for(const [i,locale] of ['zh-Hant','ja'].entries()){
    playback.i18n.locale=locale;playback.doc.emit('game-language-change');
    if(stop.site==='jinlin'||stop.site==='funan')assert(playback.modal.innerHTML.includes('水經注/01'));
    if(stop.site==='jinlin')assert(playback.modal.innerHTML.includes('太平御覽/0790'));
    if(stop.site==='panpan'||stop.site==='langyaxiu')assert(playback.modal.innerHTML.includes('舊唐書/卷197'));
    for(const word of [stop.title[i],stop.story[i],stop.note[i],'data-embassy-map'])
     assert(playback.modal.innerHTML.includes(word),word);
   }
   playback.events.dispose();
  }
  assert.deepEqual(historyRows(view([old,departure])).map(r=>r.id),[2]);
  assert(!validEvent({...departure,audience:'world',details:{days:38,storm_days:10}}));
  assert(!validEvent({...departure,audience:'world',person_ids:[]}));
  for(const player of ['wu','wei','observer']){
   const event={...departure,audience:player==='wu'?'player':'world'};
   assert(validEvent(event));
   const playback=fixture([],{dialogue:require('../game/dialogue.js')});
   const current=view([event]);current.game.player=player;current.game.year=227;
   playback.events.observe(current,{newGame:true});playback.drain();
   assert(playback.modal.open,player+' sees the voyage');
   for(const [i,locale] of ['zh-Hant','ja'].entries()){
    playback.i18n.locale=locale;playback.doc.emit('game-language-change');
    for(const word of ['呂岱','康泰','扶南','卷54','卷60','227','230','data-embassy-map',i?'朱応':'朱應',i?'ルソン北岸':'呂宋北岸'])
     assert(playback.modal.innerHTML.includes(word),locale+' '+word);
   }
   playback.events.dispose();
  }
 }
 const newCampaigns=[
  {kind:'historical_xiping_revolt',date:[220,2],sides:['wei'],people:['san14-candidate-0190','san14-candidate-0536'],cities:['xiping','jincheng'],snippets:['護羌校尉','護羌校尉'],primarySource:'三國志/卷16'},
  {kind:"historical_wu_funan",date:[227,2],sides:["wu"],people:["san14-candidate-0553","san14-candidate-0985"],cities:["nanhai","jiaozhi"],snippets:["中郎康泰","中郎の康泰"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷60"},
  {kind:"historical_jiuzhen_revolt",date:[248,1],sides:["wu"],people:["san14-candidate-0553","san14-candidate-0897"],cities:["jiuzhen","jiaozhi"],snippets:["趙貞娘","趙貞娘"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷61"},
  {kind:"historical_youzhou_pacification",date:[188,6],sides:["liu_yu","zhang_chun"],people:["san14-candidate-0932","san14-candidate-0266","san14-candidate-0628","san14-candidate-0612"],cities:["liaoxi","yuyang","yan"],snippets:["張純與張舉聯合烏桓起事","張純と張挙が烏桓と結ん"],primarySource:"https://zh.wikisource.org/zh-hant/資治通鑑/卷059"},
  {kind:"historical_dong_zhuo_coalition",date:[190,1],sides:["wang_kuang","dong_zhuo","yuan_shao","wei"],people:["san14-candidate-0035","san14-candidate-0047","san14-candidate-0521","san14-candidate-0736"],cities:["bohai","henei","henan"],snippets:["關東諸軍推袁紹為盟主，","関東の諸軍は袁紹を盟主"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷01"},
  {kind:"historical_dong_zhuo_relocation",date:[190,2],sides:["dong_zhuo"],people:["san14-candidate-0736"],cities:["henan","jingzhao"],snippets:["把獻帝抵達長安與洛陽宮廟焚毀列於三月","献帝の長安到着と洛陽の宮殿・宗廟の焼失を三月"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷06#董卓"},
  {kind:"historical_sun_jian_jingzhou",date:[191,10],sides:["sun_jian","liu_biao","yuan_shu"],people:["san14-candidate-0551","san14-candidate-0953","san14-candidate-0032"],cities:["changsha","nanyang","jiangxia","xiangyang"],snippets:["關東諸軍分裂，袁術遣孫","関東の諸軍が分裂し、袁"],primarySource:"https://zh.wikisource.org/zh-hant/資治通鑑/卷060"},
  {kind:"historical_yanzhou_counteroffensive",date:[194,6],sides:["wei","lubu"],people:["san14-candidate-0521","san14-candidate-0393","san14-candidate-0987","san14-candidate-0671"],cities:["jiyin","chenliu","dongjun"],snippets:["張邈與陳宮迎立呂布，兗","張邈と陳宮が呂布を迎え"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷01"},
  {kind:"historical_welcome_han_emperor",date:[196,6],sides:["wei"],people:["san14-candidate-0521","san14-candidate-0393","san14-candidate-0689","san14-candidate-0511"],cities:["chenliu","yingchuan","henan"],snippets:["漢獻帝自關中東返，荀彧","献帝が関中から東に戻る"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷01"},
  {kind:"historical_xiapi_expedition",date:[198,9],sides:["wei","lubu","shu"],people:["san14-candidate-0521","san14-candidate-0987","san14-candidate-0952","san14-candidate-0671"],cities:["yingchuan","qiao","xiapi"],snippets:["建安三年，高順攻劉備，","建安3年、高順が劉備を"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷01"},
  {kind:"historical_liyang_campaign",date:[202,9],sides:["wei","yuan_shang","yuan_tan"],people:["san14-candidate-0521","san14-candidate-0034","san14-candidate-0037"],cities:["dongjun","beihai","wei"],snippets:["袁紹去世後，袁尚接掌冀","袁紹の死後、袁尚が冀州"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷01"},
  {kind:"historical_three_visits",date:[207,9],sides:["shu","liu_biao"],people:["san14-candidate-0952","san14-candidate-0446","san14-candidate-0440"],cities:["yiyang","xiangyang"],snippets:["徐庶向劉備推薦諸葛亮。","徐庶が劉備に諸葛亮を推"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷35"},
  {kind:"historical_yizhou_campaign",date:[212,12],sides:["shu","liu_zhang"],people:["san14-candidate-0952","san14-candidate-0938","san14-candidate-0827"],cities:["fuxian","shujun","guanghan"],snippets:["劉璋與劉備因援軍和糧草","援軍と兵糧をめぐって劉"],primarySource:"https://zh.wikisource.org/zh-hant/資治通鑑/卷066"},
  {kind:"historical_xiangfan",date:[219,7],sides:["shu","wei"],people:["san14-candidate-0147","san14-candidate-0518","san14-candidate-0952","san14-candidate-0521"],cities:["nanjun","yiyang","xincheng","xiangyang"],snippets:["關羽由荊州北攻，曹仁據","関羽は荊州から北進し、"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷36"},
  {kind:"historical_memorial",date:[227,2],sides:["shu"],people:["san14-candidate-0440","san14-candidate-0945"],cities:["shujun","hanzhong"],snippets:["建興五年，諸葛亮向劉禪","建興5年、諸葛亮は劉禅"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷35#諸葛亮"},
  {kind:"historical_wuzhang",date:[234,2],sides:["shu","wei"],people:["san14-candidate-0440","san14-candidate-0344"],cities:["hanzhong","fufeng"],snippets:["建興十二年，諸葛亮由斜","建興12年、諸葛亮は斜"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷35#諸葛亮"},
  {kind:"historical_gaopingling",date:[249,1],sides:["wei"],people:["san14-candidate-0344","san14-candidate-0522","san14-candidate-0529"],cities:["henan"],snippets:["曹芳前往祭拜高平陵，司","曹芳が高平陵へ参拝に赴"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷04#齊王"},
  {kind:"historical_wei_invades_shu",date:[263,5],sides:["wei","shu"],people:["san14-candidate-0406","san14-candidate-0720","san14-candidate-0503","san14-candidate-0945"],cities:["fufeng","wudu","hanzhong"],snippets:["景元四年五月，曹奐下詔","景元4年5月、曹奐は鍾"],primarySource:"https://zh.wikisource.org/zh-hant/三國志/卷04#陳留王"},
  {kind:'historical_sun_liu_marriage',date:[209,12],sides:['shu','wu'],people:['liu-bei','sun-shangxiang','sun-quan'],cities:['wujun','nanjun'],snippets:['加入劉備勢力並駐於江陵','劉備軍に加わって江陵に駐在']},
  {kind:'historical_hefei',date:[215,8],sides:['wu','wei'],people:['sun-quan','cao-cao','zhang-liao'],cities:['danyang','lujiang','hefei'],snippets:['合肥','合肥']},
  {kind:'historical_hefei_defense',date:[215,8],sides:['wei','wu'],people:['zhang-liao','sun-quan'],cities:['hefei'],snippets:['合肥','合肥']},
  {kind:'historical_hanzhong_preparation',date:[217,7],sides:['shu','wei'],people:['liu-bei','cao-cao','fa-zheng'],cities:['zitong','baxi','hanzhong'],snippets:['法正勸劉備','法正が劉備に']},
  {kind:'historical_hanzhong',date:[218,1],sides:['shu','wei'],people:['liu-bei','cao-cao'],cities:['zitong','baxi','hanzhong'],snippets:['沿實際路線','実際の経路']},
  {kind:'historical_dingjun',date:[219,1],sides:['shu','wei'],people:['huang-zhong','xiahou-yuan'],cities:['hanzhong'],snippets:['勝負由本場戰鬥決定','勝敗はこの戦闘で決まります']},
  {kind:'historical_nanzhong',date:[225,7],sides:['shu','nanman'],people:['zhuge-liang','meng-huo'],cities:['jianning','zangke','yunnan'],snippets:['春季展開南征','春に南征を始め']},
  {kind:'historical_liaodong',date:[238,1],sides:['wei','gongsun'],people:['cao-rui','sima-yi','gongsun-yuan'],cities:['liaoxi','liaodong'],snippets:['遼西至襄平','遼西から襄平']}
 ];
 for(const {kind,date:[year,month],sides,people,cities,snippets,primarySource} of newCampaigns){
  const event=row(1,kind,{year,month,audience:'world',factions:sides,person_ids:people,city_ids:cities});
  assert(validEvent(event),kind);
  for(const field of ['person_ids','city_ids','factions']){
   assert(!validEvent({...event,[field]:event[field].slice(1)}),kind+' rejects an incomplete '+field);
   assert(!validEvent({...event,[field]:[...event[field],'extra']}),kind+' rejects an extra '+field);
  }
  const playback=fixture([],{portraits:{entry:id=>people.includes(id),html:id=>`<span data-portrait-person="${id}"></span>`}});
  const current=view([event]);
  const cityNames={jiujiang:'壽春',wujun:'吳',nanjun:'江陵',xincheng:'新城',jianning:'建寧',zangke:'牂牁'};
  current.catalog={...catalog,cities:cities.map((id,index)=>({id,name:cityNames[id]||id,position:[300+index*200,300]}))};
  current.catalog.city_history={
   xincheng:{names:[{name:'房陵',end:219},{name:'新城',start:220}]},
   jianning:{names:[{name:'味县',to_date:[225,9]},{name:'建宁',from_date:[225,10]}]}
  };
  playback.i18n.t=(value,language)=>value==='味县'?(language==='ja'?'味県':'味縣'):value;
  const before=JSON.stringify(current);
  playback.events.observe(current,{newGame:true});playback.drain();
  assert(playback.modal.open,kind+' opens automatically');
  if(kind==='historical_dong_zhuo_relocation')assert(!playback.modal.innerHTML.includes('data-event-relocation-effects'),
   'A pre-settlement save still displays the historical account');
  for(const [index,locale] of ['zh-Hant','ja'].entries()){
   playback.i18n.locale=locale;playback.doc.emit('game-language-change');
   assert(playback.modal.innerHTML.includes(KINDS[kind][index]),kind+' renders its title in '+locale);
   assert(playback.modal.innerHTML.includes(snippets[index]),kind+' renders event facts in '+locale);
   assertScene(playback.modal.innerHTML,sceneForEvent(row(1,kind)));
   if(primarySource)assert(playback.modal.innerHTML.includes(primarySource));
   for(const person of people)assert(playback.modal.innerHTML.includes(`data-portrait-person="${person}"`));
   if(kind==='historical_xiangfan'){
    assert.match(playback.modal.innerHTML,/<span class="event-location">[^<]*房陵/);
    assert(!playback.modal.innerHTML.includes('新城'));
    assert(playback.modal.innerHTML.includes(['房陵（上庸方向）直達襄陽','房陵（上庸方面）から襄陽へ直行'][index]));
   }
   if(kind==='historical_nanzhong'){
    const label=['味縣','味県'][index];
    assert(playback.modal.innerHTML.includes(`<span class="event-location"> · ${label}`));
    assert(playback.modal.innerHTML.includes([`孟獲據${label}、牂牁`,`孟獲が${label}・牂牁`][index]));
    assert(!playback.modal.innerHTML.includes('建寧'));
   }
  }
  if(kind==='historical_hefei')assertScene(playback.modal.innerHTML,'historical-hefei');
  if(kind==='historical_sun_liu_marriage'){
   assertScene(playback.modal.innerHTML,'wedding');
   assert(playback.modal.innerHTML.includes('data-event-history="sun-liu-marriage"'));
   assert(playback.modal.innerHTML.includes('資治通鑑/卷066'));
   assert(playback.modal.innerHTML.includes('両都市の支配は従来どおり'));
  }
  playback.modal.querySelector('[data-event-next]').onclick();playback.drain();
  assert(!playback.modal.open);
  assert.equal(JSON.stringify(current),before,'Historical playback does not alter the campaign');
  playback.events.dispose();
 }
 const relocation=row(1,'historical_dong_zhuo_relocation',{month:2,turn:4,audience:'world',factions:['dong_zhuo'],
  person_ids:['san14-candidate-0736'],city_ids:['henan','jingzhao'],details:{
   moved:{gold:21000,grain:420000,population:59500},lost:{gold:7500,grain:150000,population:21200},
   loot:{gold:50000,grain:100000,treasure:93},
   town_before:3,town_after:1,damage_before:7,damage_after:50
  }});
 assert(validEvent(relocation));
 const {loot:recordedLoot,...movementOnly}=relocation.details;
 const legacyLoot={gold:recordedLoot.gold,treasure:recordedLoot.treasure};
 assert(validEvent({...relocation,details:movementOnly}),'Pre-loot settlements remain valid');
 for(const loot of [legacyLoot,{gold:0,grain:0,treasure:0},{gold:50000,grain:100000,treasure:99}])
  assert(validEvent({...relocation,details:{...relocation.details,loot}}));
 for(const change of [{month:3},{city_ids:['jingzhao','henan']},{factions:['wei']},{person_ids:['person-a']}])
  assert(!validEvent({...relocation,...change}),'Relocation applies to the specified time, cities and leader');
 for(const invalid of [
  {town_before:0},{town_after:2},{damage_after:49},{damage_before:51},{extra:true},{moved:null},
  {moved:{gold:1,grain:2}},{lost:{...relocation.details.lost,population:1}},
  {lost:{...relocation.details.lost,grain:-1}},{moved:{...relocation.details.moved,gold:100000000}},
  {moved:{...relocation.details.moved,gold:99950001}},
  {moved:{...relocation.details.moved,grain:99900001},lost:{...relocation.details.lost,grain:0}},
  {loot:null},{loot:[50000,100000,99]},{loot:{gold:50000}},{loot:{...recordedLoot,population:0}},
  {loot:{...recordedLoot,gold:50001}},{loot:{...recordedLoot,gold:'50000'}},
  {loot:{...recordedLoot,grain:-1}},{loot:{...recordedLoot,grain:100000.5}},{loot:{...recordedLoot,grain:100001}},
  {loot:{...recordedLoot,treasure:-1}},{loot:{...recordedLoot,treasure:99.5}},{loot:{...recordedLoot,treasure:100}}
 ])assert(!validEvent({...relocation,details:{...relocation.details,...invalid}}));
 const relocationView=view([relocation]),relocationBefore=JSON.stringify(relocationView),relocationPlayback=fixture([relocation]);
 relocationPlayback.setView(relocationView);
 relocationPlayback.events.observe(relocationView,{newGame:true});relocationPlayback.drain();
 for(const [locale,expected] of [
  ['zh-Hant',['轉入長安','洛陽損失','離散 21200 人','洛陽設施','城町等級 3 → 1、災損 7 → 50','遊戲內結算數值',
   '長安額外入庫','金 50000、寶物 93 件、兵糧 100000','金 50000、寶物 99 件、兵糧 100000，按庫存容量入庫',
   '董卓命呂布發掘帝陵','遊戲中，長安另可接收增撥的兵糧']],
  ['ja',['長安へ移転','洛陽の損失','離散者 21200 人','洛陽の施設','町等級 3 → 1、被害 7 → 50','ゲーム内の処理結果',
   '長安への追加搬入','金 50000、宝物 93 点、兵糧 100000','金 50000、宝物 99 点、兵糧 100000のうち、保管できる分を収納',
   '董卓が呂布に歴代皇帝や公卿らの墓を掘らせ','ゲームでは、長安に兵糧も追加で搬入']]
 ]){
  relocationPlayback.i18n.locale=locale;relocationPlayback.doc.emit('game-language-change');
  const html=relocationPlayback.modal.innerHTML;
  assertScene(html,'historical-dong-zhuo-relocation');
  assert(html.indexOf('data-event-relocation-effects')<html.indexOf('<p class="event-facts">'));
  for(const fragment of [...expected,'金 21000、兵糧 420000、人口 59500 人','金 7500、兵糧 150000','data-relocation-loot',
   'https://zh.wikisource.org/zh-hant/後漢書/卷72#董卓'])assert(html.includes(fragment),fragment);
 }
 relocationPlayback.modal.querySelector('[data-event-next]').onclick();relocationPlayback.drain();
 assert(relocationPlayback.events.history());relocationPlayback.drain();
 selectHistory(relocationPlayback.modal,relocation.id);
 assert(relocationPlayback.modal.innerHTML.includes('金 50000、宝物 93 点、兵糧 100000'),'History renders the amounts credited in the saved receipt');
 assert.equal(JSON.stringify(relocationView),relocationBefore,'Relocation playback leaves amounts in the saved event intact');
 relocationPlayback.events.dispose();
 const earlierRelocation={...relocation,details:movementOnly},earlierPlayback=fixture([earlierRelocation]);
 earlierPlayback.events.observe(view([earlierRelocation]),{newGame:true});earlierPlayback.drain();
 assert(earlierPlayback.modal.innerHTML.includes('data-relocation-moved'));
 assert(!earlierPlayback.modal.innerHTML.includes('data-relocation-loot'),'Pre-loot settlements do not invent a deposit');
 earlierPlayback.events.dispose();
 const legacyRelocation={...relocation,details:{...movementOnly,loot:legacyLoot}},legacyPlayback=fixture([legacyRelocation]);
 legacyPlayback.events.observe(view([legacyRelocation]),{newGame:true});legacyPlayback.drain();
 assert(legacyPlayback.modal.innerHTML.includes('陵墓所得入長安'));
 assert(legacyPlayback.modal.innerHTML.includes('金 50000、寶物 93 件（金 50000、寶物 99 件，按庫存容量入庫）'));
 assert(!legacyPlayback.modal.innerHTML.includes('兵糧 100000'),'Earlier loot receipts show only the recorded deposit');
 legacyPlayback.events.dispose();
 const modernRelocation={...relocation,details:{...relocation.details,troops_to_reserves:250,
  moved:{...relocation.details.moved,troops:5100},lost:{...relocation.details.lost,troops:1700}}};
 assert(validEvent(modernRelocation));
 assert(!validEvent({...modernRelocation,details:{...modernRelocation.details,troops_to_reserves:5101}}));
 for(const field of ['gold','grain','population','troops']){
  const fractional={...modernRelocation.details.moved,[field]:modernRelocation.details.moved[field]+1};
  assert(!validEvent({...modernRelocation,details:{...modernRelocation.details,moved:fractional}}));
 }
 const modernPlayback=fixture([modernRelocation]);
 modernPlayback.events.observe(view([modernRelocation]),{newGame:true});modernPlayback.drain();
 assert(modernPlayback.modal.innerHTML.includes('兵士 5100 人（其中 250 人編入預備兵）'));
 assert(modernPlayback.modal.innerHTML.includes('兵士 1700 人'));
 modernPlayback.events.dispose();
 const reserveRelocation={...relocation,details:{...relocation.details,
  moved:{...relocation.details.moved,reserves:1200},lost:{...relocation.details.lost,reserves:400}}};
 assert(validEvent(reserveRelocation));
 assert(!validEvent({...reserveRelocation,details:{...reserveRelocation.details,troops_to_reserves:0}}));
 assert(!validEvent({...reserveRelocation,details:{...reserveRelocation.details,lost:{...reserveRelocation.details.lost,reserves:401}}}));
 const reservePlayback=fixture([reserveRelocation]);
 reservePlayback.events.observe(view([reserveRelocation]),{newGame:true});reservePlayback.drain();
 assert(reservePlayback.modal.innerHTML.includes('預備兵 1200 人'));
 assert(reservePlayback.modal.innerHTML.includes('預備兵 400 人'));
 reservePlayback.events.dispose();
 const founding=(id,kind='faction_founded',extra={})=>row(id,kind,{year:184,month:11,day:1,turn:28,audience:'world',
  person_ids:['historical-beigong-boyu','historical-li-wenhou'],city_ids:['jincheng'],factions:['beigong_boyu'],
  details:{founding_id:'liangzhou-revolt-184-11',reason:kind==='faction_founded'?'formed':'leader_unavailable',reserves:kind==='faction_founded'?1200:0},...extra});
 const formed=founding(1),skipped=founding(2,'faction_founding_skipped');
 assert(validEvent(formed));assert(validEvent(skipped));
 assert(validEvent({...formed,city_ids:['jincheng','tianshui']}),'A joint founding may concern two cities');
 assert(validEvent({...formed,details:{...formed.details,reserves:0}}),'An empty existing reserve still permits a zero-troop founding');
 assert(validEvent({...formed,details:{...formed.details,reserves:2000}}));
 for(const event of [formed,skipped]){
  for(const change of [{day:11},{audience:'player'},{city_ids:[]},{city_ids:['jincheng','longxi','home']},{city_ids:['jincheng','jincheng']},{city_ids:['']},
   {factions:[]},{factions:['beigong_boyu','song_jian']},{factions:['']},{person_ids:[]},
   {person_ids:['historical-beigong-boyu','historical-beigong-boyu']},{person_ids:['']},
   {person_ids:Array.from({length:101},(_,i)=>'historical-'+i)}])assert(!validEvent({...event,...change}));
  for(const change of [{founding_id:''},{founding_id:'x'.repeat(81)},{founding_id:'<script>'},{founding_id:1},
   {reason:'unknown'},{reserves:-1},{reserves:1.5},{reserves:true},{extra:1}])assert(!validEvent({...event,details:{...event.details,...change}}));
  for(const key of ['founding_id','reason','reserves']){const details={...event.details};delete details[key];assert(!validEvent({...event,details}));}
 }
 assert(!validEvent({...formed,details:{...formed.details,reserves:2001}}));
 assert(!validEvent({...formed,details:{...formed.details,reason:'city_occupied'}}));
 assert(!validEvent({...skipped,details:{...skipped.details,reason:'formed'}}));
 assert(!validEvent({...skipped,details:{...skipped.details,reserves:1}}));
 const song=founding(3,'faction_founded',{person_ids:['historical-song-jian'],city_ids:['longxi'],factions:['song_jian'],details:{founding_id:'song-jian-rise-184-11',reason:'formed',reserves:999}});
 assert(validEvent(song));assert(!validEvent({...song,details:{...song.details,reserves:1001}}));
 const occupied={...song,id:4,kind:'faction_founding_skipped',details:{...song.details,reason:'city_occupied',reserves:0}};
 const recruits=[{person_id:'historical-beigong-boyu',name:'北宮伯玉'},{person_id:'historical-li-wenhou',name:'李文侯'},{person_id:'historical-song-jian',name:'宋建'}],portraitCalls=[];
 const revoltCatalog={...catalog,scenario_id:'mainland184-02',library:[...catalog.library,...recruits],
  cities:[...catalog.cities,{id:'jincheng',name:'金城',position:[240,160]},{id:'longxi',name:'隴西',position:[320,240]}],
  // A skipped future faction is absent from the selectable/active roster.
  scheduled_factions:[{id:'beigong_boyu',name:'北宮伯玉勢力',city:'jincheng'},{id:'song_jian',name:'宋建勢力',city:'longxi'}]};
 const revoltView={...view([formed,skipped,song,occupied]),catalog:revoltCatalog},revoltBefore=JSON.stringify(revoltView),revolt=fixture([],{portraits:{
  entry:id=>recruits.some(p=>p.person_id===id)?{path:'/assets/portraits/generated/'+id+'.png'}:null,
  html(id,name){portraitCalls.push([id,name]);return `<img data-portrait-person="${id}" src="/assets/portraits/generated/${id}.png" alt="${name}">`;}
 }});
 revolt.setView(revoltView);revolt.events.observe(revoltView,{newGame:true});revolt.drain();
 assert.deepEqual(revolt.events.snapshot().active,[1,3]);assert.deepEqual(revolt.events.snapshot().pending,[[2,4]],'Interleaved world results retain all founding and skipped reports in separate batches');
 assert(revolt.modal.innerHTML.includes('地方勢力起兵'));assert(revolt.modal.innerHTML.includes('原有預備兵編入1200兵'));assert(revolt.modal.innerHTML.includes('每人至多1000兵'));
 assertScene(revolt.modal.innerHTML,'faction-founded');
 assert(revolt.modal.innerHTML.includes('data-portrait-person="historical-beigong-boyu"'));assert(revolt.modal.innerHTML.includes('data-portrait-person="historical-li-wenhou"'));
 assert(revolt.modal.innerHTML.includes('data-event-history="liangzhou-184"'));assert(revolt.modal.innerHTML.includes('後漢書/卷8'));assert(revolt.modal.innerHTML.includes('上旬不是史料確切起事日'));
 assert(revolt.modal.innerHTML.includes('rel="noopener noreferrer"'));const revoltSnapshot=revolt.events.snapshot();
 revolt.i18n.locale='ja';revolt.doc.emit('game-language-change');assert(revolt.modal.innerHTML.includes('地方勢力の挙兵'));assert(revolt.modal.innerHTML.includes('予備兵から1200'));assert(revolt.modal.innerHTML.includes('史実の背景'));assert(revolt.modal.innerHTML.includes('共に将軍'));
 assert.deepEqual(revolt.events.snapshot(),revoltSnapshot);assert.equal(JSON.stringify(revoltView),revoltBefore);
 assert(revolt.modal.innerHTML.includes('data-event-history="song-jian-184"'));assert(revolt.modal.innerHTML.includes('建国した正確な月は不明'));assert(revolt.modal.innerHTML.includes('別の勢力として処理'));assert(revolt.modal.innerHTML.includes('三國志/卷09'));assert(revolt.modal.innerHTML.includes('data-portrait-person="historical-song-jian"'));
 revolt.modal.querySelector('[data-event-next]').onclick();assert(revolt.modal.innerHTML.includes('挙兵の不成立'));assert(revolt.modal.innerHTML.includes('北宮伯玉は金城'));assert(revolt.modal.innerHTML.includes('登用済み'));assert(!revolt.modal.innerHTML.includes('beigong_boyu'));
 revolt.i18n.locale='zh-Hant';revolt.doc.emit('game-language-change');assert(revolt.modal.innerHTML.includes('十一月不是已證的建國月'));
 assert(revolt.modal.innerHTML.includes('宋建原定於隴西起兵'));assert(revolt.modal.innerHTML.includes('城池已易主'));assert(!revolt.modal.innerHTML.includes('song_jian'));
 revolt.modal.querySelector('[data-event-next]').onclick();revolt.events.observe(revoltView);revolt.drain();assert(!revolt.modal.open,'Acknowledged or skipped founding results do not repeat on ordinary render');
 assert.equal(JSON.stringify(revoltView),revoltBefore,'Revolt display, language changes and acknowledgement never edit troops, ownership, event receipts or RNG');
 assert(revolt.events.history());revolt.drain();assert(revolt.modal.innerHTML.includes('地方勢力起兵'));assert.equal(JSON.stringify(revoltView),revoltBefore);revolt.events.dispose();
 const coupPeople=['historical-bian-zhang','historical-beigong-boyu','historical-li-wenhou','san14-candidate-0166'],
  coup=row(5,'faction_coup',{year:186,month:12,day:1,turn:103,audience:'world',person_ids:coupPeople,city_ids:['jincheng','tianshui'],factions:['bian_zhang'],details:{coup_id:'han-sui-coup-186-12',reason:'executed',released_troops:1200}}),
  coupSkip={...coup,id:6,kind:'faction_coup_skipped',city_ids:[],details:{...coup.details,reason:'conditions_changed',released_troops:0}};
 assert(validEvent(coup));assert(validEvent(coupSkip));assert(validEvent({...coup,details:{...coup.details,released_troops:0}}));assert(validEvent({...coup,details:{...coup.details,released_troops:3000}}));
 for(const event of[coup,coupSkip]){
  for(const change of[{day:11},{audience:'player'},{person_ids:coupPeople.slice(0,3)},{person_ids:[...coupPeople,'person-a']},
   {person_ids:[...coupPeople.slice(0,3),coupPeople[0]]},{city_ids:['jincheng','jincheng']},{city_ids:['']},{city_ids:Array.from({length:101},(_,i)=>'city-'+i)},{factions:[]},{factions:['bian_zhang','shu']},{factions:['']}])assert(!validEvent({...event,...change}));
  for(const change of[{coup_id:''},{coup_id:'x'.repeat(81)},{coup_id:'<script>'},{coup_id:3},{reason:'unknown'},
   {released_troops:-1},{released_troops:true},{released_troops:1.5},{extra:1}])assert(!validEvent({...event,details:{...event.details,...change}}));
  for(const key of['coup_id','reason','released_troops']){const details={...event.details};delete details[key];assert(!validEvent({...event,details}));}
 }
 assert(!validEvent({...coup,city_ids:[]}));assert(validEvent({...coup,details:{...coup.details,released_troops:30000}}));assert(!validEvent({...coup,details:{...coup.details,released_troops:30001}}));assert(!validEvent({...coup,details:{...coup.details,reason:'conditions_changed'}}));
 assert(!validEvent({...coupSkip,details:{...coupSkip.details,reason:'executed'}}));assert(!validEvent({...coupSkip,details:{...coupSkip.details,released_troops:1}}));
 const coupNames=['邊章','北宮伯玉','李文侯','韓遂'],coupCatalog={...revoltCatalog,
  library:[...revoltCatalog.library,...coupPeople.filter(id=>!revoltCatalog.library.some(p=>p.person_id===id)).map(id=>({person_id:id,name:coupNames[coupPeople.indexOf(id)]}))],
  cities:[...revoltCatalog.cities,{id:'tianshui',name:'天水',position:[400,220]}],
  factions:[...catalog.factions,{id:'bian_zhang',name:'韓遂勢力',captain:'韓遂',city:'jincheng'}],scheduled_factions:[{id:'bian_zhang',name:'邊章勢力',captain:'邊章',city:'jincheng'}]},
  coupView={...view([coup,coupSkip]),catalog:coupCatalog},coupBefore=JSON.stringify(coupView),coupPlayback=fixture([],{portraits:{
   entry:id=>coupPeople.includes(id)?{path:'/assets/portraits/generated/'+id+'.png'}:null,
   html(id,name){return `<span data-portrait-person="${id}">${name}</span>`;}
  }});
 coupPlayback.setView(coupView);coupPlayback.events.observe(coupView,{newGame:true});coupPlayback.drain();
 assert(coupPlayback.modal.innerHTML.includes('勢力內部奪權'));assert(coupPlayback.modal.innerHTML.includes('韓遂奪取原勢力主導權並自立'));assert(coupPlayback.modal.innerHTML.includes('釋放兵員1200'));assert(coupPlayback.modal.innerHTML.includes('data-event-history="han-sui-186"'));
 for(const id of coupPeople)assert(coupPlayback.modal.innerHTML.includes(`data-portrait-person="${id}"`));
 assert(coupPlayback.modal.innerHTML.includes('另記邊章病卒'));assert(coupPlayback.modal.innerHTML.includes('不是三書一致記載'));assert(coupPlayback.modal.innerHTML.includes('也不主張韓遂史實稱王'));assert(coupPlayback.modal.innerHTML.includes('資治通鑑/卷058'));
 const coupSnapshot=coupPlayback.events.snapshot();coupPlayback.i18n.locale='ja';coupPlayback.doc.emit('game-language-change');assert(coupPlayback.modal.innerHTML.includes('勢力内の政変'));assert(coupPlayback.modal.innerHTML.includes('韓遂が元の勢力の主導権を奪って自立'));assert(coupPlayback.modal.innerHTML.includes('配下兵1200'));assert(coupPlayback.modal.innerHTML.includes('辺章の病死'));assert.deepEqual(coupPlayback.events.snapshot(),coupSnapshot);
 coupPlayback.modal.querySelector('[data-event-next]').onclick();assert(coupPlayback.modal.innerHTML.includes('政変の不成立'));assert(coupPlayback.modal.innerHTML.includes('殺害や強制的な所属変更を行いません'));assert(!coupPlayback.modal.innerHTML.includes('conditions_changed'));
 coupPlayback.modal.querySelector('[data-event-next]').onclick();coupPlayback.events.observe(coupView);coupPlayback.drain();assert(!coupPlayback.modal.open);assert.equal(JSON.stringify(coupView),coupBefore,'A coup popup and acknowledgement never kill, transfer or release troops themselves');coupPlayback.events.dispose();
 const acquired=row(1,'equipment_acquired',{person_ids:['person-a','person-b'],details:{actor:'person-a',target:'person-a',from_person:'person-b',slot:'weapon',item:6,previous:0,method:'duel',battle_id:'battle-1',chance:30,roll:29}});
 assert(validEvent(acquired));
 for(const change of [{roll:30},{chance:101},{item:29},{previous:6},{method:'owned'},{battle_id:'battle-0'}])assert(!validEvent({...acquired,details:{...acquired.details,...change}}));
 const reserved=row(2,'equipment_acquired',{details:{actor:'person-a',target:'person-a',from_person:'person-a',slot:'weapon',item:15,previous:0,method:'owned',battle_id:null,chance:0,roll:-1}});assert(validEvent(reserved));
 assert(!validEvent({...reserved,person_ids:['person-b']}));
 assert(validEvent(row(1)));for(const bad of [{id:0},{kind:'<script>'},{month:13},{day:31},{audience:'other'},{person_ids:[3]},{details:[]},{turn:0}])assert(!validEvent({...row(1),...bad}));
 assert.deepEqual(eventRows({game:{extension:{events:{items:{}}}}}),[]);
 assert.notEqual(campaignKey(view([])),campaignKey(view([],2027)));
 const originalRows=[row(3),row(2),row(1)];const source=JSON.stringify(originalRows);assert.deepEqual(eventRows(view(originalRows)).map(x=>x.id),[1,2,3]);assert.equal(JSON.stringify(originalRows),source);
 const archived={...relocation,id:1},recent=[row(4),row(7,'march_arrived',{factions:['wei']}),row(8,'battle_started')];
 const historyView=view(recent),historyFixture=fixture();
 historyView.game.extension.events.milestones=[archived,{...recent[2]},{...archived}];
 const historyBytes=JSON.stringify(historyView);
 assert.deepEqual(historyRows(historyView).map(event=>event.id),[8,7,4,1]);
 historyFixture.setView(historyView);historyFixture.events.observe(historyView,{baseline:true});historyFixture.drain();
 assert(historyFixture.events.history());assert(historyFixture.modal.innerHTML.includes('data-event-history-list'));
 assert.deepEqual(visibleHistoryIds(historyFixture.modal),[8,7,4,1]);
 historyFilter(historyFixture.modal,'own');assert.deepEqual(visibleHistoryIds(historyFixture.modal),[8,4]);
 historyFilter(historyFixture.modal,'battle');assert.deepEqual(visibleHistoryIds(historyFixture.modal),[8,7]);
 historyFilter(historyFixture.modal,'historical');assert.deepEqual(visibleHistoryIds(historyFixture.modal),[1]);
 selectHistory(historyFixture.modal,1);assertScene(historyFixture.modal.innerHTML,'historical-dong-zhuo-relocation');
 assert(historyFixture.modal.innerHTML.includes('data-event-relocation-effects'));
 historyFixture.i18n.locale='ja';historyFixture.doc.emit('game-language-change');assert(historyFixture.modal.innerHTML.includes('一覧へ戻る'));
 assert(historyFixture.modal.emit('cancel').defaultPrevented,'Escape returns from details to the list');
 assert.deepEqual(visibleHistoryIds(historyFixture.modal),[1]);assert.equal(historyFixture.modal.focused,'data-event-history-entry="1"');
 assert.equal(JSON.stringify(historyView),historyBytes);
 const nextHistoryView=view([...recent,row(9)]);historyFixture.events.observe(nextHistoryView);historyFixture.drain();
 assert.deepEqual(historyFixture.events.snapshot().pending,[[9]],'A pending campaign notification waits beside read-only history');
 historyFixture.modal.querySelector('[data-event-history-close]').onclick();historyFixture.drain();
 assert.deepEqual(historyFixture.events.snapshot().active,[9]);historyFixture.events.dispose();
 assert.deepEqual(groupRows([row(1,'officer_appeared'),row(2,'officer_appeared'),row(3,'officer_death'),row(4,'officer_death',{turn:2})]).map(g=>g.length),[2,1,1]);
 const facilityRows=[
  row(1,'town_developed',{details:{actor:'person-a',from_town:1,to_town:2,gold:200}}),
  row(2,'officer_treated',{details:{actor:'person-a',target:'person-a',gold:50,before:40,after:80}}),
  row(3,'officer_studied',{details:{actor:'person-a',target:'person-a',gold:10,before:79,after:88,bonus:9}}),
  row(4,'grain_traded',{details:{actor:'person-a',direction:'buy',batches:3,grain:300,gold:30,rate:10}}),
  row(5,'equipment_bought',{details:{actor:'person-a',target:'person-a',slot:'weapon',item:4,previous:0,gold:250}}),
  row(6,'prevention_improved',{details:{actor:'person-a',gold:18,gain:12,repair:4,preparedness_before:60,preparedness_after:72,damage_before:4,damage_after:0}}),
  row(7,'city_disaster',{person_ids:[],details:{disaster:'drought',gold:0,grain:80,reserves:40,rate:4,preparedness_before:60,preparedness_after:54,damage_before:0,damage_after:4}})
 ];
 for(const r of facilityRows){assert(validEvent(r));assert(!validEvent({...r,details:{...r.details,extra:1}}));assert(!validEvent({...r,details:{...r.details,gold:-1}}));}
 const upgradedTown={...facilityRows[0],details:{...facilityRows[0].details,gold:500,grain:2000}};
 assert(validEvent(upgradedTown));
 assert(!validEvent({...upgradedTown,details:{...upgradedTown.details,grain:1999}}));
 assert(!validEvent({...facilityRows[6],details:{...facilityRows[6].details,preparedness_before:100}}));
 assert(!validEvent({...facilityRows[3],details:{...facilityRows[3].details,grain:301}}));
 const marketTrade={...facilityRows[3],details:{...facilityRows[3].details,grain:3000,market_city:facilityRows[3].city_ids[0]}};
 assert(validEvent(marketTrade,129,50));
 assert(!validEvent({...marketTrade,details:{...marketTrade.details,market_city:'foreign'}},129,50));
 const battleTrade={...marketTrade,details:{...marketTrade.details,market_city:'foreign',battle_id:'battle-1',side:'attackers',destination:'battle'}};
 assert(validEvent(battleTrade,129,50));
 assert(!validEvent({...facilityRows[2],details:{...facilityRows[2].details,before:80}}));
 const sites=fixture(),sitesView=view([upgradedTown,...facilityRows.slice(1),{...facilityRows[5],id:8,factions:['wei']}]);const sitesBytes=JSON.stringify(sitesView);
 sites.events.observe(sitesView,{newGame:true});sites.drain();assertScene(sites.modal.innerHTML,'town-developed');assert(sites.modal.innerHTML.includes('町等級')||sites.modal.innerHTML.includes('城町'));
 assert(sites.modal.innerHTML.includes('500金和2000糧'));
 for(let n=0;n<5;n++)sites.modal.querySelector('[data-event-next]').onclick();
 assert(sites.modal.innerHTML.includes('60 → 72'));assertScene(sites.modal.innerHTML,'prevention-improved');sites.i18n.locale='ja';sites.doc.emit('game-language-change');assert(sites.modal.innerHTML.includes('防災整備'));
 sites.modal.querySelector('[data-event-next]').onclick();assert(sites.modal.innerHTML.includes('干ばつ'));assertScene(sites.modal.innerHTML,'drought');
 assert(!sites.events.snapshot().pending.length);assert.equal(JSON.stringify(sitesView),sitesBytes);sites.events.dispose();
 const drought=facilityRows[6],flood={...drought,details:{...drought.details,disaster:'flood',gold:40,reserves:0}},floodModal=fixture([flood]);
 assert(validEvent(flood));
 assert.deepEqual(groupRows([drought,flood,{...drought,id:9}]).map(g=>g.map(sceneForEvent)),[['drought','drought'],['flood']]);
 floodModal.events.observe(view([flood]),{newGame:true});floodModal.drain();
 assertScene(floodModal.modal.innerHTML,'flood');
 floodModal.events.dispose();
 const reward=row(1,'officer_rewarded',{person_ids:['person-a','person-b'],details:{actor:'person-a',target:'person-b',kind:'gold',amount:100,gain:5,loyalty_before:80,loyalty_after:85}});
 assert(validEvent(reward));
 for(const bad of [{amount:101},{gain:0},{gain:6},{loyalty_after:101},{loyalty_before:80.5},{kind:'evil'}])assert(!validEvent({...reward,details:{...reward.details,...bad}}));
 assert(!validEvent({...reward,person_ids:['person-b']}));
 const found=row(2,'treasure_found',{details:{actor:'person-a',amount:1,chance:60,gold:20}});
 assert(validEvent(found));assert(!validEvent({...found,details:{...found.details,chance:99}}));
 assert(validEvent(row(3,'treasure_search_failed',{details:{actor:'person-a',amount:0,chance:60,gold:20}})));
 assert(validEvent(row(4,'treasure_sold',{details:{actor:'person-a',amount:2,gold:200}})));
 assert(!validEvent(row(4,'treasure_sold',{details:{actor:'person-a',amount:2,gold:201}})));
 assert(validEvent(row(5,'governor_assigned',{person_ids:[],details:{governor:null,mode:'auto'}})));
 assert(!validEvent(row(5,'governor_assigned',{person_ids:[],details:{governor:null,mode:'manual'}})));
 const gifts=fixture();gifts.parent.open=true;
 const giftView=view([reward,{...reward,id:2,factions:['wei']},{...found,id:3}]);const giftBytes=JSON.stringify(giftView);
 gifts.events.observe(giftView,{newGame:true});gifts.drain();assert(!gifts.modal.open);
 gifts.parent.open=false;gifts.parent.emit('close');gifts.drain();assert.deepEqual(gifts.events.snapshot().active,[1]);
 assert(gifts.modal.innerHTML.includes('80 → 85'));assertScene(gifts.modal.innerHTML,'officer-rewarded');assert(gifts.modal.innerHTML.includes('曹操'));
 gifts.i18n.locale='ja';gifts.doc.emit('game-language-change');assert(gifts.modal.innerHTML.includes('武将への褒美'));assert(gifts.modal.innerHTML.includes('資金100'));
 gifts.modal.querySelector('[data-event-next]').onclick();assert.deepEqual(gifts.events.snapshot().active,[3]);
 assert(gifts.modal.innerHTML.includes('宝の発見'));assert.equal(JSON.stringify(giftView),giftBytes);gifts.events.dispose();
 const salary=staffRow(2,'staff_salary',{details:{amount:5,paid:0,bonus:{gold:0,grain:0,reserves:0},counts:{staff:1,total_unpaid:1,cities:1}}});
 const transport=row(8,'transport_departed',{person_ids:['clerk-000001'],city_ids:['home','enemy'],details:{convoy_id:1,gold:100,grain:300,reserves:50,treasure:2,lost:0,reason:'outbound'}}),work=row(9,'domestic_report',{person_ids:[],details:{gold:20,grain:30,reserves:180,morale:150,cities:30,reason:'turn'}});
 const receipt={cargo_dispatched:300,cargo_received:0,cargo_rations:0,cargo_route_loss:0,cargo_weather_loss:0,
  cargo_delivered:0,cargo_returned:0,cargo_abandoned:0,cargo_remaining:300,cargo_loss_remainder:0,
  escort_base_grain:0,escort_extra_grain:0};
 const fundedTransport={...transport,details:{...transport.details,grain_receipt:receipt}};
 assert(validEvent(fundedTransport));
 for(const patch of [{cargo_remaining:299},{cargo_loss_remainder:10000000},{escort_base_grain:false},{extra:0}]){
  assert(!validEvent({...fundedTransport,details:{...fundedTransport.details,grain_receipt:{...receipt,...patch}}}));
 }
 assert(!validEvent({...work,details:{...work.details,grain_receipt:receipt}}));
 // Verified art is selected by event kind for both the player's automatic
 // queue and AI history. Playback still consumes only copied event snapshots.
 const artCalls=[],originalUI={
  scene(id,{locale,className}){artCalls.push([id,locale,className]);return `<img class="${className}" data-original-scene="${id}" src="/assets/original-ui/${id}.png" alt="${locale==='ja'?'原版の挿絵':'原版插圖'}">`;},
  icon(){assert.fail('Event illustrations must not request a corner icon');}
 };
 const sale=row(10,'treasure_sold',{details:{actor:'person-a',amount:2,gold:200}}),artExamples=[
  [facilityRows[4],'armory'],[facilityRows[3],'market'],[transport,'sortie'],[fundedTransport,'sortie']
 ];
 for(const [event,id]of artExamples){
  const state=view([event]),bytes=JSON.stringify(state),visual=fixture([event],{originalUI});
  visual.events.observe(state,{newGame:true});visual.drain();
  assert(visual.modal.innerHTML.includes(`data-original-scene="${id}"`),event.kind+' selects the corresponding verified art');
  assert(visual.modal.innerHTML.includes('event-art-original original-ui-frame'));
  assert.doesNotMatch(visual.modal.innerHTML,/event-map|event-facility|event-treasure|event-original-icon/);
  assert(visual.modal.innerHTML.includes('event-location'));assert(visual.modal.innerHTML.includes('成都'));
  if(event.person_ids.includes('person-a'))assert(visual.modal.innerHTML.indexOf('data-event-scene=')<visual.modal.innerHTML.indexOf('event-people'),'Portraits follow the scene rather than obscuring it');
  if(event.kind==='transport_departed')assert(visual.modal.innerHTML.includes('data-event-art-use="remake-adaptation"'));
  assertScene(visual.modal.innerHTML,sceneForEvent(event));
  assert.match(visual.modal.innerHTML,/<details class="event-archive"[^>]*>\s*<summary>原版插圖<\/summary>/);
  const cursor=visual.events.snapshot();visual.i18n.locale='ja';visual.doc.emit('game-language-change');
  assert(visual.modal.innerHTML.includes('原版の挿絵'));assert.deepEqual(visual.events.snapshot(),cursor);
  assert(!visual.modal.innerHTML.includes('尚待核實'));assert(!visual.modal.innerHTML.includes('本作での転用'));
  visual.modal.querySelector('[data-event-next]').onclick();visual.events.observe(state);visual.drain();assert(!visual.modal.open,'Acknowledged art does not repeat');
  assert(visual.events.history());visual.drain();selectHistory(visual.modal,event.id);assert(visual.modal.innerHTML.includes(`data-original-scene="${id}"`));
  visual.modal.querySelector('[data-event-history-back]').onclick();assert.equal(JSON.stringify(state),bytes,'Display, locale, acknowledgement and replay preserve resources and RNG');visual.events.dispose();
 }
 assert(artCalls.every(([,locale,className])=>['zh-Hant','ja'].includes(locale)&&className==='event-original-scene'));
 const aiArt={...facilityRows[4],id:9,factions:['wei']},batchedArt=view([facilityRows[3],{...facilityRows[3],id:8},aiArt]),batchedVisual=fixture([],{originalUI});
 const batchBytes=JSON.stringify(batchedArt);batchedVisual.setView(batchedArt);batchedVisual.events.observe(batchedArt,{newGame:true});batchedVisual.drain();
 assert.deepEqual(batchedVisual.events.snapshot().active,[4,8]);assert.deepEqual(batchedVisual.events.snapshot().pending,[]);assert(batchedVisual.modal.innerHTML.includes('共2項'));
 assert.equal((batchedVisual.modal.innerHTML.match(/data-original-scene=/g)||[]).length,1,'Same-kind batches retain a single scene');
 batchedVisual.modal.querySelector('[data-event-next]').onclick();assert(batchedVisual.events.history());batchedVisual.drain();selectHistory(batchedVisual.modal,9);assert(batchedVisual.modal.innerHTML.includes('data-original-scene="armory"'),'AI history uses the same scene mapping');
 assert.equal(JSON.stringify(batchedArt),batchBytes);batchedVisual.events.dispose();
 for(const missing of [undefined,{}, {scene:()=>''}]){
  const fallback=fixture([facilityRows[4]],{originalUI:missing});fallback.events.observe(view([facilityRows[4]]),{newGame:true});fallback.drain();assertScene(fallback.modal.innerHTML,'equipment-bought');fallback.events.dispose();
 }
 for(const event of [acquired,row(11,'battle_started'),facilityRows[1],facilityRows[2],facilityRows[6],found,sale]){
  const fallback=fixture([event],{originalUI});fallback.events.observe(view([event]),{newGame:true});fallback.drain();assertScene(fallback.modal.innerHTML,sceneForEvent(event));assert(!fallback.modal.innerHTML.includes('event-art-original'));fallback.events.dispose();
 }
 assert(validEvent(transport));assert(validEvent(work));for(const bad of [{convoy_id:0},{gold:-1},{lost:1.5},{reason:'<script>'},{unknown:1}])assert(!validEvent({...transport,details:{...transport.details,...bad}}));
 const training=fixture([work]),trainingBefore=JSON.stringify(work);for(const locale of ['zh-Hant','ja']){training.i18n.locale=locale;const message=training.events.description(work);assert(message.includes(locale==='ja'?'練度の成果は150':'訓練度成果150'));assert(!message.includes('士氣'));assert(!message.includes('士気'));}assert.equal(JSON.stringify(work),trainingBefore,'Renaming historical training reports preserves their saved numerical details');
 const frontierWork={...work,details:{...work.details,cities:129,morale:12900}};
 assert(validEvent(frontierWork,129));assert(!validEvent(frontierWork,126));
 assert(!validEvent({...frontierWork,details:{...frontierWork.details,morale:12901}},129));
 assert(!validEvent({...work,details:{...work.details,reason:'unknown'}}));
 assert.deepEqual(groupRows([transport,{...transport,id:9},work]).map(g=>g.length),[2,1]);
 for(const kind of ['march_resupplied','march_starvation','march_retreat']){
  const sample=supplyRow(20,kind);assert(validEvent(sample));
  for(const details of [{unit_kind:'battle'},{unit_kind:[]},{unit_id:0},{unit_id:true},{grain:-1},{lost:1.5},
   {shortage_days:-1},{shortage_days:true},{reason:'<script>'},{extra:1}])assert(!validEvent({...sample,details:{...sample.details,...details}}));
  assert(!validEvent({...sample,audience:'world'}));assert(!validEvent({...sample,factions:[]}));assert(!validEvent({...sample,city_ids:[]}));
  assert(!validEvent({...sample,city_ids:['home','home']}));assert(!validEvent({...sample,person_ids:['person-a','person-a']}));
  assert(!validEvent({...sample,person_ids:Array.from({length:101},(_,i)=>'person-'+i)}));
 }
 assert(!validEvent({...supplyRow(20),details:{...supplyRow(20).details,grain:0}}));
 assert(!validEvent({...supplyRow(20,'march_starvation'),details:{...supplyRow(20,'march_starvation').details,shortage_days:0}}));
 assert(!validEvent({...supplyRow(20,'march_retreat'),details:{...supplyRow(20,'march_retreat').details,lost:1}}));
 const waitingBase=supplyRow(25,'march_retreat');
 const fundedWait={...waitingBase,person_ids:[],city_ids:['home'],
  details:{...waitingBase.details,reason:'node_wait_rescue',convoy_id:2,eta_days:1}};
 const noExit={...fundedWait,details:{...waitingBase.details,reason:'node_wait_no_exit'}};
 assert(validEvent(fundedWait));assert(validEvent(noExit));
 for(const options of [{eta_days:0},{eta_days:11},{convoy_id:0},{convoy_id:null}])
  assert(!validEvent({...fundedWait,details:{...fundedWait.details,...options}}));
 const waits=fixture();
 for(const locale of ['zh-Hant','ja']){
  waits.i18n.locale=locale;
  assert(waits.events.description(fundedWait).includes(locale==='ja'?'輸送隊 2':'補給隊 2'));
  assert(waits.events.description(noExit).includes(locale==='ja'?'受け入れ先':'接收的退路'));
 }
 const supplies=fixture(),supplyView=view([supplyRow(20),supplyRow(21,'march_starvation'),
  supplyRow(22,'march_resupplied',{details:{...supplyRow(22).details,unit_kind:'convoy',unit_id:8,reason:'convoy'}}),
  supplyRow(23,'march_retreat'),supplyRow(24,'march_starvation',{factions:['wei']})]),supplyBefore=JSON.stringify(supplyView);
 supplies.events.observe(supplyView,{newGame:true});supplies.drain();
 assert.deepEqual(supplies.events.snapshot().active,[20,22],'Same-turn replenishments share one read-only scene');
 assert.deepEqual(supplies.events.snapshot().pending,[[21],[23]],'AI supply events do not interrupt the player');
 assert(supplies.modal.innerHTML.includes('行軍補給到達'));assertScene(supplies.modal.innerHTML,'march-resupplied');
 assert(supplies.modal.innerHTML.includes('data-portrait-person="person-a"'));assert(supplies.modal.innerHTML.includes('增加隨軍糧20'));
 const supplySnapshot=supplies.events.snapshot();supplies.i18n.locale='ja';supplies.doc.emit('game-language-change');
 assert(supplies.modal.innerHTML.includes('行軍部隊への補給'));assert(supplies.modal.innerHTML.includes('携行兵糧を20補充'));
 assert.deepEqual(supplies.events.snapshot(),supplySnapshot);assert.equal(JSON.stringify(supplyView),supplyBefore);
 supplies.modal.querySelector('[data-event-next]').onclick();assert(supplies.modal.innerHTML.includes('今回の兵力損失は3'));
 assert(supplies.modal.innerHTML.includes('武将の戦死はありません'));
 supplies.modal.querySelector('[data-event-next]').onclick();assert(supplies.modal.innerHTML.includes('部隊の自動撤退'));
 assert(supplies.modal.innerHTML.includes('瞬時には戻りません'));supplies.modal.querySelector('[data-event-next]').onclick();assert(!supplies.modal.open);
 assert.equal(JSON.stringify(supplyView),supplyBefore,'Acknowledging supply, hunger and retreat never changes a save or RNG');
 assert(validEvent(staffRow(1)));assert(validEvent(salary));
 const partSalary={...salary,details:{...salary.details,paid:3,grain_amount:10,grain_paid:5}};
 assert(validEvent(partSalary));assert(!validEvent({...partSalary,details:{...partSalary.details,grain_paid:11}}));
 for(const details of [{staff_id:'san14-candidate-0952'},{staff_id:'clerk-000000'},{staff_id:12},{portrait:'../portrait'},{name:''},{reason:'<script>'},{amount:-1},{paid:1.5}])assert(!validEvent(staffRow(1,'staff_candidate',{details:{...staffRow(1).details,...details}})));
 assert(!validEvent(staffRow(1,'staff_candidate',{person_ids:['person-a']})));assert(!validEvent(staffRow(1,'staff_candidate',{city_ids:[]})));
 assert(!validEvent({...salary,details:{...salary.details,paid:6}}));assert(!validEvent({...salary,details:{...salary.details,bonus:{gold:0,grain:0,reserves:-1}}}));
 assert(!validEvent({...salary,details:{...salary.details,paid:1}}));assert(!validEvent({...salary,details:{...salary.details,counts:{staff:1,total_unpaid:0,cities:1}}}));
 assert(validEvent({...salary,details:{amount:62370,paid:62365,bonus:{gold:230,grain:200,reserves:80},counts:{staff:12474,total_unpaid:1,cities:126}}}));
 const frontierStaff={...salary,details:{amount:63855,paid:63850,bonus:{gold:230,grain:200,reserves:80},counts:{staff:12771,total_unpaid:1,cities:129}}};
 const frontierView=view([frontierWork,frontierStaff]);
 assert.deepEqual(eventRows({...frontierView,catalog:{...catalog,cities:Array(129)}}).map(event=>event.id),[frontierWork.id,frontierStaff.id].sort((a,b)=>a-b));
 assert.deepEqual(eventRows(frontierView),[],'Aggregate reports must fit the current board');
 assert.deepEqual(groupRows([staffRow(1),salary,staffRow(3),staffRow(4,'staff_candidate',{turn:2})]).map(g=>g.map(e=>e.id)),[[1,3],[2],[4]],'Interleaved staff events share one same-turn scene per kind');
 const staff=fixture(),staffView=view([staffRow(1),salary,staffRow(3,'staff_candidate',{factions:['wei'],audience:'player'}),staffRow(4,'staff_candidate',{details:{...staffRow(4).details,staff_id:'clerk-000002',name:'周平',portrait:'clerk-2'}})]);
 const staffBefore=JSON.stringify(staffView);staff.events.observe(staffView,{newGame:true});staff.drain();assert.deepEqual(staff.events.snapshot().active,[1,4]);assert.deepEqual(staff.events.snapshot().pending,[[2]],'Remote AI staff events never interrupt this player, even with a broad audience');
 assert(staff.modal.innerHTML.includes('/assets/court/people/clerk-01.webp'));assert(staff.modal.innerHTML.includes('/assets/court/people/clerk-02.webp'));assert(staff.modal.innerHTML.includes('架空文吏'));assert(staff.modal.innerHTML.includes('王安'));assert.equal(staff.portraitRequests.length,0,'Civil staff portraits never look up a historical person ID');
 const staffSnapshot=staff.events.snapshot();staff.i18n.locale='ja';staff.doc.emit('game-language-change');assert(staff.modal.innerHTML.includes('在地文官の推薦'));assert(staff.modal.innerHTML.includes('架空文官'));assert.deepEqual(staff.events.snapshot(),staffSnapshot);assert.equal(JSON.stringify(staffView),staffBefore);
 staff.modal.querySelector('[data-event-next]').onclick();assert(staff.modal.innerHTML.includes('金 0/5'));assert(staff.modal.innerHTML.includes('業務を休止'));assert(staff.modal.innerHTML.includes('今月の追加収入なし'));
 staff.modal.querySelector('[data-event-next]').onclick();assert(!staff.modal.open);
 const staffDesc=fixture();staffDesc.events.observe(view([]),{baseline:true});assert(staffDesc.events.description(staffRow(1,'staff_expired',{details:{...staffRow(1).details,reason:'filled'}})).includes('編制已補足'));assert(staffDesc.events.description(staffRow(1,'staff_expired',{details:{...staffRow(1).details,reason:'owner_changed'}})).includes('所屬已變更'));assert(staffDesc.events.description(staffRow(1,'staff_allegiance',{factions:['wei','shu']})).includes('劉備勢力'));
 const f=fixture([row(1)]),before=view([row(1)]);f.events.observe(before,{baseline:true});f.drain();assert.equal(f.modal.shows,0);assert.equal(f.events.snapshot().cursor,1);
 const changed=view([row(1),row(2,'tactic',{details:{tactic:0,success:false}})]),unchanged=JSON.stringify(changed);f.events.observe(changed);f.drain();assert(f.modal.open);assert.deepEqual(f.events.snapshot().active,[2]);assert(f.modal.innerHTML.includes('未能奏效'));assert(f.modal.innerHTML.includes('火計'));assertScene(f.modal.innerHTML,'tactic');assert(f.modal.innerHTML.includes('data-portrait-person="person-a"'));assert(!f.modal.innerHTML.includes('？'));assert.equal(JSON.stringify(changed),unchanged);assert.equal(f.modal.focuses,1);
 f.events.observe(changed);f.drain();assert.deepEqual(f.events.snapshot().pending,[]);assert.equal(f.modal.shows,1);
 const activeSnapshot=f.events.snapshot();f.i18n.locale='ja';f.doc.emit('game-language-change');assert(f.modal.innerHTML.includes('計略の発動'));assert(f.modal.innerHTML.includes('効果はありませんでした'));assert.equal(f.header.textContent,'出来事の記録');assert.deepEqual(f.events.snapshot(),activeSnapshot);assert.equal(JSON.stringify(changed),unchanged);
 f.modal.querySelector('[data-event-next]').onclick();assert(!f.modal.open);f.drain();assert.equal(f.modal.shows,1);
 // Fresh campaign deliberately plays the opening; all same-turn appearances
 // share one scene, while unrelated AI personnel never becomes an auto-popup.
 const opening=view([row(1,'campaign_start'),row(2,'officer_appeared',{audience:'world'}),row(3,'officer_appeared',{audience:'world'}),row(4,'recruit_success',{audience:'world',factions:['wei']}),row(5,'faction_ended',{audience:'world',factions:['wei']})]);
 f.events.observe(opening,{newGame:true});f.drain();assert.deepEqual(f.events.snapshot().active,[1]);assert.deepEqual(f.events.snapshot().pending,[[2,3],[5]]);assert(f.modal.innerHTML.includes('1/3'));
 f.modal.querySelector('[data-event-next]').onclick();assert.deepEqual(f.events.snapshot().active,[2,3]);assert(f.modal.innerHTML.includes('2/3'));assert.equal(f.modal.shows,2,'Advancing an event does not close/reopen native modal');
 f.modal.querySelector('[data-event-skip]').onclick();assert(!f.modal.open);assert.deepEqual(f.events.snapshot().pending,[]);
 f.events.observe(opening);f.drain();assert(!f.modal.open,'Skipped events do not replay on the next render');
 // Rollback/load establishes a fresh baseline even when the same scenario,
 // player and seed have older event IDs. Historical playback remains explicit.
 f.setView(before);f.events.observe(before,{baseline:true});f.drain();assert(!f.modal.open);assert.equal(f.events.snapshot().cursor,1);assert(f.events.history());f.modal.emit('close');f.drain();assert(f.events.snapshot().historyMode);assert(f.modal.innerHTML.includes('出来事の記録'));f.modal.close();f.events.observe(before);f.drain();assert(!f.modal.open);
 const g=fixture();g.events.observe(view([]),{baseline:true});g.setBusy(true);g.events.observe(view([row(1)]));g.drain();assert(!g.modal.open);assert.equal(g.events.snapshot().pending.length,1);g.setBusy(false);g.parent.open=true;g.events.pump();g.drain();assert(!g.modal.open);g.parent.open=false;g.setPreview(true);g.parent.emit('close');g.drain();assert(!g.modal.open);g.setPreview(false);g.events.pump();g.drain();assert(g.modal.open);g.modal.emit('cancel');g.modal.close();g.drain();assert(!g.modal.open);assert.deepEqual(g.events.snapshot().pending,[]);
 // Retained server window may start beyond the cursor; process every new row
 // once, without requiring contiguous IDs or parsing mutable battle text logs.
 const h=fixture();h.events.observe(view([row(10)]),{baseline:true});h.events.observe(view([row(90,'march_arrived'),row(91,'march_arrived')]));h.drain();assert.deepEqual(h.events.snapshot().active,[90,91]);assert.equal(h.events.snapshot().cursor,91);h.events.observe(view([row(2)]));h.drain();assert(!h.modal.open,'Counter rollback is treated as a new baseline');assert.equal(h.events.snapshot().cursor,2);
 const safe=row(3,'duel_result',{details:{result:'<img src=x onerror=alert(1)>'},person_ids:['missing-person'],city_ids:['not-a-city']});h.events.observe(view([row(2),safe]));h.drain();assert(h.modal.innerHTML.includes('&lt;img'));assert(!h.modal.innerHTML.includes('<img src=x'));assert(!h.modal.innerHTML.includes('portrait-placeholder'));assertScene(h.modal.innerHTML,'duel-result');
 for(const kind of Object.keys(KINDS))assert.equal(typeof h.events.description(row(99,kind,{details:{tactic:0,outcome:'victory',lost:30,coordinated:true},factions:['wei','shu']})),'string');
 const ai=h.events.description(row(99,'ai_campaign',{factions:['wei','shu'],details:{coordinated:true}}));assert(ai.includes('曹操勢力'));assert(!ai.startsWith('劉備勢力'));
 const capture=h.events.description(row(99,'city_captured',{factions:['wei','shu']}));assert(capture.includes('改為曹操勢力'));assert(!capture.includes('改為劉備勢力'));
 const founded=h.events.description(row(99,'city_founded',{city_ids:['home','enemy']}));assert(founded.startsWith('成都依年代建置'));assert(founded.includes('承接長安'));
 const joiners=['san14-candidate-0203','san14-candidate-0972','san14-candidate-0010'];
 const longyou=row(100,'historical_longyou_response',{year:228,month:1,audience:'world',
  person_ids:['san14-candidate-0440',...joiners,'san14-candidate-0764'],city_ids:['nanan','tianshui','anding'],
  factions:['shu','wei'],details:{joined:joiners,governor_withdrew:true}});
 assert(validEvent(longyou));
 assert(validEvent({...longyou,person_ids:['san14-candidate-0440'],details:{}}));
 for(const joined of [[null], [...joiners,joiners[0]], [...joiners].reverse()])
  assert(!validEvent({...longyou,details:{...longyou.details,joined}}));
 assert(!validEvent({...longyou,person_ids:longyou.person_ids.slice(0,-1)}));
 const peopleNames=['姜維','梁緒','尹賞'];
 const longyouView=view([longyou]);
 longyouView.catalog={...catalog,library:joiners.map((id,i)=>({person_id:id,name:peopleNames[i]}))};
 h.events.observe(longyouView,{baseline:true});
 assert(h.events.description(longyou).includes('本局加入蜀漢：姜維、梁緒、尹賞。'));
 assert(h.events.description(longyou).includes('本局馬遵率部撤往魏境。'));
 const upgrade=row(100,'city_upgraded',{year:240,month:1,day:1,audience:'world',person_ids:[],city_ids:['home'],factions:['wei'],details:{from_tier:'large',to_tier:'giant',income:{gold:90,grain:180,reserves:45}}});
 assert(validEvent(upgrade));
 for(const bad of [{to_tier:'unknown'},{from_tier:'giant'},{income:{gold:-1,grain:180,reserves:45}},{unknown:1}])assert(!validEvent({...upgrade,details:{...upgrade.details,...bad}}));
 const upgraded=fixture();upgraded.events.observe(view([]),{baseline:true});upgraded.events.observe(view([upgrade]));upgraded.drain();
 assert(upgraded.modal.open,'A city upgrade is a world event, regardless of the owning faction');assert(upgraded.modal.innerHTML.includes('都市擴建'));assert(upgraded.modal.innerHTML.includes('240年1月'));assert(upgraded.modal.innerHTML.includes('巨大都市'));assertScene(upgraded.modal.innerHTML,'city-upgraded');
 const upgradeSnapshot=upgraded.events.snapshot();upgraded.i18n.locale='ja';upgraded.doc.emit('game-language-change');assert(upgraded.modal.innerHTML.includes('都市の発展'));assert(upgraded.modal.innerHTML.includes('本作独自'));assert.deepEqual(upgraded.events.snapshot(),upgradeSnapshot);
 const renamed=row(101,'city_renamed',{year:219,month:1,day:1,audience:'world',person_ids:[],city_ids:['qiao'],factions:['wei'],details:{from_name:'小沛',to_name:'譙郡'}});
 assert(validEvent(renamed));
 for(const bad of [{day:11},{audience:'player'},{person_ids:['person-a']},{city_ids:[]},{factions:[]}])assert(!validEvent({...renamed,...bad}));
 for(const bad of [{from_name:'譙郡'},{from_name:''},{to_name:42},{to_name:'bad\nname'},{extra:1}])assert(!validEvent({...renamed,details:{...renamed.details,...bad}}));
 const dates=fixture(),datedView=view([renamed,{...upgrade,id:102,year:221,city_ids:['qiao'],details:{...upgrade.details,from_tier:'normal',to_tier:'large'}}]);
 datedView.catalog={...catalog,cities:[...catalog.cities,{id:'qiao',name:'譙郡',position:[700,300]}]};const datedBefore=JSON.stringify(datedView);
 dates.events.observe(datedView,{newGame:true});dates.drain();
 assert(dates.modal.innerHTML.includes('城名顯示變更'));assert(dates.modal.innerHTML.includes('data-event-history="qiao-219"'));
 assert(dates.modal.innerHTML.includes('史實背景'));assert(dates.modal.innerHTML.includes('不是史實上小沛於219年改名譙郡'));assertScene(dates.modal.innerHTML,'city-renamed');
 assert(dates.modal.innerHTML.includes('https://zh.wikisource.org/zh-hant/三國志/卷32'));assert(dates.modal.innerHTML.includes('rel="noopener noreferrer"'));
 const renameSnapshot=dates.events.snapshot();dates.i18n.locale='ja';dates.doc.emit('game-language-change');assert(dates.modal.innerHTML.includes('史実の背景'));assert(dates.modal.innerHTML.includes('別の都市'));assert.deepEqual(dates.events.snapshot(),renameSnapshot);
 dates.modal.querySelector('[data-event-next]').onclick();assert(dates.modal.innerHTML.includes('data-event-history="qiao-221"'));assert(dates.modal.innerHTML.includes('五都'));assert(dates.modal.innerHTML.includes('巻2'));assert(dates.modal.innerHTML.includes('ゲーム独自の設定'));
 dates.i18n.locale='zh-Hant';dates.doc.emit('game-language-change');assert(dates.modal.innerHTML.includes('黃初二年（221年）'));assert(dates.modal.innerHTML.includes('基準月產'));assert(dates.modal.innerHTML.includes('實際月產請見都市情報'));assert.equal(JSON.stringify(datedView),datedBefore,'Historical text, locale changes and acknowledgements cannot change actual troops, stores or RNG');
 dates.modal.querySelector('[data-event-next]').onclick();dates.events.observe(datedView);dates.drain();assert(!dates.modal.open,'A dated scene is not replayed after acknowledgement');
 const hostile=fixture();hostile.events.observe(view([{...renamed,details:{from_name:'<img src=x>',to_name:'譙郡'}}]),{newGame:true});hostile.drain();assert(hostile.modal.innerHTML.includes('&lt;img src=x&gt;'));assert(!hostile.modal.innerHTML.includes('<img src=x>'));
 const returned=reason=>h.events.description(row(99,'march_returned',{city_ids:['home','enemy'],details:{reason}}));
 assert(returned('army_lost').includes('帶兵全損'));assert(returned('army_lost').includes('武將返回成都原編制'));assert(!returned('army_lost').includes('返回長安'));
 assert(returned('target_changed').includes('目的城長安已易主'));assert(returned('target_changed').includes('保留在成都'));
 assert(returned('route_blocked').includes('途中城池易主'));assert(returned('route_blocked').includes('返回成都'));
 assert(returned('origin_changed').includes('出發城成都失陷'));assert(!returned('origin_changed').includes('返回成都'));
 assert(!returned('unknown_internal_reason').includes('unknown_internal_reason'));
 h.i18n.locale='ja';assert(returned('army_lost').includes('全兵力を失いました'));assert(returned('army_lost').includes('成都の元の所属部隊へ戻り'));assert(returned('target_changed').includes('目的都市長安'));assert(returned('route_blocked').includes('経由都市'));assert(returned('origin_changed').includes('出発都市成都の陥落'));
 const noNames=fixture();noNames.events.observe({...view([row(1)]),catalog:{...catalog,library:[],names:{}}},{baseline:true});const hiddenIds=noNames.events.description(row(99,'defection',{person_ids:['secret-person-id'],city_ids:['secret-city-id'],factions:['secret-faction-id']}));assert(!hiddenIds.includes('secret-'));assert(hiddenIds.includes('未具名武將'));assert(hiddenIds.includes('未具名勢力'));
 const returnScene=fixture();returnScene.events.observe(view([row(1,'march_returned',{city_ids:['home','enemy'],details:{reason:'target_changed'}})]),{newGame:true});returnScene.drain();assertScene(returnScene.modal.innerHTML,'march-returned');assert(returnScene.modal.innerHTML.includes('成都'));
 h.events.dispose();h.events.observe(view([row(5)]),{newGame:true});h.drain();assert(!h.modal.open);
 // Shipped command integration observes only successful responses. No ACK
 // command, RNG draw, or form-state mutation is part of event playback.
 const app=fs.readFileSync(require('node:path').join(__dirname,'../game/app.js'),'utf8'),commandBody=app.slice(app.indexOf('async function command('),app.indexOf('\nfunction openDialog('));
 const observations=[],ctx={busy:false,observerYearSaving:false,view:view([]),audioOutcome:null,localAutosave:null,confirmOrderCommand:async()=>true,gameEvents:{observe:(v,o)=>observations.push([v,o])},notice(){},setBusy(v){ctx.busy=v;},render(){},setTimeout:fn=>{fn();return 1},gameAudio:{play(){}},request:async()=>view([row(1)])};vm.createContext(ctx);vm.runInContext(commandBody,ctx);assert(await ctx.command('new'));assert.equal(observations.length,1);assert.equal(observations[0][1].newGame,true);ctx.request=async()=>{throw Error('rejected')};assert.equal(await ctx.command('recruit_officer'),false);assert.equal(observations.length,1);
 assert(app.includes('gameEvents?.observe(view,{baseline:true})'));assert(app.includes('getView:()=>view,isBusy:()=>busy,isPreview:()=>!!setupPreview'));
 const html=fs.readFileSync(require('node:path').join(__dirname,'../game/index.html'),'utf8');assert(html.indexOf('/events.js')<html.indexOf('/app.js'));assert(html.includes('id="event-dialog" aria-labelledby="event-title" aria-describedby="event-description"'));
 const inheritedView=view([]);inheritedView.catalog={...catalog,factions:[{id:'shu',name:'劉備勢力',display_name:'劉禪',captain:'劉禪',city:'home'}]};
 const inherited=fixture();inherited.setView(inheritedView);inherited.events.observe(inheritedView,{baseline:true});
 const captured=row(1,'city_captured',{person_ids:[],audience:'world'}),inheritedBefore=JSON.stringify(inheritedView);
 for(const locale of ['zh-Hant','ja']){
  inherited.i18n.locale=locale;const line=inherited.events.description(captured);
  assert(line.includes('劉禪'));assert(!line.includes('劉備'),'Event faction labels follow the live ruler, not the opening name');
 }
 assert.equal(JSON.stringify(inheritedView),inheritedBefore,'Bilingual event display never changes faction identity or state');inherited.events.dispose();
 console.log('events: '+Object.keys(KINDS).length+' bilingual kinds, strict event snapshots, deduplicated visit control, read-only history, locale continuity and immutable presentation passed');
})().catch(error=>{console.error(error);process.exitCode=1});
