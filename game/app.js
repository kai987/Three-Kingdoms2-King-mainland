'use strict';
let view=null, busy=false, selectedCity=null, mapMode='all', actor=null, target=null, mapPositions=null, setupPreview=null, cityLabels='major', dialogGeneration=0;
let mapNavigation=null,mapCamera=null,mapCameraKey='',refreshRouteDialog=null,mapAction=null;
let cloudSave=null,cloudSaveUI=null;
let civilStaffUI=null,domesticUI=null,treasuryUI=null,facilitiesUI=null,cityDevelopmentUI=null,diplomacyUI=null;
let campaignDifficulty='normal';
let campaignLifespan='historical';
let localHan=globalThis.location?.hash==='#prefectures', historicalWomen=localHan;
let historicRoads=globalThis.location?.hash==="#roads", farmMode=localHan?30:0, realmSupport=false, winterSupply=false, civicTrial=false, adaptivePayroll=false, localFinance=false, districtBudget=false, familyMode='off', terrainMarch=true, landTrial=false;
let grainRotation=false;
let weatherLayerVisible=false,disasterMap=null;
const hiddenMapLayers=new Set(['history']);
const lifespanLabels={historical:['史實','史実'],none:['無','なし']};
let allocationDialogContext=null,allocationCloseEpoch=0;
let battleDestination=null,battleViewKey='';
let dialogueFeedback=null;
const OBSERVER_SPEEDS={
 slow:{delay:3600,labels:['慢速','低速']},
 normal:{delay:1800,labels:['普通','標準']},
 fast:{delay:600,labels:['快速','高速']},
 instant:{delay:0,labels:['無等待','待機なし']}
};
let observerPlaying=false,observerTimer=null,observerSpeed='normal';
let observerYearSaving=false;
const viewCache=typeof GameViewCache==='undefined'?null:GameViewCache.create();
const localAutosave=typeof GameAutosave==='undefined'?null:GameAutosave.create({getRawSave:()=>request('/api/save?compact=1',undefined,{text:true}),getView:()=>view,isBusy:()=>busy,loadRawSave:loadSave,locale:()=>GameI18n.locale,onStatus:state=>{if(state.state==='error')notice(localAutosave.statusText(),true);}});
document.addEventListener('game-language-change',()=>{
 localAutosave?.refresh();refreshDialogueFeedback();refreshPersonnelDialogue();
 if(setupPreview){
  setPreviewFaction(setupPreview.faction,setupPreview.focus);
  // Title placement uses translated text lengths, including the western realms.
  if($('#world-map'))renderMap();
 }else if(view?.game?.battle&&!busy&&!dialog.open)renderBattle();
});
document.addEventListener('game-language-change',()=>{
 if(!setupPreview&&view?.game&&$('#world-map')){
  refreshRoadMapLanguage(view.catalog.map_road_status||[]);
  globalThis.GameMapExtent?.language($('#stage'),GameI18n.locale);
  globalThis.GameCampaignUI?.labelMap?.($('#stage'),GameI18n.locale);
  globalThis.GameMapRim?.language($('#stage'),GameI18n.locale);
 }
 disasterMap?.refresh();
 mapTopics?.language(GameI18n.locale);
});
const difficultyName=id=>({easy:'初級',normal:'中級',hard:'上級'}[id]||'中級');
const $=s=>document.querySelector(s), dialog=$('#dialog'),survivorPreviews=new WeakMap();
const shownRecruitOffers=new WeakSet();
const gameAudio=GameAudio.page();
const orderConfirmation=typeof GameOrderConfirmation==='undefined'||typeof GameCommandBooks==='undefined'?null:GameOrderConfirmation.create({document,books:GameCommandBooks,getView:()=>view,cityName:id=>cityName(id),personName:id=>name(id),i18n:GameI18n,onSound:cue=>gameAudio.play(cue)});
const battleScene=typeof GameBattleScene==='undefined'?null:GameBattleScene.create({i18n:GameI18n,portraits:GamePortraits,name:id=>name(id),canInteract:()=>!busy&&!document.querySelector('dialog[open]'),onPiece:id=>siegeUI?.pick(id),onSelect:selectBattleUnit,onCell:selectBattleCell,onNavigate:navigateBattleCell,onConfirmMove:confirmBattleMove,onCancelMove:()=>{if(!busy){battleDestination=null;renderBattle();}},onSound:scene=>{
 gameAudio.setScene(scene.kind.startsWith('duel')?'duel':'battle');
 gameAudio.play(typeof GameBattleView==='undefined'?'attack':GameBattleView.sceneCue(scene));
},onSettled:()=>gameAudio.setScene(view?.game?.battle?.extended?.duel?'duel':['battle','result'].includes(view?.game?.phase)?'battle':'strategy'),onOutcome:cue=>gameAudio.play(cue)});
const battleView=typeof GameBattleView==='undefined'?null:GameBattleView.create({document,window});
const tutorial=typeof GameTutorial==='undefined'?null:GameTutorial.create({document,i18n:GameI18n,getView:()=>view,getSelection:()=>selectedCity,isBusy:()=>busy});
const siegeUI=typeof GameSiegeUI==='undefined'?null:GameSiegeUI.create({i18n:GameI18n,getView:()=>view,speed:()=>battleScene?.speed||1,isBusy:()=>busy,command,name:id=>name(id),portrait:id=>portraitHtml(id,'battle'),refresh:()=>renderBattle()});
document.addEventListener('visibilitychange',()=>{
 siegeUI?.stop();
 if(document.hidden){clearTimeout(observerTimer);observerTimer=null;}
 else{
  if(view?.game?.battle?.extended?.siege&&!busy)renderBattle();
  scheduleObserver();
 }
});
const gameEvents=typeof GameEvents==='undefined'?null:GameEvents.create({getView:()=>view,isBusy:()=>busy,isPreview:()=>!!setupPreview,parentDialog:dialog,onVisit:submitThreeVisit,onSettlement:showLuzonProject,battleExperience:battleExperienceHtml});
let audioOutcome=null;
// Browsers require a real gesture before creating/resuming the audio context.
for(const type of ['pointerdown','keydown'])document.addEventListener(type,event=>{if(event.isTrusted&&event.target?.id!=='cover-switch')void gameAudio.unlock();},{capture:true});
dialog.addEventListener('cancel',()=>gameAudio.play('cancel'));
dialog.addEventListener('close',()=>{const context=allocationDialogContext;allocationDialogContext=null;queueAllocationClose(context);});
$('#event-dialog')?.addEventListener('cancel',()=>gameAudio.play('cancel'));
for(const modal of [dialog,$('#event-dialog')])modal?.addEventListener('close',maybeOpenRecruitSuccession);
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&mapAction&&!dialog.open&&!$('#event-dialog')?.open&&!$('#order-confirm-dialog')?.open){event.preventDefault();gameAudio.play('cancel');cancelMapAction();}});
document.addEventListener('keydown',battleKeyboard);
document.addEventListener('click',event=>{
 if(!event.isTrusted)return;
 const button=event.target.closest('button');
 if(!button||button.disabled)return;
 const before=gameAudio.getStatus().effectRequestSequence;
 // Command/error feedback takes precedence over the generic selection sound.
 setTimeout(()=>{
  if(busy||gameAudio.getStatus().effectRequestSequence!==before)return;
  const back=button.matches('[data-cancel],#back-to-pick,#back-library,#cancel-setup,#home');
  gameAudio.play(back?'cancel':button.matches('#review-departure')?'confirm':'click');
 },0);
},{capture:true});
document.addEventListener('change',event=>{if(event.isTrusted&&event.target.matches('select,input[type=checkbox],input[type=radio]'))gameAudio.play('click');});
$('#inspector').addEventListener('click',event=>{
 const button=event.target.closest('[data-march-officer]');
 if(button&&!busy)showPerson(GameOfficerChoices.ref(button.dataset.marchOfficer),{fromList:true});
});
const escapeHtml=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const name=id=>view.catalog.names[String(id)]||'武将';
const isRuler=id=>GameOfficerChoices.isRuler(id,view?.game?.extension?.leaders);
const portraitHtml=(id,size='roster',source=false,personId=null,displayName=null)=>{
 const identity=personId||GamePortraits.personId(view.catalog,id);
 return GamePortraits.html(identity,displayName??name(id),{size,source,year:setupPreview?.year,enthroned:setupPreview?.crowned?.has(identity)});
};
const faction=id=>id==='neutral'?'无主':factionDisplayName(view.catalog.factions.find(f=>f.id===id))||'守备军';
const capacity=()=>view.catalog.rules.city_officer_capacity;
const marching=(()=>{
 // Every command, load and state refresh replaces view. Scan once per
 // snapshot so same-turn control changes cannot reuse the previous roster.
 const byView=new WeakMap();
 return ()=>{
  if(byView.has(view))return byView.get(view);
  const game=view.game,ext=game?.extension||{};
  const ids=new Set([...(ext.travel?.marches||[]).flatMap(row=>row.officers),
   ...(view.catalog.logistics?.marching_officers||[]),
   ...(view.catalog.transport_infrastructure?.marching_officers||[]),
   ...Object.values(ext.diplomacy?.envoys||{}).map(row=>row.envoy)]);
  if(ext.runan_yuan_audience)ids.add(ext.runan_yuan_audience.officer);
  for(const orders of [game?.battle?.extended?.reinforcements?.pending,ext.battle_reinforcement_returns]){
   for(const order of orders||[])for(const id of order.officers){
    const officer=game.officers[id];
    if(officer?.alive&&officer.faction_id===order.owner)ids.add(id);
   }
  }
  byView.set(view,ids);
  return ids;
 };
})();
const usesLogisticsV2=()=>view.game?.extension?.logistics_rules_version===2;
const namedRoutes={puyin:['蒲陰陘','蒲陰陘'],tangluo:['儻駱道','儻駱道'],baixing:['白陘','白陘'],taihang:['太行陘','太行陘']};
const routeModes=()=>['fastest','land',...(view.catalog.regional_roads?.some(r=>r.road_book)?Object.keys(namedRoutes):[]),...(view.catalog.river_routes?.length?['river']:[]),...(view.catalog.travel_hazards?['special','sea','explore']:[])];
const routeModeSelect=(mode='fastest')=>`<div class="route-choice"><label class="field" id="route-field">行军路线<select id="route-mode" data-exploring="${mode==='explore'}"></select></label><p class="small" id="route-unavailable" hidden>没有已知的可用路线。</p><button type="button" id="route-explore" aria-pressed="false" hidden>探索未知航路</button></div>`;
const routeQuotes=()=>view.game?.extension?.terrain_march ? view.catalog.travel_quotes : MarchCore.quotesFor(view)??view.catalog.travel_quotes??null;
const travelQuote=(source,target,mode='fastest',quotes=routeQuotes())=>quotes?.[`${source}:${target}:${mode}`];
function routeOptionLabel(option,count){
 const type={land:'陆路',sea:'海路',mixed:'海陆并用',river:'内河水路',river_sea:'海河并用'}[option.kind],number=count>1&&option.kindCount>1?option.indexWithinKind:'';
 const alias=typeof namedRoutes!=="undefined"&&(option.aliases||[option.mode]).find(k=>namedRoutes[k]);
 const title=alias?battlePlain(...namedRoutes[alias]):option.quote.routes?.[0]?.special==='ziwu'?battlePlain('子午道','子午道'):option.mode==='explore'?`未知航路探索（${type}）`:option.shortest?`最短日数${count>1||option.kind!=='land'?`（${type}${number}）`:''}`:`${type}${number}`;
 return `${title} · ${option.quote.days}日`;
}
function syncRouteModes(source,target,preferred='fastest'){
 const select=$('#route-mode');if(!select)return 'fastest';
 const pair=`${source}:${target}`;
 if(select.dataset.routePair&&select.dataset.routePair!==pair)select.dataset.exploring='false';
 select.dataset.routePair=pair;
 const currentQuotes=routeQuotes();
 const quotes=Object.fromEntries(routeModes().map(mode=>[mode,travelQuote(source,target,mode,currentQuotes)]).filter(([,quote])=>quote));
 const choices=GameRouteOptions.build(quotes,{preferred,exploring:select.dataset.exploring==='true'});
 select.dataset.exploring=String(choices.exploring);
 select.innerHTML=choices.options.map(option=>`<option value="${option.mode}" data-route-kind="${option.kind}">${escapeHtml(routeOptionLabel(option,choices.options.length))}</option>`).join('');
 const supplyMode=usesLogisticsV2()&&choices.options.length&&!choices.exploring;
 if(supplyMode)select.insertAdjacentHTML('beforeend','<option value="minimum_grain">'+escapeHtml(battlePlain('最低耗糧','兵糧消費最小'))+'</option>');
 select.value=supplyMode&&preferred==='minimum_grain'?preferred:choices.value;
 $('#route-field').hidden=!choices.options.length;
 $('#route-unavailable').hidden=!!choices.options.length;
 const explore=$('#route-explore');explore.hidden=!choices.canExplore;
 explore.textContent=choices.exploring?'取消未知航路探索':'探索未知航路';
 explore.setAttribute('aria-pressed',String(choices.exploring));
 explore.onclick=()=>{select.dataset.exploring=String(!choices.exploring);refreshRouteDialog?.();};
 GameI18n.apply();
 return select.value;
}
function factionResources(id,preview=setupPreview){
 const supplied=(preview?.faction_resources||(!preview&&view.catalog.faction_resources))?.[id];
 const counts=preview?.faction_officers||(!preview&&view.catalog.faction_officers);
 const officers=counts?.[id]??(preview?preview.factions.find(f=>f.id===id)?.initial_officers||0:new Set(Object.values(view.game?.officers||{}).filter(o=>o.alive&&o.faction_id===id).map(o=>o.person_id)).size);
 if(supplied)return {...supplied,officers};
 if(preview)return null;
 const cities=Object.values(view.game?.cities||{}).filter(c=>c.owner===id);
 return cities.reduce((r,c)=>({...r,gold:r.gold+c.gold,grain:r.grain+c.grain,reserves:r.reserves+c.reserves,cities:r.cities+1}),{gold:0,grain:0,reserves:0,cities:0,officers});
}
function resourceSummary(id,preview=setupPreview){
 const r=factionResources(id,preview);
 return r?`钱 ${r.gold} · 粮 ${r.grain} · 预备兵 ${r.reserves} · 武将 ${r.officers}人${view.catalog.civil_staff?` · 文吏 ${preview?0:view.catalog.civil_staff.faction_counts?.[id]??0}人`:''}`:'资源资料待载入';
}
function setupResourceSummary(id,preview,includeCities=false){
 const r=factionResources(id,preview);
 const cities=includeCities?[`<span class="faction-stat faction-choice-cities">都市 ${r?.cities??'—'}</span>`]:[];
 if(!r)return [...cities,'资源资料待载入'].join(' · ');
 if(!includeCities){
  return [['troops','兵士',r.troops],['grain','兵糧',r.grain],['gold','金',r.gold],
          ['reserve','預備兵',r.reserves],['officers','現役',r.officers]].map(([key,label,n])=>
   `<span class="faction-stat" data-resource="${key}"${key==='gold'?' data-l10n-literal':''}>${label} <b>${n?.toLocaleString('en-US')??'—'}${key==='officers'?'人':''}</b></span>`
  ).join('');
 }
 return [...cities,
  `<span class="faction-stat" data-l10n-literal>金 ${r.gold}</span>`,
  `<span class="faction-stat">兵糧 ${r.grain}</span>`,
  `<span class="faction-stat-pair"><span class="faction-stat">兵士 ${r.troops??'—'}</span> · <span class="faction-stat">預備兵 ${r.reserves}</span></span>`,
  `<span class="faction-stat">現役 ${r.officers}人</span>`,
 ].join(' · ');
}
function factionBase(row){
 return mapRealms.status(view).seats.get(row.id);
}
function coordinationOverview(standings,names){
 const ledger=view.catalog.transport_coordination;
 if(!ledger)return '';
 const reasons={
  source_convoy_limit:['運輸位置已滿','輸送枠使用中'],
  source_transport_busy:['運輸位置已滿','輸送枠使用中'],
  no_eligible_escort:['缺少合格押運人員','護送担当者不足'],
  no_spare_officer:['缺少合格押運人員','護送担当者不足'],
  no_escorts:['缺少合格押運人員','護送担当者不足'],
  source_minimum_reserve:['來源城保護儲糧','輸送元の備蓄保護'],
  insufficient_return_rations:['往返口糧不足','往復の兵糧不足'],
  no_legal_route:['沒有合法路線','通行可能な経路なし'],
  no_legal_return:['沒有合法返程','帰還可能な経路なし'],
  too_late_or_already_covered:['趕不上缺糧期限','不足の期限に間に合わない'],
  unsafe_weather_window:['天氣風險過高','天候リスクが高い'],
  market_stock_or_gold:['市糧或資金不足','市場在庫・資金不足'],
  below_economic_load:['貨糧不足以抵銷運輸成本','積荷が輸送費を下回る'],
 };
 const rows=standings.filter(({f})=>ledger[f.id]).map(({f})=>{
  const report=ledger[f.id];
  const blocked=Object.entries(report.blockers).filter(([key])=>reasons[key])
   .sort((a,b)=>b[1]-a[1]).map(([key])=>battleText(...reasons[key]));
  if(report.remaining&&!report.books)blocked.unshift(battleText('命令書不足','命令書不足'));
  return `<tr><th scope="row">${escapeHtml(names.get(f.id))}</th><td>${report.urgent}</td>
   <td>${report.demand}</td><td>${report.reliable}</td><td>${report.remaining}</td>
   <td>${report.sources}</td><td>${report.books}</td><td>${report.active}</td><td>${report.completed}</td>
   <td>${escapeHtml([...new Set(blocked)].slice(0,3).join('、')||'—')}</td></tr>`;
 }).join('');
 const captions=[['勢力','勢力'],['緊急需求','緊急需要'],['需求糧','必要兵糧'],['可靠到貨','確度の高い到着見込み'],
  ['未覆蓋糧','未充足兵糧'],['可用來源','輸送候補都市'],['命令書','命令書'],['活動運隊','活動中の輸送隊'],
  ['已完成供糧','供給完了'],['主要限制','主な制約']];
 const pending=battleText('完成首個 AI 回合後顯示。','最初のAIターン終了後に表示します。');
 return `<details class="faction-logistics-overview" data-transport-coordination><summary>${battleText('輸送統籌','輸送調整')}</summary>
  ${rows?`<div class="faction-ledger-scroll"><table><thead><tr>${captions.map(label=>`<th scope="col">${battleText(...label)}</th>`).join('')}</tr></thead>
   <tbody>${rows}</tbody></table></div>`:`<p class="small">${pending}</p>`}</details>`;
}

function transferDecision(cityId){
 const row=view.catalog.logistics?.personnel_decisions?.[cityId];
 if(!row)return '';
 const describe=lang=>{
  const t=(tc,ja)=>lang==='ja'?ja:tc;
  const reasons={
   already_dispatched:t('本旬已派出貨運隊，未啟動調兵','今旬は物資を発送済みのため、人員移動を見送り'),
   in_transit:t('運輸隊仍在途，未啟動調兵','輸送隊が移動中のため、人員移動を見送り'),
   retain_staff:t('須留守本城','都市の守備人員を確保'),target_full:t('目的城已滿員','目的都市の定員に到達'),
   target_satisfied:t('目的城人手已足','目的都市の必要人数を確保済み'),wrong_phase:t('目前無法調兵','現在の段階では移動不可'),
   command_books:t('命令書不足','命令書が不足'),no_target:t('沒有可用的友方目的城','移動先となる味方都市なし'),
   insufficient_resources:t('貨運保留量不足，未啟動調兵','輸送元の備蓄不足のため、人員移動を見送り'),
   no_safe_route:t('沒有符合方針的路線','方針を満たす経路なし'),insufficient_grain:t('可用行糧不足','携行できる食糧が不足'),
   no_spare_officer:t('沒有符合資格的武將','派遣条件を満たす武将なし'),sent:t('已派出人員','人員を派遣済み')
  };
  const fields=[reasons[row.reason] || row.reason];
  if(row.target)fields.push(GameI18n.t(cityName(row.target),lang)+' '+t('尚缺','不足')+' '+row.wanted+t(' 人','人'));
  if(row.present!=null)fields.push(t('在城','在城')+' '+row.present+' / '+t('須留守','必要留守人数')+' '+row.retained+
   ' / '+t('留守以外','留守を除く人数')+' '+row.spare);
  fields.push(t('押運中','護送中')+' '+row.escorts);
  if(row.sent)fields.push(t('派出','派遣')+' '+row.sent+t(' 人','人'));
  if(!row.route_checked)fields.push(t('路線與行糧尚未評估','経路・携行糧は未評価'));
  else if(!row.rations_checked)fields.push(t('行糧尚未評估','携行糧は未評価'));
  return '第'+row.turn+t('旬調兵','旬の人員移動')+' · '+fields.join(' · ');
 };
 return `<p class="small" data-transfer-decision>${battleText(describe('zh-Hant'),describe('ja'))}</p>`;
}
function factionLedger({observer=false}={}){
 const standings=view.catalog.factions.map(f=>({f,r:factionResources(f.id,null)}));
 if(observer)standings.sort((a,b)=>b.r.cities-a.r.cities);
 const names=new Map(standings.map(({f})=>[f.id,factionDisplayName(f)]));
 const logistics=view.catalog.faction_logistics;
 const logisticsView=logistics&&Object.keys(logistics).length?`<details class="faction-logistics-overview" data-faction-logistics><summary>${battleText('勢力後勤總覽','勢力の兵站') }</summary>
 <p class="small">${battleText('各城官倉各自結算，跨城供應依運輸及到貨處理。','備蓄は都市ごとに精算され、都市間の補給は輸送・到着時に反映されます。')}</p>
 <div class="faction-ledger-scroll"><table><thead><tr>${[['勢力','勢力'],['官倉糧','官倉の兵糧'],['金','資金'],['月產／支出／淨糧','月産出／支出／収支'],['實駐／在途／預備兵','駐屯／移動中／予備兵'],['缺糧預警','不足警戒'],['可供糧城／戰略糧倉','供給候補／戦略備蓄都市'],['庫存餘糧','備蓄余剰'],['在途／預計及時到貨','輸送中／期限内到着見込み'],['軍糧承諾','出陣用の確保量']].map(([tc,ja])=>`<th scope="col">${battleText(tc,ja)}</th>`).join('')}</tr></thead><tbody>${standings.filter(({f})=>logistics[f.id]).map(({f})=>{
  const r=logistics[f.id],cities=ids=>ids.map(id=>escapeHtml(cityName(id))).join('、')||'—';
  return `<tr><th scope="row">${escapeHtml(names.get(f.id))}</th><td>${r.grain}</td><td>${r.gold}</td><td>${r.regular} / ${r.fixed} / ${r.net}</td><td>${r.stationed} / ${r.deployed} / ${r.reserves}</td><td>${cities(r.needs)}</td><td>${cities(r.donors)} / ${cities(r.granaries)}</td><td>${r.exportable}</td><td>${r.inbound} / ${r.timely}</td><td>${r.committed}</td></tr>`;
 }).join('')}</tbody></table></div></details>`:'';
 const recoveryRows=standings.filter(({f})=>logistics?.[f.id]?.recovery).map(({f})=>{
  const r=logistics[f.id].recovery;
  const time=r.months===null?battleText('未有可靠恢復來源','確実な回復手段なし'):`${r.months}${battleText('個月','か月')}`;
  const status=r.status==='ready'?battleText('就緒','準備完了'):r.status==='recovering'?battleText('補充中','回復中'):battleText('待籌措','物資を確保中');
  return `<tr><th scope="row">${escapeHtml(names.get(f.id))}</th><td>${r.committed_wars}／${r.enroute}</td><td>${(r.soldiers_to_draft??0)+(r.reserves_assigned??0)}／${r.reserves_assigned??0}</td><td>${r.gold_need??0}／${r.grain_need??0}</td><td>${r.pending_grain}／${r.incoming_grain??0}</td><td>${time}</td><td>${status} · ${r.multiplier}%</td></tr>`;
 });
 const recoveryView=recoveryRows.length?`<details class="faction-logistics-overview" data-war-recovery><summary>${battleText('戰事與補充','戦況と戦力回復')}</summary><p class="small">${battleText('以下為補充預算與在途預測，實際官倉庫存見勢力後勤總覽。','補充予算と輸送見込みです。実際の備蓄は勢力の兵站で確認できます。')}</p><div class="faction-ledger-scroll"><table><thead><tr>${[['勢力','勢力'],['已承諾戰線／在途部隊','作戦中の戦線／移動部隊'],['待補兵／可配預備兵','要補充兵／配備可能な予備兵'],['補兵金／糧','補充費用・資金／兵糧'],['未支付預留糧／預計到貨糧','確保済み兵糧／到着見込み兵糧'],['預計恢復','回復見込み'],['準備狀態／進攻風險權重','準備状況／進攻評価の重み']].map(([zh,ja])=>`<th scope="col">${battleText(zh,ja)}</th>`).join('')}</tr></thead><tbody>${recoveryRows.join('')}</tbody></table></div></details>`:'';
 const alliances=view.catalog.non_aggression||[];
 const rows=standings.map(({f,r})=>{
  const base=observer?factionBase(f):null;
  const allies=alliances.map(([first,second])=>first===f.id?second:second===f.id?first:null)
   .filter(id=>names.has(id)).map(id=>escapeHtml(names.get(id))).join('、')||'—';
  const pigment=globalThis.GameMapLandscape?.pigment(f.id,mapColor(f.id))||mapColor(f.id);
  return `<tr data-faction-resources="${f.id}">
  <th scope="row"><svg class="faction-city-icon ledger-swatch" width="25" height="26" viewBox="0 -33 26 31" color="${pigment}" aria-hidden="true" focusable="false">${castleSprite(factionCastleColors(f.id),'','banner',globalThis.GameMapLandscape?.standard?.(f,view.game)||f.captain)}</svg>${escapeHtml(names.get(f.id))}</th>
  <td data-faction-cities="${f.id}">${r.cities}</td>
  ${observer?`<td data-faction-base="${f.id}" data-city-id="${escapeHtml(base||'')}">${base?escapeHtml(mapCityName(base)):'—'}</td>`:''}<td data-faction-allies="${f.id}">${allies}</td><td data-faction-officers="${f.id}">${r.officers}</td>
  <td data-faction-troops="${f.id}">${r.troops??'—'}</td><td>${r.reserves}</td><td>${r.gold}</td><td>${r.grain}</td></tr>`;
 }).join('');
 return `<details class="faction-ledger"><summary>各势力资源</summary>
 <p class="small">${battleText('物資按目前所屬都市的庫存合計。','物資は現在支配する都市の備蓄を合計しています。')}</p>
 <p class="small">${battleText('兵士為武將所率的兵力，現役為在籍武將人數。行軍與戰鬥中的人員也計入。','兵士は武将が率いる兵の数、現役は所属武将の人数です。行軍中・戦闘中の部隊も集計に含まれます。')}</p>
 <div class="faction-ledger-scroll"><table${observer?' class="faction-ledger-with-base"':''}><thead><tr><th scope="col">势力</th><th scope="col"${observer?' aria-sort="descending"':''}>都市</th>${observer?`<th scope="col">${battleText('本據','本拠')}</th>`:''}<th scope="col">同盟</th><th scope="col">現役</th><th scope="col">兵士</th><th scope="col">預備兵</th><th scope="col" data-l10n-literal>金</th><th scope="col">兵糧</th></tr></thead><tbody>${rows}</tbody></table></div></details>${logisticsView}${recoveryView}${coordinationOverview(standings,names)}`;
}
function plateauRisk(quote){
 const passes=quote.plateau??(quote.routes||[]).filter(r=>r.plateau).map(r=>({...r.plateau,origin:r.from}));
 if(!passes.length)return '';
 const peak=Math.max(...passes.map(r=>r.peak)),capacity=Math.min(...passes.map(r=>r.capacity));
 const estimates=passes.map(r=>r.estimates[r.origin]);
 const loss=(100*(1-estimates.reduce((n,r)=>n*(1-r.loss_bps/10000),1))).toFixed(2);
 const sick=estimates.at(-1).sick;
 return '<span class="plateau-risk" role="note">'+battleText(
  `高原山路 · 分段海拔最高約 ${peak} 米 · 載量 ${capacity}% · 平時估計折損 ${loss}%，出山口時約 ${sick}% 暫時不適。雪阻、缺糧會加重折損。`,
  `高地の山道・区間標高は最高約 ${peak} m・積載量 ${capacity}%・通常の推定損耗 ${loss}%、通過時に約 ${sick}% が一時不調。雪や兵糧不足で損耗が増えます。`)+'</span>';
}
function routeRisk(quote){
 const lines=(quote.routes||[]).filter(r=>r.hazard).map(r=>{
  const h=r.hazard,lo=h.loss_percent_min,hi=h.loss_percent_max;
  const percent=value=>Number.isInteger(value)?String(value):value.toFixed(1);
  const loss=typeof lo==='number'?(lo===hi?`${percent(lo)}%`:`${percent(lo)}—${percent(hi)}%`):null;
  const detail=h.label||`行军损耗${loss?'：减员'+loss:''}`;
  return `${escapeHtml(detail)}${typeof h.speed_km_per_day==='number'?` · 航速${h.speed_km_per_day}公里/日`:typeof r.base_days==='number'?` · 平地基准${r.base_days}日，本段${r.days}日`:''}`;
 });
 if(view.catalog.travel_hazards&&(quote.routes||[]).some(r=>r.mode==='sea'&&!r.hazard))lines.push('季风过渡期：本次海段不叠加季风暴风雨减员。');
 if((quote.routes||[]).some(r=>r.exploration))lines.push('未知海路：成功完成航行后才会显示在地图上。');
 if((quote.routes||[]).some(r=>r.hazard?.kind==='monsoon_storm'))lines.push('暴风雨减员按整次航行结算一次，不按海路分段重复扣减。');
 if(view.catalog.coastal_rules&&(quote.routes||[]).some(r=>r.mode==='sea')){
  lines.push(battleText('沿岸航行時，每經一處交戰方海岸，帶兵及護衛約損失 2%。己方或同盟港可自動補給最多三日口糧並休整一日，預估航期未計靠泊。',
   '交戦中の勢力の沿岸を通るたび、兵・護衛が約 2% 減少。自国・同盟港で最大 3 日分を自動補給し、1 日休養します。予定日数に寄港は含みません。'));
 }
 const inland=(quote.routes||[]).filter(r=>r.mode==='river');
 const riverInfo=inland.length?`<div class="river-flow-info" role="note"><p>内河不适用海路季风、暴风雨减员。</p>${inland.flatMap(r=>(r.river_segments||[]).map(segment=>{const riverName=segment.name_tc&&segment.name_ja?[escapeHtml(segment.name_tc),escapeHtml(segment.name_ja)]:segment.speed_key==='yangtze'?['長江','長江']:['湘水（含洞庭出口）','湘水（洞庭出口を含む）'],flow=segment.flow==='downstream'?['順流','下り']:['逆流','上り'];return `<p data-locale-only="zh-Hant" data-l10n-native="zh-Hant">${riverName[0]}：${flow[0]} · 航速${segment.speed_km_per_day}公里/日。</p><p data-locale-only="ja" data-l10n-native="ja">${riverName[1]}：${flow[1]} · 航速${segment.speed_km_per_day}km/日。</p>`;})).join('')}</div>`:'';
 return plateauRisk(quote)+riverInfo+(lines.length?`<div class="route-risks" role="note">${[...new Set(lines)].map(line=>`<p>${line}</p>`).join('')}<p>损耗从行军武将的带兵中结算；确认前不抽取事件结果、不扣兵。</p></div>`:'');
}
function travelEstimate(source,target,mode='fastest',q=travelQuote(source,target,mode)){
 if(!q)return '<p class="small">没有符合条件的路线。</p>';
 const cities=view.catalog.map_regional?.cities;
 const delayKey=q.routes?.[0]?.mode==='sea'?'sea':'delay';
 const delay=cities?Math.max(...q.path.slice(0,2).map(id=>cities[id]?.[delayKey]||0)):0;
 const days=(q.logistics?.weather?.days??q.days)+delay,turns=Math.max(1,Math.ceil(days/10));
 const arrival=GameCalendar.advance(view.game,turns);
 const legs=q.routes||[],bridges=legs.reduce((n,r)=>n+(r.bridge_days||0),0);
 const riverSea=legs.reduce((n,r)=>n+(r.draw||[]).filter((p,i,a)=>i&&p.mode!==a[i-1].mode&&p.mode!=='land'&&a[i-1].mode!=='land').length,0);
 const landWater=legs.reduce((n,r)=>n+(r.transfer_days||0),0)-riverSea;
 const pauses=[[bridges,'過橋','渡橋'],[landWater,'水陸轉換','水陸の乗換'],[riverSea,'河海轉換','河川・海の乗換']]
  .filter(([days])=>days>0).map(([days,tc,ja])=>battleText(tc,ja)+' +'+days+'日').join(' · ');
 return `<p class="travel-estimate">${q.path.map(id=>escapeHtml(cityName(id))).join(' → ')}<br>约${q.distance_km}公里 · 估算${days}日 · ${turns}旬（每旬10日）${pauses?`<br><span class="passage-days">${battleText('已計入','内訳')}  ${pauses}</span>`:''}<br>预计${GameCalendar.text(arrival)}到达。${q.modes.includes('sea')?'含海路及上岸接驳。':q.modes.includes('river')?'含内河水路及陆地接入。':'陆路行军。'}</p>${delay?`<p class="route-risks" data-weather-delay="${delay}">${battleText(`已計入首段旬初天候停行 ${delay} 日，等待期間仍耗糧。`,`最初の区間で天候による ${delay} 日の待機を含みます。待機中も兵糧が必要です。`)}</p>`:''}${routeRisk(q)}`;
}
function previewSurvivors(element,quote,ids){
 if(!element)return;
 const token={};survivorPreviews.set(element,token);
 if(!quote||(quote.routes||[]).every(r=>!r.hazard)||!ids.length)return;
 const generation=dialogGeneration,counts=ids.map(id=>view.game.officers[id].troops),requestView=view;
 MarchCore.survivalPreview(requestView,quote,counts).then(result=>{
  if(!result||view!==requestView||!element.isConnected||generation!==dialogGeneration||survivorPreviews.get(element)!==token)return;
  const total=rows=>rows.reduce((sum,n)=>sum+n,0),lo=total(result.minimum),hi=total(result.maximum),range=lo===hi?lo:`${lo}—${hi}`;
  element.insertAdjacentHTML('beforeend',`<p class="small" data-locale-only="zh-Hant" data-l10n-native="zh-Hant">預計抵達兵力：${range}兵（行軍損耗區間）。</p><p class="small" data-locale-only="ja" data-l10n-native="ja">到着時の兵力見込み：${range}（行軍損耗の範囲）。</p>`);
  GameI18n.apply();
 });
}
function watchRouteDialog(refresh){
 const generation=dialogGeneration;
 refreshRouteDialog=()=>{if(dialog.open&&generation===dialogGeneration)refresh();};
}
MarchCore.subscribe(()=>{
 refreshRouteDialog?.();
 if(mapAction?.kind!=='depart'||mapAction.revision!==view?.revision)return;
 const targets=actionTargetCities('depart',view.game.cities[mapAction.source]);
 if(targets.join(',')!==mapAction.targets.join(',')){
  mapAction.targets=targets;
  renderMap();
 }else renderMapMarchPreview();
});
function renderMarches(){
 const rows=view.game?.extension?.travel?.marches||[],observing=isObserver();
 const returns=(view.game?.extension?.battle_reinforcement_returns||[]).filter(row=>observing||row.owner===view.game.player);
 const returning=returns.map(row=>`<p data-battle-reinforcement-return><strong>${escapeHtml(cityName(row.source))}</strong> · ${'waiting_credit' in row ? battleText('援軍已回到義陽，等待通往劉表領地的道路','援軍は義陽に着き、劉表領への道が開くのを待っています') : battleText(`援軍沿原路返回，尚需 ${row.remaining} 日`,`援軍は元の経路で帰還中・残り ${row.remaining} 日`)}<br>${row.officers.map(id=>escapeHtml(name(id))).join('、')}</p>`).join('');
 const visible=rows.filter(r=>observing||r.owner===view.game.player);
 const entries=visible.map(r=>`<p data-march="${r.id}">${observing?escapeHtml(faction(r.owner))+' · ':''}${escapeHtml(cityName(r.journey_source||r.source))} → ${escapeHtml(cityName(r.target))}<br>${r.officers.map(i=>`<button type="button" class="person-detail" data-march-officer="${escapeHtml(i)}">${escapeHtml(name(i))}</button>`).join('、')} · ${r.quote.distance_km}公里<br>${marchStatusHtml(r)}${marchPositionHtml(r)}${r.supply?'<br>'+marchSupplyHtml(r.supply,r.history):''}</p>`).join('');
 if(observing){
  return `<details id="observer-marches" class="marches"><summary>${battleText('各勢力在途部隊','各勢力の行軍部隊')} · ${visible.length+returns.length}</summary>${entries||(!returning?`<p>${battleText('目前沒有在途部隊。','現在行軍中の部隊はありません。')}</p>`:'')}${returning}</details>`;
 }
 const joint=Object.keys(view.catalog.allied_attacks||{}).map(id=>`<p data-allied-target="${escapeHtml(id)}"><strong>${escapeHtml(cityName(id))}</strong> · ${alliedAttackNote(id)}</p>`).join('');
 const allies=joint?`<h3>${battleText('盟軍出征','同盟軍の出陣')}</h3>${joint}`:'';
 return rows.length||returns.length?`<div class="marches"><h3>在途部队</h3>${entries||(!returning?'<p>本方暂无在途部队。</p>':'')}${returning}${allies}<p class="small">在途者保留出发城编制与容量，不参加守城，不能再次行动。每旬固定10日，每月3旬。</p></div>`:'';
}
// The frozen journey renderer connects roads to survey anchors. The map,
// labels, districts and camera use the projected city marker instead.
const mapPosition=c=>globalThis.GameMapRegistration?.sourcePosition?.(c)??cityPoint(c);
const cityPoint=c=>(setupPreview?setupPreview.world:view.catalog.world)?(globalThis.GameMapRegistration?.position(c)??c.position):mapPositions?.positions[c.id]||c.position;
// Both views already supply city names resolved for their respective dates.
// Index positions only. A same-array update can replace a dated city or its name.
const seatIndexes=new WeakMap();
function seatName(id){
 const opening=setupPreview?.city_names?.[id];
 if(opening)return opening;
 const sites=view.catalog.cities;
 let slots=seatIndexes.get(sites);
 if(!slots||slots.size!==sites.length||(slots.has(id)&&sites[slots.get(id)]?.id!==id)){
  slots=new Map(sites.map((city,index)=>[city.id,index]));
  seatIndexes.set(sites,slots);
 }
 return sites[slots.get(id)]?.name||id;
}
// Keep the dated, full district name available for search and the seat alias.
const districtName=id=>(setupPreview||view.catalog).map_names?.[id]||seatName(id);
const cityName=id=>shortMapName(districtName(id),true);
function mapCityName(id){return shortMapName(cityName(id));}
function shortMapName(name,districtOnly=false){
 if(!name)return name;
 return name.replace(districtOnly?/[郡国國]$/u:/[郡县縣国國道亭]$/u,'')||name;
}
const mapColor=id=>(setupPreview?setupPreview.faction_colors:view.catalog.faction_colors)?.[id]||view.catalog.map_presentation.colors[id]||(setupPreview?.factions||view.catalog.factions).find(f=>f.id===id)?.color||view.catalog.map_presentation.colors.neutral;
const unbuiltSettlement=city=>view.game?.cities?.[city]?.owner==='neutral'&&
 view.catalog.cities?.some(site=>site.id===city&&site.settlement_site);
// Stable treatments for the two native castle masks. Campaign colors are the accents.
const factionCastleStyles=new Map([
 ['goguryeo','colored-border'],['gongsun_zan','colored-border'],['han','colored-border'],['ma_teng','white-fill'],
 ['yuan_shang','black-fill'],['yuan_shao','black-fill'],['yuan_shu','white-border'],['wuhuan','white-border']
]);
// Fills that were hard to distinguish from Wei, Shu or Wu at castle size.
// Keep the replacements tied to the faction so the map reads consistently across campaigns.
const factionCastleFills=new Map([
 ['dong_zhuo','#a40000'],['hua_xin','#00ff00'],['liu_you','#ff80ff'],['liu_yu','#e80000'],
 ['lubu','#b80000'],['song_jian','#f000ff'],['wu_ju','#00ff00'],
 ['yuan_yi','#ff80ff'],['zhang_chao','#a0b880']
]);
function factionCastleColors(id){
 const accent=factionCastleFills.get(id)||mapColor(id);
 if(id==='neutral')return ['#fff',accent];
 switch(factionCastleStyles.get(id)){
  case 'black-fill':return ['#ffffff','#000000'];
  case 'white-fill':return ['#000','#ffffff'];
  case 'colored-border':return [accent,'#ffffff'];
  case 'white-border':return ['#ffffff',accent];
  default:return ['#000',accent];
 }
}
function castleSprite([border,fill],position='',tier='normal',captain='',origin=null,local=null){
 const walls=local?`<use class="fort-walls" href="#town-${local}-${tier}"${position}/>`:tier==='camp'?globalThis.GameMapRim.camp(position):globalThis.GameMapLandscape&&tier!=='banner'?`<use class="fort-walls" href="#fort-${tier}"${position}/>`:'';
 const banner=`<use class="castle-border" href="#castle-outline-pixels"${position} fill="${escapeHtml(border)}"/><use class="castle-fill" href="#castle-fill-pixels"${position} fill="${escapeHtml(fill)}"/>${globalThis.GameMapLandscape?.insignia?.(captain,position)||''}`;
 return origin&&walls?`${walls}<g class="fort-standard" transform-origin="${origin[0]} ${origin[1]}">${banner}</g>`:walls+banner;
}
function smoothMapPath(points){
 if(!Array.isArray(points)||points.length<2)return '';
 let d=`M${points[0].join(' ')}`;
 if(points.length>2)d+=`L${(points[0][0]+points[1][0])/2} ${(points[0][1]+points[1][1])/2}`;
 for(let i=1;i<points.length-1;i++)d+=`Q${points[i].join(' ')} ${(points[i][0]+points[i+1][0])/2} ${(points[i][1]+points[i+1][1])/2}`;
 return d+`L${points.at(-1).join(' ')}`;
}
function landMapPath(points,{smooth=true,from=null,to=null}={}){
 if(!Array.isArray(points)||points.length<2)return '';
 const cities=typeof setupPreview!=='undefined'&&setupPreview?.map_cities||view.catalog.cities;
 const anchors=cities.map(city=>({id:city.id,center:mapPosition(city)})),centers=anchors.map(row=>row.center);
 const endpoint=id=>id===null?null:anchors.find(row=>row.id===id)?.center;
 const origin=endpoint(from),destination=endpoint(to);
 // Only explicit road vertices can be junctions; nearby cities do not create new links.
 const snapped=points.map((p,index)=>index===0&&origin?origin:index===points.length-1&&destination?destination:centers.find(c=>Math.hypot(c[0]-p[0],c[1]-p[1])<=3)||p);
 if(!smooth)return snapped.map((p,i)=>(i?'L':'M')+p.join(' ')).join('');
 let start=0,path='';
 for(let i=1;i<snapped.length;i++)if(i===snapped.length-1||centers.includes(snapped[i])){
  // End a curve at a city, rather than using its center as an off-curve control point.
  path+=smoothMapPath(snapped.slice(start,i+1));start=i;
 }
 return path;
}
function mapBackgroundHref(original){
 const value=view.catalog.map_presentation?.road_center_corrections?.backgrounds?.[original]||original;
 return typeof GamePaths==='undefined'?value:GamePaths.asset(value);
}
function mapBridgeLayer(layers,complete=[],routes=[]){
 const meta=globalThis.GameMapGeoBridges||view.catalog.map_presentation?.road_bridges;if(!meta)return '';
 const ids=new Set(meta.baked);
 for(const d of complete)for(const id of meta.by_path[d]||[])ids.add(id);
 for(const layer of layers)for(const match of layer.matchAll(/<path class="road-underlay" d="([^"]+)"/g))
  for(const id of meta.by_path[match[1]]||[])ids.add(id);
 const spans=new Map([...ids].map(id=>[id,meta.bridges[id]]));
 for(const route of routes){
  const decks=globalThis.GameLandChart?.bridges?.[route.id];
  if(!decks)continue;
  for(const [i,points] of decks.entries()){
   const path=globalThis.GameMapExtent.active?points:points.map(([x,y])=>GameMapExtent.equalArea(72+x/26,50-y/30));
   spans.set('world-'+route.id+'-'+i,{d:'M'+path.map(p=>p.join(' ')).join('L')});
  }
 }
 return [...spans].map(([id,bridge])=>{if(!bridge)return '';
  return `<g data-river-bridge="${escapeHtml(id)}" fill="none" stroke-linecap="butt" stroke-linejoin="round" pointer-events="none">${meta.style.map(style=>`<path d="${escapeHtml(bridge.d)}" stroke="${style.stroke}" stroke-width="${style.width}"/>`).join('')}</g>`;
 }).join('');
}
const mapAccessKey=points=>{
 const forward=JSON.stringify(points),backward=JSON.stringify([...points].reverse());
 return forward<backward?forward:backward;
};
function notice(text='',error=false){$('#notice').textContent=text;$('#notice').classList.toggle('error',error);if(error)gameAudio.play('error');}
function clearDialogueFeedback(){dialogueFeedback=null;document.querySelectorAll('[data-command-feedback]').forEach(node=>node.remove());}
function refreshDialogueFeedback(){
 if(!dialogueFeedback||typeof GameDialogue==='undefined')return;
 const {kind,payload,before,after,error}=dialogueFeedback;
 const lines=GameDialogue.command(kind,payload,before,after,{language:GameI18n.locale,i18n:GameI18n,error});
 document.querySelectorAll('[data-command-feedback]').forEach(node=>node.remove());
 if(!lines.length)return;
 const inDialog=error&&dialog.open;
 const panel=document.createElement(inDialog?'section':'li');panel.dataset.commandFeedback=kind;panel.className='command-dialogue';panel.setAttribute('aria-live','polite');
 if(inDialog)panel.innerHTML=GameDialogue.html(lines,{language:GameI18n.locale,portraits:GamePortraits,compact:true});
 else{
  const label=GameI18n.locale==='ja'?'対話を詳しく読む':'展開完整對白';
  panel.innerHTML=`<button type="button" class="dialogue-preview" data-dialogue-open aria-label="${label}" data-l10n-native="${GameI18n.locale}"><span data-dialogue-exchange>${lines.map(line=>`<span class="dialogue-turn"><strong>${escapeHtml(line.name)}</strong><span>${escapeHtml(line.text)}</span></span>`).join('')}</span></button>`;
  panel.querySelector('[data-dialogue-open]').onclick=()=>{
   if(busy||dialog.open||$('#event-dialog')?.open)return;
   openDialog(GameI18n.locale==='ja'?'軍中の対話':'軍情對白',
    ['zh-Hant','ja'].map(language=>`<div data-locale-only="${language}" data-l10n-native="${language}"${GameI18n.locale===language?'':' hidden'}>${GameDialogue.html(GameDialogue.command(kind,payload,before,after,{language,i18n:GameI18n,error}),{language,portraits:GamePortraits})}</div>`).join(''),
    '<button data-cancel>返回戰役</button>');
   $('#dialog-title').innerHTML=cityCommandText('軍情對白','軍中の対話');
   GameI18n.apply();
  };
 }
 if(inDialog)dialog.querySelector('.dialog-actions')?.before(panel);else $('#journal')?.prepend(panel);
}
function showDialogueFeedback(kind,payload,before,after,error=null){dialogueFeedback={kind,payload,before,after,error};refreshDialogueFeedback();if($('#journal [data-command-feedback]'))$('#journal').scrollTop=0;}
function refreshPersonnelDialogue(){
 if(typeof GameDialogue==='undefined'||!dialog.open||!$('#personnel-dialogue-guidance'))return;
 const mode=$('#recruit-mode')?.value,person=$('#recruit-person')?.value,executor=$('#recruit-actor')?.value;
 if(!mode||!person||!executor){$('#personnel-dialogue-guidance').innerHTML='';return;}
 const lines=GameDialogue.guidance(mode,{actor:executor,officer:person},view,GameI18n.locale,GameI18n);
 const basis=GameDialogue.relation(view,person,GameI18n.locale);
 $('#personnel-dialogue-guidance').innerHTML=`<p class="small" data-l10n-native="${GameI18n.locale}">${GameI18n.locale==='ja'?'操作の事前案内':'操作預覽'}</p>`+GameDialogue.html(lines,{language:GameI18n.locale,portraits:GamePortraits,compact:true})+(basis?`<p class="dialogue-relation" data-l10n-native="${GameI18n.locale}">${escapeHtml(basis)}</p>`:'');
}
function refreshDomesticButton(){
 const button=$('#faction-domestic');if(button)button.disabled=busy||!!setupPreview||view?.game?.phase!=='city'||!view?.catalog?.domestic?.factions?.[view?.game?.player]||!Object.values(view?.game?.cities||{}).some(c=>c.owner===view.game.player);
}
function setBusy(value){
 busy=value;refreshDomesticButton();refreshDiplomacyButton();refreshObserverControls();
 document.body.classList.toggle('busy',value);
 if($('#city-jump'))$('#city-jump').disabled=value;
 $('#main-menu').disabled=value||observerYearSaving||!view?.game||!!setupPreview;
 cloudSaveUI?.refreshButton();
 if($('#event-history'))$('#event-history').disabled=value||!!setupPreview||!view?.game?.extension?.events?.items?.length;
 if(!value){gameEvents?.pump();maybeOpenRecruitSuccession();scheduleObserver();}
}
async function request(path,body,{raw=false,text=false,refreshOnConflict=true}={}){
 const settings=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:raw?body:JSON.stringify(body)};
 if(viewCache&&typeof GameBrowserEngine!=='undefined'&&['/api/state','/api/command','/api/load'].includes(path)){
  settings.tk2ViewCache=viewCache.token(GameBrowserEngine.sharedScenarios);
  settings.tk2SharedRows=viewCache.sharedRows===true;
 }else if(viewCache?.sharedRows&&typeof GameBrowserEngine==='undefined'&&
          (path==='/api/load'||path==='/api/command'&&(body?.kind==='observe_turn'||
           body?.kind==='new'&&body.payload?.faction==='observer'))){
  settings.tk2ViewCache=viewCache.token(true);
  settings.headers['X-TK2-Observer-View']=settings.tk2ViewCache;
 }
 if(path==='/api/command'&&body?.kind==='observe_turn')settings.tk2ObserverTurn=view.game.turn;
 const response=await fetch(path,settings);
 let value;
 try{
  if(text&&response.ok)return await response.text();
  value=await response.json();
  if(viewCache)value=viewCache.hydrate(value);
  if(settings.tk2ViewCache!==undefined&&response.ok&&
     (!value?.catalog||!Number.isSafeInteger(value.revision)||!Object.hasOwn(value,'game')||value.transport))
   throw Error('Invalid view response');
 }catch(error){
  if(settings.tk2ViewCache===undefined||!response.ok)throw error;
  viewCache.clear();
  // The command may have committed. Recover its view with a plain read.
  const full=await fetch('/api/state');
  if(!full.ok)throw error;
  value=await full.json();
  if(!value?.catalog||!Number.isSafeInteger(value.revision)||!Object.hasOwn(value,'game')||value.transport)
   throw error;
 }
 if(!response.ok){if(response.status===409&&refreshOnConflict){if(typeof battleScene!=='undefined')battleScene?.reset();view=await request('/api/state');gameEvents?.observe(view,{baseline:true});render();}throw new Error(value.error||'操作未完成。');}
 return value;
}
function resetAllocationDialogs(){allocationCloseEpoch++;allocationDialogContext=null;}
async function confirmOrderCommand(kind,payload){
 const price=typeof GameCommandBooks==='undefined'?null:GameCommandBooks.cost(view,kind,payload);
 if(price===0||price===null&&!(typeof GameOrderConfirmation!=='undefined'&&GameOrderConfirmation.ACTIONS[kind]))return true;
 if(!orderConfirmation){notice(GameI18n.locale==='ja'?'命令書の確認を開けません。ゲームを再読込してください。':'無法開啟命令書確認，請重新載入遊戲。',true);return false;}
 return orderConfirmation.ask(kind,payload);
}
async function command(kind,payload={}){
 if(busy||observerYearSaving||(typeof orderConfirmation!=='undefined'&&orderConfirmation?.pending))return false;
 const silentDialogue=typeof GameDialogue!=='undefined'&&GameDialogue.COMMANDS[kind]==='silent';
 try{payload=JSON.parse(JSON.stringify(payload));if(!await confirmOrderCommand(kind,payload)||busy||observerYearSaving)return false;}
 catch(error){notice(error.message,true);if(!silentDialogue&&typeof showDialogueFeedback==='function')showDialogueFeedback(kind,payload,view,view,error.message);return false;}
 const dialogueBefore=view;
 if(!silentDialogue&&typeof clearDialogueFeedback==='function')clearDialogueFeedback();
 const resumeAutosave=localAutosave?.status().state==='saving';
 localAutosave?.invalidate();let checkpoint=null,completed=false;
 setBusy(true);notice();
 try{
  const previousView=view,previousTurn=view.game?.turn,previousOutcome=audioOutcome;
  if(kind==='new'&&typeof globalThis.crypto?.getRandomValues==='function'){
   const bytes=globalThis.crypto.getRandomValues(new Uint8Array(16));
   payload.campaign_id=Array.from(bytes,byte=>byte.toString(16).padStart(2,'0')).join('');
  }
  view=await request('/api/command',{kind,payload,revision:view.revision});
  if(kind==='observer_control'){
   mapAction=null;
   if(!isObserver()){
    const holdings=Object.values(view.game.cities).filter(c=>c.owner===view.game.player);
    selectedCity=holdings.find(c=>c.id===selectedCity)?.id||holdings[0]?.id;
   }
  }
  if(kind==='new'&&typeof resetMapTopics==='function')resetMapTopics();
  if(kind==='new'&&typeof resetAllocationDialogs==='function')resetAllocationDialogs();
  if(kind==='new'&&typeof siegeUI!=='undefined')siegeUI?.reset();
  if(kind==='new'&&typeof battleView!=='undefined')battleView?.reset();
  const scene=typeof battleScene==='undefined'?null:battleScene;
  scene?.observe(kind,payload,previousView,view);
  if(['tactic','duel_start','retreat'].includes(kind)&&typeof dialog!=='undefined'&&dialog.open)dialog.close();
  if(typeof tutorial!=='undefined')tutorial?.command(kind,payload,previousView,view);
  if(typeof gameEvents!=='undefined')gameEvents?.observe(view,{newGame:kind==='new'});render();
  if(!audioOutcome||audioOutcome===previousOutcome){
   const sound=typeof GameBattleView==='undefined'?'confirm':GameBattleView.commandCue(kind,payload,previousView,view);
   if(!scene?.state().queued)gameAudio.play(sound);
  }
  if(view.game?.player==='observer'){
   if(kind==='observe_turn'&&view.game.year>previousView.game?.year)checkpoint='observer-year';
  }else if(kind==='new')checkpoint='new';
  else if(kind==='settle'||['result','finished'].includes(view.game?.phase))checkpoint='battle';
  else if(kind==='strategy'||kind==='battle_place'||kind==='history_choice'||kind==='three_visits'||kind==='southern_mission'||
   ['stage','worked','paused'].some(key=>view.catalog?.southern_mission?.[key]!==previousView.catalog?.southern_mission?.[key]))checkpoint='progress';
  else if(kind==='end_turn'||previousTurn!==view.game?.turn)checkpoint='turn';
  await scene?.play();
  if(!silentDialogue&&typeof showDialogueFeedback==='function')showDialogueFeedback(kind,payload,dialogueBefore,view);
  completed=true;
  return true;
 }
 catch(e){notice(e.message,true);if(!silentDialogue&&typeof showDialogueFeedback==='function')showDialogueFeedback(kind,payload,dialogueBefore,view,e.message);return false;}
 finally{
  // These stages have already committed and rendered a new phase. Preserve
  // the input guard on repeated orders, errors and paced observation.
  const advanced=completed&&(kind==='end_turn'||kind==='ai'||kind==='arrivals');
  if(!advanced&&(kind!=='observe_turn'||observerSpeed!=='instant'))await new Promise(resolve=>setTimeout(resolve,180));
  observerYearSaving=checkpoint==='observer-year';
  setBusy(false);
  if(observerYearSaving){
   try{await localAutosave?.checkpoint(checkpoint);}
   finally{observerYearSaving=false;setBusy(false);}
  }else if(view.game?.player!=='observer'&&(checkpoint||resumeAutosave))void localAutosave?.checkpoint(checkpoint||'progress');
 }
}
function queueAllocationClose(context){
 if(!context?.flow)return;
 const epoch=allocationCloseEpoch;
 const close=()=>{
  if(epoch!==allocationCloseEpoch)return;
  const active=typeof GameCommandBooks==='undefined'?null:GameCommandBooks.activeAllocation(view,context.city);
  if(!active||active.id!==context.flow)return;
  if(busy||(typeof orderConfirmation!=='undefined'&&orderConfirmation?.pending)){setTimeout(close,50);return;}
  void command('allocation_close',{city:context.city,flow:context.flow});
 };
 setTimeout(close,0);
}
function openDialog(title,body,actions,{allocation=null}={}){
 if(busy)return;
 if(dialogueFeedback?.error)clearDialogueFeedback();
 const generation=++dialogGeneration;refreshRouteDialog=null;
 const previous=allocationDialogContext;allocationDialogContext=allocation?{...allocation,generation}:null;
 if(previous&&(previous.flow!==allocation?.flow||previous.city!==allocation?.city))queueAllocationClose(previous);
 dialog.innerHTML=`<div class="dialog-heading"><h2 id="dialog-title">${escapeHtml(title)}</h2><label class="language-picker">語言<select id="dialog-language" data-language-picker aria-label="切換語言"><option value="zh-Hant" ${GameI18n.locale==='zh-Hant'?'selected':''}>繁體中文</option><option value="ja" ${GameI18n.locale==='ja'?'selected':''}>日本語</option></select></label></div>${body}<div class="dialog-actions">${actions}</div>`;
 if(!dialog.open)dialog.showModal();
 dialog.querySelectorAll('[data-cancel]').forEach(b=>b.onclick=()=>dialog.close());
 return generation;
}
function showHistoryChoices(){
 const rows=view.catalog.history_choices||[];
 if(!rows.length||busy)return;
 const cards=rows.map(({kind,city,cost,can_record,reprieve},index)=>{
  const story=GameEvents.story(kind);
  const path=GameEvents.sceneAsset(GameEvents.sceneForEvent({kind}));
  const town=view.catalog.cities.find(c=>c.id===city);
  const place=escapeHtml(town?.name||city);
  const hint=can_record?'':battleText('人物不在任、壽命設定、運輸或戰線條件不符。','人物・寿命設定・輸送・戦線の条件を満たしていません。');
  return `<article class="history-choice">
   <img src="${escapeHtml(globalThis.GamePaths?.asset(path)||path)}" width="2172" height="724" alt="">
   <div><small>${view.game.year} · ${view.game.month}　${place}</small>
    <h3>${battleText(...story.title)}</h3><p>${battleText(...(story.intro??story.text))}</p>
    ${reprieve?'<p>'+battleText('若改寫，該武將壽命延長三年，仍可能戰死。','分岐を選ぶと当人の寿命が三年延びます。戦死は防げません。')+'</p>':''}
    <div class="history-actions">
     <button data-story="${index}" data-path="record" ${can_record?'':'disabled'}>${battleText('依循史勢','史実に沿う')}<small>${battleText(...story.effect)}</small></button>
     <button data-story="${index}" data-path="diverge">${battleText(...story.alternative)}<small>${battleText('金 −'+cost+' · 士氣 +4（上限 100）','金 −'+cost+' · 士気 +4（上限 100）')}</small></button>
    </div>${hint}</div></article>`;
 }).join('');
 openDialog(battlePlain('歷史抉擇','歴史の岐路'),cards+
  '<p class="small">'+battleText('可先返回調兵。下旬結束時，未選事件依史勢處理；本方死亡或投降須主動選擇。','戻って軍を動かせます。下旬終了時に史実に沿って処理します。自勢力の死亡と降伏は選択が必要です。')+'</p>',
  '<button data-cancel>'+battleText('返回','戻る')+'</button>');
 dialog.querySelectorAll('[data-story]').forEach(button=>button.onclick=()=>{
  const kind=rows[Number(button.dataset.story)].kind;
  const branch=button.dataset.path;
  if(branch==='record'&&['historical_arc_chengdu','historical_arc_jianye'].includes(kind)&&
    !window.confirm(battlePlain('確定交出全部城池、結束本方戰役？','全都市を引き渡し戦役を終了しますか？')))return;
  dialog.close();
  command('history_choice',{kind,branch});
 });
}
function refreshLifespanLabels(){
 for(const option of $('#lifespan')?.options||[]){
  option.dataset.l10nNative=GameI18n.locale;
  option.textContent=battlePlain(...lifespanLabels[option.value]);
 }
}

const roadSafetyModes={
 off:['關閉','無効'],safety:['安全撤離','安全な撤収'],full:['安全撤離與道路接濟','安全な撤収と道路上の救援']
};
const roadSafetyReasons={
 already_funded:['口糧已足','携行兵糧は確保済み'],active_or_exhausted:['已有任務或超過原期限','手配済み、または元の期限を超過'],
 closed_road:['道路目前不通','現在は通行不可'],no_corridor:['沒有可到達會合點的道路','合流地点まで通れる道路がありません'],
 receiver_funded:['現有口糧足以抵達','手持ちの兵糧で到達可能'],
 receiver_cannot_reach:['受援方口糧不足以抵達會合點','受援部隊は合流地点までの兵糧が不足'],
 command_books:['命令書不足','命令書不足'],in_transit:['來源城運輸名額已滿','出発都市の輸送枠が満員'],
 already_dispatched:['本旬已派出運輸隊','今旬はすでに輸送隊を派遣済み'],
 escort_not_present:['押運人員目前不在接收城','護送要員は受入都市にいません'],
 escort_other_duty:['押運人員目前無法出任','護送要員は現在任命できません'],
 escort_eligible:['具備押運資格，請選擇路線和貨物','護送に任命可能。経路と積荷を選んでください'],
 no_spare_officer:['沒有閒置押運人員','護送要員なし'],donor_defence:['來源城需保留守軍','出発都市に守備兵が必要'],
 donor_grain_or_capacity:['來源可用糧或裝載空間不足','出発都市の余剰兵糧または積載枠が不足'],
 donor_route_policy:['路線不符合來源城的運輸方針','出発都市の輸送方針に合わない経路'],
 cargo_limit:['所需援糧超出載量','必要な兵糧が積載上限を超過'],
 unsafe_return:['目前缺乏有足夠口糧的返程','帰路の携行兵糧が不足'],
 target_changed:['目的城已易主','目的都市の支配勢力が変わりました'],
 city_full:['接收城人員已滿','受入都市の人員枠が満員'],
 road_or_receiver_access:['道路或接收權已變更','道路または受入条件が変わりました'],
 receiver_city_full:['接收城無法接納受援方','受入都市は受援部隊を収容できません'],
 window_expired:['已超過會合時限','合流期限を超過'],
 receiver_moved:['行軍路線或位置已變更','経路または現在地が変わりました'],
 movement_interrupted:['部隊行動中斷','部隊の移動が中断されました'],
 unfunded_meal:['會合前口糧已不足','合流までの兵糧が不足'],
 return_unavailable:['目前沒有合法返程','現在は合法な帰路がありません'],
 protected_return_or_capacity:['必須保留回程口糧或接收容量不足','帰還用兵糧の確保が必要、または積載上限']
};
const roadSafetyVersions={305:"V3.0.5",3051:"V3.0.5.1",3052:"V3.0.5.2",3053:"V3.0.5.3"};
function roadSafetyPanel(){
 const ledger=view.catalog.route_safety;
 if(!ledger)return '';
 return `<p><button type="button" id="open-road-safety">${battleText('糧道安全','補給路の安全')} ${roadSafetyVersions[ledger.version]}</button></p>`;
}
function openRoadSafety(){
 const ledger=view.catalog.route_safety,t=battleText;
 if(!ledger)return;
 const city=id=>escapeHtml(id?cityName(id):'—');
 const escort=id=>view.game.extension?.civil_staff?.people?.[id]?.name||name(id);
 const grain=n=>Number(n).toLocaleString();
 const kind=row=>row.kind==='march'?t('行軍部隊','行軍部隊'):t('運輸隊','輸送隊');
 const reason=key=>Object.hasOwn(roadSafetyReasons,key)?t(...roadSafetyReasons[key]):'';
 const escortStatus=row=>(row.escort_status||[]).map(person=>
  `<span data-escort-status="${person.status}"> · ${escapeHtml(escort(person.officer))} ${person.status==='escort_cooling'
   ?t(`休整中，第 ${person.reusable_turn} 旬解除`,`休養中。第${person.reusable_turn}旬に解除`):reason(person.status)}</span>`).join('');
 const risk=({kind:unit,target,city:here,position,grain:bag,reason:key,restrictions})=>
  `<li>${kind({kind:unit})} #${target} · ${city(here||position)} · ${t('攜糧','携行兵糧')} ${grain(bag)}
  ${reason(key)} ${(restrictions||[]).map(reason).filter(Boolean).join(' · ')}</li>`;
 const phases={approach:['前往會合點','合流地点へ移動中'],handed:['已交糧，準備返程','補給済み・帰還準備中'],
  recall:['已取消，安排撤回','中止・撤収を手配中'],return:['援糧隊返程中','救援隊は帰還中'],closed:['任務已結算','任務を精算済み']};
 const status=row=>`<li data-road-mission="${row.id}">${kind(row)} #${row.target} · ${city(row.source)} → ${city(row.origin)}
  · ${t(...phases[row.phase])} ${reason(row.reason)}
  ${row.handoff!==null?` · ${t('道路實交','道路で引渡済み')} <strong data-road-received>${grain(row.received)}</strong>`:''}
  ${row.receiver_end?.city?` · ${t('受援方抵達','受援部隊が到着')} ${city(row.receiver_end.city)}`:''}
  ${row.returned?.city?` · ${t('援糧隊已接收','救援隊を受入済み')} ${city(row.returned.city)}`:''}
  ${row.returned?.physical_tick!=null?` · ${t(`第 ${row.returned.physical_tick} 日抵達，第 ${row.returned.tick} 日接收`,
       `${row.returned.physical_tick}日目に到着、${row.returned.tick}日目に受入`)}`:''}
  ${row.escort_status?escortStatus(row):row.reusable_turn?` · ${t(`第 ${row.reusable_turn} 旬解除運輸休整`,`第${row.reusable_turn}旬に輸送の休養が終了`)}`:''}</li>`;
 const body=`<section data-road-safety>
 <p>${t(...roadSafetyModes[ledger.mode])} · ${t('戰役建立時選定','戦役開始時に設定')}</p>
 ${ledger.risks.length?`<ul>${ledger.risks.map(risk).join('')}</ul>`:''}
 ${ledger.exits.map((row,index)=>`<p>${kind({kind:'convoy'})} #${row.target} · ${city(row.origin)} → ${city(row.city)}
 · ${t(`預計 ${row.days} 日，需糧 ${grain(row.grain)}`,`見込み ${row.days}日・必要兵糧 ${grain(row.grain)}`)}
 <button type="button" data-road-exit="${index}">${row.days?t('撤離','撤収する'):t('就地接收','現在地で受け入れる')}</button></p>`).join('')}
 ${ledger.options.map((row,index)=>`<article data-road-offer>
 <h3>${kind(row)} #${row.target} · ${city(row.origin)} ↔ ${city(row.source)}</h3>
 <p>${t(`援糧隊從 ${cityName(row.source)} 出發，由 ${escort(row.officer)} 押運`,`救援隊は ${cityName(row.source)} から ${escort(row.officer)} が護送`)}</p>
 <p>${t(`預計 ${row.eta-row.now} 日後在道路中點會合，受援方再行 ${row.exit_days} 日。`,
       `${row.eta-row.now}日後に道路の中間地点で合流し、受援側はさらに ${row.exit_days}日進む見込みです。`)}</p>
 <p>${t(`受援方會合前需 ${grain(row.receiver_rations)} 糧。援糧隊需 ${grain(row.rations)} 糧，其中回程 ${grain(row.return_rations)} 糧，另帶貨糧 ${grain(row.cargo)}。`,
         `合流までに受援側は ${grain(row.receiver_rations)}、救援隊は携行兵糧 ${grain(row.rations)}（うち帰路 ${grain(row.return_rations)}）と積荷 ${grain(row.cargo)} が必要です。`)}</p>
 <button type="button" data-road-relief="${index}">${t('派出援糧隊','救援隊を派遣')}</button>
 </article>`).join('')}
 ${ledger.tasks.length?`<h3>${t('接濟任務','救援任務')}</h3><ul>${ledger.tasks.map(status).join('')}</ul>`:''}
 ${ledger.history.length?`<h3>${t('近期結算','最近の精算')}</h3><ul>${ledger.history.map(status).join('')}</ul>`:''}
 ${!ledger.risks.length&&!ledger.exits.length&&!ledger.options.length&&!ledger.tasks.length&&!ledger.history.length?
 `<p>${t('目前沒有待處理的道路接濟。','対応を待つ道路上の救援はありません。')}</p>`:''}</section>`;
 const version=roadSafetyVersions[ledger.version];
 const generation=openDialog(`糧道安全 ${version}`,body,`<button type="button" data-cancel>${t('關閉','閉じる')}</button>`);
 if(!generation)return;
 $('#dialog-title').innerHTML=`${t('糧道安全','補給路の安全')} ${version}`;
 async function send(action,payload){
  if(await command(action,payload)&&dialog.open&&generation===dialogGeneration)openRoadSafety();
 }
 for(const button of dialog.querySelectorAll('[data-road-relief]')){
  const {kind,target,source,road,officer}=ledger.options[Number(button.dataset.roadRelief)];
  button.onclick=()=>send('dispatch_road_relief',{kind,target,source,road,officer});
 }
 for(const button of dialog.querySelectorAll('[data-road-exit]')){
  const {target}=ledger.exits[Number(button.dataset.roadExit)];
  button.onclick=()=>send('road_safety_exit',{target});
 }
}

// Shared by new player and observer campaigns only. Imported campaigns
// keep their recorded versions, including rules that were originally off.
function newCampaignRules(fullWorld=false){
 return {
  public_granary_version:1,disaster_rules_version:fullWorld?20:19,disaster_cost_version:1,
  weather_rules_version:23,weather_forecast_version:231,weather_options:{exceptional_cold_wave:true,coastal_ice:true},
  ai_logistics_strategy_version:212,army_ration_budget_rules_version:306,
  node_refill_rules_version:3062,node_wait_rules_version:307,
  route_safety_rules_version:3053,route_safety_mode:'full',transport_emergency_rules_version:222,
  regional_market_rules_version:301,regional_trade_automation:true,
  strategic_granary_rules_version:3021,
  strategic_granary_options:{proactive:true,winter:true,relay:true,coordination:true,return_safety:true},
  transport_capacity_rules_version:303,transport_capacity_options:{double_dispatch:true},
  transshipment_rules_version:304,transport_infrastructure_rules_version:308,
  transport_coordination_rules_version:30412,grain_timing_rules_version:3083,
  monsoon_cargo_rules_version:3089,monsoon_followup_rules_version:30810,
  field_ambush_rules_version:310
 };
}

function expandedPreview(base,pack){
 if(pack.late&&base.year>=pack.late_year)pack={...pack,...pack.late};
 else if(pack.middle&&base.year>=pack.middle_year)pack={...pack,...pack.middle};
 else if(pack.transition&&base.year>=pack.transition_year)pack={...pack,...pack.transition};
 const station=pack.stations?.[base.xiyu_station];
 const rows=station?pack.cities.map(c=>c.id==='xiyu'?{...c,name:station.seat,position:station.position}:c):pack.cities;
 const ids=rows.map(c=>c.id);
 const roads=station?pack.regional_roads.map(r=>station.roads[r.id]??r):pack.regional_roads;
 const add=(field,values)=>[...(base[field]||[]),...values];
 const extend=(field,value)=>({...base[field],...Object.fromEntries(rows.map(c=>[c.id,value(c)]))});
 const option={...base,full_world:true,silk_court:pack.initial_owners.merv?.slice(6),cities:base.cities+rows.length,
  map_cities:add('map_cities',rows),active_cities:add('active_cities',ids),added_city_ids:add('added_city_ids',ids),
  factions:add('factions',pack.factions),faction_resources:{...base.faction_resources,...pack.faction_resources},
  faction_colors:{...base.faction_colors,...pack.faction_colors},
  faction_officers:{...base.faction_officers,...pack.faction_officers},
  serving:base.serving+rows.length*2,configured:base.configured+rows.length*2,
  initial_owners:{...base.initial_owners,...pack.initial_owners},city_names:extend('city_names',c=>c.name),
  city_profiles:extend('city_profiles',c=>({tier:c.tier??(c.rim_kind==='large'?'large':'normal')})),
  regional_roads:add('regional_roads',roads),sea_routes:add('sea_routes',pack.sea_routes)};
 if(station){
  const owner=base.xiyu_owner,former=pack.initial_owners.xiyu;
  option.city_history={...base.city_history,xiyu:station.history};
  if(owner===former){
   option.factions=option.factions.map(f=>f.id===former?{...f,captain:'西域長史'}:f);
  }else{
   // Transfer the two existing garrison officers and the one city's stocks.
   // The immutable pack is shared by all chapters, including earlier openings.
   option.initial_owners.xiyu=owner;
   option.factions=option.factions.filter(f=>f.id!==former);
   const totals=option.faction_resources[owner]={...base.faction_resources[owner]};
   for(const [key,value] of Object.entries(pack.faction_resources[former]))totals[key]+=value;
   option.faction_officers[owner]+=pack.faction_officers[former];
   for(const table of [option.faction_colors,option.faction_resources,option.faction_officers])delete table[former];
  }
 }
 if(base.steppe){
  const {faction,stocks,posts,added,note}=base.steppe,count=Object.keys(posts).length;
  const city=faction?.city||'taiyuan';
  option.city_history={...option.city_history,[city]:{...option.city_history[city],detail:note[0],detail_ja:note[1]}};
  option.configured+=added;
  option.serving+=count;
  option.free-=count-added;
  if(faction){
   option.steppe_camp=faction.city;
   option.factions.push(faction);
   option.faction_colors[faction.id]=faction.color;
   option.initial_owners[city]=faction.id;
   option.faction_resources[faction.id]=stocks;
   option.faction_officers[faction.id]=count;
  }else option.faction_officers.wei+=count;
 }
 return option;
}

// Title actions share the campaign's save, audio and language controls.
function titleActions(scenarios){
 const footer=document.querySelector('.loading-cover-footer');
 if(!footer)return;
 let nav=$('#title-actions');
 if(!nav){
  nav=document.createElement('div');nav.id='title-actions';
  footer.querySelector('.loading-cover-start').after(nav);
 }
 const actions=[
  ['resume','繼續遊戲','続きから'],['load','載入存檔','ロード'],['gallery','歷史圖鑑','歴史絵巻'],
  ['settings','遊戲設定','ゲーム設定'],['credits','製作人員','制作情報']
 ];
 nav.innerHTML=actions.map(([id,tc,ja])=>`<button type="button" id="title-${id}">${battleText(tc,ja)}</button>`).join('');
 const title=globalThis.GameLoadingCover;
 $('#title-resume').onclick=()=>{
  if(view.game){title.dismiss();$('#cancel-setup')?.click();return;}
  // Always allow a choice of recovery point. A title click never overwrites a game.
  title.dismiss();showLoadDialog();
  dialog.querySelector('[data-autosave-recover]:not(:disabled),#load-local:not(:disabled)')?.focus();
 };
 $('#title-load').onclick=()=>{title.dismiss();showLoadDialog();};
 $('#title-settings').onclick=()=>$('#audio-settings').click();
 const close=`<button data-cancel>${battleText('返回','戻る')}</button>`;
 $('#title-credits').onclick=()=>openDialog(battlePlain('製作人員','制作情報'),
  `<article class="court-credits"><h3>三國志 Ⅱ · ${battleText('大陸戰役','大陸戦役')}</h3>
   <p>${battleText('專案維護','プロジェクト管理')}　kai987</p>
   <p>${battleText('歷史場景與選單插畫採用 AI 輔助創作。','歴史画・メニューの挿絵は AI を活用して制作しました。')}</p>
   <a href="https://github.com/kai987/Three-Kingdoms2-King-mainland" target="_blank" rel="noopener">${battleText('專案與貢獻者','プロジェクトと貢献者')} ↗</a></article>`,close);
 $('#title-gallery').onclick=()=>{
  const scenes=title.gallery(scenarios);
  const caption=s=>Array.isArray(s.title)?battlePlain(...s.title):GameI18n.t(s.title);
  const gallery=()=>{
   openDialog(battlePlain('歷史圖鑑','歴史絵巻'),`<div class="court-gallery">${scenes.map((s,i)=>
    `<button data-gallery="${i}"><img alt="" loading="lazy" src="${escapeHtml(s.url)}">${escapeHtml(caption(s))}</button>`).join('')}</div>`,close);
   for(const button of dialog.querySelectorAll('[data-gallery]'))button.onclick=()=>{
    const s=scenes[Number(button.dataset.gallery)];
    openDialog(caption(s),`<img class="scenario-art-full" alt="" src="${escapeHtml(s.large)}">`,
     `<button id="gallery-back">${battleText('返回圖鑑','一覧へ')}</button>${close}`);
    $('#gallery-back').onclick=gallery;
   };
  };
  gallery();
 };
}

// A place alone can identify two different paintings in the same chapter.
const shortSceneTitles={
 'red-fleet':['周瑜督戰','周瑜の指揮'],'208-10':['黃蓋火攻','黄蓋の火攻め'],
 'record-040':['曹軍疫起','曹軍の疫病'],'record-043':['江陵攻防','江陵の攻防'],
 'record-012':['呂布誅董卓','呂布、董卓を討つ'],'record-197':['孟獲被擒','孟獲を捕らえる'],
 'record-152':['關羽敗走麥城','関羽の麦城敗走'],'white-robes':['呂蒙白衣渡江','呂蒙の白衣渡江'],
 'record-173':['王凌之謀','王凌の謀'],'record-174':['毌丘儉文欽起兵','毌丘倹と文欽の乱'],
 'record-175':['壽春之圍','寿春包囲'],'221-07':['劉備伐吳','劉備の呉征討'],
 'record-067':['孟獲獲釋','孟獲の解放'],'record-072':['吳船出海','呉船の出航']
};
function scrollOfYears(rows,selected){
 return rows.map(row=>{
  const fictional=row.main_scenario?.fictional;
  const art=globalThis.GameLoadingCover?.openingArt?.(row);
  const caption=row.main_scenario?.title_i18n;
  const label=GameI18n.traditional(caption?.['zh-Hant']||row.main_scenario?.title||row.title.split(' · ').at(-1));
  return `<button type="button" class="court-chapter" data-chapter="${escapeHtml(row.id)}" aria-pressed="${row.id===selected}">
   ${art?`<img width="512" height="288" alt="" data-cover="${escapeHtml(art.url)}" src="${escapeHtml(art.url.replace('/loading/history/','/loading/chapters/'))}">`:'<i aria-hidden="true"></i>'}
   <span><b>${fictional?'<small>IF</small> ':''}${row.year} · ${String(row.month).padStart(2,'0')}</b>${caption?.ja?battleText(label,caption.ja):escapeHtml(label)}</span></button>`;
 }).join('');
}

// Give the compositor one frame before parsing the next map. Only the
// newest selection can commit. The list and the back button stay available.
let chapterRequest=null;
function cancelChapter(){
 if(!chapterRequest)return;
 const {frame,blocked,indicator,stage,choice}=chapterRequest;
 chapterRequest=null;
 cancelAnimationFrame(frame);
 choice?.removeAttribute('data-loading');
 stage.removeAttribute('aria-busy');
 for(const node of blocked)node.inert=false;
 indicator.remove();
}
function selectFaction(){
 cancelChapter();
 clearDialogueFeedback();
 setObserverPlaying(false);
 if(typeof siegeUI!=='undefined')siegeUI?.stop();
 mapAction=null;
 if($('#event-history'))$('#event-history').disabled=true;
 gameAudio.setScene('menu');
 const ruleDraft={};
 const current=view.catalog.scenario_id;
 const scenarios=view.catalog.scenarios,pack=view.catalog.world_pack;
 // Sort copies only. The gallery and carousel follow this same chapter order.
 const fictional=row=>!!row.main_scenario?.fictional;
 const grouped=[
  {label:'史实',heading:battleText('歷史劇本','史実シナリオ'),rows:[]},
  {label:'假想',heading:battleText('假想劇本','仮想シナリオ'),rows:[]}
 ];
 for(const row of scenarios)grouped[Number(fictional(row))].rows.push(row);
 for(const {rows} of grouped)rows.sort(globalThis.GameLoadingCover?.compareChapters??
  ((a,b)=>a.year-b.year||a.month-b.month||a.id.localeCompare(b.id)));
 const [realCount,imaginaryCount]=grouped.map(g=>g.rows.length);
 titleActions(scenarios);
 let surveyBattles=['#battle=536','#battle=542','#battle=543'].includes(globalThis.location?.hash);
 let fullWorld=!!view.catalog.full_world||(!view.game&&!!pack&&new URLSearchParams(globalThis.location?.search).get('full')==='1');
 // Keep the opening atlas intact. Frame the first explicit chapter choice
 // once, leaving manual zoom, full-world and resumed campaigns alone.
 let frameChapter=!view.game;
 function chooseChapter(id,keep){
  const atlas=globalThis.GameMapExtent;
  const frame=frameChapter&&atlas?.active&&!fullWorld&&mapMode==='all'&&mapCamera?.zoom===1&&!mapCamera.filling;
  frameChapter=false;
  draw(id,keep);
  // The Central Plains and middle Yangtze share the frame on the wide EQC map.
  if(frame)mapNavigation?.focus(...atlas.project(112,33.5),2.5);
 }
 let previewError;
 function clearPreviewError(){
  if(previewError&&$('#notice').textContent===previewError)notice();
  previewError=null;
 }
 function queueChapter(id,choice){
  cancelChapter();
  const option=scenarios.find(row=>row.id===id);
  if(!option)return;
  clearPreviewError();
  const stage=$('#stage'),indicator=document.createElement('div');
  const prior=setupPreview,seed=$('#seed').value;
  const blocked=[stage,...document.querySelectorAll('#inspector .setup-content,#inspector .setup-fields,#inspector .actions,#inspector .court-plates')].filter(n=>!n.inert);
  for(const node of blocked)node.inert=true;
  indicator.id='chapter-loading';
  indicator.setAttribute('role','status');
  indicator.setAttribute('aria-live','polite');
  indicator.setAttribute('data-l10n-native',GameI18n.locale);
  indicator.textContent=battlePlain('載入劇本中','シナリオ読込中')+' · '+option.year+ '年';
  stage.setAttribute('aria-busy','true');
  choice?.setAttribute('data-loading','');
  document.body.append(indicator);
  const job=chapterRequest={blocked,stage,choice,indicator};
  job.frame=requestAnimationFrame(()=>{
   if(chapterRequest!==job)return;
   job.frame=requestAnimationFrame(()=>{
    if(chapterRequest!==job)return;
    try{
     if(prior!==setupPreview||!$('#scenario'))return;
     chooseChapter(id,{seed,fromList:!!choice});
     if(choice)choice.focus({preventScroll:true});
    }catch(error){
     console.error(error);
     setupPreview=prior;
     draw(prior.id,{seed,faction:prior.faction});
     previewError=battlePlain('劇本載入失敗，請重試','シナリオを読み込めませんでした。再試行してください。');
     notice(previewError,true);
    }finally{cancelChapter();}
   });
  });
 }
 const initial=scenarios.find(x=>x.id===current)||scenarios[0];
 $('#main-menu').disabled=true;$('#main-menu').setAttribute('aria-expanded','true');
 if($('#faction-diplomacy'))$('#faction-diplomacy').disabled=true;
 if(dialog.open)dialog.close();
 const draw=(scenario,keep=null)=>{
  const base=scenarios.find(x=>x.id===scenario);
  const option=fullWorld?expandedPreview(base,pack):base;
  // A faction slot can have a different ruler by date (e.g. Ma Chao
  // occupies ma_teng in 212). Reuse the title painting's reviewed cast.
  const lead=globalThis.GameLoadingCover?.scenarioLead?.(base.id);
  const candidates=[keep?.faction,lead,view.game?.player,'shu'];
  const byId=new Map(option.factions.map(f=>[f.id,f]));
  const choice=byId.get(candidates.find(id=>byId.has(id)))||option.factions[0];
  const preferred=choice.id,focus=choice.city;
  // Resolve reigns once per opening. A running game's rulers must not leak into a preview.
  const crowned=new Set();
  if(typeof GamePortraits!=='undefined'){
   for(const row of byId.values())if((GamePortraits.mayWearMian||GamePortraits.imperial)?.(row,option))crowned.add(row.ruler_person_id);
  }
  setupPreview={...option,crowned,faction:preferred,focus,district:setupPreview?.district?focus:null};
  const retained=keep?.fromList&&$('#inspector .court-scroll');
  const chaptersHTML=retained?'':grouped.map(({heading,rows},i)=>rows.length?`<div class="court-volume" role="group" aria-labelledby="volume-${i}">
    <div class="court-volume-heading" id="volume-${i}">${heading}</div>
    ${scrollOfYears(rows,scenario)}</div>`:'').join('');
  const options=retained?'':grouped.map(({label,rows})=>rows.length?`<optgroup label="${label}">${rows.map(x=>`<option value="${x.id}"${x.main_scenario?.group==='dlc'?' data-scenario-dlc="true"':''} ${x.id===scenario?'selected':''}>${escapeHtml(x.title)}${x.main_scenario?.group==='dlc'?' · DLC':''}</option>`).join('')}</optgroup>`:'').join('');
  const expectedCount=Number(document.querySelector('meta[name="game-campaign-count"]')?.content)||scenarios.length;
  const catalogSummary=`<p id="scenario-count" class="small" data-scenario-count="${scenarios.length}"><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">共${scenarios.length}篇 · 史實${realCount}／假想${imaginaryCount}；DLC按年代排列。</span><span data-locale-only="ja" data-l10n-native="ja">全${scenarios.length}本 · 史実${realCount}／仮想${imaginaryCount}。DLCは年代順に表示します。</span></p>`;
  const catalogWarning=scenarios.length<expectedCount?`<aside id="scenario-version-warning" role="status"><p data-locale-only="zh-Hant" data-l10n-native="zh-Hant">目前服務仍載入舊版${scenarios.length}篇劇本，本頁版本應有${expectedCount}篇。請先儲存進度，再開啟線上最新版；重新整理無法更新這個舊服務。最新版請新開戰役，原戰役可留在此分頁繼續。</p><p data-locale-only="ja" data-l10n-native="ja">現在のサーバーには旧版${scenarios.length}本が読み込まれています。このページの版は${expectedCount}本です。進行状況を保存してからオンライン最新版を開いてください。この旧サーバーはページの再読み込みでは更新されません。最新版は新規戦役用です。進行中の戦役は元のタブで続けられます。</p><a data-update-game href="https://kai987.github.io/Three-Kingdoms2-King-mainland/" target="_blank" rel="noopener noreferrer"><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">開啟線上最新版</span><span data-locale-only="ja" data-l10n-native="ja">オンライン最新版を開く</span></a></aside>`:'';
  const meta=option.main_scenario||{},sources=meta.official_source?[meta.official_source]:meta.source_urls||[];
  const scenarioSource=sources.length?sources.map(url=>`<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">查看官方剧本目录</a>`).join(' · '):'<p>补充年代采用本作的城池、人物与年代配置。</p>';
  const category=fictional(option)?'假想':'史实';
  const chronology=(meta.chronology_overrides||[]).map(row=>{const changes=Object.entries({birth_year:'出生年',service_year:'出仕年',death_year:'卒年'}).filter(([key])=>row.before[key]!==row.after[key]).map(([key,label])=>`${label} ${row.before[key]??'未详'} → ${row.after[key]??'未详'}`).join('、');return `<li>${escapeHtml(row.name)}：${changes}（${row.is_historical_correction?'史料修订':'本作游戏设定'}）。</li>`;}).join('');
  const scenarioKind=`<p class="small scenario-kind" data-scenario-kind>剧本类型：${escapeHtml(category)}${meta.fictional?' · 假想剧本（IF）':''}</p>`;
  const scenarioExtra=`${meta.story_note_i18n?.['zh-Hant']?`<p>${escapeHtml(meta.story_note_i18n['zh-Hant'])}</p>`:''}${meta.official_same_date_title?`<p>同年月官方剧本：${escapeHtml(meta.official_same_date_title['zh-Hant'])}。</p>`:''}${meta.scope_note?`<p>${escapeHtml(meta.scope_note)}</p>`:''}${chronology?`<details class="chronology-exceptions"><summary>人物年代例外</summary><p>以下个别年代修订仅适用于本剧本。游戏设定不等同史实。</p><ul>${chronology}</ul></details>`:''}`;
  const lifespanOptions=Object.entries(lifespanLabels).map(([id,labels])=>
   `<option value="${id}" data-l10n-native="${GameI18n.locale}" ${campaignLifespan===id?'selected':''}>${labels[GameI18n.locale==='ja'?1:0]}</option>`).join('');
  const plates=globalThis.GameLoadingCover?.paintings?.(base)??[];
  const plateTitle=plate=>Array.isArray(plate.title)?battlePlain(...plate.title):GameI18n.t(plate.title);
  const plateCards=plates.map(plate=>{
   const title=plateTitle(plate);
   const compact=shortSceneTitles[plate.key??base.id.slice('mainland'.length)];
   const label=compact?battleText(...compact):Array.isArray(plate.title)?battleText(...plate.title.map(text=>
    text.replace(/^(?:[0-9–]+年[^・、]*|景初年間|建安年間|初平年間)[・、]/u,'').split('，')[0])):
    battleText('放大封面','表紙を拡大');
   const id=plate.key?`class="scenario-scene" data-art="${plate.key}"`:'id="scenario-cover"';
   return `<button type="button" ${id} title="${escapeHtml(title)}" aria-label="${escapeHtml(title)}">
    <img alt="" decoding="async" src="${escapeHtml(plate.url)}"><span>${label}</span></button>`;
  }).join('');
  const strip=plateCards?`<div class="court-plates">
   <button type="button" data-plate-step="-1" aria-label="${battlePlain('上一幅','前の絵')}">‹</button>
   <div class="court-scenes">${plateCards}</div>
   <button type="button" data-plate-step="1" aria-label="${battlePlain('下一幅','次の絵')}">›</button>
  </div>`:'';
  const scroll=retained?'':`<section class="court-scroll">
  <label class="field setup-scenario" for="scenario">选择剧本<select id="scenario">${options}</select></label>
  <div class="court-chapters">${chaptersHTML}</div>
  ${strip}</section>`;
  const content=`${scroll}<div class="setup-fields"><label class="field" for="difficulty">游戏难度<select id="difficulty">${['easy','normal','hard'].map(id=>`<option value="${id}" ${campaignDifficulty===id?'selected':''}>${difficultyName(id)}</option>`).join('')}</select></label>
  <label class="field" for="lifespan">${battleText('武將壽命','武将の寿命')}<select id="lifespan" aria-describedby="lifespan-help">${lifespanOptions}</select></label>
  <label class="world-option"><input type="checkbox" id="survey-battles" ${surveyBattles?'checked':''}>
   <span><strong>${battleText('地形戰役','地形戦役')}</strong><small>${battleText('依各城山川與進軍方向布陣','各都市の地形と進軍方向に応じて布陣')}</small></span></label>
  ${pack?`<label class="world-option"><input type="checkbox" id="full-world" ${fullWorld?'checked':''}>
  <span><strong>${battleText('全域戰役','全域戦役')}</strong>
  <small>${battleText(`貴霜、漠北、西域、倭地、南海與南亞 · ${pack.cities.length} 座據點。域外勢力可互攻，電腦不主動攻入本土。`,`クシャーナ・漠北・西域・倭・南海・南アジアに ${pack.cities.length} 拠点。域外の勢力は互いに戦い、AIは本土に侵攻しません。`)}</small></span></label>`:''}

  <button type="button" id="campaign-rules" aria-haspopup="dialog"></button>
  </div><div class="setup-content">
  ${catalogWarning}<p class="intro">${option.year}年${option.month}月 · ${option.cities}城 · 每城${option.capacity}人<br>开局在籍${option.serving}人，在野${option.free}人。</p>
  <button type="button" id="court-choose" aria-controls="faction-search">${battleText('切換勢力','勢力を変更')} <span aria-hidden="true">⌄</span></button>
  <div class="setup-search"><label for="faction-search">${battleText('選擇勢力','勢力を選択')}</label>
   <input id="faction-search" type="search" autocomplete="off" placeholder="${battlePlain('查找勢力、君主或城池','勢力・君主・都市を検索')}">
   <output id="faction-count" for="faction-search">${option.factions.length}</output></div>
  <div class="choice-list">${option.factions.map(f=>`<label class="faction-choice">
    <input type="radio" name="faction" value="${f.id}" ${f.id===preferred?'checked':''}>
    <svg class="faction-city-icon" width="32" height="34" viewBox="0 -33 26 31" color="${globalThis.GameMapLandscape?.pigment(f.id,mapColor(f.id))||mapColor(f.id)}" aria-hidden="true" focusable="false" shape-rendering="crispEdges">${castleSprite(factionCastleColors(f.id),'','banner',globalThis.GameMapLandscape?.standard?.(f,option)||f.captain)}</svg>
    <span class="faction-choice-body"><span class="faction-choice-heading">
      <span class="faction-choice-name">${escapeHtml(factionDisplayName(f))}</span>
      <span>${escapeHtml(f.captain)} · ${escapeHtml(mapCityName(f.city))}</span>
    </span><span class="faction-choice-resources" data-faction-resources="${f.id}">${setupResourceSummary(f.id,option,true)}</span></span>
  </label>`).join('')}</div>
  <p id="faction-empty" role="status" class="small" hidden>${battleText('查無勢力，按 Esc 清除搜尋。','該当する勢力がありません。Escで検索を解除できます。')}</p>
  <p id="setup-summary" class="small" aria-live="polite"></p>
  <details class="setup-options"><summary><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">進階設定與劇本資料</span><span data-locale-only="ja" data-l10n-native="ja">詳細設定・シナリオ資料</span></summary>${catalogSummary}<p id="lifespan-help" class="small">${battleText('選「無」時，武將不會因年齡自然死亡。','「なし」では、武将は加齢による自然死を迎えません。')}</p><details class="difficulty-notes"><summary>游戏难度</summary><p class="small" id="difficulty-help">简单：较少进攻，使用普通攻击；普通：长期目标、双路协同；困难：更积极进攻、三路协同与完整计略评估。各档沿用相同的资源与战斗规则。</p></details>
  ${option.main_scenario?`<details class="scenario-notes"><summary>剧本资料与配置范围</summary>${scenarioKind}<p>${escapeHtml(option.main_scenario.summary)}</p>${scenarioExtra}<p>本作${option.cities}城改编，现有${option.configured}份完整属性。${option.main_scenario.virtue_default_policy?'部分德值按用户指定暂设60，人物库可查评分来源。':''}新年代的部分归属为前后快照推定，未确认者不自动入场。</p>${option.main_scenario.city_chronology_note?`<p class="small">${escapeHtml(option.main_scenario.city_chronology_note)}</p>`:''}${scenarioSource}</details>`:scenarioKind}
  <div id="rule-fields">
  <label class="field" for="family-mode">${battleText('家族試行','家族の試行')}<select id="family-mode">
   <option value="off">${battlePlain('關閉','オフ')}</option>
   <option value="on" ${familyMode==='on'?'selected':''}>${battlePlain('婚育、動態文吏與他勢力自動婚配','婚姻・子育て・文吏の男女比・他勢力の自動縁組')}</option>
   <option value="social" ${familyMode==='social'?'selected':''}>${battlePlain('家族與武將人際關係','家族と武将の人間関係')}</option>
  </select></label>
  <label class="field" for="han-autonomy">${battleText('地方漢官自治與流民安置','地方漢官の自治と難民受入')}<select id="han-autonomy">
   <option value="off">${battlePlain('關閉','オフ')}</option>
   <option value="on" ${localHan?'selected':''}>${battlePlain('開啟 · 184 年地方自治及各期安置','オン・184年自治と全期の受入')}</option>
  </select></label>
  <label class="field" for="historical-women">${battleText('史傳女性人物','史書の女性人物')}<select id="historical-women">
   <option value="off">${battlePlain('原有名冊','従来の名簿')}</option>
   <option value="on" ${historicalWomen?'selected':''}>${battlePlain('增補 24 人','24人を追加')}</option>
  </select></label>
  <label class="field" for="historic-roads">${battleText('歷史道路與關隘試行','古道と関所・試行')}<select id="historic-roads">
   <option value="off">${battlePlain('關閉','オフ')}</option>
   <option value="on" ${historicRoads?'selected':''}>${battlePlain('開啟 · 新路與駐防','オン・新道と駐屯')}</option>
  </select></label>
  <label class="field" for="terrain-march">${battleText('陸軍行軍','陸軍の行軍')}<select id="terrain-march">
   <option value="gis">${battlePlain('十類地形 · 分段計時','地形10種・区間別の所要日数')}</option>
   <option value="legacy" ${terrainMarch?'':'selected'}>${battlePlain('原有三類地形','従来の地形3種')}</option>
  </select></label>
  <label class="field" for="field-area">${battleText('農牧面積試行','農牧地の試行')}<select id="field-area">
   <option value="off">${battlePlain('關閉','オフ')}</option>
   <option value="on" ${landTrial?'selected':''}>${battlePlain('分區農牧與糧食承載（含 GIS）','地域別の農牧と扶養人口（GIS 込み）')}</option>
  </select></label>
  <label class="field" for="farm-mode">${battleText('經營階段（含舊版回放）','経営段階（旧版の再現を含む）')}<select id="farm-mode">
   ${[['原有糧產','従来の収穫'],['GIS 自然糧產','GIS 自然収量'],['自然糧產＋屯田','自然収量＋屯田'],
     ['屯田＋史實推廣','屯田＋史実の奨励策'],['史實推廣＋電腦經營','史実の奨励策＋自動経営'],['電腦經營＋官牛供應','自動経営＋官牛の供給'],['官牛商隊運輸與互市','官牛の商隊輸送と互市'],
     ['③ 牧場與軍馬','③ 牧場と軍馬'],['④ 地域生產與工坊','④ 地域生産と工房'],['⑤ 造船場與船隊','⑤ 造船場と船隊'],
     ['⑥ 實物易貨與幣制','⑥ 物々交換と貨幣政策'],['⑦ 經營與護送','⑦ 経営と護送'],['⑧ 礦冶與鹽業','⑧ 鉱冶と製塩'],
     ['⑨ 糧肉魚與災損（含農牧面積）','⑨ 糧・肉・魚と災害（農牧地含む）'],
     ['⑩ 食品加工、牲畜與商隊','⑩ 食品加工・家畜と商隊'],['⑪ 漁場、水軍與遠征供給','⑪ 漁場・水軍と遠征補給'],
     ['⑫ 民市與實際產銷計稅','⑫ 市場と生産・交易に応じた税収'],
     ['⑬ 賦役簿・田租與戶調','⑬ 賦役台帳・田租と戸調'],['⑭ 民廩・納帛與借糧','⑭ 民の穀倉・絹納と借糧'],
     ['⑮ 徭役・雇工與工程','⑮ 徭役・雇用と工事'],['⑯ 戶籍・失籍與復籍','⑯ 戸籍・離脱と復籍'],
     ['⑰ 歷史賦役與智能施政','⑰ 史実の賦役と自動施政'],
     ['⑰改 留俸與小勢力守備（試行）','⑰改 俸給の確保と小勢力の守備（試行）'],
     ['⑰再改 工程專款與協餉（試行）','⑰再改 工事積立と俸給の相互支援（試行）'],
     ['⑱ 餘糧交易與冬賑（試行）','⑱ 余剰穀物の取引と冬の救済（試行）'],
     ['⑲ 工糧專儲與提前備糧（試行）','⑲ 工事用の備蓄と早期の食糧輸送（試行）'],
     ['⑳ 官倉與在途糧統算（試行）','⑳ 官倉と輸送中の食糧を一括管理（試行）'],
     ['㉑ 友好糧貿實運交割（試行）','㉑ 友好交易の兵糧を到着時に引渡し（試行）'],
     ['㉒ 水軍實裝糧與巡邏（試行）','㉒ 水軍の積荷と哨戒（試行）'],
     ['㉓ 成年子女任職（試行）','㉓ 成人した子の任官（試行）'],
     ['㉔ 分層委任（試行）','㉔ 勢力・軍団・都市の委任（試行）']].map(([zh,ja],n)=>
    `<option value="${n}" data-l10n-native="${GameI18n.locale}" ${farmMode===n?'selected':''}>${battlePlain(zh,ja)}</option>`).join('')}
  </select></label>
  <label id="rotation-settings" hidden>${battleText('官倉糧齡（試行）','官倉の保管期間（試行）')}
   <select id="grain-rotation"><option value="off">${battlePlain('關閉','無効')}</option><option value="on" ${grainRotation?'selected':''}>${battlePlain('分批儲糧、自然損耗與常平買賣','分別保管・自然減耗・価格調整')}</option></select>
   <span class="small">${battleText('開局月起計齡，調運不重置。俸糧限兩年內，陳糧折價。','開始月から記録。輸送後も期間を継承。俸給は2年未満、古い穀物は値引き。')}</span>
  </label>
  <label id="support-settings" hidden>${battleText('協餉與守備（試行）','俸給支援と守備（試行）')}
   <select id="realm-support"><option value="off">${battlePlain('關閉','無効')}</option><option value="on" ${realmSupport&&!winterSupply?'selected':''}>${battlePlain('跨城協餉、分流敗軍、小勢力留守','都市間の俸給支援・退却先の分散・小勢力の守備')}</option><option value="winter" ${winterSupply&&!civicTrial?'selected':''}>${battlePlain('協餉守備＋提前運糧、調防與守城保俸','俸給支援・守備＋早期輸送・転属・籠城支援')}</option>
    <option value="civic" ${civicTrial&&!adaptivePayroll?'selected':''}>${battlePlain('冬運保俸＋跨區押運、孤城借餉與兵變','冬季輸送・広域輸送・孤城の借入・武将の反乱')}</option>
    <option value="adaptive" ${adaptivePayroll&&!localFinance?'selected':''}>${battlePlain('民政試行＋AI 春夏餘糧折俸','民政試行＋AIの春夏の余剰穀物による代給')}</option>
    <option value="local" ${localFinance&&!districtBudget?'selected':''}>${battlePlain('彈性折俸＋AI 地方保俸與跨城分糧','柔軟な代給＋AIの地域別俸給確保と都市間の現物支給')}</option>
    <option value="budget" ${districtBudget?'selected':''}>${battlePlain('地方保俸＋郡縣財政與量入募兵（試行）','地方俸給＋郡県財政・予算内の募兵（試行）')}</option></select>
   <span id="civic-note" class="small" hidden>${battleText('一併啟用家族與人際關係。其他勢力可主動往來、調整婚姻。低忠武將可能嘩變，預警後有一個月可安撫。','家族と人間関係も有効になります。他勢力は交流や婚姻の見直しを行います。忠誠が低い武将は反乱を起こす恐れがあり、警告から一か月の猶予があります。')}</span>
  </label>
  <p class="small">${battleText('試行僅用於新局。自然糧產依城區地形、熱量、降水與河流決定。史實劇本選史實壽命時，部分武將會逐年成長。','試行は新規開始時のみ選べます。地形・気温・降水・河川で収穫が変化します。史実シナリオで寿命を史実にすると一部の武将が年代に応じて成長します。')}</p>
  </div>
  <details class="seed-settings"><summary>随机种子</summary><label class="seed-label" for="seed">随机种子<input id="seed" type="number" min="1" max="4294967295" step="1" value="2026" aria-describedby="seed-help"></label><p id="seed-help" class="small">控制招募、战斗等随机判定；相同种子与操作可重现战局。</p></details></details></div>`;
  $('#inspector').classList.add('setup-menu');
  const observerEntry=view.catalog.observer_mode?`<button id="begin-observation" aria-describedby="observation-help">${battleText('開始觀戰','観戦を開始')}</button>`:'';
  // Reuse the selected painting already loaded by the gallery.
  const scene=plates.find(p=>!p.key)??plates[0];
  const frieze=scene?`<img class="era-painting" alt="" decoding="async" src="${escapeHtml(scene.url)}">`:'';
  $('#court-era').innerHTML=`${frieze}<strong data-seal="${fictional(base)?'假想':'史傳'}">${battleText('選擇劇本','シナリオ選択')}</strong><span>${escapeHtml(base.title)}</span><button id="court-back">${battleText('返回','戻る')}</button>`;
  $('#court-back').onclick=()=>{cancelChapter();clearPreviewError();globalThis.GameLoadingCover?.returnToTitle?.();};
  const markup=`${content}<div class="actions">${view.game?`<button class="primary" id="cancel-setup">${view.game.phase==='finished'?'返回战役结果':'继续当前战役'}</button>`:''}<button class="${view.game?'':'primary'}" id="begin">${view.game?'开始新战役':'开始战役'}</button>${observerEntry}</div>`;
  if(retained){
   // Preserve both scroll axes, focus and decoded thumbnails without a
   // layout read. Only the selected scene and faction panel change.
   const inspector=$('#inspector');
   while(retained.nextSibling)retained.nextSibling.remove();
   retained.querySelector('.court-plates')?.remove();
   retained.insertAdjacentHTML('beforeend',strip);
   inspector.insertAdjacentHTML('beforeend',markup);
   $('#scenario').value=scenario;
   for(const button of retained.querySelectorAll('[data-chapter]')){
    const value=String(button.dataset.chapter===scenario);
    if(button.getAttribute('aria-pressed')!==value)button.setAttribute('aria-pressed',value);
   }
  }else $('#inspector').innerHTML=markup;
  const chapters=$('.court-chapters');
  if(!retained){
   // The small cards load independently of the carousel. Fall back once if
   // a client still has the previous static asset list during an upgrade.
   for(const image of chapters.querySelectorAll('img[data-cover]')){
    const retry=()=>{image.onerror=null;image.src=image.dataset.cover};
    image.onerror=retry;
    if(image.complete&&!image.naturalWidth)retry();
   }
  }
  const active=chapters.querySelector('[aria-pressed=true]');
  if(active&&!retained){
   const list=active.offsetParent===chapters?chapters:active.parentElement;
   list.scrollLeft=active.offsetLeft-(list.clientWidth-active.offsetWidth)/2;
   list.scrollTop=active.offsetTop-(list.clientHeight-active.offsetHeight)/2;
  }
  chapters.onclick=event=>{
   const choice=event.target.closest('[data-chapter]');
   if(!choice)return;
   if(choice.dataset.chapter===scenario&&(!byId.has(lead)||setupPreview.faction===lead)){
    cancelChapter();$('#scenario').value=scenario;return;
   }
   queueChapter(choice.dataset.chapter,choice);
  };
  function bindPainting(preview,title,small,large){
   const picture=preview.querySelector('img');
   picture.onerror=()=>{preview.hidden=true;};
   if(picture.complete&&!picture.naturalWidth)preview.hidden=true;
   preview.onclick=()=>{
    const full=escapeHtml(large);
    if(!openDialog(title,`<img class="scenario-art-full" width="3840" height="2160" src="${full}" alt="${escapeHtml(title)}">`,
     `<a href="${full}" target="_blank" rel="noopener">${battleText('開啟 4K 圖片','4K 画像を開く')}</a>
      <button data-cancel>${battleText('關閉','閉じる')}</button>`))return;
    const enlarged=dialog.querySelector('.scenario-art-full'),link=dialog.querySelector('.dialog-actions a');
    enlarged.onerror=()=>{enlarged.onerror=null;enlarged.src=small;link.hidden=true;};
   };
  }
  for(const plate of plates){
   const button=plate.key?$(`[data-art="${plate.key}"]`):$('#scenario-cover');
   bindPainting(button,plateTitle(plate),plate.url,plate.large);
  }
  const stripNode=$('.court-scenes');
  if(stripNode){
   const steps=stripNode.parentElement.querySelectorAll('[data-plate-step]');
   const updateSteps=()=>{
    const end=stripNode.scrollWidth-stripNode.clientWidth;
    steps[0].disabled=stripNode.scrollLeft<1;
    steps[1].disabled=stripNode.scrollLeft>=end-1;
   };
   for(const button of steps)button.onclick=()=>{
    const card=stripNode.firstElementChild;
    const stride=card.nextElementSibling?card.nextElementSibling.offsetLeft-card.offsetLeft:card.offsetWidth;
    stripNode.scrollBy({left:Number(button.dataset.plateStep)*stride});
   };
   stripNode.onscroll=updateSteps;
   if(globalThis.ResizeObserver)new ResizeObserver((_,observer)=>{
    if(!stripNode.isConnected)observer.disconnect();
    else updateSteps();
   }).observe(stripNode);
   if(!globalThis.ResizeObserver)updateSteps();
  }
  if(observerEntry)$('#setup-summary').insertAdjacentHTML('afterend',`<p id="observation-help" class="small">${battleText('觀戰可暫停接管勢力，下令後交還 AI。','一時停止して勢力を操作し、AIに戻せます。')}</p>`);
  const refreshPreview=(id=setupPreview.faction,focus=setupPreview.focus,reveal=false)=>{
   setPreviewFaction(id,focus,reveal);
   if(setupPreview.district)setupPreview.district=setupPreview.focus;
   $('#library').disabled=true;renderMap();
  };
  const search=$('#faction-search');
  const column=$('#inspector .setup-content');
  const chooser=$('#court-choose');
  function showRuler(){
   column.scrollTop=0;
   if(chooser.offsetHeight)chooser.focus({preventScroll:true});
  }
  chooser.onclick=()=>{
   if(column.scrollTop>column.clientHeight/3)return showRuler();
   search.focus({preventScroll:true});
   search.closest('.setup-search').scrollIntoView({block:'start'});
  };
  search.onkeydown=event=>{
   if(event.isComposing)return;
   if(event.key==='Escape'&&search.value){
    event.preventDefault();search.value='';search.oninput();
   }else if(event.key==='Escape'&&chooser.offsetHeight){
    event.preventDefault();showRuler();
   }else if(event.key==='ArrowDown'){
    event.preventDefault();
    document.querySelector('.choice-list .faction-choice:not([hidden]) input:checked')?.focus();
   }
  };
  search.oninput=()=>{
   const query=search.value.trim().toLowerCase();
   const term=(GameI18n.locale==='zh-Hant'?GameI18n.traditional(query):query).replace(/扶[余餘]/g,'夫餘');
   let count=0;
   for(const node of document.querySelectorAll('.choice-list .faction-choice')){
    const text=node.querySelector('.faction-choice-heading').textContent.toLowerCase();
    node.hidden=!text.includes(term);
    if(!node.hidden)count++;
   }
   $('#faction-count').textContent=String(count);
   $('#faction-empty').hidden=count!==0;
   const visible=document.querySelector('.choice-list .faction-choice:not([hidden]) input');
   $('#begin').disabled=!visible;
   if(visible&&!document.querySelector('.choice-list .faction-choice:not([hidden]) input:checked')){
    visible.checked=true;
    refreshPreview(visible.value,null);
   }
  };
  document.querySelectorAll('input[name=faction]').forEach(input=>{
   input.onchange=()=>refreshPreview(input.value,null);
   // Keep focus in the list for arrow navigation. A pointer can reselect the current ruler.
   input.onclick=event=>{if(event.detail&&chooser.offsetHeight)showRuler();};
  });
  if($('#cancel-setup'))$('#cancel-setup').onclick=()=>{setupPreview=null;render();$('#main-menu').focus();};
  refreshPreview(preferred,focus,!!keep?.reveal);
  $('#scenario').onchange=()=>queueChapter($('#scenario').value);
  if(keep)$('#seed').value=keep.seed;
  if($('#survey-battles'))$('#survey-battles').onchange=e=>{surveyBattles=e.target.checked;};
  if($('#full-world'))$('#full-world').onchange=e=>{
   fullWorld=e.target.checked;
   draw(scenario,{seed:$('#seed').value,faction:setupPreview.faction});
   $('#full-world').focus();
  };
  $('#difficulty').onchange=()=>{campaignDifficulty=$('#difficulty').value;};
  $('#family-mode').onchange=event=>{familyMode=event.target.value;};
  $('#han-autonomy').onchange=event=>{localHan=event.target.value==='on';};
  $('#historical-women').onchange=event=>{historicalWomen=event.target.value==='on';};
  $('#historic-roads').onchange=event=>{historicRoads=event.target.value==='on';};
  $('#terrain-march').onchange=event=>{terrainMarch=event.target.value==='gis';};
  $('#field-area').onchange=event=>{landTrial=event.target.value==='on';};
  const setSupport=value=>{
   realmSupport=value!=='off';
   districtBudget=value==='budget';
   localFinance=districtBudget||value==='local';
   adaptivePayroll=localFinance||value==='adaptive';
   civicTrial=adaptivePayroll||value==='civic';
   winterSupply=civicTrial||value==='winter';
   selectFood();
  };
  $('#realm-support').onchange=event=>setSupport(event.target.value);
  $('#grain-rotation').onchange=event=>{grainRotation=event.target.value==='on';};
  const selectFood=()=>{
   $('#rotation-settings').hidden=farmMode<30;
   $('#grain-rotation').disabled=farmMode<30;
   $('#support-settings').hidden=farmMode<28;
   $('#realm-support').disabled=farmMode<28;
   const civic=farmMode>=28&&civicTrial;
   $('#civic-note').hidden=!civic;
   $('#family-mode').disabled=civic;
   $('#family-mode').value=civic?'social':familyMode;
   $('#field-area').disabled=farmMode>=13;
   $('#field-area').value=landTrial||farmMode>=13?'on':'off';
  };
  $('#farm-mode').onchange=event=>{farmMode=Number(event.target.value);selectFood();};
  selectFood();
  GameCampaignUI.setup({t:battleText,remember:ruleDraft,
   get:()=>({localHan,historicalWomen,rotation:grainRotation&&farmMode>=30,roads:historicRoads,family:familyMode,stage:farmMode,land:landTrial,terrain:terrainMarch,support:$('#realm-support').value}),
   set:config=>{
    familyMode=config.family;
    localHan=!!config.localHan;
    historicalWomen=!!config.historicalWomen;
    $('#han-autonomy').value=localHan?'on':'off';
    $('#historical-women').value=historicalWomen?'on':'off';
    historicRoads=!!config.roads;
    $('#historic-roads').value=historicRoads?'on':'off';
    terrainMarch=config.terrain;
    landTrial=config.land;
    farmMode=config.stage;
    $('#farm-mode').value=String(farmMode);
    $('#terrain-march').value=terrainMarch?'gis':'legacy';
    grainRotation=!!config.rotation;
    $('#grain-rotation').value=grainRotation?'on':'off';
    $('#realm-support').value=config.support;
    setSupport(config.support);
   }
  });
  $('#lifespan').onchange=()=>{campaignLifespan=$('#lifespan').value;};
  bindNumberInput($('#seed'));
  const start=async f=>{
   const family=$('#family-mode').value;
   const seed=clampNumberInput($('#seed'),true);
   if(!Number.isInteger(seed)||seed<1||seed>4294967295)return notice('随机种子请填写1到4294967295之间的整数。',true);
   const pending=setupPreview;setupPreview=null;
   weatherLayerVisible=false;
   hiddenMapLayers.clear();hiddenMapLayers.add('history');
   if(await command('new',{faction:f,seed,scenario,difficulty:campaignDifficulty,lifespan:campaignLifespan,
       ...newCampaignRules(fullWorld),...(farmMode>=30?{public_granary_version:2}:{}),...(farmMode>=30&&grainRotation?{grain_rotation:true}:{}),...(localHan?{han_autonomy:true}:{}),...(historicalWomen?{historical_women:true}:{}),...(historicRoads?{historic_roads:true}:{}),...(terrainMarch?{terrain_march:true}:{}),...(landTrial||farmMode>=13?{farmland:true}:{}),...(farmMode>=28&&districtBudget?{district_budget:true}:{}),...(farmMode>=28&&localFinance?{local_finance:true}:{}),...(farmMode>=28&&adaptivePayroll?{adaptive_payroll:true}:{}),...(farmMode>=28&&civicTrial?{civic_affairs:true}:{}),...(family!=='off'?{households:true}:{}),...(family==='social'?{officer_bonds:true}:{}),...(farmMode?{agriculture:Math.min(farmMode,5)}:{}),...(farmMode>=6?{cattle_freight:true}:{}),...(farmMode>=7?{industry:Math.min(8,farmMode-4)}:{}),...(farmMode>=13?{food:Math.min(3,farmMode-12)}:{}),...(farmMode>=16?{city_revenue:1}:{}),...(farmMode>=17?{taxation:Math.min(5,farmMode-16)}:{}),...(farmMode>=22?{fiscal_balance:Math.min(4,farmMode-21)}:{}),...(farmMode>=26?{grain_delivery:Math.min(2,farmMode-25)}:{}),...(farmMode>=28?{operational_rules:farmMode-6}:{}),...(farmMode>=28&&realmSupport?{realm_support:true}:{}),...(farmMode>=28&&winterSupply?{winter_supply:true}:{}),...(surveyBattles?{battle_rules_version:536}:{}),...(fullWorld?{full_world:true}:{})})){
    GameStrategy.clearPreferences();
    cityCommandGroups.clear();
    selectedCity=view.catalog.factions.find(x=>x.id===f)?.city||pending.focus;actor=target=null;mapMode='all';dialog.close();render();
    if(isObserver())setObserverPlaying(true);
   }else{setupPreview=pending;renderMap();}
  };
  $('#begin').onclick=()=>start(document.querySelector('input[name=faction]:checked')?.value);
  if(observerEntry)$('#begin-observation').onclick=()=>start('observer');
 };
 draw(initial.id);
 globalThis.GameLoadingCover?.setScenarios?.(scenarios,(scenario,faction)=>{
  if(!setupPreview||!$('#begin')||!scenarios.some(row=>row.id===scenario))return;
  const sample=globalThis.GameGIS?.sample||globalThis.GameMapCanvas?.scenario;
  if(sample&&pack&&scenarios.some(row=>row.id===sample)){
   fullWorld=true;
   chooseChapter(sample,{seed:globalThis.GameGIS?.sampleSeed??$('#seed').value,reveal:true});
   return;
  }
  const open=scenario===initial.id?draw:chooseChapter;
  open(scenario,{faction,seed:$('#seed').value,reveal:true});
 });
 $('#scenario').focus();
}
function previewRulerPortrait(preview,chosen){
 if(typeof GamePortraits==='undefined')return '';
 // The dated scenario supplies identity. A faction key or a translated name
 // cannot identify a ruler after succession, so neither is used as a fallback.
 const rulerId=preview.faction_rulers?.[chosen.id];
 const personId=chosen.ruler_person_id??(rulerId!==undefined?GamePortraits.personId(view.catalog,rulerId):null);
 const enthroned=(GamePortraits.mayWearMian||GamePortraits.imperial)?.(chosen,preview)??false;
 return personId?`<span class="setup-ruler-portrait">${GamePortraits.html(personId,chosen.captain||'',{size:'detail',enthroned,year:preview.year})}</span>`:'';
}
function factionDisplayName(row){
 // Live rows come from the current leader; opening previews retain their own
 // dated ruler. Never infer a person or change ownership from a display name.
 return row?.display_name||(row&&!row.world_realm&&/[势勢]力/.test(row.name||'')?row.captain||row.name:row?.name||'');
}
// A polity title belongs to the map. The biography, choice of ruler and
// event records retain the actual person's name and the full formal title.
function mapFactionName(row){
 const polity=row?.world_realm||row?.id==='goguryeo'||row?.id==='wuhuan';
 const name=(polity&&row.name)||factionDisplayName(row);
 return name?.replace(/帝?[國国]$/u,'')||name;
}
function mapAuthority(catalog,id,owner){
 const realms=globalThis.GameMapRealms;
 const kind=realms?.authority?.(catalog,id,owner);
 if(!kind)return '';
 if(kind==='tribe'&&owner.startsWith('realm_'))
  return GameI18n.locale==='ja'?'域外政権':'域外政權';
 return realms.authorities[kind][GameI18n.locale==='ja'?1:0];
}
function setPreviewFaction(id,focus=null,reveal=false){
 const preview=setupPreview,chosen=preview?.factions.find(f=>f.id===id);
 if(!chosen)return false;
 preview.faction=chosen.id;preview.focus=focus??chosen.city;
 let selected;
 document.querySelectorAll('input[name=faction]').forEach(input=>{input.checked=input.value===chosen.id;if(input.checked)selected=input;});
 const count=Object.values(preview.initial_owners).filter(owner=>owner===chosen.id).length;
 const standard=globalThis.GameMapLandscape?.standard?.(chosen,preview)||chosen.captain;
 const glyph=/^\p{Script=Han}/u.exec(standard||'')?.[0]||'';
 const mark=GameI18n.traditional?.(glyph)||glyph;
 const colour=globalThis.GameMapLandscape?.pigment?.(chosen.id,preview.faction_colors?.[chosen.id])||preview.faction_colors?.[chosen.id];
 const flag=`<i class="court-banner" aria-hidden="true" data-l10n-literal data-mark="${escapeHtml(mark)}"></i>`;
 const location=`<span class="court-seat">${battleText('根據地','本拠')}`+
  `<span data-setup-faction-base="${escapeHtml(chosen.city)}">${escapeHtml(mapCityName(chosen.city))}</span></span>
  <span class="court-cities">${battleText('城池','都市')}<b>${count}</b></span>`;
 const kind=mapAuthority(preview,chosen.city,chosen.id);
 const note=(kind?escapeHtml(kind)+' · ':'')+battleText('地圖已預覽本劇本歸屬，開始後才建立新戰役。','開始時の所属を表示中です。確定すると新しく開始します。');
 $('#setup-summary').innerHTML=`${previewRulerPortrait(preview,chosen)}<span class="setup-summary-copy">
  <strong${chosen.world_realm?' data-world-title':''}>${flag}${escapeHtml(factionDisplayName(chosen))}</strong>${location}<span class="court-resources">${setupResourceSummary(chosen.id,preview)}</span><small>${note}</small></span>`;
 const banner=$('#setup-summary').querySelector?.('.court-banner');
 if(banner&&/^#[\da-f]{6}$/i.test(colour))banner.style.setProperty('--standard',colour);
 if(reveal&&selected){
  const row=selected.closest('.faction-choice'),list=row?.closest('.choice-list');
  if(row?.hidden){
   $('#faction-search').value='';
   $('#faction-search').oninput();
  }
  const column=list?.closest?.('.setup-content');
  if(column?.querySelector('#court-choose')?.offsetHeight)column.scrollTop=0;
  if(list){const item=row.getBoundingClientRect(),box=list.getBoundingClientRect();if(item.top<box.top)list.scrollTop+=item.top-box.top;else if(item.bottom>box.bottom)list.scrollTop+=item.bottom-box.bottom;}
 }
 return true;
}
function layoutCityLabels(cities,offsets,world,labelFor=cityName,visible=()=>true,{size=16,priority=()=>0,sparse=false,wharves=[],profiles={},owners={},metric=false,detail=false,markerPoint=cityPoint}={}){
 const pad=detail?size*.14:Math.ceil(size/8);
 const tablet=!!globalThis.GameMapLandscape;
 const above=[0,tablet?-20-2*pad:-17,'middle'];
 const nearby=[above,[0,38,'middle'],[-23,8,'end'],[23,8,'start'],
  [-23,-13,'end'],[23,-13,'start'],[-23,29,'end'],[23,29,'start'],
  [-32,-19,'end'],[32,-19,'start'],[0,-36,'middle'],[0,54,'middle'],
  [-8,-17,'middle'],[8,-17,'middle'],[-23,22,'end'],[23,22,'start'],
  [-23,5,'end'],[23,5,'start'],[-24,-27,'end'],[24,-27,'start'],
  [-42,43,'end'],[42,43,'start'],[0,-50,'middle']];
 const positions=cities.map(c=>markerPoint(c));
 // Within this layout pass only, compare a label against nearby icons
 // and placed text. Wide labels occupy every strip they cross.
 const icons=new Map(),placed=new Map(),local=[];
 const overlaps=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
 function indexBox(index,box){
  for(let i=Math.floor(box[0]/64),end=Math.floor(box[2]/64);i<=end;i++){
   if(!index.has(i))index.set(i,[]);
   index.get(i).push(box);
  }
 }
 function occupied(index,box){
  for(let i=Math.floor(box[0]/64),end=Math.floor(box[2]/64);i<=end;i++){
   const nearby=index.get(i);
   if(nearby)for(const other of nearby)if(overlaps(box,other))return true;
  }
  return false;
 }
 const art=globalThis.GameMapLandscape,chart=globalThis.GameMapRegistration,gis=!!chart?.gis;
 for(const [i,[x,y]] of positions.entries()){
  if(!tablet){indexBox(icons,[x-17,y-9,x+17,y+17]);continue;}
  const city=cities[i],site=city.settlement_site&&(owners[city.id]||'neutral')==='neutral';
  const tier=site?'site':art.tier(profiles[city.id]);
  const scale=chart?.iconScale?.(tier)??1;
  const outpost=tier==='outpost'?art.outpostScale():1;
  const [left,topEdge,width,height]=art.frame(tier,x,y,gis);
  const unit=scale*(gis||detail?art.miniature(tier,gis):1);
  const [l,t,w,h]=[x+(left-x)*unit,y+(topEdge-y)*unit,width*unit,height*unit];
  if(detail){
   // The miniature and its standard share a pivot with the full-size fort.
   // Keep the original hit cell and stockade position independent of zoom.
   const half=w/2,rise=h/2;
   indexBox(icons,[x-half,y-rise,x+half,y+rise+scale]);
   const k=unit*outpost;
   const cloth=k*(art.flagScale?.(scale,true)??.48);
   if(!site)indexBox(icons,[x+5*k,y-3*k-33*cloth,x+5*k+25*cloth,y-3*k-4*cloth]);
   local[i]={half,rise,flag:5*k,peak:Math.max(rise,3*k+33*cloth)};
   continue;
  }
  indexBox(icons,[l-1,t-1,l+w+1,t+h+1]);
  if(!site){
   const k=unit*outpost*(art.flagScale?.(scale,false)??1);
   indexBox(icons,[x,y-33*k,x+26*k,y-4*k]);
  }
 }
 // Wharf targets stay centred on the shoreline symbols, above grain labels.
 for(const {position:[x,y],radius:r=9,halfWidth:u=r} of wharves)indexBox(icons,[x-u,y-r,x+u,y+r]);
 const top=world.y||0;
 const plans=cities.flatMap((city,index)=>{
  if(!visible(city))return [];
  const [x,y]=positions[index],name=labelFor(city.id);
  // Unifont uses half-width digits. Count only the numeric topic suffix this way.
  const translated=GameI18n.t(name),suffix=translated.match(/ [+-]?[0-9,]+$/u);
  const width=(Array.from(translated).length-(suffix?suffix[0].length/2:0))*size;
  const gutter=detail?size*.56:tablet?Math.ceil(size*.4):pad;
  const ownFrame=[x-21,y-13,x+21,y+21];
  const offset=offsets[city.id];
  const preferred=offset?.[0]===0&&offset[1]===-24&&offset[2]==='middle'?above:offset||above;
  const wide=size>16&&tablet?[above,[0,22+size,'middle'],[-23-gutter,size/2,'end'],[23+gutter,size/2,'start']]:size>16?[[0,-15-pad,'middle'],[0,23+size,'middle'],[-22-pad,size/2,'end'],[22+pad,size/2,'start']]:[];
  const clear=tablet?[[0,size+19,'middle'],[0,-34-2*pad,'middle'],
   [-23-gutter,size/2,'end'],[27+gutter,size/2,'start'],
   [-gutter-1,-17-2*pad,'end'],[gutter+27,-17-2*pad,'start']]:[];
  const choices=[...clear,...wide,preferred,...nearby];
  if(detail){
   const {half,rise,flag,peak}=local[index];
   const dx=Math.min(0,flag-width/2-gutter-.4);
   // A quay beside the gate can block the default tablet. Try over
   // the pennant before sending the name across the channel.
   choices.unshift([dx,-rise-pad*2-.4,'middle'],[0,-peak-pad*2-.4,'middle'],
    [dx,-peak-pad*2-.4,'middle'],[0,rise+size+1.4,'middle'],
    [-half-gutter-.5,size*.36,'end'],[half+gutter+.5,size*.36,'start']);
  }
  const unique=new Map(choices.map(point=>[point.join(','),point]));
  if(!sparse){
   for(const dy of [-16,25,-28,38,-40,50])for(const dx of [-16,16,-28,28])
    unique.set([dx,dy,'middle'].join(','),[dx,dy,'middle']);
  }
  const candidates=[...unique.values()].map(([dx,dy,anchor])=>{
   const tx=x+dx,ty=y+dy,left=tx-(anchor==='middle'?width/2:anchor==='end'?width:0);
   return {x:tx,y:ty,anchor,bounds:[left-gutter,ty-size,left+width+gutter,ty+pad*2]};
  });
  const inside=b=>b[0]>=world.x&&b[1]>=top&&b[2]<=world.x+world.width&&b[3]<=top+world.height;
  const fit=({bounds:b})=>inside(b)&&(tablet||!overlaps(b,ownFrame))&&!occupied(icons,b);
  const valid=candidates.filter(fit);
  if(tablet&&!detail){
   // Price only feasible locations. Keep a nearby name preferable to a
   // remote patch of clear ground, even in the floodplain.
   const score=new Map(valid.map(c=>{
    const [l,t,r,b]=c.bounds;
    const distance=Math.hypot((l+r)/2-x,(t+b)/2-y);
    return [c,distance+9*(globalThis.GameMapRegistration?.labelCost?.(c.bounds)||0)];
   }));
   valid.sort((a,b)=>score.get(a)-score.get(b));
  }
  // In a crowded full-name view try a smaller tablet in the gaps.
  // Never shrink the zoom-dependent topic values.
  function compact(){
   if(!tablet||metric||sparse)return;
   const scale=.75,half=width*scale/2+3;
   let best,score=Infinity;
   for(let dy=-52;dy<=52;dy+=3)for(let dx=-52;dx<=52;dx+=3){
    const distance=Math.hypot(dx,dy-4);
    if(distance>score||distance>52)continue;
    const tx=x+dx,ty=y+dy;
    const c={x:tx,y:ty,anchor:'middle',scale,bounds:[tx-half,ty-size*scale,tx+half,ty+3]};
    if(!inside(c.bounds)||occupied(placed,c.bounds))continue;
    // Allow a small intrusion into the decorative trim only as a last resort.
    const [l,t,r,b]=c.bounds;
    let trim=0;
    while(trim<=6&&occupied(icons,[l+trim,t+trim,r-trim,b-trim]))trim+=3;
    if(trim>6)continue;
    const weight=distance+trim*25+6*(globalThis.GameMapRegistration?.labelCost?.(c.bounds)||0);
    if(weight<score){score=weight;best=c;}
   }
   return best;
  }
  return [{city,name,index,rank:priority(city),candidates:valid,compact,fallback:candidates[0]}];
 });
 // Give the most crowded cities first choice; retain board order for drawing.
 const labels=[];
 for(const {city,name,index,candidates,fallback,rank,compact} of plans.sort((a,b)=>b.rank-a.rank||a.candidates.length-b.candidates.length)){
  const free=candidates.find(({bounds})=>!occupied(placed,bounds));
  if(sparse&&!free&&rank<5)continue;
  const label=free||compact()||candidates[0]||fallback;
  indexBox(placed,label.bounds);
  labels[index]={city,name,...label};
 }
 return labels;
}

// The permanent network and the dated connections share one screen-space
// stroke. Status overlays always refer to a route ID, never just a city pair.
function earthquakeTime(date,turns,ja){
 const [year,month,day]=date;
 const period=['上旬','中旬','下旬'][Math.floor((day-1)/10)];
 return ja?`地震で陸路が寸断 · 残り${turns}旬 · ${year}年${month}月${period}に再開予定`:
  `地震中斷陸路 · 尚餘${turns}旬 · 預計${year}年${month}月${period}復通`;
}
function waterClosure(row,ja){
 const [year,month,day]=row.reopens||row.date;
 const period=['上旬','中旬','下旬'][Math.floor((day-1)/10)];
 const reason=row.reason==='tsunami'?(ja?'津波で港が閉鎖':'海嘯封港'):(ja?'土砂ダムで川が閉塞':'堰塞湖阻航');
 return `${reason} · ${ja?'残り':'尚餘'}${row.turns}旬 · ${year}年${month}月${period}${ja?'に再開予定':'預計復航'}`;
}
function earthquakeDetour(row,ja){
 if(!Object.hasOwn(row,'alternative'))return '';
 const q=row.alternative;
 if(!q)return ja?' · 現在利用できる代替経路なし':' · 目前無可用替代路線';
 const path=q.path.map(id=>GameI18n.t(mapCityName(id))).join(' → ');
 const delta=q.extra>0?`+${q.extra}`:String(q.extra);
 const kind=q.modes.includes('river')?(ja?'河川経由':'經河運'):q.modes.includes('sea')?(ja?'海路経由':'經海運'):(ja?'陸路迂回':'陸路繞行');
 return ` · ${kind} ${path} · ${q.days}日（${delta}日）`;
}

function roadMapMessage(row){
 const text=(tc,ja)=>GameI18n.locale==='ja'?ja:tc;
 const closed=row.kind==='closed',rain=row.kind==='ziwu'&&row.rain;
 const cause=closed?(row.reason==='coastal_road_seasonal_flood_record'?text('濱海道水患','海岸道の冠水'):text('道路中斷','通行止め')):
  row.kind==='yinping'?text('陰平單行險道','陰平の一方通行'):rain?text('子午谷雨季','子午谷の雨季'):text('子午谷險道','子午谷の険路');
 const until=closed&&row.reopens?text(` · ${row.reopens[0]}年${row.reopens[1]}月恢復通行`,` · ${row.reopens[0]}年${row.reopens[1]}月に再開`):'';
 const pair=[row.source,row.target].map(id=>GameI18n.t(mapCityName(id))).join(row.kind==='yinping'?'→':'–');
 const ja=GameI18n.locale==='ja';
 const strength=row.magnitude?`M${(row.magnitude/10).toFixed(1)} · ${ja?'中国震度':'烈度'}${['Ⅶ','Ⅷ','Ⅸ'][row.intensity-7]} · `:'';
 const causeLabel=row.aftershock?text('餘震 · ','余震 · '):'';
 const detail=row.reason==='garrison'?row.post+text('封鎖','封鎖')+' · '+row.turns+text(' 旬',' 旬'):['tsunami','lake'].includes(row.reason)?waterClosure(row,ja):row.reason==='earthquake'?causeLabel+strength+earthquakeTime(row.reopens,row.turns,ja)+earthquakeDetour(row,ja):cause+until;
 return `${pair} · ${detail}`;
}

function earthquakeLabel(row,edge){
 const ja=GameI18n.locale==='ja',belt=row.belt[ja?1:0];
 const location=edge?(ja?'地図の範囲外':'圖幅外'):(ja?'震央':'震中');
 const extent=row.major?(ja?' · 着色は中国震度Ⅵ以上の目安':' · 色塊為烈度Ⅵ以上示意'):'';
 const parent=row.aftershock;
 const phase=parent?(ja?`余震 · 本震 M${(parent.magnitude/10).toFixed(1)}から ${parent.delay} 旬 · `:`餘震 · 主震 M${(parent.magnitude/10).toFixed(1)} 後第 ${parent.delay} 旬 · `):'';
 return `${location} · ${phase}${belt} · M${(row.magnitude/10).toFixed(1)}${extent}`;
}

function earthquakeLayers(quakes,world){
 // Radius is stored in tenths of km. Legacy views use the old nominal scale.
 const radiusToMap=(globalThis.GameMapRegistration?.units??.4)/10;
 const marks=[],contours=[],notes=[],points=[];
 for(const [i,row] of quakes.entries()){
  // The displayed world is hand drawn. Keep an off-map marker on the edge
  // but never move the actual VI+ contour to the clipped location.
  const x=Math.min(world.x+world.width-14,Math.max(world.x+14,row.x));
  const y=Math.min((world.y||0)+world.height-14,Math.max((world.y||0)+14,row.y));
  const edge=row.x<world.x||row.x>world.x+world.width||row.y<(world.y||0)||row.y>(world.y||0)+world.height;
  const label=escapeHtml(earthquakeLabel(row,edge));
  const stretch=world.projection==='eqc'&&Number.isFinite(row.lat)?26/(30*Math.cos(row.lat*Math.PI/180)):1;
  const adjust=stretch===1?'':`translate(${row.x} 0) scale(${stretch} 1) translate(${-row.x} 0) `;
  if(row.major)contours.push(`<ellipse data-quake-contour="${escapeHtml(row.event)}" pointer-events="none" cx="${row.x}" cy="${row.y}" rx="${row.major*radiusToMap}" ry="${row.minor*radiusToMap}" transform="${adjust}rotate(${row.strike-90} ${row.x} ${row.y})" fill="#ff9f32" fill-opacity=".25" stroke="#702106" stroke-dasharray="4 2" vector-effect="non-scaling-stroke"/>`);
  for(const [degree,major,minor] of row.bands||[]){
   contours.push(`<ellipse data-intensity-band="${degree}" data-band="${degree}" pointer-events="none" cx="${row.x}" cy="${row.y}" rx="${major*radiusToMap}" ry="${minor*radiusToMap}" transform="${adjust}rotate(${row.strike-90} ${row.x} ${row.y})" vector-effect="non-scaling-stroke"/>`);
  }
  const arrow=edge?`<path d="M1 -5L9 0L1 5Z" transform="rotate(${Math.atan2(row.y-y,row.x-x)*180/Math.PI})" fill="#fff3be"/>`:'<circle r="3" fill="#fff3be"/>';
  marks.push(`<g id="epicentre-${i}" data-l10n-native="${GameI18n.locale}" data-epicentre="${escapeHtml(row.event)}" role="img" aria-label="${label}" pointer-events="none"><title>${label}</title><g transform="translate(${x} ${y})" stroke="#571609" stroke-width="2"><circle r="12" fill="none" stroke-width="4"/><circle r="12" fill="none" stroke="#ffdc7c"/><circle r="7" fill="#b63811"/>${arrow}</g></g>`);
  notes.push(`<button type="button" id="epicentre-note-${i}" class="epicentre" data-l10n-native="${GameI18n.locale}" data-edge="${edge}">◎ ${label}</button>`);
  points.push({x,y});
 }
 return {marks:marks.join(''),contours:contours.join(''),notes:notes.join(''),points};
}

function refreshRoadMapLanguage(conditions){
 for(const [i,row] of (view.catalog.map_earthquakes||[]).entries()){
  const marker=$('#epicentre-'+i),note=$('#epicentre-note-'+i);
  if(!marker||!note)continue;
  const label=earthquakeLabel(row,note.dataset.edge==='true');
  marker.dataset.l10nNative=note.dataset.l10nNative=GameI18n.locale;
  marker.setAttribute('aria-label',label);
  marker.querySelector('title').textContent=label;
  note.textContent='◎ '+label;
 }
 // Translate distances and dates without disturbing zoom, focus or a pending order.
 for(const [i,row] of conditions.entries()){
  const sign=$('#condition-sign-'+i),note=$('#condition-note-'+i);
  if(!sign||!note)continue;
  const message=roadMapMessage(row);
  sign.dataset.l10nNative=note.dataset.l10nNative=GameI18n.locale;
  sign.setAttribute('aria-label',message);
  sign.querySelector('title').textContent=message;
  note.textContent=(row.kind==='closed'?'× ':'! ')+message;
 }
}

function roadMapLayers(conditions){
 const line=[],sign=[],notes=[];
 for(const [i,row] of conditions.entries()){
  const closed=row.kind==='closed',message=escapeHtml(roadMapMessage(row));
  const id=escapeHtml(row.id),kind=closed?'closed':'hazard';
  const curves=row.paths.join('');
  const geo=globalThis.GameMapRegistration?.gis;
  const key=row.survey_route||(row.reason==='garrison'||row.kind==='ziwu'?row.id:null);
  const measured=key?geo?.journey?.(key,row.source,row.target):null;
  const d=escapeHtml(measured?.map(p=>p.d).join('')||globalThis.GameMapRegistration?.path(curves)||curves);
  line.push(`<g class="map-condition ${kind}" data-road-condition="${id}" pointer-events="none">
    <path class="condition-bed" d="${d}"/><path id="condition-path-${i}" d="${d}"/></g>`);
  sign.push(`<g class="map-condition-sign ${kind}" id="condition-sign-${i}" role="button" tabindex="0" aria-label="${message}" data-road-sign="${id}" data-l10n-native="${GameI18n.locale}">
    <title>${message}</title><circle r="7"/><path d="${closed?'M-3 -3L3 3M-3 3L3 -3':'M0 -4V0M0 3v.2'}"/></g>`);
  notes.push(`<button type="button" id="condition-note-${i}" class="${kind}" data-l10n-native="${GameI18n.locale}">${closed?'×':'!'} ${message}</button>`);
 }
 return {lines:line.join(''),signs:sign.join(''),notes:notes.join('')};
}

const mapTopics=globalThis.GameMapTopics?.create();
const mapRealms=globalThis.GameMapRealms?.create(globalThis.GameMapRelief);
function resetMapTopics(){
 mapTopics?.reset();
 mapRealms?.reset();
 // A restored save can have exactly the same scene key as the last view.
 if(mapNavigation){mapNavigation.destroy();mapNavigation=null;}
 const stage=$('#stage');
 delete stage.dataset.topic;
 delete stage.dataset.roadKey;
 stage.dataset.network='false';
}
function updateRoadNetwork(){
 const stage=$('#stage');
 // The manual legend can be combined with any topic. Opening the disaster
 // topic alone must not change the legend height or the map's viewport.
 const enabled=stage.dataset.roadKey==='true'||stage.dataset.topic==='disaster';
 const wasEnabled=stage.dataset.network==='true';
 stage.dataset.network=String(enabled);
 if(enabled&&!wasEnabled)disasterMap?.paint();
}
function historicPicker(chapters){
 const options=Object.entries(chapters).map(([k,v])=>
  `<option value="${k}">${escapeHtml(v.title)}${v.closed?' · '+battlePlain('中斷','不通'):''}</option>`).join('');
 return `<label class="historic-route">${battleText('古道','古道')}<select id="historic-select"><option value="">${battleText('選擇路線','経路を選択')} · ${Object.keys(chapters).length}</option>${options}</select></label>
  <span id="historic-itinerary" aria-live="polite"></span>`;
}
function bindRoadMap(conditions,chapters){
 const svg=$('#world-map'),stage=$('#stage'),toggle=$('#map-roads'),key=$('#map-road-key');
 const routes=Array.from(key.querySelectorAll('[data-focus-road]'));
 const picker=chapters&&key.querySelector('#historic-select');
 const selectRoad=id=>{
  if(picker){
   picker.value=id||'';
   const chapter=chapters[id],info=key.querySelector('#historic-itinerary');
   info.textContent=chapter?chapter.chain.map(cityName).join(' → ')+' ｜ '+chapter.nodes.map(n=>n[0]).join(' · ')+
    (chapter.closed?' · '+battlePlain('七月積水，八月復通','七月浸水、八月再開'):''):'';
   svg.querySelector('#historic-posts')?.remove();
   if(chapter){
    const group=document.createElementNS('http://www.w3.org/2000/svg','g');
    group.id='historic-posts';
    group.innerHTML=chapter.marks.map(([name,x,y])=>`<g transform="translate(${x} ${y})"><circle r=".56"/>${globalThis.GameCampaignUI?.post?.(name)??''}<title>${escapeHtml(name)}</title></g>`).join('');
    svg.append(group);
   }
   for(const p of svg.querySelectorAll('[data-water-trace]'))p.classList.toggle('traced',p.dataset.waterTrace===id);
  }
  for(const el of routes)el.setAttribute('aria-pressed',String(el.dataset.focusRoad===id));
  for(const path of svg.querySelectorAll('[data-shu-road]'))
   path.classList.toggle('traced',path.dataset.shuRoad===id);
 };
 for(const el of routes)el.onclick=()=>{
  if(el.getAttribute('aria-pressed')==='true')return selectRoad(null);
  const id=el.dataset.focusRoad;
  focusRoad(id);
 };
 if(picker)picker.onchange=()=>focusRoad(picker.value);
 function focusRoad(id){
  selectRoad(id);
  if(!id)return;
  const box=svg.querySelector('[data-shu-road="'+id+'"]').getBBox();
  mapNavigation.resize();
  const viewBox=svg.viewBox.baseVal;
  const fraction=Math.min(1,innerHeight/svg.getBoundingClientRect().height);
  const zoom=.71*mapCamera.zoom*Math.min(viewBox.width/box.width,viewBox.height*fraction/box.height);
  mapNavigation.focus(box.x+box.width/2,box.y+box.height/2,zoom);
  if(picker){
   const dots=svg.querySelectorAll('#historic-posts g');
   const scale=svg.viewBox.baseVal.width/Math.max(1,svg.getBoundingClientRect().width);
   const occupied=[];
   for(const [i,[name,x,y]] of chapters[id].marks.entries()){
    const size=scale*13,width=size*(name.length+1);
    let row=0;
    while(row<4&&occupied.some(([u,v,w])=>Math.abs(x-u)<(width+w)/2&&Math.abs(y-(row+1)*size*1.4-v)<size*1.25))row++;
    if(row===4)continue;
    occupied.push([x,y-(row+1)*size*1.4,width]);
    dots[i].insertAdjacentHTML('beforeend',`<text y="${-size*(row+1)*1.4}" font-size="${size}" stroke-width="${size*.3}">${escapeHtml(name)}</text>`);
   }
  }
  // The touch toolbar can sit one scroll below the centre of the map.
  const frame=svg.getBoundingClientRect();
  if(frame.top<0||frame.bottom>innerHeight)svg.scrollIntoView({block:'center',inline:'nearest'});
 };
 const set=enabled=>{
  if(!enabled)selectRoad(null);
  stage.dataset.roadKey=String(enabled);
  toggle.setAttribute('aria-pressed',String(enabled));
  key.hidden=!enabled;
  updateRoadNetwork();
 };
 const active=()=>stage.dataset.roadKey==='true';
 set(active());
 toggle.onclick=()=>set(!active());
 // Different roads can use the same drawn line in opposite directions.
 // Group their midpoint once and keep each sign selectable at any zoom.
 const shared=new Map();
 const signs=conditions.map((row,i)=>{
  const line=$('#condition-path-'+i),sign=$('#condition-sign-'+i),note=$('#condition-note-'+i);
  const point=line.getPointAtLength(line.getTotalLength()/2);
  const inspect=()=>{
   set(true);
   sign.dispatchEvent(new Event('map-road-inspect',{bubbles:true}));
   note.focus({preventScroll:true});note.scrollIntoView({block:'nearest'});
  };
  sign.onclick=e=>{if(!mapNavigation.shouldSuppressClick(e))inspect();};
  sign.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();inspect();}};
  note.onclick=()=>{mapNavigation.resize();mapNavigation.focus(point.x,point.y,Math.max(3,mapCamera.zoom));};
  const entry={sign,point,offset:0};
  if(['earthquake','tsunami','lake'].includes(row.reason)){
   const key=point.x.toFixed(2)+','+point.y.toFixed(2);
   if(!shared.has(key))shared.set(key,[]);
   shared.get(key).push(entry);
  }
  return entry;
 });
 for(const group of shared.values()){
  if(group.length>1)group.forEach((entry,i)=>{entry.baseOffset=(i-(group.length-1)/2)*22;});
 }
 return signs;
}

// Reflow only when a readability threshold changes, never on pan.
function mapNamePlan({active,offsets,world,profiles,owners,focused,capitals,player,major,mode,markerPoint,opening=false}){
 const rank=c=>c.id===focused?5:capitals.has(c.id)?4:player&&owners[c.id]===player?3:
  ['giant','large'].includes(profiles[c.id]?.tier)?2:major.has(c.id)?1:0;
 const auto=mode==='major';
 function settings(zoom,scale){
  const level=zoom>=3?3:zoom>=1.9?2:zoom>=1.5?1:0;
  const detail=scale>=2.2&&!!globalThis.GameMapLandscape?.miniature;
  const size=detail?Math.min(8,Math.max(3,Math.round(30/scale))):auto&&scale?Math.max(12,Math.min(44,2*Math.ceil(5.5/scale))):16;
  return {level,size,detail,key:level+'-'+size};
 }
 function markup({level,size,detail=false},labelFor=mapCityName,metric=false,wharves=[]){
  if(mode==='none')return '';
  function visible(c){
   if(!auto)return mode==='all'||profiles[c.id]?.tier===mode;
   // Preserve space for faction names in the chooser, even when zoomed in.
   if(opening)return c.id===focused||capitals.has(c.id)||profiles[c.id]?.tier==='giant'||
    (level>=3&&player&&owners[c.id]===player)||
    (detail&&!!globalThis.GameRimDistricts?.sites[c.id]);
   return level>=2||rank(c)>=(level===1||size<=18?1:2);
  }
  const sparse=auto&&(level<3||metric);
  const options={size,detail,sparse,wharves,markerPoint,profiles,owners,metric,priority:sparse?rank:undefined};
  return layoutCityLabels(active,offsets,world,labelFor,visible,options)
   .map(({city,name,x,y,anchor,bounds,scale})=>{
    const text=`<text class="map-city-name" x="${x}" y="${y}" text-anchor="${anchor}" data-city-label="${city.id}" aria-hidden="true">${escapeHtml(name)}</text>`;
    if(!globalThis.GameMapLandscape||metric)return text;
    const [l,t,r,b]=bounds;
    const cut=Math.min(3,size*.26);
    return `<g class="city-tablet"${city.id===focused?' data-focused=""':''}${scale?' font-size="'+(scale*size)+'"':''}><path d="M${l+cut} ${t}H${r-cut}l${cut} ${cut}V${b-cut}l-${cut} ${cut}H${l+cut}l-${cut} -${cut}V${t+cut}Z"/>${text}</g>`;
   }).join('');
 }
 return {settings,markup,focus(id){focused=id;}};
}

function districtToolbar(count){
 return `<div id="district-bar">
  <button type="button" id="map-districts" aria-pressed="false" aria-controls="district-layer district-detail">
   <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" aria-hidden="true"><path d="M2 5l7-3 6 3 7-3v17l-7 3-6-3-7 3zM9 2v17M15 5v17"/></svg>
   ${battleText('區域地圖','地域図')}
  </button>
  <div id="district-intro">${battleText('點選領地切換勢力，開啟區域地圖查看面積','領地を選んで勢力を切替。地域図で面積を表示')}<span class="district-count">${battleText(count+' 個區域',count+' 地域')}</span></div>
  <div id="district-detail" role="status" hidden>
   <svg id="district-shape" width="44" height="32" aria-hidden="true"><path/></svg>
   <strong id="district-name"></strong>
   <span class="district-hint">${battleText('點選郡縣查看','郡県を選択')}</span>
   <span class="district-area">${battleText('陸地約','陸地 約')} <b id="district-value"></b> km²</span>
  </div>
 </div>`;
}

// Only the preview owns the pinned id. Looking at another district must
// never choose a ruler or change the new campaign's opening city.
function bindDistrictPreview(preview,active,world){
 const svg=$('#world-map'),layer=$('#district-layer'),button=$('#map-districts');
 const detail=$('#district-detail'),jump=$('#city-jump'),shape=$('#district-shape');
 // The realm groups can be reused after a change of ruler. Bind once per
 // group, reading ownership from this opening, never from the active save.
 const playable=new Set(preview.factions.map(f=>f.id));
 for(const group of [$('#realm-areas'),$('#realm-marks')]){
  const separateHits=group.querySelector('[data-realm-hit]');
  for(const node of group.querySelectorAll('[data-territory],[data-realm-title],[data-realm-hit]')){
   const {faction,realmTitle,realmHit,territory}=node.dataset;
   const owner=realmHit?preview.initial_owners[realmHit]:faction||realmTitle;
   node.classList.toggle('selectable-realm',playable.has(owner)&&!(territory&&separateHits));
   node.classList.toggle('selected-realm',!realmHit&&owner===preview.faction);
  }
  group.onclick=e=>{
   if(busy||preview.district||mapNavigation.shouldSuppressClick(e))return;
   const row=e.target.closest('.selectable-realm')?.dataset;
   if(!row)return;
   const id=row.realmHit||row.territory;
   if(setPreviewFaction(id?preview.initial_owners[id]:row.realmTitle,id,true))renderMap();
  };
 }
 let current;
 function prepare(){
  if(layer.firstElementChild)return true;
  const mesh=mapRealms.districts({active,world,position:cityPoint});
  if(!mesh)return false;
  const colours=GameMapRealms.districtColours(mesh);
  // The transparent original rings preserve picks even on a softened step.
  const hits=mesh.hitPaths?.map((d,i)=>
   `<path data-district-hit="${escapeHtml(active[i].id)}" fill="transparent" d="${d}"/>`
  ).join('')||'';
  layer.innerHTML=active.map(({id},i)=>{
   return `<path data-district="${escapeHtml(id)}" data-area="${mesh.areas.get(id)}" fill="${colours[i]}" d="${mesh.paths[i]}"${hits?' pointer-events="none"':''}/>`;
  }).join('')+hits+`<path class="province-borders" d="${mesh.provincePath}"/><path class="district-outline"/>`;
  return true;
 }
 function display(id){
  if(current?.dataset.district===id)return;
  const path=layer.querySelector('[data-district="'+id+'"]');
  if(!path)return;
  current?.classList.remove('inspected');
  current=path;
  const d=path.getAttribute('d'),box=path.getBBox();
  path.classList.add('inspected');
  layer.lastElementChild.setAttribute('d',d);
  shape.setAttribute('viewBox',[box.x,box.y,box.width,box.height].join(' '));
  shape.firstElementChild.setAttribute('d',d);
  const province=globalThis.GameMapAdministration?.provinces[id];
  $('#district-name').textContent=(province?province+' · ':'')+cityName(id);
  $('#district-value').textContent=Number(path.dataset.area).toLocaleString('en-US');
 }
 function select(id,fromMap=true){
  preview.district=id;
  jump.value=id;
  display(id);
  if(fromMap&&setPreviewFaction(preview.initial_owners[id],id,true))renderMap();
 }
 function toggle(enabled){
  if(enabled&&!prepare()){button.disabled=true;return;}
  svg.toggleAttribute('data-districts',enabled);
  button.setAttribute('aria-pressed',String(enabled));
  $('#district-intro').hidden=enabled;
  detail.hidden=!enabled;
  if(enabled)select(preview.district||preview.focus,false);
  else{preview.district=null;jump.value=preview.focus;}
 }
 button.onclick=()=>{if(!busy)toggle(!preview.district);};
 layer.onclick=e=>{
  const id=e.target.dataset.districtHit||e.target.dataset.district;
  if(!busy&&id&&!mapNavigation.shouldSuppressClick(e))select(id);
 };
 svg.onpointerover=e=>{
  if(!preview.district||e.pointerType!=='mouse'||e.buttons)return;
  const row=e.target.closest('[data-district-hit],[data-district],[data-city],[data-city-label]')?.dataset;
  display(row?.districtHit||row?.district||row?.city||row?.cityLabel||preview.district);
 };
 svg.onpointerleave=()=>{if(preview.district)display(preview.district);};
 if(preview.district)toggle(true);
 return {select};
}

let exchangeMap;
function renderMap(){
 const game=view.game,preview=setupPreview,owners=preview?.initial_owners||Object.fromEntries(Object.values(game?.cities||{}).map(c=>[c.id,c.owner]));
 const campaignWorld=(preview?preview.world:view.catalog.world)||{x:0,y:0,width:1352,height:1024,background:view.catalog.map_presentation.background};
 const fullWorld=!!(preview||view.catalog).full_world;
 const {steppe_camp:camp,silk_court:court}=preview||view.catalog;
 const extent=globalThis.GameMapExtent;
 if(fullWorld){
  if(extent&&!extent.active)extent.select(true);
  globalThis.GameMapRim?.prepare(view.catalog.world_pack);
  globalThis.GameMapRegistration?.registerWorld?.(view.catalog.world_pack);
 }
 // Both Map 3.0 projections have close-up tiles. Keep the camera limit
 // local to this view, including when the projection returns the catalog object.
 const date={day:1,...(preview||game||view.catalog.scenarios.find(s=>s.id===view.catalog.scenario_id))};
 if(!preview&&view.catalog.canal_paid)date.canalPaid=view.catalog.canal_paid;
 const board=preview?.map_cities||view.catalog.cities;
 const opening=preview||view.catalog.scenarios?.find(s=>s.id===view.catalog.scenario_id)||
  {scenario_id:view.catalog.scenario_id,...date};
 globalThis.GameMapChronology?.select(opening,fullWorld,!preview&&fullWorld&&view.catalog.xiyu_station==='legacy',
  !preview&&!!view.catalog.prior_guangxin);
 const rim=globalThis.GameMapRegistration?.gis&&globalThis.GameMapRim;
 const baseWorld=extent?.world(campaignWorld)??campaignWorld;
 const world=rim?{...baseWorld,...rim.bounds}:baseWorld;
 const maxZoom=24;
 const locationText=(zh,ja)=>GameI18n.locale==='ja'?ja:zh;
 const baseBackgroundHref=mapBackgroundHref(world.background);
 const cameraKey=[world.x,world.y||0,world.width,world.height,world.background].join(':')+(fullWorld?':full':'');
 const landscape=globalThis.GameMapLandscape;
 const gisDirectory=landscape?.gisDirectory?.(date.month)||'';
 const backgroundHref=globalThis.GameMapRegistration?.gis?
  mapBackgroundHref('/assets/map-426/'+gisDirectory+(rim?'expanded.webp':'world.webp'))+(landscape?.gisSuffix??''):
  extent?.active?extent.asset():globalThis.GameMapTerrain?.controller?.resolve(baseBackgroundHref)??baseBackgroundHref;
 const playable=new Set(preview?.active_cities||view.catalog.active_cities);
 const aliases=(preview||view.catalog).map_names;
 const active=board.filter(c=>playable.has(c.id)).map(c=>aliases?.[c.id]?{...c,name:aliases[c.id]}:c);
 if(!preview)exchangeMap=()=>({active,world,position:cityPoint,mesh:mapRealms?.districts({active,world,position:cityPoint})});
 const factions=preview?.factions||view.catalog.factions;
 const factionsById=new Map(factions.map(f=>[f.id,f]));
 const chart=globalThis.GameMapRegistration;
 const wharves=preview?[]:(view.catalog.transport_infrastructure?.nodes||[]).map(row=>
  chart?.wharf?.(row)??row);
 const conditions=preview?[]:view.catalog.map_road_status||[];
 const quakes=preview?[]:(view.catalog.map_earthquakes||[]).map(row=>{
  if(!chart?.project||!Number.isFinite(row.lon)||!Number.isFinite(row.lat))return row;
  const [x,y]=chart.project(row.lon,row.lat);
  return {...row,x,y};
 });
 const ownerName=(id,city)=>{
  if(id==='neutral'){
   const history=(preview?.city_history||view.catalog.city_history)?.[city];
   return history?.neutral_label||(history?.opening?.basis==='unmapped_local_han_administration'?'地方汉郡（中立）':'无主');
  }
  const row=factionsById.get(id);
  return mapFactionName(row)||'守备军';
 };
 const ownerDetail=(owner,id)=>{
  const name=ownerName(owner,id),kind=mapAuthority(preview||view.catalog,id,owner);
  return kind?name+' · '+kind:name;
 };
 const added=preview?.added_city_ids||view.catalog.added_city_ids||[],activeIds=new Set(active.map(c=>c.id));
 const reports=!preview&&game&&globalThis.GameMapDisasters?GameMapDisasters.project(game,view.catalog,activeIds):null;
 const environment=landscape?.project(active,cityPoint,preview?null:view.catalog.weather,reports)||[];
 const cityProfiles=preview?.city_profiles||view.catalog.city_profiles||{};
 const focused=preview?.focus||selectedCity,selected=board.find(c=>c.id===focused);
 let center=selected?cityPoint(selected):[760,440];
 // Only presentation inputs belong in this key. Troops, funds, RNG and command
 // revisions do not change the map, and must not reset its DOM or gestures.
 const mapRenderCache=typeof GameMapRenderCache==='undefined'?null:GameMapRenderCache;
 const mission=!preview&&date.year<=230?game?.extension?.southern_mission:null;
 const visited=mission?.visited;
 const missionChart=visited!=null?globalThis.GameMapHistory:null;
 const itinerary=missionChart?.itinerary(mission);
 const destination=itinerary?.[visited];
 const sceneKey=mapRenderCache?.key({
  survey:chart?.epoch,
  embassy:missionChart?[visited,itinerary.length]:null,
  scenario:preview?.id||view.catalog.scenario_id,preview:!!preview,focused,previewFaction:preview?.faction,
  mode:mapMode,fullWorld,labels:cityLabels,locale:GameI18n.locale,date:[date.year,date.month,date.day],world,backgroundHref,
  positions:board.map(c=>[c.id,cityPoint(c)]),
  cities:active.map(c=>[c.id,owners[c.id]||'neutral',factionCastleColors(owners[c.id]||'neutral'),preview?cityName(c.id):c.name||c.id,ownerDetail(owners[c.id],c.id),mapColor(owners[c.id]||'neutral'),!!c.settlement_site,cityProfiles[c.id]?.tier,cityProfiles[c.id]?.kind]),
  added,capitals:factions.map(f=>[f.city,f.captain,f.standard]),player:game?.player,presentation:view.catalog.map_presentation,
  offsets:preview?.city_label_offsets||view.catalog.city_label_offsets||{},
  roads:preview?.road_additions||view.catalog.road_additions,
  hazards:!!(preview?preview.travel_hazards:view.catalog.travel_hazards),
  seas:preview?.sea_routes||view.catalog.sea_routes||[],discovered:!preview?view.catalog.discovered_routes||[]:[],
  rivers:preview?.river_routes||view.catalog.river_routes||[],
  regional:preview?.regional_roads||view.catalog.regional_roads||[],
  conditions,quakes,reports,environment,regionalHazards:!preview&&!!view.catalog.map_regional,chronicle:preview?null:view.catalog.map_chronicle,field:preview?null:view.catalog.map_field,winter:!preview&&!!view.catalog.weather,
  ...(wharves.length?{wharves:wharves.map(n=>[n.id,n.owner,n.status,n.position])}:{}),
  action:mapAction?{kind:mapAction.kind,source:mapAction.source,targets:mapAction.targets}:null
 });
 const epicentres=earthquakeLayers(quakes,world);
 const reuseMap=!!mapNavigation&&!!mapRenderCache?.matches($('#world-map'),sceneKey);
 if(mapNavigation&&!reuseMap){mapNavigation.destroy();mapNavigation=null;}
 if(cameraKey!==mapCameraKey){mapCamera=null;mapCameraKey=cameraKey;}
 const box=`${world.x} ${world.y||0} ${world.width} ${world.height}`;
 if(preview)$('#date').textContent=`${GameCalendar.text(date)} · 选择势力`;
 const showTopics=!!(mapTopics&&game&&!preview&&!mapAction);
 const canInspect=preview&&mapRealms&&globalThis.GameMapRelief;
 const topicLayer=id=>showTopics||(canInspect&&id.startsWith('realm-'))?`<g id="${id}" aria-hidden="true" pointer-events="none"></g>`:'';
 let chapters,namePlan,nameKey,roadSigns=[],lastScale,labelQuays=wharves;
 if(!reuseMap){
 const spritePixels=pixels=>pixels.map(([x,y])=>`<rect x="${x}" y="${y}" width="4" height="4"/>`).join('');
 const spriteDefs=(chart?.gis?landscape?.gisCastles:landscape?.castles)||`<g id="castle-fill-pixels">${spritePixels(view.catalog.map_presentation.castle_fill_pixels)}</g><g id="castle-outline-pixels">${spritePixels(view.catalog.map_presentation.castle_outline_pixels)}</g>`;
 const inactiveIds=view.catalog.map_presentation.inactive_castle_ids||[];
 const inactiveGround=view.catalog.map_presentation.inactive_castle_ground;
 const roadBed=view.catalog.map_presentation.city_road_bed;
 // Map 2.5 has no baked castles or roads. Only patch the old ground
 // before decode or on fallback. Keep the same path for every zoom level.
 const hasRoadBed=roadBed?.schema==='tk2-city-road-bed-v1'&&roadBed.path;
 const regional=backgroundHref!==baseBackgroundHref;
 const bakedRoads=baseBackgroundHref===mapBackgroundHref('/assets/map-road-centers.png');
 const bedCities=regional?[]:bakedRoads?board.filter(c=>!activeIds.has(c.id)||cityProfiles[c.id]?.kind==='frontier_outpost'):board;
 const repair=hasRoadBed&&!regional?`<g data-terrain-repair><defs><mask id="city-road-bed-mask" maskUnits="userSpaceOnUse" x="${world.x}" y="${world.y||0}" width="${world.width}" height="${world.height}">${bakedRoads?'':`<path d="${escapeHtml(roadBed.repair_path||'')}" fill="none" stroke="white" stroke-width="6.4" stroke-linecap="round" stroke-linejoin="round"/>`}<g shape-rendering="crispEdges">${bedCities.map(c=>{const[x,y]=cityPoint(c);return [...view.catalog.map_presentation.castle_fill_pixels,...view.catalog.map_presentation.castle_outline_pixels].map(([dx,dy])=>`<rect x="${x+dx}" y="${y+dy}" width="4" height="4" fill="white"/>`).join('');}).join('')}</g></mask></defs><g mask="url(#city-road-bed-mask)"><image href="${mapBackgroundHref(roadBed.ground)}" x="${world.x}" y="${world.y||0}" width="${world.width}" height="${world.height}"/></g></g>`:'';
 const ink=new Set(),bridgePaths=new Set();
 const paintRoad=full=>{
  const visible=globalThis.GameMapRegistration?.uniqueSegments?.(full,ink)??full;
  if(visible!==full)bridgePaths.add(full);
  return visible;
 };
 const cityRoadBed=hasRoadBed&&!chart?.gis?`<g data-city-road-bed pointer-events="none">${repair}<defs><path id="map-land-geometry" d="${escapeHtml(paintRoad(globalThis.GameMapRegistration?.bed(roadBed.path)??roadBed.path))}" fill="none"/></defs></g>`:'';
 const permanentRoads=cityRoadBed?`<g data-road-tier="trunk" pointer-events="none"><use class="road-underlay" href="#map-land-geometry"/><use class="road-line" href="#map-land-geometry"/></g>`:'';
 const inactiveCastles=inactiveGround&&!chart?.gis?board.filter(c=>inactiveIds.includes(c.id)&&!activeIds.has(c.id)).map(c=>{
  if(cityRoadBed||regional)return `<g data-inactive-city="${c.id}" pointer-events="none"/>`;
  const [x,y]=cityPoint(c),clip=`inactive-castle-${c.id}`;
  const mask=[...view.catalog.map_presentation.castle_fill_pixels,...view.catalog.map_presentation.castle_outline_pixels].map(([dx,dy])=>`<rect x="${x+dx}" y="${y+dy}" width="4" height="4"/>`).join('');
  return `<g data-inactive-city="${c.id}" pointer-events="none"><defs><clipPath id="${clip}" clipPathUnits="userSpaceOnUse">${mask}</clipPath></defs><image href="${mapBackgroundHref(inactiveGround)}" x="${world.x}" y="${world.y||0}" width="${world.width}" height="${world.height}" clip-path="url(#${clip})"/></g>`;
 }).join(''):'';
 const recolor=!regional?view.catalog.map_presentation.mountain_recolors:null;
 const mountainMask=recolor?.patches.map(p=>p.runs.map(([y,x,n])=>`M${x} ${y}h${n}v1h-${n}z`).join('')).join('')||'';
 const mountainDefs=mountainMask?`<clipPath id="western-mountain-faces"><path d="${mountainMask}"/></clipPath><filter id="western-mountain-color" color-interpolation-filters="sRGB"><feColorMatrix type="matrix" values="${recolor.color_matrix.join(' ')}"/></filter>`:'';
 const mountainColors=mountainMask?`<g clip-path="url(#western-mountain-faces)" data-terrain-recolor="chengdu-west"><image href="${backgroundHref}" x="${world.x}" y="${world.y||0}" width="${world.width}" height="${world.height}" filter="url(#western-mountain-color)"/></g>`:'';
 const capitals=new Set(factions.map(f=>f.city));
 const markers=chart?.markers?.(active,cityPoint,cityProfiles);
 const markerPoint=markers?.point||cityPoint;
 const centres=chart?.gis?new Map():null;
 const castles=active.map(c=>{
  const [ax,ay]=cityPoint(c),[x,y]=markerPoint(c);
  const owner=owners[c.id]||'neutral';
  const outpost=cityProfiles[c.id]?.kind==='frontier_outpost';
  const type=outpost?cityTypeLabel(cityProfiles[c.id]):'';
  const site=c.settlement_site&&owner==='neutral';
  const managed=owner==='neutral'&&!!mapAuthority(preview||view.catalog,c.id,owner);
  const tier=site?'site':globalThis.GameMapLandscape?.tier(cityProfiles[c.id]);
  const grade=camp===c.id?locationText('南匈奴營地','南匈奴の野営地'):rim?.isCamp(c.id)?locationText('季節營地','季節野営地'):
   globalThis.GameMapLandscape?.tierName(tier,GameI18n.locale==='ja')||type;
  const position=outpost?'':` x="${x}" y="${y}"`;
  const local=globalThis.RegionalArt?.town(c.id,camp,court);
  const layers=site
   ?`<path d="M${x-9},${y} L${x},${y-9} L${x+9},${y} L${x},${y+9} Z" fill="#102824" fill-opacity=".75" stroke="#fff" stroke-width="2" stroke-dasharray="4 2"/>`
   :castleSprite(factionCastleColors(owner),position,!local&&rim?.isCamp(c.id)?'camp':tier,globalThis.GameMapLandscape?.standard?.(factionsById.get(owner),date)||factionsById.get(owner)?.captain,outpost?[0,0]:[x,y],local);
  const pigment=globalThis.GameMapLandscape?.pigment(owner,mapColor(owner));
  const seal=outpost&&!site?`<g transform="translate(${x} ${y}) scale(${landscape?.outpostScale?.()??.75})">${layers}</g>`:layers;
  const sprite=pigment?`<g class="map-fort" data-tier="${tier}" color="${pigment}"${capitals.has(c.id)?' data-capital=""':''}>${seal}</g>`:seal;
  // Regional symbols retain their square artwork in the historical projection.
  const square=!!centres||!!local;
  const [left,top,w,h]=globalThis.GameMapLandscape?.frame(tier,x,y,square)??[x-20,y-11,40,30];
  const iconScale=chart?.iconScale?.(tier)??1;
  const [sx,sy]=chart?.gis?.inland(c.id,tier)||[0,0];
  const cx=x+sx,cy=y+sy;
  centres?.set(c.id,[cx,cy]);
  const poly=(markers||chart)?.hitPolygon?.(c.id,activeIds);
  const offset=cx===ax&&cy===ay?'':` transform="translate(${cx-ax} ${cy-ay})"`;
  const clip=poly?`<defs><clipPath id="hit-${c.id}"><polygon points="${poly}"/></clipPath></defs>`:'';
  const limit=poly?` clip-path="url(#hit-${c.id})"`:'';
  const fit=iconScale===1&&!sx&&!sy?'':` transform="translate(${cx} ${cy}) scale(${iconScale}) translate(${-x} ${-y})"`;
  const wallFit=landscape?.wallFit?.(tier,square)??1;
  const pivot=pigment?` class="fort-pivot" transform-origin="${x} ${y}" data-fort-fit="${wallFit} ${landscape.flagScale?.(iconScale,true)??.48} ${landscape.flagScale?.(iconScale,false)??1} ${landscape.miniature(tier,!!centres)}"`:'';
  const actionable=mapAction?.targets.includes(c.id);
  const seat=chart?.seat?.(c.id);
  const alias=seat&&aliases?.[c.id]&&['danyang','yingchuan'].includes(c.id)?
   ' · '+locationText('戰役名','シナリオ名')+' '+seatName(c.id):'';
  const title=escapeHtml(mapCityName(c.id)+(seat?' · '+seat:'')+alias);
  return `<g role="button" tabindex="0" class="city-hit ${owner==='neutral'&&!managed?'unowned':''} ${focused===c.id?'selected':''} ${preview&&owner===preview.faction?'preview-owned':''} ${mapAction?(actionable?'action-target':mapAction.kind==='depart'?'action-inspectable':'action-unavailable'):''}" data-road-town="${ax} ${ay} ${cx} ${cy}" data-city="${c.id}" data-owner="${owner}"${outpost?' data-city-kind="frontier_outpost"':''}${mapAction?` data-action-eligible="${!!actionable}"`:''} aria-label="${alias?title:escapeHtml(mapCityName(c.id))}，${type?escapeHtml(type)+'，':''}${escapeHtml(ownerDetail(owner,c.id))}${actionable?'，可选择目标':''}"${grade?` aria-description="${escapeHtml(grade)}"`:''}><title>${title} · ${grade?escapeHtml(grade)+' · ':''}${escapeHtml(ownerDetail(owner,c.id))}</title><g${fit}><g${pivot}><rect class="city-outline" x="${left}" y="${top}" width="${w}" height="${h}"/>${sprite}</g></g>${preview?`<circle class="district-seat" cx="${ax}" cy="${ay}" r="4"/>`:''}${clip}<g${limit}><rect class="city-hit-area" x="${ax-21}" y="${ay-21}" width="42" height="42" fill="transparent"${offset}/></g></g>`;
 }).join('');
 const registeredPath=(points,options)=>{
  const d=landMapPath(points,options);
  return paintRoad(globalThis.GameMapRegistration?.path(d)??d);
 };
 const extras=preview?.road_additions||view.catalog.road_additions;
 const hazardous=!!(preview?preview.travel_hazards:view.catalog.travel_hazards);
 const roads=chart?.gis?'':view.catalog.map_presentation.added_land_roads.filter(r=>extras.some(e=>e.includes(r.from)&&e.includes(r.to))).map(r=>{
  const d=registeredPath(r.new_branch,{to:r.to});
  if(!d)return '';
  const oneway=hazardous&&r.from==='yinping'&&r.to==='shujun';
  return `<g data-road="${r.from}-${r.to}"${oneway?' data-oneway="yinping-shujun"':''}><path class="road-underlay" d="${d}"/><path class="road-line" d="${d}"${oneway?' marker-end="url(#oneway-road-arrow)"':''}/></g>`;
 }).join('');
 const docks=!chart?.gis&&chart?.harbourRoad?globalThis.GameHarbours.scene(chart,paintRoad,camp,court):null;
 const drawnAccess=new Set(),drawnRiverReaches=new Set();
 const firstAccess=part=>{if(part.mode!=='land')return true;const key=mapAccessKey(part.points);if(drawnAccess.has(key))return false;drawnAccess.add(key);return true;};
 const expansionRoads=chart?.gis?'':preview?.world||!preview&&view.catalog.world?view.catalog.map_presentation.expansion_connections.filter(r=>activeIds.has(r.from)&&activeIds.has(r.to)).flatMap(r=>r.draw.map((part,index)=>{if(hazardous&&(part.mode==='sea'||docks&&r.draw.some(p=>p.mode==='sea')||!firstAccess(part)))return '';const d=part.mode==='sea'?(globalThis.GameMapRegistration?.path(smoothMapPath(part.points))??smoothMapPath(part.points)):registeredPath(part.points,{smooth:false,from:index===0?r.from:null,to:index===r.draw.length-1?r.to:null});if(!d)return '';return part.mode==='sea'?`<path class="coastal-lane" d="${d}" data-coastal-route="${r.from}-${r.to}"/>`:`<g data-access-road="${r.from}-${r.to}-${index}"><path class="road-underlay" d="${d}"/><path class="road-line" d="${d}"/></g>`;})).join(''):'';
 const seaRoutes=hazardous?[...(preview?.sea_routes||view.catalog.sea_routes||[]),...(!preview?view.catalog.discovered_routes||[]:[])]:[];
 const discoveredIds=new Set(!preview?(view.catalog.discovered_routes||[]).map(r=>r.id||[r.from,r.to].sort().join(':')):[]);
 const roadAvailable=r=>{const n=date.year*12+date.month,w=r.availability;return (!w||(!w.from||n>=w.from[0]*12+w.from[1])&&(!w.to||n<w.to[0]*12+w.to[1]))&&!(r.closures||[]).some(p=>n>=p.from[0]*12+p.from[1]&&n<p.to[0]*12+p.to[1]);};
 const firstLane=part=>{
  const forward=JSON.stringify(part.points),backward=JSON.stringify([...part.points].reverse());
  const key=part.mode+':'+(forward<backward?forward:backward);
  if(drawnRiverReaches.has(key))return false;
  drawnRiverReaches.add(key);return true;
 };
 const seaPairs=new Set();
 const navigableSeas=chart?.gis?'':seaRoutes.filter(r=>{
  const key=[r.from,r.to].sort().join(':');if(seaPairs.has(key)||!activeIds.has(r.from)||!activeIds.has(r.to))return false;seaPairs.add(key);return true;
 }).flatMap(r=>(r.draw||[]).map((part,index)=>{
  if(docks&&part.mode==='land'){
   const link=docks.approach(r,index);
   if(link!==null)return link;
  }
  if(!firstAccess(part))return '';
  if(part.mode!=='land'&&!firstLane(part))return '';
  const stream=part.mode==='land'?null:smoothMapPath(part.points);
  const shared=part.mode==='sea'?globalThis.GameMapRegistration?.seaPath?.(stream,drawnRiverReaches):null;
  const d=stream?(shared??globalThis.GameMapRegistration?.path(stream)??stream):registeredPath(part.points,{smooth:false,from:index===0?r.from:null,to:index===r.draw.length-1?r.to:null});
  if(!d)return '';
  if(part.mode==='river')return `<path class="river-lane" d="${d}" data-river-reach="${escapeHtml(part.reach_id)}" data-river-route="${escapeHtml(r.id)}"/>`;
  const discovered=discoveredIds.has(r.id||[r.from,r.to].sort().join(':'));
  return part.mode==='sea'?`<path class="coastal-lane${discovered?' discovered-lane':''}" d="${d}" data-coastal-route="${r.from}-${r.to}" data-sea-route="${escapeHtml(r.id||r.from+'-'+r.to)}"${discovered?' data-discovered-route="'+escapeHtml(r.id||r.from+'-'+r.to)+'"':''}/>`:`<g data-access-road="${r.from}-${r.to}-${index}"><path class="road-underlay" d="${d}"/><path class="road-line" d="${d}"/></g>`;
 })).join('');
 const riverLines=preview?.river_routes||view.catalog.river_routes||[];
 const chencang=(preview?.regional_roads||view.catalog.regional_roads||[]).some(r=>r.id==='fufeng:wudu:land');
 const book=(preview?.regional_roads||view.catalog.regional_roads||[]).find(r=>r.road_book)?.road_book;
 const survey=chart?.gis?.scene({book,epoch:date.year*100+date.month,chencang,activeIds,centres,camp,court,seaRoutes,riverLines:riverLines.filter(roadAvailable),discoveredIds});
 const canalWater=globalThis.GameCanals?.layer(riverLines,date,smoothMapPath)||'';
 const navigableRivers=chart?.gis?'':riverLines.filter(r=>roadAvailable(r)&&activeIds.has(r.from)&&activeIds.has(r.to)).flatMap(r=>(r.draw||[]).map((part,index)=>{
  if(docks&&part.mode==='land'){
   const link=docks.approach(r,index);
   if(link!==null)return link;
  }
  if(!firstAccess(part))return '';
  if(part.mode==='river'&&!firstLane(part))return '';
  const stream=part.mode==='river'||r.canal?smoothMapPath(part.points):null;
  const projected=stream&&(globalThis.GameMapRegistration?.path(stream)??stream);
  const d=projected?(part.mode==='land'?paintRoad(projected):projected)
   :registeredPath(part.points,{smooth:false,from:index===0?r.from:null,to:index===r.draw.length-1?r.to:null});
  if(!d)return '';
  const arrow=r.one_way&&index===r.draw.length-2?' marker-end="url(#oneway-river-arrow)"':'';
  return part.mode==='river'?`<path class="river-lane" d="${d}" data-river-route="${escapeHtml(r.id)}"${part.reach_id?' data-river-reach="'+escapeHtml(part.reach_id)+'"':''}${arrow}/>`:`<g data-access-road="${r.from}-${r.to}-${index}"><path class="road-underlay" d="${d}"/><path class="road-line" d="${d}"/></g>`;
 })).join('');
 const regionalRoutes=(preview?.regional_roads||view.catalog.regional_roads||[]).filter(r=>activeIds.has(r.from)&&activeIds.has(r.to)&&roadAvailable(r));
 const regionalRoads=chart?.gis?'':regionalRoutes.flatMap(r=>r.draw.map((part,index)=>{
  if(!firstAccess(part))return '';
  const d=registeredPath(part.points,{from:index===0&&!r.shared_junction?r.from:null,to:index===r.draw.length-1?r.to:null});
  if(!d)return '';
  return `<g data-regional-road="${r.from}-${r.to}"${r.shared_junction?' data-shared-junction=""':''}><path class="road-underlay" d="${d}"/><path class="road-line" d="${d}"/></g>`;
 })).join('');
 if(survey?.labelObstacles)labelQuays=wharves.concat(survey.labelObstacles);
 const offsets=preview?.city_label_offsets||view.catalog.city_label_offsets||{};
 namePlan=mapNamePlan({active,markerPoint:centres?c=>centres.get(c.id):markerPoint,offsets,world,profiles:cityProfiles,owners,focused,mode:cityLabels,opening:!!canInspect,
  capitals,player:preview?.faction||game?.player,
  major:new Set([...added,...view.catalog.map_presentation.labelled_city_ids])});
 // The topic bar changes the available height. Let the camera measure the
 // live viewport before placing campaign labels, including their metric.
 let labels='<g id="map-names"></g>';
 if(!showTopics){
  const initial=namePlan.settings(mapCamera?.zoom||1,$('#stage').clientWidth/world.width);
  nameKey=initial.key;
  labels=`<g id="map-names" font-size="${initial.size}">${namePlan.markup(initial)}</g>`;
 }
 const infrastructure=wharves.map(n=>{
  const [x,y]=n.position,label=escapeHtml(battlePlain(n.name_tc,n.name_ja));
  const [a,b]=n.berth??n.position;
  if(n.harbour&&(survey?.hasLanding?.(n.harbour)||docks?.entries.has(n.harbour)))return `<g data-map-wharf="${escapeHtml(n.id)}" data-wharf-status="${escapeHtml(n.status)}" class="harbour-action" role="button" tabindex="0" aria-label="${label}" transform="translate(${x} ${y})"><title>${label}</title><circle r="1.8" fill="transparent" pointer-events="fill"/></g>`;
  const stem=x===a&&y===b?'':`<g class="wharf-stem" pointer-events="none" stroke="#2d2114" stroke-width="1.1"><path d="M${a} ${b}L${x} ${y}"/><circle cx="${a}" cy="${b}" r="1.7" fill="#ffe890"/></g>`;
  return stem+`<g data-map-wharf="${escapeHtml(n.id)}" data-wharf-status="${escapeHtml(n.status)}" role="button" tabindex="0" aria-label="${label}" transform="translate(${x} ${y}) scale(.18)"><title>${label}</title><circle r="10" fill="transparent" pointer-events="fill"/><path pointer-events="none" d="M0-8L8 0L0 8L-8 0Z"/><path pointer-events="none" d="M-4 0H4"/></g>`;
 }).join('');
 const bridges=survey?.spans??mapBridgeLayer([roads,expansionRoads,regionalRoads,navigableSeas,navigableRivers],bridgePaths,
  fullWorld?[...regionalRoutes,...seaRoutes.filter(r=>activeIds.has(r.from)&&activeIds.has(r.to))]:[]);
 const labelName={major:'主城',giant:'巨大都市',large:'大都市',all:'全部',none:'关闭'}[cityLabels];
 const searchName=GameI18n.locale==='ja'?'都市・勢力を検索':'搜尋城池或勢力';
 const fullscreenName=GameI18n.locale==='ja'?'全画面表示':'全螢幕地圖';
 const picker=`<dialog id="map-picker" aria-label="${searchName}">
  <header><strong id="map-search-title">${searchName}</strong><strong id="map-near-title" hidden>${battleText('請選擇附近城池','近くの都市を選択')}</strong>
  <button type="button" id="map-picker-close">${battleText('取消','戻る')}</button></header>
  <input type="search" id="map-query" autocomplete="off" aria-label="${searchName}" placeholder="${searchName}">
  <p id="map-empty" hidden>${battleText('查無相符城池','一致する都市がありません')}</p>
  <div id="map-matches"></div>
 </dialog>`;
 const zoomLabel=locationText('地圖縮放比例（1–24 倍）','地図の倍率（1～24倍）');
 const toolbar=`<div class="map-toolbar" role="group" aria-label="地图视角"><button id="region" class="${mapMode==='region'?'selected':''}" aria-pressed="${mapMode==='region'}">本城</button><button type="button" id="map-closeup" title="${locationText('放大至選定城池','選択した都市を拡大')}">近景</button><button id="all-map" class="${mapMode==='all'?'selected':''}" aria-pressed="${mapMode==='all'}">全图</button><label class="city-jump"><select id="city-jump" aria-label="选择城池" ${busy?'disabled':''}>${active.map(c=>`<option value="${c.id}" ${c.id===focused?'selected':''} ${mapAction?.kind==='recruit'&&!mapAction.targets.includes(c.id)?'disabled':''}>${escapeHtml(mapCityName(c.id))} · ${escapeHtml(ownerDetail(owners[c.id],c.id))}</option>`).join('')}</select></label>
 <button type="button" id="map-find" title="${searchName}" aria-label="${searchName}" aria-haspopup="dialog"><svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="8" cy="8" r="5.5"/><path d="M12 12L18 18"/></svg></button><button id="map-labels" data-label-mode="${cityLabels}" aria-label="切换城名显示" title="城名：${labelName}"><span class="map-labels-full">城名：${labelName}</span><span class="map-labels-compact">${{major:'名：主',giant:'名：巨',large:'名：大',all:'名：全',none:'名：隐'}[cityLabels]}</span></button>
 <button type="button" id="map-fullscreen" title="${fullscreenName}" aria-label="${fullscreenName}">
  <svg viewBox="0 0 20 20" aria-hidden="true" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M2 8V2H8 M12 2H18V8 M18 12V18H12 M8 18H2V12"/></svg>
  <span>${battleText('全螢幕','全画面')}</span>
 </button><button type="button" id="map-fill">${battleText('鋪滿','全面')}</button></div>`;
 const roadLayers=roadMapLayers(conditions);
 const routeKey=(id,zh,ja)=>survey?.shuRoads?.includes('data-shu-road="'+id+'"')
  ?`<button type="button" data-focus-road="${id}" aria-pressed="false">${battleText(zh,ja)}</button>`:'';
 chapters=survey?.chapters;
 const corridorKeys=survey?.chapters?historicPicker(survey.chapters):routeKey('jinniu','金牛道','金牛道')+routeKey('chencang','陳倉故道','陳倉故道');
 const marchMap=mapAction?.kind==='depart',marchRoutes=(marchMap?`
 <defs>${mapMarchArrowMarker('map-march-arrow')}</defs>
 <g id="map-march-routes" aria-hidden="true" pointer-events="none"></g>`:'')+roadLayers.lines;
 const actionPrompt=mapAction?`<div class="map-action-prompt"><span role="status">${escapeHtml(cityName(mapAction.source))} · ${mapAction.kind==='depart'?cityCommandText('選擇目的地以查看行軍路線','行き先を選んで経路を確認'):'请选择高亮城池招募或劝降'}</span><button id="cancel-map-action">取消选城</button></div>`:'';
 $('#stage').innerHTML=`<div class="map-frame${marchMap?' march-map-board':''}"><svg id="world-map" data-map-month="${date.month}" ${rim?'data-rim="510"':''} ${survey?'data-gis="426"':''} data-projection="${world.projection==='eqc'?'eqc':'laea'}" viewBox="${box}" aria-label="${active.length}城地图，${active.length}城开放" aria-describedby="map-gesture-help"><defs>${spriteDefs}${mountainDefs}<marker id="oneway-road-arrow" viewBox="0 0 10 10" refX="26" refY="5" markerWidth="12" markerHeight="12" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0L10 5L0 10Z" fill="#704518" stroke="#e4b45e" stroke-width="1"/></marker><marker id="oneway-river-arrow" viewBox="0 0 10 10" refX="16" refY="5" markerWidth="8" markerHeight="8" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 3H4V1L10 5L4 9V7H0Z" fill="#ffedb0" stroke="#123c46" stroke-width="1"/></marker></defs><image href="${backgroundHref}" x="${world.x}" y="${world.y||0}" width="${world.width}" height="${world.height}"/><g id="map-detail" pointer-events="none" aria-hidden="true"></g>${survey?'':globalThis.GameMapLandscape?.estuaries?.(world.projection)||''}${chart?.delta?.ground()||''}${canalWater}${!preview&&view.catalog.weather?'<g id="map-ice-field" aria-hidden="true" pointer-events="none"></g>':''}<rect id="map-horizon" width="1" height="1" fill="url(#ridge-air)" pointer-events="none" aria-hidden="true" transform="scale(0)"/>${inactiveCastles}${mountainColors}${landscape?.paint(date.month,environment,escapeHtml)||''}${extent?.marks(locationText)||''}${cityRoadBed}${topicLayer('realm-areas')}${topicLayer('people-areas')}${topicLayer('commerce-areas')}${permanentRoads}${!preview&&view.catalog.weather?'<g id="map-storms" aria-hidden="true" pointer-events="none"></g><g id="map-weather-layer" aria-hidden="true" pointer-events="none"></g>':''}${survey?.lines||''}<g id="shu-roads" pointer-events="none" fill="none">${survey?.shuRoads||''}</g>${roads}${expansionRoads}${regionalRoads}${navigableSeas}${navigableRivers}${missionChart&&world.projection==='eqc'?missionChart.voyageLines(extent.project,destination,false,itinerary):''}<g id="bridge-layer" pointer-events="none"><g class="bridge-register">${bridges}</g></g><g id="merchant-shipping" aria-hidden="true"></g>${epicentres.contours}<g id="disaster-flows" pointer-events="none" aria-hidden="true"></g>${marchRoutes}${topicLayer('army-routes')}${topicLayer('grain-routes')}${topicLayer('people-flows')}${canInspect?'<g id="district-layer" aria-hidden="true"></g>':''}${rim?.layer(locationText,activeIds.has('purusa'))||''}${castles}${survey?.icons||''}${docks?.icons()||''}${topicLayer('realm-marks')}${topicLayer('army-marks')}${topicLayer('grain-marks')}${topicLayer('people-marks')}${epicentres.marks}${labels}${infrastructure}${topicLayer('mineral-marks')}${topicLayer('trade-caravans')}<g id="disaster-marks"></g>${roadLayers.signs}</svg>
 ${landscape&&!mapAction?`<div class="season-tablet" data-season-month="${date.month}">${date.year}年 ${date.month}月 <b>${landscape.seasonName(date.month)}</b></div>`:''}
 ${!mapAction&&extent?extent.controls(locationText):''}
 ${showTopics?GameMapTopics.toolbar(GameI18n.locale):''}
 ${canInspect?districtToolbar(active.length):''}
 <div id="map-dock" class="map-dock">
 <button type="button" id="map-roads" aria-controls="map-road-key" aria-pressed="false">${reports?battleText('路網・災情','経路・災害'):battleText('路網','経路')}</button>
 <div id="map-road-key" hidden>
  ${reports?'<button type="button" id="map-layers" aria-haspopup="dialog" aria-controls="map-disasters"></button>':''}
  ${missionChart?`<button id="map-embassy" type="button">${battleText('使團航線','使節航路')} ${visited}/${itinerary.length}</button>`:''}
  ${corridorKeys}
  <span class="map-key trunk">${battleText('幹道','幹線')}</span>
  <span class="map-key branch">${battleText('支路','支線')}</span>
  <span class="map-key river">${battleText('河運','河川')}</span>
  <span class="map-key sea">${battleText('海路','海路')}</span>${epicentres.notes}${roadLayers.notes}
 </div>
 ${!preview&&view.catalog.weather?`<div class="map-weather-control"><button id="map-weather" type="button" aria-pressed="false">${battleText('天氣','天候')}</button></div>`:''}
 ${!preview&&view.catalog.weather?`<div id="map-weather-key" hidden>${battleText('圓點表示降雪和積雪。冰區航速　浮冰 75% · 部分封凍 50% · 冰封停航','丸印は降雪と積雪。氷域の航速　流氷 75%・一部結氷 50%・全面結氷は運休')}</div>`:''}
 <div class="map-zoom-controls" role="group" aria-label="${zoomLabel}"><button id="map-zoom-out" aria-label="缩小地图" title="缩小地图">−</button><output id="map-zoom" aria-label="${zoomLabel}">100%</output><button id="map-zoom-in" aria-label="放大地图" title="放大地图">＋</button></div>
 <p id="map-gesture-help" class="visually-hidden">${locationText('拖曳地圖，用滾輪或雙指縮放至 24 倍。點選近景放大至選定城池。','ドラッグで移動、ホイールまたはピンチで最大24倍に拡大。近景で選択した都市を拡大。')}</p>
 <div class="map-bottom-bar">${toolbar}<time id="map-date" data-season="${landscape?.seasonName(date.month)||''}" datetime="${GameCalendar.iso(date)}" aria-label="${GameCalendar.text(date)}">${date.year}年<span>${date.month}月${GameCalendar.period(date.day)}</span></time></div>
 </div>${picker}${reports?'<dialog id="map-disasters" aria-labelledby="disaster-heading"></dialog>':''}${mapAction&&!marchMap?actionPrompt:''}</div>
 ${marchMap?`<div class="map-march-panel" id="map-march-panel">${actionPrompt}<section id="map-march-preview" aria-labelledby="map-march-heading" hidden>
  <h3 id="map-march-heading" tabindex="-1"></h3><div id="map-march-detail" role="status" tabindex="0"></div>
  <div class="map-march-actions" hidden><button class="primary" id="continue-map-departure" disabled>${battleText('選擇出征武將','出陣する武将を選ぶ')}</button></div>
 </section></div>`:''}`;
 // The local server blocks inline style attributes. Apply the four numeric
 // fit factors once per freshly built scene, before caching the rendered SVG.
 for(const pivot of $('#stage').querySelectorAll('[data-fort-fit]')){
  const [wall,local,wide,miniature]=pivot.dataset.fortFit.split(' ');
  const [x,y]=pivot.getAttribute('transform-origin').split(' ');
  pivot.style.setProperty('--town-origin',x+'px '+y+'px');
  pivot.style.setProperty('--wall-fit',wall);
  pivot.style.setProperty('--flag-local',local);
  pivot.style.setProperty('--flag-wide',wide);
  pivot.style.setProperty('--miniature',miniature);
 }
 if(canInspect)mapRealms.paint({
  stage:$('#stage'),opening:owners,catalog:preview,active,world,position:cityPoint,escape:escapeHtml,
  owner:id=>GameI18n.t(ownerName(owners[id],id))
 });
 if(canInspect&&mapRealms.titleBoxes?.().length)nameKey=null;
 mapRenderCache?.remember($('#world-map'),sceneKey);
 }
 // Refresh handlers even when the SVG is retained: commands replace the game
 // snapshot, so city clicks must read the current phase, owners and board.
 const districts=canInspect?bindDistrictPreview(preview,active,world):null;
 const choose=(id,inspect=false,focusPoint=null)=>{
  if(busy)return;
  if(districts&&preview.district){
   // A location jump in district mode inspects area without changing sides.
   districts.select(id,inspect);
   if(!inspect)mapNavigation.focus(...cityPoint(board.find(c=>c.id===id)),mapCamera.zoom);
   return;
  }
  if(mapAction&&!preview&&game.phase==='city'){
   if(mapAction.kind==='depart'&&!inspect){
    const destination=board.find(c=>c.id===id);
    if(destination)mapNavigation.focus(...cityPoint(destination),mapCamera?.zoom||1);
   }
   return finishMapAction(id,inspect);
  }
  if(preview){preview.focus=id;setPreviewFaction(owners[id],id,true);}
  else if(isObserver()){selectedCity=id;renderObserver();}
  else{
   selectedCity=id;
   const marketCity=$('#commerce-key [name=trade-city]');
   if(marketCity&&game.cities[id]?.owner===game.player)marketCity.value=id;
   if(game.phase==='city'){
    $('#inspector').scrollTop=0;
    if(game.extension?.pending_succession?.[game.player])renderSuccession();else renderCity();
   }
  }
  if(!inspect){const city=board.find(c=>c.id===id);if(city)mapNavigation.focus(...(focusPoint||cityPoint(city)),mapCamera?.zoom||1);}
  // At close range the realm sheet uses a dense, focus-independent
  // layout. Only change selection here. Recompute sparse/metric labels
  // normally, and invalidate reuse for the next game-driven render.
  if(inspect&&!preview&&!mapAction&&game.phase==='city'&&!isObserver()&&
     canvas?.motion.active()&&mapCamera.zoom>=3&&$('#stage').dataset.topic==='realm'&&!mapTopics.hasValues){
   const svg=$('#world-map');
   svg.querySelector('.city-hit.selected')?.classList.remove('selected');
   svg.querySelector(`[data-city="${id}"]`).classList.add('selected');
   svg.querySelector('.city-tablet[data-focused]')?.removeAttribute('data-focused');
   svg.querySelector(`[data-city-label="${id}"]`)?.closest('.city-tablet')?.setAttribute('data-focused','');
   canvas.names.focus(id);
   center=cityPoint(board.find(c=>c.id===id));
   $('#city-jump').value=id;
   mapRenderCache?.remember(svg,null);
   return showCityInformation(id,{local:true});
  }else renderMap();
  if(inspect)$(`[data-city="${id}"]`).focus({preventScroll:true});
  if(inspect||preview||game.phase!=='city')showCityInformation(id);
 };
 const canvas=globalThis.GameMapCanvas?.bind($('#world-map'),{
  opening:preview?.id||view.catalog.scenario_id,fullWorld,date,action:!!mapAction,
  focus:p=>mapNavigation.focus(p.x,p.y,p.zoom),
  refresh:()=>{if(lastScale&&!canvas.draw(lastScale))landscape?.detail?.($('#world-map'),lastScale);}
 });
 if(canvas&&namePlan)canvas.names=namePlan;
 const navigationControls=(scale,forceNames=false)=>{
  const zoom=mapCamera.zoom;
  if(scale&&lastScale!==scale){
   lastScale=scale;
   const ink=scale<.38?'small':scale<.9?'normal':scale<1.65?'near':'close';
   $('#world-map').dataset.ink=ink;
   $('#world-map').style?.setProperty('--mine-scale',Math.min(1.4,1/scale));
   $('#world-map').style?.setProperty('--sailing-scale',Math.min(.95,1/scale));
   landscape?.prepareRoads?.($('#world-map'));
   $('#world-map').style?.setProperty('--bridge-width',Math.max(.85,5.4/scale)+'px');
   $('#world-map').dataset.range=scale>=2.2?'local':scale<1.4?'atlas':'regional';
   if(extent?.active)$('#world-map').style.setProperty('--landmark-size',Math.min(76,Math.max(17,13/scale))+'px');
   // Nearby midpoints can still overlap after changing projection or zoom.
   // Reserve the displayed positions before laying out disaster callouts.
   const placed=[];
   for(const entry of roadSigns){
    const {sign,point,baseOffset=0}=entry,x=point.x*scale,y=point.y*scale;
    let offset=baseOffset;
    for(let i=1;placed.some(([px,py])=>Math.hypot(x+offset-px,y-py)<21);i++)
     offset=baseOffset+(i%2?1:-1)*Math.ceil(i/2)*22;
    entry.offset=offset;
    placed.push([x+offset,y]);
    sign.setAttribute('transform',`translate(${point.x} ${point.y}) scale(${1/scale}) translate(${offset} 0)`);
   }
  }
  if(scale&&!canvas?.draw(scale))landscape?.detail?.($('#world-map'),scale);
  if(scale)disasterMap?.resize(scale,zoom);
  if(scale&&namePlan){
   const settings=namePlan.settings(zoom,scale);
   if(forceNames||nameKey!==settings.key){
    const names=$('#map-names');
    names.setAttribute('font-size',settings.size);
    names.innerHTML=namePlan.markup(settings,showTopics?topicName:mapCityName,showTopics&&mapTopics.hasValues,
     settings.detail?labelQuays:showTopics&&['grain','people','resources','trade'].includes($('#stage').dataset.topic)?wharves:
     cityLabels==='major'&&$('#stage').dataset.realms==='on'?mapRealms?.titleBoxes?.()||[]:[]);
    names.querySelectorAll('[data-city-label]').forEach(mapTopics?.bindTarget||bindMapTarget);
    nameKey=settings.key;
   }
  }
  $('#map-zoom').textContent=`${Math.round(zoom*100)}%`;
  $('#map-zoom-out').disabled=zoom<=1+1e-6;$('#map-zoom-in').disabled=zoom>=maxZoom-1e-6;
  for(const[id,selected]of [['region',mapMode==='region'],['all-map',zoom<=1+1e-6&&!mapCamera.filling],['map-fill',!!mapCamera.filling]]){$('#'+id).classList.toggle('selected',selected);$('#'+id).setAttribute('aria-pressed',String(selected));}
 };
 let topicNames;
 const topicName=id=>mapTopics.label(id,topicNames.get(id)||id);
 if(!reuseMap){
  delete $('#stage').dataset.topic;
  disasterMap=null;
  roadSigns=bindRoadMap(conditions,chapters);
  if(missionChart)$('#map-embassy').onclick=()=>missionChart.openEmbassy(battleText,mission);
  const names=reports||showTopics?new Map(active.map(c=>[c.id,shortMapName(c.name||c.id)])):null;
  topicNames=names;
  disasterMap=reports?GameMapDisasters.mount({
   chronicles:view.catalog.map_chronicle,regional:view.catalog.map_regional,field:view.catalog.map_field,onOrder:payload=>command('field_response',payload),
   rows:reports,hidden:hiddenMapLayers,points:new Map(active.map(c=>[c.id,cityPoint(c)])),
   owners,world,signs:roadSigns,locale:()=>GameI18n.locale,name:id=>GameI18n.t(names?.get(id)||id),
   roadLabel:i=>roadMapMessage(conditions[i]),escape:escapeHtml,
   focus:(x,y)=>{mapNavigation.resize();mapNavigation.focus(x,y,Math.max(3,mapCamera.zoom));},
   suppress:e=>mapNavigation.shouldSuppressClick(e)
  }):null;
  epicentres.points.forEach(({x,y},i)=>{
   $('#epicentre-note-'+i).onclick=()=>{mapNavigation.resize();mapNavigation.focus(x,y,Math.max(3,mapCamera.zoom));};
  });
 }
 if(mapTopics){
  // The same mounted navigation object owns all scale changes. Resource-only
  // commands refresh the readout against the new snapshot without reattaching it.
  mapTopics.refresh({
   stage:$('#stage'),game,catalog:view.catalog,revision:view.revision,active,language:GameI18n.locale,
   selected:()=>selectedCity,suppress:e=>mapNavigation?.shouldSuppressClick(e),
   market:!preview&&game?.phase==='city'&&!isObserver()&&!mapAction&&!game.extension?.pending_succession?.[game.player]?
    (id,direction,good,order={})=>{
     if(busy||view.game!==game||mapAction||game.cities[id]?.owner!==game.player)return;
     if(direction==='regional')return openRegionalMarket(id);
     openCouncilAt(id,'exchange',false,{...order,direction,good,contracts:direction==='contracts'});
    }:null,
   officerName:id=>GameI18n.t(name(id)),respond:payload=>command('epidemic_response',payload),
   network:updateRoadNetwork,escape:escapeHtml,busy:()=>busy,realms:mapRealms,world,position:cityPoint,
   // A late military read must never replace the view of a newer command.
   request:path=>request(path,undefined,{refreshOnConflict:false}),faction:id=>GameI18n.t(mapFactionName(factionsById.get(id))||faction(id)),
   bindTarget:bindMapTarget,redraw:reuseMap?null:()=>{if(lastScale)navigationControls(lastScale,true);},
   standard:id=>globalThis.GameMapLandscape?.standard?.(factionsById.get(id),date),
   translate:value=>GameI18n.t(value),owner:id=>GameI18n.t(ownerName(owners[id],id)),
   locate:(id,deposit,event)=>{
    if(deposit&&(mapAction||event&&mapNavigation.shouldSuppressClick(event)))return;
    if(busy||!activeIds.has(id))return;
    const destination=board.find(c=>c.id===id);
    const mine=deposit&&view.catalog.mineral_sites?.find(m=>m.id===deposit&&m.city===id);
    const point=mine?GameMapCommerce.point(mine,world):cityPoint(destination);
    mapNavigation.focus(...point,Math.max(mine?8:3,mapCamera.zoom));
    choose(id,false,point);
    $('#mineral-marks [data-selected]')?.removeAttribute('data-selected');
    if(mine)$(`#mineral-marks [data-mine="${mine.id}"]`)?.setAttribute('data-selected','');
    $(`[data-city="${id}"]`)?.focus({preventScroll:true});
   }
  });
 }
 if(!reuseMap){
  let initialCameraUpdate=true;
  mapNavigation=MapNavigation.attach($('#world-map'),{world:{...world,maxZoom},motion:canvas?.motion,initial:canvas?.initial||mapCamera||chart?.gis?.focus||(mapMode==='region'?{x:center[0],y:center[1],zoom:3}:null),onChange:(camera,scale)=>{mapCamera=camera;if(!initialCameraUpdate)mapMode=camera.zoom<=1+1e-6?'all':'custom';initialCameraUpdate=false;navigationControls(scale);}});
 }else navigationControls();
 if(mapNavigation.actions)mapNavigation.actions.district=districts?id=>{if(!busy)districts.select(id);}:null;
 $('#city-jump').disabled=busy;
 $('#region').onclick=()=>{mapNavigation.focus(center[0],center[1],3);mapMode='region';navigationControls();};
 $('#map-closeup').onclick=()=>{
  // Aim for one screen pixel per painted detail pixel. Smaller screens
  // reach the camera limit first, while large windows need fewer steps.
  const box=$('#world-map').getBoundingClientRect();
  const fit=Math.min(box.width/world.width,box.height/world.height);
  const zoom=Math.min(maxZoom,Math.max(1,Math.round(8/fit)));
  const district=preview?.district&&board.find(c=>c.id===preview.district);
  const point=district?cityPoint(district):center;
  mapNavigation.focus(...point,zoom);
 };
 $('#all-map').onclick=()=>mapNavigation.reset();
 extent?.bind($('#stage'),locationText,()=>renderMap(),
  (x,y)=>mapNavigation.focus(x,y,3),()=>mapNavigation.reset(),()=>busy||!!mapAction,date);
 rim?.bind($('#stage'),locationText,(x,y,zoom)=>mapNavigation.focus(x,y,zoom));
 globalThis.GameCampaignUI?.bindMap?.($('#stage'));
 // The regional Lambert crop omits most of the frontier. Keep all seats
 // reachable on the complete EQC sheet for the life of a full campaign.
 $('#world-map').toggleAttribute('data-full-world',fullWorld);
 $('#world-map').dataset.diannongDate=(preview||view.catalog).city_history?.piling?
  String(date.year*100+date.month):'';
 landscape?.bindColour?.($('#world-map'),$('.projection-tools'));
 if($('#map-projection')){
  $('#map-projection').hidden=fullWorld;
  $('#map-projection').disabled=fullWorld;
 }
 $('#map-fill').onclick=()=>mapCamera.zoom<=1?mapNavigation.fill(...center):mapNavigation.fill();
 $('#map-zoom-out').onclick=()=>mapNavigation.zoomBy(1/1.25);$('#map-zoom-in').onclick=()=>mapNavigation.zoomBy(1.25);
 $('#city-jump').onchange=()=>choose($('#city-jump').value);
 $('#map-labels').onclick=()=>{cityLabels={major:'giant',giant:'large',large:'all',all:'none',none:'major'}[cityLabels];renderMap();};
 updateMapWeather(environment);
 if($('#cancel-map-action'))$('#cancel-map-action').onclick=cancelMapAction;
 for(const el of wharves.length ? document.querySelectorAll('[data-map-wharf]') : []){
  const open=()=>{if(!busy&&!mapAction)openInfrastructure(el.dataset.mapWharf);};
  el.onclick=e=>{if(!mapNavigation.shouldSuppressClick(e))open();};
  el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open();}};
 }
 if(MapNavigation.bindPicker){
  const points=active.map(c=>[c.id,...cityPoint(c)]);
  MapNavigation.bindPicker(mapNavigation,$('#world-map'),points,(id,inspect)=>{
   if(busy)return;
   if(!inspect&&!mapAction){
    const city=board.find(c=>c.id===id);
    if(city)mapNavigation.focus(...cityPoint(city),Math.max(3,mapCamera.zoom));
   }
   choose(id,inspect);
  },value=>GameI18n.t(value.trim().normalize('NFKC')).replace(/\s+/g,'').toLowerCase(),()=>{
   const historic=new Map((globalThis.GameHistoricalPlaces||[]).filter(p=>p.region==='C')
    .map(p=>[p.id,[p.name,p.seat].join('|')]));
   return new Map(active.map(c=>[c.id,[seatName(c.id),districtName(c.id),historic.get(c.id)].join('|')]));
  });
 }
 document.querySelectorAll('[data-city],[data-city-label]').forEach(bindMapTarget);
 function bindMapTarget(el){
  const id=el.dataset.city||el.dataset.cityLabel;
  const inspect=()=>{
   if(!mapAction||mapAction.kind==='depart'||mapAction.targets.includes(id))gameAudio.play('click');
   choose(id,true);
  };
  el.onclick=e=>{if(!mapNavigation.shouldSuppressClick(e))inspect();};
  el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();inspect();}};
 }
 if(mapAction?.kind==='depart')renderMapMarchPreview();
}
const WINTER_REGION_NAMES={
 liaodong:['遼東與東北','遼東・東北'],northern_frontier:['北疆與河套','北辺・河套'],northwest:['西北','西北'],
 qinling_highlands:['秦嶺高地','秦嶺高地'],north_china:['華北','華北'],central_plains:['中原','中原'],
 huai_north_jing:['淮河與荊北','淮河・荊北'],southern_basins:['江南與四川盆地','江南・四川盆地'],
 southern_highlands:['南方高地','南方高地'],lingnan:['嶺南','嶺南'],tropical_islands:['南方島嶼','南方諸島']
};
const WINTER_SNOW_NAMES=[['無雪','降雪なし'],['小雪','小雪'],['大雪','大雪'],['暴雪','吹雪']];
const WINTER_ICE_NAMES=[['通航','通航'],['浮冰','流氷'],['部分封凍','一部結氷'],['完全冰封','全面結氷']];
function updateMapWeather(environment){
 const button=$('#map-weather'),layer=$('#map-weather-layer'),weather=view.catalog.weather;
 if(!button||!layer||!weather)return;
 const paint=()=>{
  button.setAttribute('aria-pressed',String(weatherLayerVisible));
  $('#map-weather-key').hidden=!weatherLayerVisible;
  layer.innerHTML=weatherLayerVisible?environment.map(({xy:[x,y],severity,depth})=>{
   if(!severity&&!depth)return '';
   const level=Math.max(severity,depth>=5?2:1);
   return `<circle cx="${x+15}" cy="${y-11}" r="${5+level}" class="map-weather-snow" data-snow-level="${level}"/>`;
  }).join(''):'';
 };
 globalThis.GameMapIce?.draw($('#world-map'),weather);
 globalThis.GameMapStorms?.draw($('#world-map'),view.catalog.map_regional?.storms);
 button.onclick=()=>{weatherLayerVisible=!weatherLayerVisible;paint();};
 paint();
}
function cityClimateHtml(local,month){
 const phase={wet:['雨季','雨季'],dry:['乾季','乾季'],normal:['平季','平常期'],freeze:['嚴冬','厳冬期']}[local.phase];
 const moisture={wet:['濕潤','湿潤'],dry:['乾燥','乾燥'],normal:['平常','平常']}[local.moisture];
 const status=local.snow?WINTER_SNOW_NAMES[local.snow]:moisture;
 return `<div data-local-climate><p>${battleText(...phase)} · ${battleText('本旬','今旬')} ${battleText(...status)}</p>
  <p>${battleText(`${month}月氣候常年值`,`${month}月の平年値`)} · ${local.mean} °C · ${local.rain} mm</p>
  <p>${battleText('每旬降雪機率','1旬あたりの降雪確率')} ${local.snow_chance}%</p></div>`;
}
function cityWeatherHtml(id){
 const weather=view.catalog.weather,region=weather?.cities[id]?.climate_region_id,row=weather?.regions[region];
 if(!row)return '';
 const local=weather.local_climate?.[id];
 const [tc,ja]=WINTER_REGION_NAMES[region],names=WINTER_SNOW_NAMES[row.severity],date=weather.as_of;
 const grouped=new Map(),seasonal=weather.seasonal?.[id],limit=row.depth_limit??30;
 const snowCover=row.snow_cover_run;
 const cropRegion=weather.cities[id].agriculture_region_id??region;
 const agriculture=weather.regions[cropRegion]?.agriculture,production=view.catalog.city_development?.cities[id]?.climate_production;
 const climateLabels={
  observing:['觀察中','観測中'],insufficient:['觀測期不足','観測期間不足'],disabled:['僅觀測','観測のみ'],
  normal:['正常','平年並み'],moisture:['瑞雪有利','適度な積雪の恩恵'],mild:['輕度春耕延遲','軽度の春耕遅れ'],
  moderate:['中度低溫影響','中程度の低温影響'],severe:['嚴重春耕延遲','深刻な春耕遅れ']
 };
 const observed=value=>battleText(value?'完成':'未完成',value?'完了':'未完了');
 for(const route of view.catalog.river_routes||[]){
  if(route.from!==id&&route.to!==id)continue;
  for(const part of route.draw||[]){
   const ice=weather.ice[part.reach_id];
   if(ice)grouped.set(part.reach_id,ice);
  }
 }
 for(const key of globalThis.GameMapIce?.coastal.get(id)||[]){
  if(weather.ice[key])grouped.set(key,weather.ice[key]);
 }
 const climate=local?cityClimateHtml(local,date[1]):'';
 const [readingTC,readingJA]=local?['道路區域觀測','街道の広域観測']:[tc,ja];
 return `<div class="small city-weather" data-city-weather>${climate}
  ${local?`<details><summary>${battleText('沿線積雪與通行預報','街道の積雪と通行予報')}</summary>`:''}
  <p>${battleText(
  `${readingTC} · ${names[0]} · 積雪指數 ${row.depth}/${limit} · 寒冷 ${row.cold}/3・${date[1]}月${date[2]}日觀測`,
  `${readingJA}・${names[1]}・積雪指数 ${row.depth}/${limit}・寒さ ${row.cold}/3・${date[1]}月${date[2]}日観測`)}</p>
  <p>${battleText(`道路 ${WINTER_SNOW_NAMES[['clear','light_snow','heavy_snow','blizzard'].indexOf(row.road)][0]} · 本月每旬降雪機率 ${row.season_chance}%`,
   `道路 ${WINTER_SNOW_NAMES[['clear','light_snow','heavy_snow','blizzard'].indexOf(row.road)][1]}・今月の降雪確率は1旬あたり ${row.season_chance}%`)}</p>
  ${row.road_time_percent?`<p data-road-time>${battleText(`本區陸路行軍與運輸用時為平日的 ${row.road_time_percent}%`,`この地域の陸路の行軍・輸送時間は平常の ${row.road_time_percent}%`)}</p>`:''}
  ${snowCover!==undefined?`<p>${battleText(`連續積雪 ${snowCover} 日`,`積雪継続 ${snowCover} 日`)}</p>`:''}
  ${row.snowpack_risk!==undefined?`<p data-snowpack-outlook>${battleText(
   `10 日後預估道路雪況風險 ${Math.round(row.snowpack_risk/100)}%`,
   `10日後の道路の積雪・降雪リスク予測 ${Math.round(row.snowpack_risk/100)}%`)}</p>`:''}
  ${local?'</details>':''}
  ${agriculture&&production?`<details data-agricultural-climate><summary>${battleText(
   `${agriculture.year} 年農業氣候`,`${agriculture.year} 年の農業気候`)}</summary>
   ${cropRegion!==region?`<p>${battleText('農業氣候區','農業気候区')} ${battleText(...WINTER_REGION_NAMES[cropRegion])}</p>`:''}
   <p>${battleText('冬季觀測','冬季観測')} ${observed(agriculture.winter_observed)} ·
   ${battleText('春季觀測','春季観測')} ${observed(agriculture.spring_observed)} ·
   ${battleText(...climateLabels[agriculture.status])}</p>
   ${agriculture.finalized&&agriculture.spring_observed&&agriculture.status!=='disabled'?`<p>${battleText(
    `年度產糧倍率 ${agriculture.multiplier}% · 適用 6～9 月`,
    `年間の生産補正 ${agriculture.multiplier}%・適用期間 6～9月`)}</p>`:''}
   ${!agriculture.finalized&&agriculture.risk_multiplier!==undefined?`<p data-agriculture-risk>${battleText(
    `基準產量 100% · 風險情境 ${agriculture.risk_multiplier}% · 實際倍率待定`,
    `基準の生産量 100%・リスク想定 ${agriculture.risk_multiplier}%・実際の補正は未確定`)}</p>`:''}
   <p>${battleText(`常規月產糧 ${production.regular.toLocaleString()} · 氣候調整後 ${production.adjusted.toLocaleString()}`,
    `通常の月間生産 ${production.regular.toLocaleString()}・気候補正後 ${production.adjusted.toLocaleString()}`)}</p>
  </details>`:''}
  ${[...grouped].map(([reach,ice])=>`<p data-city-river-ice="${escapeHtml(reach)}">${battleText(
   `${WINTER_ICE_NAMES[ice.state][0]} · ${reach.startsWith('coast:')?'近海':'河段'}航速 ${ice.speed_percent}%`,
   `${WINTER_ICE_NAMES[ice.state][1]}・${reach.startsWith('coast:')?'沿岸':'区間'}の航速 ${ice.speed_percent}%`)}</p>`).join('')}
  ${seasonal?`<p data-city-winter-logistics>${battleText(
   `未來九旬 · 平時缺口 ${seasonal.baseline} · 冬季缺口 ${seasonal.winter} · ${seasonal.extra?`需額外備糧 ${seasonal.extra}`:'現有供應可覆蓋冬季增量'}`,
   `今後9旬・平時の不足 ${seasonal.baseline}・冬季の不足 ${seasonal.winter}・${seasonal.extra?`追加備蓄 ${seasonal.extra} が必要`:'冬季の追加分は確保済み'}`)}</p>
   <details><summary>${battleText('冬季補給明細','冬季補給の内訳')}</summary><p>${battleText(
   `可動用庫存 ${seasonal.covered} · 已承諾用糧 ${seasonal.committed} · 受天候影響的預計到貨 ${seasonal.projected_delivery}`,
   `利用可能な備蓄 ${seasonal.covered}・引当済み ${seasonal.committed}・天候の影響を受ける到着見込み ${seasonal.projected_delivery}`)}
   </p>${seasonal.reaches.length?`<p>${battleText('有冰封風險的河段','結氷のおそれのある区間')} ${escapeHtml(seasonal.reaches.join('、'))}</p>`:''}</details>`:''}</div>`;
}

function monsoonRangeText(range){
 const amount=n=>n.toLocaleString(GameI18n.locale);
 return battleText(`季風風險下預計到貨 ${amount(range.low)}–${amount(range.high)} 糧`,
                  `季節風を考慮した到着見込み ${amount(range.low)}–${amount(range.high)} 糧`);
}

function cityMonsoonShipments(id){
 const rows=view.catalog.logistics?.monsoon_shipments||[];
 return rows.filter(row=>row.target===id).map(row=>`<p data-monsoon-convoy="${row.convoy}">${battleText(
  `運隊 #${row.convoy} · 風險折算前 ${row.before_hazards.toLocaleString(GameI18n.locale)} 糧`,
  `輸送隊 #${row.convoy}・リスク反映前 ${row.before_hazards.toLocaleString(GameI18n.locale)} 糧`)} ·
  ${monsoonRangeText(row.interval)}${row.credit_cap==null?'':` · ${battleText('在途計入上限','輸送中の算入上限')} ${row.credit_cap.toLocaleString(GameI18n.locale)}`}${row.received===null?'':` · ${battleText('實際入倉','実際の入庫量')} ${row.received}`}</p>`).join('');
}

// In the volunteer opening the engine assigns a field commander automatically.
// Distinguish that role from the historical office of commandery administrator.
function localCommandLabel(id,year,history,owner){
 if(id==='piling'&&year>=234&&year<281)return battleText('典農校尉','典農校尉');
 return year===184&&owner===history?.opening?.owner&&history?.opening?.basis==='youzhou_184'?
  (id==='fanyang'?battleText('義將','義将'):battleText('守將','守将')):battleText('太守','太守');
}
async function showCityInformation(id,{local=false}={}){
 const preview=setupPreview,title=cityName(id)+' · 城池资料',close='<button data-cancel autofocus>关闭资料</button>';
 // Live inspection already has the roster. Open once and let the active
 // localisation observer handle just the changed inspector and dialog.
 const generation=local?dialogGeneration:openDialog(title,'<p>正在读取城池资料……</p>',close);
 if(generation===undefined)return;
 try{
  let data;
  if(preview){
   data=await request('/api/city-preview?'+new URLSearchParams({scenario:preview.id,city:id}));
   if(data.city.owner!=='neutral')data.city.owner_name=factionDisplayName(preview.factions.find(f=>f.id===data.city.owner))||data.city.owner_name;
  }
  else{
   const c=view.game.cities[id],def=view.catalog.cities.find(c=>c.id===id);
   data={title:view.catalog.title,year:view.game.year,month:view.game.month,day:view.game.day,capacity:capacity(),city:{...c,
    owner_name:faction(c.owner),governor:view.catalog.treasury?.cities?.[id]?.governor,terrain:def.terrain,profile:view.catalog.city_profiles[id],income:view.catalog.city_income[id],grain_balance:view.catalog.city_grain_balance?.[id],agriculture:view.catalog.city_agriculture?.[id],history:view.catalog.city_history?.[id],frontier_outpost:view.catalog.frontier_outposts?.[id],
    officers:c.roster.officer_ids.map(i=>{const o=view.game.officers[i];return {id:i,name:name(i),age:o.age,leadership:o.profile.leadership,martial_strength:o.profile.martial_strength,intellect:o.profile.intellect,politics:o.profile.politics,virtue:o.profile.virtue,loyalty:o.loyalty,is_ruler:isRuler(i),health:o.health,troops:o.troops,experience:o.experience,equipment:view.catalog.equipment?.officers?.[String(i)]};})}};
  }
  if((!local&&!dialog.open)||generation!==dialogGeneration||preview!==setupPreview)return;
  const c=data.city,naming=view.catalog.map_presentation.city_names[id],history=c.history,troops=c.officers.reduce((n,o)=>n+o.troops,0);
  const authorityLabel=mapAuthority(preview||view.catalog,id,c.owner);
  const administration=history?.administrative_names?.findLast(({from_date:[year,month]})=>
   year<data.year||year===data.year&&month<=data.month);
  const rows=c.officers.map(o=>`<tr><td><button type="button" class="officer-identity person-detail city-information-officer" data-city-information-officer="${escapeHtml(o.id)}" aria-label="${escapeHtml(o.name)}">${portraitHtml(o.id,'roster',false,o.person_id,o.name)}<span>${escapeHtml(o.name)}</span></button> ${ageLabel(o.age)}${typeof GameEquipment!=='undefined'?GameEquipment.render(o.equipment,{id:o.id,locale:GameI18n.locale,bilingual:true,compact:true}):''}</td><td>${o.troops}</td><td>${o.leadership??'—'}</td><td>${o.martial_strength}</td><td>${o.intellect}</td><td>${o.politics??'—'}</td><td>${o.virtue}</td><td data-stat="loyalty">${GameOfficerChoices.loyalty(o,{isRuler:o.is_ruler===true})}</td><td>${GameOfficerChoices.experience(o.experience)}</td><td data-stat="health">${o.health??'—'}</td></tr>`).join('');
  const garrisonLabels={attested_yanmen_post_227:'史料任职',attested_expansion_post:'史料任职',reviewed_SAN14_source_city_to_board:'攻略驻城参考',retained_faction_ruler_seat:'君主营地'};
  const garrisons=history?.garrisons;
  let garrisonHistory='';
  if(garrisons?.length)garrisonHistory=`<p>开局驻防：${garrisons.map(g=>`${escapeHtml(g.name)}（${garrisonLabels[g.basis]||'区域防务调配'}）`).join('、')}</p>`;
  else if(garrisons)garrisonHistory='<p>未虚构初始郡守，驻防名册暂空，可在战役中调将或招募。</p>';
  const historySources=(history?.sources||[]).map((source,i)=>{const url=typeof source==='string'?source:source?.url,label=typeof source==='object'&&source?.note?source.note:`参考资料${i+1}`;return typeof url==='string'&&url?`<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)}</a>`:`<span>${escapeHtml(label)}</span>`;}).join(' · ');
  const openingNote=history?.opening?.note&&history.opening.note!==history.detail?`<p>${escapeHtml(history.opening.note)}</p>`:'';
  const governor=c.officers.find(officer=>officer.id===c.governor);
  const development=preview?{catalog:{city_development:{cities:{[id]:c.city_development}}}}:view;
  const developmentStats=typeof GameCityDevelopment==='undefined'?'':GameCityDevelopment.summary(development,id);
  const budget=!preview&&view.catalog.local_budgets?.[id];
  const workNames={relief:'購糧賑濟',repair:'災後重建',resettle:'安置流民',governance:'整頓吏治',preparedness:'防災整備',land:'農牧整備',area:'拓地',industry:'興辦工坊',wall:'修繕城防',town:'城鎮建設'};
  const body=`<div class="city-information" data-inspected-city="${id}" data-information-mode="${preview?'preview':'live'}">
   <p class="small">${preview?'剧本开局预览':'当前战役'} · ${GameCalendar.text({...data,day:data.day??1})}</p>
   <p class="city-information-owner">归属：${escapeHtml(c.owner==='neutral'&&history?.neutral_label?history.neutral_label:c.owner_name)}${authorityLabel?' · '+escapeHtml(authorityLabel):''}</p>
   ${developmentStats}
   ${budget?`<p data-local-budget>地方自治 · ${workNames[budget.action]||'休養生息'} · 用金 ${budget.cost} · 用糧 ${budget.ration} · 用材 ${budget.timber} · 用工 ${budget.labor}<br>本月購糧 ${budget.imports} · 售糧 ${budget.exports}</p>`:''}
   ${GameI18n.t(cityName(id))!==GameI18n.t(seatName(id))?`<p class="small" data-city-alias>${cityCommandText('城址別稱','別称')} ${escapeHtml(seatName(id))}</p>`:''}
   ${administration?`<p class="small" data-city-administration>${cityCommandText(`建置 ${administration.zh}`,`行政区分 ${administration.ja}`)}</p>`:''}
   ${governor?`<p data-city-governor="${escapeHtml(String(governor.id))}">${localCommandLabel(id,data.year,history,c.owner)} <span>${escapeHtml(governor.name)}</span></p>`:''}
   ${history?.summary_i18n?`<div class="city-island-status" data-island-status="${id}"><p data-locale-only="zh-Hant" data-l10n-native="zh-Hant">${escapeHtml(history.summary_i18n['zh-Hant'])}</p><p data-locale-only="ja" data-l10n-native="ja">${escapeHtml(history.summary_i18n.ja)}</p></div>`:''}
   ${naming?.detail?`<p class="small">${escapeHtml(naming.detail)}</p>`:''}
   ${history?`<details class="scenario-notes city-history"><summary>年代与开局归属依据</summary>${sourceEvidence(`<p>${escapeHtml(history.detail)}</p>${openingNote}${historySources}`,history.detail_ja||'都市の年代・開始時所属について、史料の記録と本作の配置設定を区別しています。詳細な根拠と資料の精度は原資料で確認できます。')}<p>驻将按攻略参考、君主营地和同势力防务调配安排；史料任职会单独注明，不代表所有驻将均为史实郡守。</p>${garrisonHistory}</details>`:''}
   <p class="small">${escapeHtml(cityTypeLabel(c.profile,'旧版城市'))} · 地形：${{plain:'平地',mountain:'山地',water:'水地'}[c.terrain]||'未配置'}</p>
   ${c.frontier_outpost?frontierOutpostNote(c.frontier_outpost,c.owner):cityEconomyNote(c.profile)}
   ${!preview&&typeof GameDomestic!=='undefined'?GameDomestic.summary(view,id):''}${!preview&&typeof GameDomestic!=='undefined'?GameDomestic.logisticsSummary(view,id):''}
   ${!preview?transferDecision(id):''}
   ${!preview&&typeof GameFacilities!=='undefined'?GameFacilities.summary(view,id):''}
   ${!preview&&view.catalog.regional_market?.cities[id]?`<p><button type="button" id="city-information-regional-market">${battleText('區域市場與調糧','地域市場・兵糧輸送')}</button></p>`:''}
   ${preview?'':cityMonsoonShipments(id)}
   ${!preview&&view.catalog.strategic_granary?.cities[id]?`<p><button type="button" id="city-information-strategic-granary">${battleText('戰略糧倉','戦略備蓄')}</button></p>`:''}
   ${!preview&&view.catalog.transport_infrastructure?.nodes.some(n=>n.anchor===id)?`<p><button type="button" id="city-infrastructure">${battleText('交通設施','交通施設')}</button></p>`:''}
   ${!preview&&view.catalog.transshipment?.cities.includes(id)?`<p><button type="button" id="city-information-transshipment">${battleText('水陸中轉運輸','水陸中継輸送')}</button></p>`:''}
   ${preview&&c.facilities?`<p class="small" data-locale-only="zh-Hant" data-l10n-native="zh-Hant">開局町等級 ${c.facilities.town}/3 · 防災 ${c.facilities.preparedness}/100${c.facilities.damage?` · 災損 ${c.facilities.damage}/50`:''} · ${c.facilities.services.map(service=>({hospital:'醫館',market:'市場',school:'學問所',armory:'武器屋'}[service])).join('、')}</p><p class="small" data-locale-only="ja" data-l10n-native="ja">開始時の町 ${c.facilities.town}/3・防災 ${c.facilities.preparedness}/100${c.facilities.damage?`・被害 ${c.facilities.damage}/50`:''}・${c.facilities.services.map(service=>({hospital:'医館',market:'市場',school:'学問所',armory:'武器屋'}[service])).join('・')}</p>`:''}
   ${preview?`<p class="small"><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">寶 ${c.treasure??0}/100</span><span data-locale-only="ja" data-l10n-native="ja">宝 ${c.treasure??0}/100</span></p>`:typeof GameTreasury!=='undefined'?GameTreasury.summary(view,id):''}
   <dl class="resources"><div class="resource-pair"><dt>資金</dt><dd>${c.gold}</dd></div><div class="resource-pair"><dt>兵糧</dt><dd>${c.grain}</dd></div><div class="resource-pair"><dt>預備兵</dt><dd>${c.reserves}</dd></div></dl>
   ${c.income?`<p class="small">${c.owner==='neutral'?(authorityLabel?cityCommandText('本地自理，未向勢力繳納。','現地管理のため勢力への納入なし。'):'无主城暂无月收入'):`每月金${c.income.gold} / ${foodIncome(id,c.income)} / 预备兵${c.income.reserves}`}</p>`:''}
   ${preview?'':cityWeatherHtml(id)+cityGrainWarning(id)}
   ${preview?'':grainRecoveryNotice(id)}
   ${c.grain_balance?`<dl class="resources city-grain-balance" data-city-grain-balance><div class="resource-pair"><dt>${cityCommandText('月產糧','月間兵糧収入')}</dt><dd data-grain-production>${c.grain_balance.production}</dd></div><div class="resource-pair"><dt>${cityCommandText('駐軍耗糧','駐屯軍の兵糧消費')}</dt><dd data-grain-upkeep>${c.grain_balance.upkeep}</dd></div><div class="resource-pair"><dt>${cityCommandText('居民月耗糧','住民の月間消費')}</dt><dd data-civilian-grain>${c.grain_balance.civilian}</dd></div><div class="resource-pair"><dt>${cityCommandText('駐軍士氣','駐屯軍の士気')}</dt><dd>${c.city_development?.garrison_spirit??100}</dd></div><div class="resource-pair"><dt>${cityCommandText('兵糧淨收支','兵糧の収支')}</dt><dd data-grain-net>${c.grain_balance.net>0?'+':''}${c.grain_balance.net}</dd></div></dl><p class="small">${cityCommandText(`1 點兵糧相當於 ${(preview?data.grain_people_per_day:view.catalog.grain_people_per_day)??1000} 名士兵的單日基本口糧。`,`兵糧1は兵 ${(preview?data.grain_people_per_day:view.catalog.grain_people_per_day)??1000} 人の1日分の基本配給です。`)}</p>`:''}
   ${c.agriculture&&typeof GameCityDevelopment!=='undefined'?GameCityDevelopment.agriculture(c.agriculture):''}
   <p class="city-information-strength">驻城 ${c.officers.length}/${data.capacity}人 · 武将带兵合计 ${troops}</p>
   ${!preview&&typeof GameCivilStaff!=='undefined'?GameCivilStaff.summary(view,id,{locale:GameI18n.locale,cityName,bilingual:true}):''}
   <div class="roster-scroll"><table class="roster-table"><thead><tr><th>武将</th><th>兵</th><th>統</th><th>武</th><th>知</th><th title="政治">政</th><th>魅</th><th>忠</th><th>经</th><th>体</th></tr></thead><tbody>${rows||'<tr><td colspan="10">暂无驻军</td></tr>'}</tbody></table></div>
   </div>`;
  const rosterButton=officer=>dialog.querySelector(`[data-city-information-officer="${officer.id}"]`);
  const draw=()=>{
   if(openDialog(title,body,close)===undefined)return;
   dialog.scrollTop=0;
   bindCityGrainWarning(dialog);
   const marketButton=$('#city-information-regional-market');
   if(marketButton)marketButton.onclick=()=>openRegionalMarket(id);
   const granaryButton=$('#city-information-strategic-granary');
   if(granaryButton)granaryButton.onclick=()=>openStrategicGranary(id,draw);
   const wharfButton=$('#city-infrastructure');
   if(wharfButton)wharfButton.onclick=()=>openInfrastructure(view.catalog.transport_infrastructure.nodes.find(n=>n.anchor===id)?.id,draw);
   const transshipmentButton=$('#city-information-transshipment');
   if(transshipmentButton)transshipmentButton.onclick=()=>openTransshipment(draw);
   for(const officer of c.officers)rosterButton(officer).onclick=()=>{
    const scroll=dialog.scrollTop,table=dialog.querySelector('.roster-scroll');
    const rowScroll=[table.scrollLeft,table.scrollTop];
    const expanded=Array.from(dialog.querySelectorAll('.city-information details'),section=>section.open);
    const back=()=>{
     draw();
     const restored=dialog.querySelector('.roster-scroll');
     if(!restored)return;
     dialog.querySelectorAll('.city-information details').forEach((section,index)=>section.open=expanded[index]);
     restored.scrollLeft=rowScroll[0];restored.scrollTop=rowScroll[1];
     dialog.scrollTop=scroll;
     rosterButton(officer).focus({preventScroll:true});
    };
    if(preview)showOpeningOfficer(officer,{...data,cityName:cityName(id),back});
    else showPerson(officer.id,{back,fromCity:true});
   };
   if(!local)GameI18n.apply();
  };
  draw();
 }catch(e){if((local||dialog.open)&&generation===dialogGeneration)openDialog(title,`<p role="alert">${escapeHtml(e.message)}</p>`,close);}
}

function cityEconomyNote(profile){
 if(!profile?.economy_reference_date)return '';
 const [year,month]=profile.economy_reference_date,tc=escapeHtml(profile.economy_period_label_tc||''),ja=escapeHtml(profile.economy_period_label_ja||'');
 return `<p class="small city-economy-note" data-locale-only="zh-Hant" data-l10n-native="zh-Hant">開局經濟：${year}年${month}月 · ${tc}。資源數值為本作平衡設定，開局後隨實際戰役增減。</p><p class="small city-economy-note" data-locale-only="ja" data-l10n-native="ja">開始時の経済：${year}年${month}月 · ${ja}。資源量は本作の調整値で、開始後は実際の戦況に応じて増減します。</p>`;
}

function staffInterface(){
 if(!civilStaffUI&&typeof GameCivilStaff!=='undefined')civilStaffUI=GameCivilStaff.create({getView:()=>view,readFamily:v=>GameStrategy.readFamily(v,path=>request(path,undefined,{refreshOnConflict:false})),cityName:id=>cityName(id),openDialog:(...args)=>openDialog(...args),command:(kind,payload)=>command(kind,payload),dialog,i18n:GameI18n,isBusy:()=>busy,isPreview:()=>!!setupPreview});
 return civilStaffUI;
}

function showCivilStaff(id){staffInterface()?.open(id);}
function delegationInterface(){
 if(!domesticUI&&typeof GameDomestic!=='undefined')domesticUI=GameDomestic.create({getView:()=>view,cityName:id=>cityName(id),openDialog:(...args)=>openDialog(...args),command:(kind,payload)=>command(kind,payload),dialog,i18n:GameI18n,isBusy:()=>busy,isPreview:()=>!!setupPreview,
  routePreview:payload=>request('/api/logistics-preview',payload)});
 return domesticUI;
}
function cityGrainWarning(id,{showCity=false}={}){
 const diplomacy=view.catalog.diplomacy,warning=diplomacy?.grain_relief?.[id];
 if(!warning)return '';
 const label=warning.zero_in===0?cityCommandText('本城糧庫已空。','この都市の食糧は底をつきました。'):
  cityCommandText(`預計 ${warning.zero_in} 旬內糧庫將見底。`,`${warning.zero_in} 旬以内に食糧が底をつく見込みです。`);
 const canRequest=warning.amount>0&&diplomacy.can_command&&diplomacy.targets.some(row=>row.actions?.request_grain);
 const request=canRequest?` <button type="button" data-city-grain-aid="${escapeHtml(id)}">${cityCommandText('向盟友請求兩個月用糧','同盟勢力に2か月分の食糧を要請')}</button>`:'';
 return `<p class="small" data-city-grain-warning="${warning.zero_in}">${showCity?`<strong>${escapeHtml(cityName(id))}</strong> · `:''}${label}${request}</p>`;
}
function grainRecoveryNotice(id,{faction=false}={}){
 const outlook=view.catalog.grain_recovery;
 const turns=faction?outlook?.turns:outlook?.cities?.[id];
 if(!Number.isInteger(turns))return '';
 const label=faction?cityCommandText('全勢力糧儲預計三個月內用盡。','勢力全体の食糧が3か月以内に尽きる見込みです。'):
  cityCommandText('糧儲不足三個月，政務官將優先購糧或開墾土地。','3か月以内に食糧が不足する見込みです。政務官は食糧購入または土地開墾を優先します。');
 const offer=faction?null:outlook?.market_purchases?.[id];
 let market='';
 if(offer?.blocked_reason){
  market=cityCommandText(GameFacilities.marketConstraint(offer.blocked_reason,'zh-Hant'),
   GameFacilities.marketConstraint(offer.blocked_reason,'ja'));
 }else if(offer&&offer.grain<offer.demand){
  market=cityCommandText(`當地市場可緊急購得 ${offer.grain} / ${offer.demand} 糧。`,
   `現地市場で緊急購入できるのは ${offer.grain} / ${offer.demand} 糧です。`);
 }
 return `<p class="small" data-grain-recovery="${turns}">${label}${market?` ${market}`:''}</p>`;
}
function bindCityGrainWarning(container){
 const button=container.querySelector('[data-city-grain-aid]');
 if(button)button.onclick=()=>diplomacyInterface()?.open({aidCity:button.dataset.cityGrainAid});
}
function councilLinks(cityId){
 const {catalog:c}=view;
 return {
  supply:c.logistics?.cities[cityId]&&(()=>delegationInterface()?.open(cityId,'logistics')),
  aid:diplomacyInterface()?.canOpen()&&(()=>diplomacyInterface().open({aidCity:cityId})),
  officers:()=>showCityInformation(cityId),
  develop:c.city_development&&(()=>cityDevelopmentInterface()?.open(cityId)),
  prevention:c.facilities?.cities[cityId]?.can_manage&&(()=>facilitiesInterface()?.open(cityId,{section:'civic',action:'prevention'})),
  local:c.facilities?.cities[cityId]?.services?.includes('market')&&(()=>facilitiesInterface()?.open(cityId,{service:'market'})),
  facilities:c.facilities&&(()=>facilitiesInterface()?.open(cityId)),
  staff:c.civil_staff&&(()=>showCivilStaff(cityId)),
  domestic:c.domestic&&(()=>delegationInterface()?.open(cityId,'domestic')),
  regional:c.regional_market?.cities[cityId]&&(back=>openRegionalMarket(cityId,back)),
  granary:c.strategic_granary?.cities[cityId]&&(back=>openStrategicGranary(cityId,back)),
  transfer:c.transshipment?.cities.includes(cityId)&&(back=>openTransshipment(back)),
  diplomacy:diplomacyInterface()?.canOpen()&&(()=>diplomacyInterface().open()),
  marriage:view.game.extension.households&&(()=>openCouncilAt(cityId,'family',true))
 };
}
function openCouncilAt(cityId,tab,diplomatic=false,mapMarket=null){
 return GameStrategy.open({diplomatic,mapMarket,exchangeMap,get links(){return councilLinks(cityId);},openCity:id=>openCouncilAt(id,'front'),
  dialog,dialogue:openDialog,history:showHistoryChoices,view:()=>view,command,request:path=>request(path,undefined,{refreshOnConflict:false}),
  city:id=>GameI18n.t(cityName(id)),faction:id=>GameI18n.t(faction(id)),name:id=>GameI18n.t(name(id))
 },cityId,tab);
}
function diplomacyInterface(){
 if(!diplomacyUI&&typeof GameDiplomacy!=='undefined')diplomacyUI=GameDiplomacy.create({exchangeMap:()=>exchangeMap?.(),readFamily:v=>GameStrategy.readFamily(v,path=>request(path,undefined,{refreshOnConflict:false})),openMarriage:id=>openCouncilAt(id,'family',true),getView:()=>view,cityPoint,cityName,factionName:faction,openDialog,command,dialog,i18n:GameI18n,isBusy:()=>busy,isPreview:()=>!!setupPreview});
 return diplomacyUI;
}
function refreshDiplomacyButton(){
 const button=$('#faction-diplomacy');
 if(button)button.disabled=!diplomacyInterface()?.canOpen();
 const shortcut=$('#court-diplomacy');
 if(shortcut)shortcut.disabled=!button||button.disabled;
}
function treasuryInterface(){
 if(!treasuryUI&&typeof GameTreasury!=='undefined')treasuryUI=GameTreasury.create({getView:()=>view,cityName:id=>cityName(id),openDialog:(...args)=>openDialog(...args),command:(kind,payload)=>command(kind,payload),dialog,i18n:GameI18n,isBusy:()=>busy,isPreview:()=>!!setupPreview});
 return treasuryUI;
}
function cityDevelopmentInterface(){
 if(!cityDevelopmentUI&&typeof GameCityDevelopment!=='undefined')cityDevelopmentUI=GameCityDevelopment.create({getView:()=>view,cityName:id=>cityName(id),openDialog:(...args)=>openDialog(...args),command:(kind,payload)=>command(kind,payload),dialog,i18n:GameI18n,isBusy:()=>busy,isPreview:()=>!!setupPreview});
 return cityDevelopmentUI;
}
function facilitiesInterface(){
 if(!facilitiesUI&&typeof GameFacilities!=='undefined')facilitiesUI=GameFacilities.create({getView:()=>view,cityName:id=>cityName(id),openDialog:(...args)=>openDialog(...args),openRegional:openRegionalMarket,command:(kind,payload)=>command(kind,payload),dialog,i18n:GameI18n,isBusy:()=>busy,isPreview:()=>!!setupPreview});
 return facilitiesUI;
}


const WHARF_STATUS={
 inactive:['尚未開放','未開放'],permission:['沒有通行或接收權','通行・受入権がありません'],
 frozen:['河段封凍','河川が結氷'],storage:['庫容不足','保管枠が不足'],no_staff:['目前無作業人員','現在は作業員なし'],
 working:['有押運人員在場','護送人員が作業中'],road_closed:['路段中斷','経路が閉鎖'],
 no_facility:['路線沒有實體河埠','経路に実体のある河港がありません'],direction:['方向不可通行','この向きには通れません'],
 in_transit:['來源城運位已滿','出発都市の輸送枠が満員'],already_dispatched:['來源城本旬已發運','出発都市は今旬発送済み'],
 books:['等待命令書','命令書を待機'],staff:['沒有合資格押運武將','護送できる武将がいません'],
 grain_or_capacity:['可供糧、庫容或載重不足','搬出可能な兵糧・保管枠・積載量が不足'],
 capacity:['下一段載重不足','次の区間の積載量が不足'],
 deadline:['原定期限前無法送達','当初期限に間に合いません'],plan_limit:['已達接駁計畫上限','積み替え計画が上限'],
 load:['請輸入有效貨糧','荷糧を正しく入力してください'],route:['等待合法退路','合法な帰路を待機'],queue:['等待裝卸作業位','荷役枠を待機'],
 moving:['運輸中','輸送中'],unloading:['卸貨中','荷下ろし中'],loading:['裝貨中','積み込み中'],
 returning:['返程中','帰路の途中'],waiting_return:['等待接收','受入待ち'],closed:['已結算','決済済み'],
};
function wharfStatus(status){return WHARF_STATUS[status]?battleText(...WHARF_STATUS[status]):'';}
function wharfRoutePreview(host,route,source){
 const row=view.catalog.river_routes?.find(r=>r.id===route);
 if(!row?.draw?.length)return;
 const chart=globalThis.GameMapRegistration;
 const parts=row.draw.map(({mode,points},i)=>{
  if(mode==='land'&&chart?.harbourRoad){
   const entry=chart.harbourRoad((i?row.to:row.from)+'@'+(i?points[0]:points.at(-1)));
   if(entry)return '<path data-wharf-preview-mode="land" d="'+entry.d+'"/>';
  }
  const d=mode==='river'||row.canal?smoothMapPath(points):landMapPath(points,{
   smooth:false,from:i===0?row.from:null,to:i===row.draw.length-1?row.to:null
  });
  return '<path data-wharf-preview-mode="'+escapeHtml(mode)+'" d="'+escapeHtml(chart?.path(d)??d)+'"/>';
 });
 if(source!==row.from)parts.reverse();
 const banks=(view.catalog.transport_infrastructure?.nodes||[]).filter(n=>n.anchor===row.from||n.anchor===row.to);
 const circles=banks.map(n=>{
  const [x,y]=chart?.wharf?.(n)?.berth??chart?.point?.(n.position)??n.position;
  return '<circle cx="'+x+'" cy="'+y+'" r="4"/>';
 });
 host.innerHTML='<svg class="wharf-route-preview" aria-hidden="true">'+parts.join('')+circles.join('')+'</svg>';
 const svg=host.firstElementChild;
 const {x,y,width,height}=svg.getBBox();
 svg.setAttribute('viewBox',[x-12,y-12,width+24,height+24].join(' '));
}

const WHARF_CHOICE={
 no_timely_grain:['接駁無法在原期限前補糧','積み替えは当初期限に間に合いません'],
 chain_book_budget:['現有命令書不足以支應各段','全区間に必要な命令書が足りません'],
 timely_emergency:['建議接駁，可在原期限前補糧','当初期限に間に合う積み替えを推奨'],
 smaller_or_uncertain_gain:['建議直運，接駁的送達糧量優勢不明確','直送を推奨。積み替えによる受取量の改善が不確かです'],
 cost_tradeoff:['建議直運，接駁增加部分往返成本','直送を推奨。積み替えで往復費用の一部が増えます'],
 demonstrable_gain:['建議接駁，可改善送達量或成本','受取量または費用を改善できる積み替えを推奨'],
 prefer_direct:['建議直運，預計效果相同','見込みが同等のため直送を推奨'],
 direct_weather_uncertain:['直運受天候影響，無法可靠比較','天候により直送との比較が不確かです'],
};

function wharfCostComparison(comparison,day,fmt){
 const t=battleText;
 const rows=[[t('直運','直送'),comparison.direct],[t('接駁','積み替え'),comparison.relay]];
 const detail=(offer)=>[
  t('期限前可補','期限前の補給')+' '+fmt(offer.effective_low)+
    (offer.effective_high===offer.effective_low?'':'–'+fmt(offer.effective_high)),
  t('來源投入','出発地の支出')+' '+fmt(offer.source_grain),
  t('口糧／途耗','食糧／輸送損失')+' '+fmt(offer.rations)+' / '+fmt(offer.route_loss),
  offer.books+' '+t('命令書','命令書'),
  t('武將日／運位日','武将日／輸送枠日')+' '+offer.officer_days+' / '+offer.slot_days,
  t('到達／返抵／可再押運','到着／帰還／再出発')+' '+[offer.eta,offer.return_eta,offer.reuse_eta].map(value=>value-day).join(' / ')+' '+t('日','日'),
  t('歸隊','帰隊先')+' '+escapeHtml(cityName(offer.return_city)),
  ...(offer.late_grain?[t('期限後預計到糧','期限後の受取見込み')+' '+fmt(offer.late_grain)]:[]),
 ].join(' · ');
 return '<section data-wharf-comparison><p>'+t('原期限剩餘','当初期限まで')+' '+(comparison.original_deadline-day)+' '+t('日','日')+'</p>'+
  rows.map(([name,offer])=>'<p><strong>'+name+'</strong> · '+
    (offer?detail(offer):t('目前無有效報價','有効な見積りなし'))+'</p>').join('')+
  '<p>'+t(...WHARF_CHOICE[comparison.reason])+'</p></section>';
}

function openInfrastructure(nodeId,back){
 const ledger=view.catalog.transport_infrastructure;
 if(!ledger||setupPreview)return;
 const t=battleText,fmt=n=>Number.isFinite(n)?n.toLocaleString(GameI18n.locale):'—';
 const node=ledger.nodes.find(row=>row.id===nodeId);
 const heading=node?[node.name_tc,node.name_ja]:['交通設施','交通施設'];
 const nodes=node?[node]:ledger.nodes;
 const title=key=>{const n=ledger.nodes.find(r=>r.id===key);return n?t(n.name_tc,n.name_ja):escapeHtml(cityName(key));};
 const offers=ledger.offers.filter(offer=>!node||offer.banks.includes(node.id));
 const jobs=ledger.jobs.filter(job=>!node||job.banks.includes(node.id));
 const interactive=view.game.phase==='city'&&!isObserver();
 const body='<section data-infrastructure>'+nodes.map(n=>'<div data-wharf-stock="'+escapeHtml(n.id)+'">'+
  '<h3>'+title(n.id)+'</h3><p>'+escapeHtml(factionDisplayName(view.catalog.factions.find(f=>f.id===n.owner))||cityName(n.anchor))+' · '+
  wharfStatus(n.status)+'</p><p>'+t('實存糧／倉容','在庫／保管上限')+' '+fmt(n.grain)+' / '+fmt(n.capacity)+
  ' · '+t('預留容量','予約枠')+' '+fmt(n.promised)+' · '+t('扣押存糧','押収在庫')+' '+fmt(n.seized)+
  '</p><p>'+t('作業位','荷役枠')+' '+n.berths+' · '+t('每日裝卸上限','1日荷役上限')+' '+fmt(n.throughput)+
  ' · '+t('排隊','待ち行列')+' '+n.queue+(n.staff.length?' · '+n.staff.map(id=>escapeHtml(name(id))).join('、'):'')+'</p></div>').join('')+
  jobs.map(job=>'<section class="wharf-order" data-wharf-job="'+job.id+'"><h3>#'+job.id+' · '+escapeHtml(cityName(job.source))+' → '+
   escapeHtml(cityName(job.target))+'</h3><p>'+escapeHtml(name(job.escort))+' · '+wharfStatus(job.phase)+
   (job.blocked?' · '+wharfStatus(job.blocked):'')+(job.at?' · '+title(job.at):'')+'</p><p>'+
   t('最終實收','最終受取')+' '+fmt(job.balances.delivery)+' · '+t('裝卸在庫','荷役在庫')+' '+fmt(job.balances.bank0+job.balances.bank1)+
   ' · '+t('餘糧','携行食糧')+' '+fmt(job.balances.rations)+' · '+t('命令書','命令書')+' '+job.paid.length+'</p>'+
   (interactive&&!job.terminal&&!job.cancel&&!job.returning?'<p><button type="button" data-wharf-cancel="'+job.id+'">'+t('取消並嘗試撤回','取消して帰路を探す')+'</button></p>':'')+
   '</section>').join('')+
  (interactive&&offers.length?'<form id="wharf-quote-form" class="wharf-order"><label class="field">'+t('接駁路線','積み替え経路')+
   '<select id="wharf-route">'+offers.map((offer,i)=>'<option value="'+i+'">'+escapeHtml(cityName(offer.source)+' → '+cityName(offer.target))+'</option>').join('')+
   '</select></label><label class="field">'+t('貨糧','荷糧')+amountInput('wharf-amount',ledger.capacity,offers[0].grain)+'</label>'+
   '<label class="field">'+t('第二批貨糧（可留零）','第2便の荷糧（任意）')+amountInput('wharf-second',ledger.capacity,0,0)+'</label>'+
   '<label class="field">'+t('期限距今天數','期限までの日数')+amountInput('wharf-deadline',900,60)+'</label>'+
   '<div class="actions"><button type="submit">'+t('預覽直運及接駁','直送と積み替えを比較')+
   '</button><button type="button" data-wharf-dispatch disabled>'+t('確定發運','発送する')+'</button></div><div data-wharf-quote role="status"></div></form>':'')+'</section>';
 const generation=openDialog(battlePlain(...heading),body,back?
  '<button type="button" data-wharf-back>'+t('返回','戻る')+'</button>':'<button type="button" data-cancel>'+t('關閉','閉じる')+'</button>');
 if(generation===undefined)return;
 const previous=$('[data-wharf-back]');if(previous)previous.onclick=back;
 const send=async payload=>{
  if(!busy&&dialogGeneration===generation&&await command('infrastructure_order',payload)&&dialogGeneration===generation)
   openInfrastructure(nodeId,back);
 };
 for(const button of dialog.querySelectorAll('[data-wharf-cancel]'))
  button.onclick=()=>send({action:'cancel',id:Number(button.dataset.wharfCancel)});
 const form=$('#wharf-quote-form');
 if(!form)return;
 const details=$('[data-wharf-quote]'),dispatch=$('[data-wharf-dispatch]');
 let serial=0;
 form.oninput=()=>{serial++;details.replaceChildren();dispatch.disabled=true;};
 form.onsubmit=async e=>{
  e.preventDefault();
  const number=++serial, revision=view.revision, offer=offers[$('#wharf-route').value];
  const batches=[Number($('#wharf-amount').value),Number($('#wharf-second').value)].filter(n=>n>0);
  const deadline=ledger.day+Number($('#wharf-deadline').value);
  dispatch.disabled=true;
  try{
   const reply=await request('/api/infrastructure-preview',{route:offer.route,source:offer.source,batches,deadline,revision});
   if(number!==serial||revision!==view.revision||dialogGeneration!==generation)return;
   if(reply.blocked){
    details.innerHTML=wharfStatus(reply.blocked)+(reply.comparison?wharfCostComparison(reply.comparison,ledger.day,fmt):'');
    return;
   }
   const direct=reply.direct;
   details.innerHTML='<div data-wharf-route-map></div><p>'+reply.sections.map(section=>title(section.start)+' → '+title(section.end)+
    ' '+(section.mode==='land'?t('陸路','陸路'):t('河運','河川輸送'))+' '+section.days+t('日','日')).join(' · ')+'</p><p>'+
    t('預計卸裝／排隊','荷役／待ち見込み')+' '+reply.handling_days+' / '+reply.queue_days+' '+t('日','日')+
    ' · '+t('預計最終實收','最終受取見込み')+' '+fmt(reply.net)+' · '+t('到達／返抵距今','到着／帰還まで')+' '+
    (reply.eta-ledger.day)+' / '+(reply.return_eta-ledger.day)+' '+t('日','日')+' · '+t('押運武將日','護送武将日')+' '+reply.officer_days+
    ' · '+t('備糧','携行食糧')+' '+fmt(reply.rations)+' · '+t('各段命令書合計','区間合計の命令書')+' '+reply.command_books+'</p><p>'+
    t('直運','直送')+' '+(direct&&!direct.blocked?fmt(direct.net)+' · '+(direct.eta-ledger.day)+' '+t('日','日')+' · '+direct.books+' '+t('命令書','命令書'):
     t('目前無有效報價','有効な見積りなし'))+'</p>';
   if(reply.comparison)details.insertAdjacentHTML('beforeend',wharfCostComparison(reply.comparison,ledger.day,fmt));
   wharfRoutePreview(details.querySelector('[data-wharf-route-map]'),offer.route,offer.source);
   dispatch.disabled=false;
   dispatch.onclick=()=>send({action:'dispatch',id:ledger.next_id,route:offer.route,source:offer.source,batches,deadline,escort:reply.escort});
  }catch(error){if(number===serial&&dialogGeneration===generation)details.textContent=GameI18n.t(error.message);}
 };
}

function openTransshipment(back){
 const ledger=view.catalog.transshipment;
 if(!ledger||setupPreview)return;
 const t=battleText,interactive=view.game.phase==='city';
 const status={active:['執行中','進行中'],cancelled:['已停止','終了'],complete:['已完成','完了']};
 const reasons={manual:['手動取消','手動取消'],ownership:['城池易主','都市の所属変更'],covered:['需求已由其他補給覆蓋','別の補給で需要を充足'],
  deadline:['已超過需求期限','需要期限切れ'],fulfilled:['已足額送達','必要量が到着'],batches_exhausted:['批次已用完','発送枠を使用済み']};
 const blocked={plan:['本階段批次已用完','この区間の発送枠を使用済み'],in_transit:['來源城運隊已滿','出発都市の輸送枠が満杯'],
  already_dispatched:['來源城本旬已發運','出発都市は今旬発送済み'],books:['命令書不足','命令書不足'],
  escorts:['等待合資格押運人員','護送可能な人員を待機'],waiting_for_stock:['等待實際入倉及下一旬','実入庫と次の旬を待機'],
  grain_or_room:['可用糧或接收空間不足','兵糧または受入枠が不足'],route:['等待安全往返路線','安全な往復経路を待機'],
  deadline:['預計超過最早期限','最早期限に間に合わない見込み']};
 const modes={land:['陸路','陸路'],river:['河運','河川輸送'],sea:['海運','海上輸送'],fastest:['最快合法路線','最短の合法経路']};
 const city=key=>escapeHtml(cityName(key));
 const number=value=>Number.isFinite(value)?value.toLocaleString(GameI18n.locale):'—';
 const citySelect=(id,label,optional=false)=>`<label class="field">${t(...label)}<select id="${id}" ${optional?'':'required'}>
  <option value="">${optional?t('不選擇','指定なし'):t('選擇城池','都市を選択')}</option>
  ${ledger.cities.map(key=>`<option value="${escapeHtml(key)}">${city(key)}</option>`).join('')}</select></label>`;
 const modeSelect=(id,label,selected)=>`<label class="field">${t(...label)}<select id="${id}">${Object.entries(modes).map(([key,names])=>
  `<option value="${key}" ${key===selected?'selected':''}>${t(...names)}</option>`).join('')}</select></label>`;
 const body=`<section data-transshipment>
  ${ledger.plans.map(p=>`<section data-transshipment-plan="${p.id}"><h3>${p.sources.map(city).join('／')} → ${p.hubs.map(city).join(' → ')} → ${city(p.target)}</h3>
   <p>${t(...status[p.status])} ${reasons[p.reason]?t(...reasons[p.reason]):''} · ${t('最終實到','最終到着量')} <b data-transshipment-final>${number(p.final_received)}</b> / ${number(p.grain)}</p>
   <p class="small">${t('最早期限','最早期限')} ${p.original_deadline} ${t('旬','旬')} · ${t('承諾期限','約束期限')} ${p.promise} ${t('旬','旬')}</p>
   ${p.hubs.map(key=>{
    const lots=p.batches.filter(b=>b.target===key);
    const received=lots.reduce((sum,b)=>sum+(b.receipt?.grain||0),0);
    const actual=lots.reduce((sum,b)=>sum+b.available,0);
    const pending=lots.filter(b=>!b.receipt&&!b.terminal).reduce((sum,b)=>sum+b.estimated,0);
    return `<p>${city(key)} · ${t('實際入倉','実入庫')} ${number(received)} · ${t('中轉標記餘糧','中継用の残量')} ${number(actual)} · ${t('在途預估','輸送中の見込み')} ${number(pending)}</p>`;
   }).join('')}
   ${p.batches.length?`<ul class="regional-market-list">${p.batches.map(b=>`<li data-transshipment-batch="${b.convoy}">${t('第','第')}${b.stage+1}${t('段','区間')} · #${b.convoy} · ${city(b.source)} → ${city(b.target)}
    <br>${t('貨糧','荷糧')} ${number(b.grain)} · ${t('獨立口糧','携行兵糧')} ${number(b.rations)} · ${t('命令書','命令書')} ${b.books} ·
    ${b.receipt?`${t('實收','実到着')} ${number(b.receipt.grain)}`:b.terminal?t('未交付即終結','未到着で終了'):t('等待實際到貨','到着待ち')}</li>`).join('')}</ul>`:''}
   ${interactive&&p.status==='active'?p.offers.map((row,index)=>`<div class="transshipment-stage"><p>${t('第','第')}${row.stage+1}${t('段','区間')} · ${city(row.source)}${row.target?` → ${city(row.target)}`:''}
    ${row.blocked?` · ${t(...blocked[row.blocked])}`:`<br>${t('總容量','総積載量')} ${number(row.capacity)} · ${t('可裝貨糧','貨物上限')} ${number(row.max_cargo)} · ${t('往返口糧','往復口糧')} ${number(row.rations)} · ${t('預計最終到達','最終到着見込み')} ${row.final_eta} ${t('旬','旬')}`}</p>
    ${row.blocked?'':`<form data-ts-send="${p.id}:${index}" class="granary-actions"><label class="field">${t('裝載貨糧','積載する荷糧')}${amountInput(`ts-amount-${p.id}-${index}`,row.max_cargo,row.max_cargo)}</label>
     <button type="submit">${t('發運（1 本命令書）','発送（命令書1枚）')}</button></form>`}</div>`).join('')+`<p><button type="button" data-ts-cancel="${p.id}">${t('停止中轉計畫','中継計画を停止')}</button></p>`:''}
   </section>`).join('')}
   ${!ledger.plans.length?`<p>${t('目前沒有中轉計畫。','現在、中継計画はありません。')}</p>`:''}
   ${interactive&&ledger.cities.length>=3?`<details><summary>${t('建立中轉計畫','中継計画を作成')}</summary><form id="transshipment-create">
    ${citySelect('ts-origin',['來源城','出発都市'])}${citySelect('ts-origin-2',['第二來源城','第2出発都市'],true)}
    ${citySelect('ts-hub',['第一中轉城','第1中継都市'])}${citySelect('ts-hub-2',['第二中轉城','第2中継都市'],true)}
    ${citySelect('ts-target',['最終目標城','最終目的都市'])}
    ${modeSelect('ts-mode-0',['集貨路線','集荷経路'],'land')}${modeSelect('ts-mode-1',['第二段路線','第2区間の経路'],'river')}
    ${modeSelect('ts-mode-2',['第三段路線','第3区間の経路'],'land')}
    <label class="field">${t('用途','用途')}<select id="ts-purpose"><option value="reserve">${t('補充儲備','備蓄を補充')}</option>
    <option value="shortage">${t('填補預計缺糧','見込みの不足を補う')}</option></select></label>
    <label class="field">${t('目標實到糧','目標到着量')}${amountInput('ts-grain',100000000,60000)}</label>
    <label class="field">${t('承諾期限（旬）','約束期限（旬）')}${amountInput('ts-promise',90,30,2)}</label>
    <button type="submit">${t('建立計畫','計画を作成')}</button></form></details>`:''}
   ${ledger.unloads.length?`<ul class="regional-market-list">${ledger.unloads.map(receipt=>`<li>#${receipt.convoy} · ${city(receipt.city)} · ${t('改道卸貨','迂回時の荷下ろし')} ${number(receipt.grain)} → ${city(receipt.target)}</li>`).join('')}</ul>`:''}
  </section>`;
 const generation=openDialog(battlePlain('水陸中轉運輸','水陸中継輸送'),body,
  `<button type="button" data-ts-back>${t('返回','戻る')}</button>`);
 if(generation===undefined)return;
 $('[data-ts-back]').onclick=back;
 const send=async payload=>{
  if(busy||dialogGeneration!==generation)return;
  const scroll=dialog.scrollTop;
  if(await command('transshipment_order',payload)&&dialog.open&&dialogGeneration===generation){
   openTransshipment(back);dialog.scrollTop=scroll;
  }
 };
 const create=$('#transshipment-create');
 if(create){
  const grain=$('#ts-grain'),promise=$('#ts-promise');
  bindNumberInput(grain);bindNumberInput(promise);
  create.onsubmit=event=>{
   event.preventDefault();
   const selected=id=>$(id).value;
   const hubs=[selected('#ts-hub'),selected('#ts-hub-2')].filter(Boolean);
   const modes=Array.from({length:hubs.length+1},(_,i)=>selected('#ts-mode-'+i));
   return send({action:'create',sources:[selected('#ts-origin'),selected('#ts-origin-2')].filter(Boolean),hubs,
    target:selected('#ts-target'),modes,purpose:selected('#ts-purpose'),
    grain:clampNumberInput(grain,true),promise_turns:clampNumberInput(promise,true)});
  };
 }
 dialog.querySelectorAll('[data-ts-send]').forEach(form=>{
  const amount=form.querySelector('input');bindNumberInput(amount);
  form.onsubmit=event=>{
   event.preventDefault();
   const [plan,index]=form.dataset.tsSend.split(':').map(Number);
   const row=ledger.plans.find(candidate=>candidate.id===plan).offers[index];
   return send({action:'dispatch',plan,stage:row.stage,source:row.source,officer:row.officer,
    grain:clampNumberInput(amount,true)});
  };
 });
 dialog.querySelectorAll('[data-ts-cancel]').forEach(button=>{button.onclick=()=>send({action:'cancel',plan:Number(button.dataset.tsCancel)});});
}

function rotationPanel(row,stock,interactive,t,number){
 if(!row)return '';
 const policies=[['auto','自動輪換','自動循環'],['reserve','優先儲備','備蓄優先'],['sell','優先出售','売却優先'],['manual','手動管理','手動管理']];
 const labels=[['新糧','新穀'],['正常','通常'],['舊糧','古穀'],['陳糧','陳穀'],['極陳','長期保管'],['高風險','高リスク']];
 const years=['<1','1–2','2–3','3–5','5–7','≥7'];
 const pct=n=>stock?100*n/stock:0;
 const facts=[
  ['官倉庫存 / 有效容量','在庫 / 有効容量',number(stock)+' / '+number(row.capacity)],
  ['粟穀 / 稻穀','粟 / 米',number(stock-row.rice)+' / '+number(row.rice)],
  ['軍民口糧可支撐','軍民の食料備蓄',row.monthly?number(Math.floor(stock*10/row.monthly)/10)+t(' 個月',' か月'):'—'],
  ['平均糧齡','平均保管期間',stock?number(row.age)+t(' 個月',' か月'):'—'],
  ['最早入庫','最古の入庫',row.oldest?row.oldest[0]+t(' 年 ',' 年 ')+row.oldest[1]+t(' 月',' 月'):'—'],
  ['本月自然損耗','今月の自然減耗',number(row.loss)],
  ['未來一年預計損耗','今後1年の推定減耗',number(row.projected)],
  ['建議出售 / 調撥','売却 / 輸送の目安',number(row.sell)+' / '+number(row.transfer)],
  ['本月收購 / 平糶','今月の買入 / 放出',number(row.bought)+' / '+number(row.sold)]
 ];
 const status=row.durability<100?t('待修繕','要修理'):t('完好','良好');
 return `<section class="grain-age" data-grain-age>
  <h3>${t('糧齡與輪換','穀物の保管と循環')}</h3>
  <svg class="grain-bar" aria-hidden="true" viewBox="0 0 100 1" preserveAspectRatio="none">${row.bands.map((n,i)=>
   `<rect class="v${i}" x="${pct(row.bands.slice(0,i).reduce((a,b)=>a+b,0))}" width="${pct(n)}" height="1"/>`).join('')}</svg>
  <ul>${row.bands.map((n,i)=>`<li><i aria-hidden="true" class="v${i}"></i>${t(...labels[i])} · ${years[i]}${t('年','年')} <strong>${number(n)} · ${pct(n).toFixed(1)}%</strong></li>`).join('')}</ul>
  <dl>${facts.map(([zh,ja,v])=>`<div><dt>${t(zh,ja)}</dt><dd>${v}</dd></div>`).join('')}</dl>
  <p class="small">${t('預測按現存批次及季節推算，不含收支和未來災害。倍率越低，受損越少。','現物と季節による試算。出納や将来の災害は含みません。倍率が低いほど損失が減ります。')}</p>
  <p>${status} · ${t('耐久','耐久')} ${row.durability}% · ${t('加固','補強')} ${row.fort}/3<br>
  ${t('防潮後自然損耗倍率','季節・防湿を含む減耗率')} ×${(row.humidity/100).toFixed(2)} · ${t('防火後損失倍率','防火後の損失率')} ×${(row.fire/100).toFixed(2)}</p>
  <form id="grain-policy" class="granary-actions"><label class="field">${t('本城策略','都市方針')}<select ${interactive?'':'disabled'}>
   ${policies.map(([key,zh,ja])=>`<option value="${key}" ${key===row.policy?'selected':''}>${t(zh,ja)}</option>`).join('')}</select></label>
   ${interactive?`<button type="submit">${t('套用','適用')}</button>`:''}</form>
  <p class="small">${t('自動、儲備、出售分別保留約 12、24、6 個月用糧。手動停用常平買賣，口糧照常先出陳糧。','自動・備蓄・売却は順に約12・24・6か月分を確保。手動は自動売買を停止し、消費は古い順です。')}</p>
  ${row.automatic?'':`<p>${t('本城尚未委任糧務。自動買賣需先在軍議的「委任」開啟糧食權限。','軍議の「委任」で兵糧の権限を有効にすると自動売買を行います。')}</p>`}
 </section>`;
}

function openStrategicGranary(id,back){
 const ledger=view.catalog.strategic_granary,city=ledger?.cities[id];
 if(!city||setupPreview)return;
 const t=battleText, title=['戰略糧倉','戦略備蓄'];
 const number=value=>Number.isFinite(value)?value.toLocaleString(GameI18n.locale):'—';
 const arrivalDate=date=>Array.isArray(date)?`${date[0]}年${date[1]}月${date[2]}日`:'';
 const cityLabel=key=>t(GameI18n.t(cityName(key),'zh-Hant'),GameI18n.t(cityName(key),'ja'));
 const pathLabel=path=>path.map(cityLabel).join(' → ');
 const interactive=view.game.phase==='city';
 const statuses={reserved:['已預留','確保済み'],dispatched:['已發運','発送済み'],in_transit:['運輸中','輸送中'],
  delayed:['延誤','遅延'],diverted:['改道','迂回'],delivered:['已交付','到着済み'],partially_delivered:['部分交付','一部到着'],
  settled:['空運隊已結案','空の輸送隊は任務終了'],returned:['已實際接收運隊','輸送隊受け入れ済み'],failed:['運輸失敗','輸送失敗'],cancelled:['已取消','取消済み']};
 const reasons={ownership:['城市易主','所属変更'],expired:['預留逾期','確保期限切れ'],source_safety:['來源城保留量不足','出発都市の必要備蓄不足'],
  no_legal_route:['沒有合法去程','往路を確保できない'],no_legal_return:['沒有合法返程','復路を確保できない'],
  no_eligible_escort:['無合資格的押運武將','護送可能な武将がいない'],source_convoy_limit:['來源城已有運隊','出発都市に輸送隊がいる'],
  no_command_books:['命令書不足','命令書不足'],no_transport_capacity:['運力不足','輸送力不足'],
  already_committed:['已有調出承諾','輸送の確保済み'],winter_route_risk:['冬季路況風險','冬季の通行リスク'],
  no_return_rations:['返程口糧不足','復路の口糧不足'],source_defence:['來源城需保留守軍','出発都市に守備兵が必要'],
  route_blocked:['路線受阻','経路が遮断された'],target_changed:['目的地易主','目的地の所属変更'],
  unsafe_return:['返程不安全','復路の安全を確保できない'],resource_full:['到貨城倉位不足','到着都市の倉庫が満杯'],
  transport_weather:['天候延誤','天候による遅れ'],no_friendly_city:['沒有可接收的本方城市','受け入れ可能な自勢力都市なし'],
  no_return_route:['無法返程','帰還経路なし'],journey_limit:['已達改道上限','迂回回数上限'],
  returned_home:['已返回原城','出発都市へ帰還'],received_elsewhere:['由其他城市接收','別の都市で受け入れ'],
  city_full:['接收城市名冊已滿','受け入れ都市の武将枠が満員'],manual:['手動操作','手動操作'],
  empty_closed:['交付後已無人員或物資','引渡後の護送員・積荷なし'],surrender_settlement:['受降時實際接收','降伏時に受け入れ']};
 const stateReason=key=>t(...(reasons[key]||['路況或執行條件已變更','経路または実行条件が変わりました']));
 const facts=[
  ['官倉總糧','官倉の総量',city.total],['普通可動用','通常の使用可能量',city.available],
  ['戰略儲備','戦略備蓄',city.strategic],['儲備目標','備蓄目標',city.target],['儲備容量','備蓄容量',city.capacity],
  ['已承諾調出','輸送確保量',city.committed],['行軍預留','行軍の確保量',city.military],
  ['九旬內規劃計入的到貨','9旬以内の計画算入量',city.inbound],['九旬內風險到貨','9旬以内の到着不確実分',city.inbound_risk],
  ['冬季儲備目標增額','冬季備蓄の上積み',city.winter]];
 if(city.demand){
  facts.push(['到貨前九旬缺口','到着分を加える前の9旬の不足量',city.demand.baseline],
   ['按計入量可覆蓋','計画算入量で補える量',city.demand.covered],
   ['未覆蓋缺口','補給後も残る不足量',city.demand.uncovered],
   ['視到貨條件可補','条件付きで補える量',city.demand.contingent_coverage],
   ['未發運承諾','発送前の確保量',city.demand.committed_inbound]);
 }else facts.push(['九旬預計缺口','9旬の見込み不足量',city.shortfall]);
 const receipts=city.receipts||[];
 const sea=new Map((view.catalog.logistics?.monsoon_shipments||[]).map(r=>[r.convoy,r]));
 const receiptStatus={reliable:['可靠到貨','到着見込み'],seasonal:['有延誤風險','遅延のおそれ'],
  blocked:['暫無可靠抵達時間','到着時期は未定']};
 const orders=ledger.orders.filter(row=>row.source===id||row.target===id).toReversed();
 const relays=(ledger.relays||[]).filter(row=>[row.source,row.hub,row.target].includes(id));
 const options=Object.keys(ledger.cities).filter(key=>key!==id);
 const body=`<section data-strategic-granary>
  <h3>${cityLabel(id)}</h3>
  <dl class="resources">${facts.map(([zh,ja,value])=>`<div class="resource-pair"><dt>${t(zh,ja)}</dt><dd>${number(value)}</dd></div>`).join('')}</dl>
  ${rotationPanel(city.rotation,city.total,interactive,t,number)}
  <h3>${t('九旬糧食預測','今後9旬の兵糧予測')}</h3>
  <p>${city.first===null?t('九旬內無預計缺糧。','9旬以内に不足の見込みはありません。'):
    city.first===0?t('官倉目前已無糧。','官倉の兵糧は既にありません。'):
    t(`預計第 ${city.first} 旬首次缺糧。`,`${city.first}旬後に最初の不足が見込まれます。`)}</p>
  <div class="roster-scroll"><table class="roster-table"><thead><tr>
   ${[['旬','旬'],['產糧','生産'],['應付','消費'],['計入到貨','算入する到着量'],['期末庫存','期末在庫'],['缺口','不足']].map(label=>`<th scope="col">${t(...label)}</th>`).join('')}
   </tr></thead><tbody>${city.forecast.map(row=>`<tr><th scope="row">${row.ahead}</th>${['harvest','due','reliable','ending','missing'].map(key=>`<td>${number(row[key])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
  ${receipts.length?`<h3>${t('在途到貨','輸送中の荷糧')}</h3><ul class="regional-market-list">
   ${receipts.map(row=>`<li>${cityLabel(row.source)} · ${t(...receiptStatus[row.status])} ·
    ${sea.has(row.convoy)?monsoonRangeText(sea.get(row.convoy).interval)+' · '+t(`規劃計入 ${number(row.net)} 糧`,`計画算入量 ${number(row.net)} 糧`):row.net?t(`預計淨到 ${number(row.net)} 糧`,`到着見込み ${number(row.net)} 糧`):
     t(`在途載糧 ${number(row.cargo)}`,`積荷 ${number(row.cargo)} 糧`)}
    ${row.expected_date?` · ${arrivalDate(row.expected_date)}`:''}</li>`).join('')}</ul>`:''}
  ${interactive?`<form id="granary-reserve-form"><fieldset><legend>${t('本城儲備管理','備蓄管理')}</legend><div class="granary-actions">
   <label class="field">${t('糧量','兵糧量')}${amountInput('granary-reserve-amount',city.capacity,0,0)}</label>
   <button type="submit" value="hold">${t('預留','備蓄に確保')}</button>
   <button type="submit" value="release">${t('釋放','備蓄から解放')}</button>
   <button type="submit" value="set_target">${t('設定儲備目標','備蓄目標を設定')}</button>
  </div><small>${t('目標輸入 0 可恢復自動計算。','目標に0を入力すると自動計算に戻ります。')}</small></fieldset></form>`:''}
  ${interactive&&options.length?`<form id="granary-transfer-form"><fieldset><legend>${t('預覽向本城調糧','この都市への輸送を見積もる')}</legend>
   <label class="field">${t('來源城','出発都市')}<select id="granary-source"><option value="">${battlePlain('比較本方運路','自勢力の輸送経路を比較')}</option>
    ${options.map(key=>`<option value="${escapeHtml(key)}">${escapeHtml(cityName(key))}</option>`).join('')}</select></label>
   <label class="field">${t('目標到貨糧量','到着希望量')}${amountInput('granary-transfer-amount',100000000,1000)}</label>
   <button type="submit">${t('查詢路線及口糧','経路と口糧を確認')}</button></fieldset></form>
   <p id="granary-preview-status" role="status" aria-live="polite"></p><ol id="granary-preview-quotes" class="regional-market-list"></ol>`:''}
  ${relays.length?`<h3>${t('中轉路線','積み替え経路')}</h3><ul class="regional-market-list">
   ${relays.map(row=>`<li>${pathLabel([row.source,row.hub,row.target])} · ${row.received?
    t(`中轉倉實收 ${number(row.received)} 糧`,`中継都市で ${number(row.received)} 糧を受け取り済み`):
    t('第一段運輸中','第1区間を輸送中')}</li>`).join('')}</ul>`:''}
  ${orders.length?`<h3>${t('調糧紀錄','輸送記録')}</h3><ul class="regional-market-list">${orders.map(row=>`<li data-granary-order="${row.id}">
   <p><strong>${pathLabel([row.source,row.target])}</strong> · ${t(...statuses[row.status])}</p>
   <p>${t(`貨糧 ${number(row.load)} · 口糧 ${number(row.rations)} · 實到 ${number(row.delivered_grain)}`,
     `荷糧 ${number(row.load)}・口糧 ${number(row.rations)}・実到着 ${number(row.delivered_grain)}`)} ${row.reason?stateReason(row.reason):''}</p>
   ${row.reception?`<p>${t('運隊接收城市','輸送隊の受け入れ先')} ${cityLabel(row.reception)}</p>`:''}
   ${interactive&&row.status==='reserved'?`<div class="granary-actions">
    <button type="button" data-granary-dispatch>${t('確認發運（1 張命令書）','発送を確定（命令書1枚）')}</button>
    <button type="button" data-granary-cancel>${t('取消預留','確保を取り消す')}</button></div>`:''}
   </li>`).join('')}</ul>`:''}
  </section>`;
 const generation=openDialog(battlePlain(...title),body,`<button type="button" data-granary-back>${t('返回','戻る')}</button>`);
 if(generation===undefined)return;
 const active=()=>dialog.open&&dialogGeneration===generation;
 let sending=false,serial=0;
 const send=async (payload,kind='strategic_granary_order')=>{
  if(sending||!active())return;
  sending=true;
  const scroll=dialog.scrollTop;
  try{
   if(await command(kind,payload)&&active()){
    openStrategicGranary(id,back);
    dialog.scrollTop=scroll;
   }
  }finally{sending=false;}
 };
 $('[data-granary-back]').onclick=back;
 const rotation=$('#grain-policy');
 if(rotation&&interactive)rotation.onsubmit=e=>{
  e.preventDefault();
  send({city:id,policy:rotation.querySelector('select').value},'grain_policy');
 };
 const form=$('#granary-reserve-form');
 if(form){
  const amount=$('#granary-reserve-amount');
  bindNumberInput(amount);
  form.onsubmit=event=>{
   event.preventDefault();
   send({action:event.submitter?.value||'set_target',city:id,amount:clampNumberInput(amount,true)});
  };
 }
 for(const node of dialog.querySelectorAll('[data-granary-order]')){
  const order=Number(node.dataset.granaryOrder),dispatch=node.querySelector('[data-granary-dispatch]');
  if(dispatch)dispatch.onclick=()=>send({action:'dispatch',order});
  const cancel=node.querySelector('[data-granary-cancel]');
  if(cancel)cancel.onclick=()=>send({action:'cancel',order});
 }
 const transfer=$('#granary-transfer-form');
 if(transfer){
  const source=$('#granary-source'),amount=$('#granary-transfer-amount'),status=$('#granary-preview-status'),
   list=$('#granary-preview-quotes');
  bindNumberInput(amount);
  transfer.oninput=()=>{serial++;status.replaceChildren();list.replaceChildren();};
  transfer.onsubmit=async event=>{
   event.preventDefault();
   const marker=++serial,revision=view.revision,quantity=clampNumberInput(amount,true);
   status.innerHTML=t('正在查詢…','確認中…');
   list.replaceChildren();
   try{
    const result=await request('/api/strategic-granary-preview',{target:id,source:source.value||null,quantity,revision});
    if(!active()||marker!==serial||revision!==view.revision)return;
    status.innerHTML=result.quotes.length?'':(Object.keys(result.reasons).map(stateReason).join(' · ')||
       t('目前沒有可執行的方案。','実行可能な経路がありません。'));
    list.innerHTML=result.quotes.map((q,index)=>`<li><strong>${pathLabel(q.path)}</strong>
     <p>${t('返程','復路')} ${pathLabel(q.return_path)}</p>
     <p>${t(`去程 ${q.days} 日 · 返程 ${q.return_days} 日`,`往路 ${q.days} 日・復路 ${q.return_days} 日`)} ·
      ${q.monsoon_range?monsoonRangeText(q.monsoon_range):t(`預計淨到貨 ${number(q.net)} 糧`,`到着見込み ${number(q.net)} 糧`)}</p>
     <p>${t(`來源可輸出 ${number(q.free)} 糧 · 來回備糧 ${number(q.rations)}（返程基礎 ${number(q.return_rations)}） · 每千糧到岸估計${q.monsoon_range?'（風險折算前）':''} ${(q.landed_cents/100).toFixed(2)} 金`,
       `出発都市の輸送可能量 ${number(q.free)} 糧・往復の準備口糧 ${number(q.rations)}（復路基本 ${number(q.return_rations)}）・千糧当たりの到着費用${q.monsoon_range?'（リスク反映前）':''} ${(q.landed_cents/100).toFixed(2)} 金`)}</p>
     ${q.risk||q.ice.length?`<p>${t('有冬季延誤或結冰風險。','冬季の遅延または結氷の恐れがあります。')}</p>`:''}
     <button type="button" data-granary-quote="${index}">${t('預留這筆調糧','この輸送を確保')}</button></li>`).join('');
    for(const button of list.querySelectorAll('[data-granary-quote]')){
     const q=result.quotes[Number(button.dataset.granaryQuote)];
     button.onclick=()=>send({action:'reserve',target:id,source:q.source,quantity,token:q.token});
    }
    GameI18n.apply?.();
   }catch(error){if(active()&&marker===serial)status.textContent=GameI18n.t(error.message,GameI18n.locale);}
  };
 }
 $('#dialog-language').addEventListener('change',()=>queueMicrotask(()=>{
  if(!active())return;
  $('#dialog-title').textContent=battlePlain(...title);
  const anySource=$('#granary-source');
  if(anySource)anySource.options[0].textContent=battlePlain('比較本方運路','自勢力の輸送経路を比較');
 }));
 GameI18n.apply?.();
}

function openRegionalMarket(initialCity,back){
 const market=view.catalog.regional_market;
 if(!market||!market.cities[initialCity]||setupPreview)return;
 const t=battleText, idOf=escapeHtml, localCity=id=>t(GameI18n.t(cityName(id),'zh-Hant'),GameI18n.t(cityName(id),'ja'));
 const number=value=>Number.isFinite(value)?value.toLocaleString(GameI18n.locale):'—';
 const cityRows=Object.entries(market.cities), own=view.game.cities[initialCity].owner===view.game.player;
 const interactive=own&&market.stage>=2&&view.game.phase==='city';
 const region=(id,index)=>market.labels[id]?.[index]||id;
 const statuses={
  dispatched:['運輸中','輸送中'],awaiting_sale:['已抵達，待售','到着・売却待ち'],delivered:['已交付','引き渡し済み'],
  sold:['已出售','売却済み'],failed:['已購糧，未發運','購入済み・未発送'],received_elsewhere:['另城接收','別都市で受け入れ'],
  returned:['已返程','帰還済み'],expired:['出售期限已過','売却期限切れ'],cancelled:['已取消出售','売却取消']};
 const marketRows=cityRows.toSorted(([,a],[,b])=>a.region.localeCompare(b.region)).map(([id,m])=>
  `<tr><th scope="row">${localCity(id)}</th><td>${t(region(m.region,0),region(m.region,1))}</td><td>${idOf(faction(m.owner))}</td><td>${number(m.stock)} / ${number(m.capacity)}</td><td>${number(m.supply)}</td><td>${m.buy} / ${m.sell}</td><td>${t(GameFacilities.marketBand(m.band,'zh-Hant'),GameFacilities.marketBand(m.band,'ja'))}</td></tr>`).join('');
 const orderList=market.orders.filter(row=>row.source===initialCity||row.target===initialCity).reverse().map(row=>{
  const actors=row.offer?.batches&&interactive?view.catalog.facilities?.cities?.[row.target]?.eligible_actors||[]:[];
  return `<li data-regional-order="${row.id}"><p><strong>${localCity(row.source)} → ${localCity(row.target)}</strong> · ${t(...(statuses[row.status]||[row.status,row.status]))}</p>
   <p class="small">${t(`採購 ${number(row.purchased)} 糧／${number(row.purchase_gold)} 金 · 實到 ${number(row.delivered)} 糧 · 實售 ${number(row.sold)} 糧／收入 ${number(row.sale_gold)} 金`,
    `購入 ${number(row.purchased)} 糧／${number(row.purchase_gold)} 金・到着 ${number(row.delivered)} 糧・売却 ${number(row.sold)} 糧／収入 ${number(row.sale_gold)} 金`)}</p>
   ${row.status==='failed'&&row.reason?`<p class="small" role="status">${t(GameI18n.t(row.reason,'zh-Hant'),GameI18n.t(row.reason,'ja'))}</p>`:''}
   ${actors.length?`<div class="facility-amount"><label class="field">${t('出售武將','売却する武将')}<select data-sale-actor>${actors.map(id=>`<option value="${idOf(id)}">${idOf(name(id))}</option>`).join('')}</select></label><label class="field">${t(`出售批數（每批 ${row.offer.batch_grain} 糧）`,`売却口数（1口 ${row.offer.batch_grain} 糧）`)}<input type="number" min="1" max="${row.offer.batches}" value="${row.offer.batches}" data-sale-batches></label><button type="button" data-regional-sell>${t(`按 ${row.offer.rate} 金出售`,`単価 ${row.offer.rate} 金で売却`)}</button></div>`:''}
   ${interactive&&row.status==='awaiting_sale'&&!row.auto?`<button type="button" data-regional-cancel>${t('取消出售，糧留在官倉','売却を取り消し、官倉に保管')}</button>`:''}</li>`;
 }).join('');
 const flags=view.game.extension?.weather_rules_version;
 const cityMarket=market.cities[initialCity];
 const regionalTotals=market.regions[cityMarket.region];
 const body=`<section data-regional-market-dialog>
  <p>${localCity(initialCity)} · ${t('商品糧庫存','市場の在庫')} ${number(cityMarket.stock)} / ${number(cityMarket.capacity)} · ${t('買／賣（每千糧）','買値／売値（1,000糧）')} ${cityMarket.buy} / ${cityMarket.sell}</p>
  <p class="small">${t(region(cityMarket.region,0),region(cityMarket.region,1))} · ${t(
   `可查閱市場近三個月購入 ${number(regionalTotals.bought_three)} 糧，出售 ${number(regionalTotals.sold_three)} 糧`,
   `閲覧できる市場の直近3か月の購入 ${number(regionalTotals.bought_three)} 糧、売却 ${number(regionalTotals.sold_three)} 糧`)}</p>
  <details><summary>${t('可查閱的區域市場','閲覧できる地域市場')}</summary><div class="roster-scroll"><table class="roster-table regional-market-table"><thead>
  <tr>${[['都市','都市'],['區域','地域'],['勢力','勢力'],['庫存／容量','在庫／容量'],['月供應','月間供給'],['買／賣','買値／売値'],['旬初狀態','旬初の状態']].map(label=>`<th scope="col">${t(...label)}</th>`).join('')}</tr>
  </thead><tbody>${marketRows}</tbody></table></div></details>
  ${interactive?`<form id="regional-market-form"><fieldset><legend>${t('跨城採購預覽','他都市からの調達見積り')}</legend>
  <label class="field">${t('用途','用途')}<select id="regional-purpose"><option value="procurement">${battlePlain('官倉補糧','官倉への補給')}</option><option value="trade">${battlePlain('運抵後出售','輸送後に売却')}</option></select></label>
  <label class="field">${t('來源城','購入する都市')}<select id="regional-source"><option value="">${battlePlain('所有本方可行市場','自勢力で利用可能な全市場')}</option>${cityRows.filter(([id])=>id!==initialCity).map(([id])=>`<option value="${idOf(id)}">${idOf(cityName(id))}</option>`).join('')}</select></label>
  <label class="field">${t('需求糧量','希望する兵糧量')}<input id="regional-qty" type="number" min="1" max="${market.max_quantity}" value="1000" required></label>
  <p class="small">${t('來源城付款與備妥往返口糧。購入與發運合計使用兩張命令書。','購入元の都市が代金と往復の口糧を負担します。購入と発送に命令書を計2枚使います。')}</p>
  <button type="submit">${t('比較可行路線','利用可能な経路を比較')}</button></fieldset></form>
  <div id="regional-preview-status" role="status" aria-live="polite"></div><ol id="regional-preview-quotes" class="regional-market-list"></ol>`:''}
  ${orderList?`<section><h3>${t('本城相關訂單','この都市に関わる注文')}</h3><ul class="regional-market-list">${orderList}</ul></section>`:''}
  </section>`;
 const generation=openDialog('區域市場',body,`<button type="button" data-cancel>${t('返回','戻る')}</button>`);
 if(back)dialog.querySelector('[data-cancel]').onclick=back;
 if(generation===undefined)return;
 const active=()=>dialog.open&&dialogGeneration===generation;
 let committing=false,serial=0;
 async function send(payload){
  if(committing||!active())return;
  committing=true;
  try{
   if(await command('regional_market_order',payload)&&active())openRegionalMarket(initialCity,back);
  }finally{committing=false;}
 }
 for(const node of dialog.querySelectorAll('[data-regional-order]')){
  const order=market.orders.find(item=>item.id===Number(node.dataset.regionalOrder));
  const sell=node.querySelector('[data-regional-sell]'),cancel=node.querySelector('[data-regional-cancel]');
  if(cancel)cancel.onclick=()=>send({action:'cancel',order:order.id});
  if(sell)sell.onclick=()=>{
   const quantity=node.querySelector('[data-sale-batches]');
   send({action:'sell',order:order.id,actor:GameOfficerChoices.ref(node.querySelector('[data-sale-actor]').value),
    batches:clampNumberInput(quantity,true),token:order.offer.price_token});
  };
  if(sell)bindNumberInput(node.querySelector('[data-sale-batches]'));
 }
 const form=$('#regional-market-form');
 if(form){
  const status=$('#regional-preview-status'),list=$('#regional-preview-quotes'),snapshot=view.revision;
  bindNumberInput($('#regional-qty'));
  form.oninput=()=>{serial++;status.replaceChildren();list.replaceChildren();};
  form.onsubmit=async event=>{
   event.preventDefault();
   const marker=++serial,purpose=$('#regional-purpose').value,qty=clampNumberInput($('#regional-qty'),true);
   list.replaceChildren();
   status.innerHTML=t('正在查詢庫存與路線…','在庫と経路を確認中…');
   try{
    const result=await request('/api/regional-market-preview',{target:initialCity,qty,purpose,source:$('#regional-source').value||null,revision:snapshot});
    if(!active()||marker!==serial||snapshot!==view.revision)return;
    const {local,deadline,quotes}=result;
    status.innerHTML=`<p>${t(`本城即時可買 ${number(local.grain)} 糧，需 ${number(local.gold)} 金。`,`この都市ですぐに購入できる量は ${number(local.grain)} 糧、代金は ${number(local.gold)} 金。`)}
     ${deadline===null?t('目前無近期缺糧預測。','直近に兵糧不足の予測はありません。'):t(`預計 ${deadline} 日後缺糧。`,`不足まで推定 ${deadline} 日。`)}${quotes.length?'':t('沒有符合當前資源及路權的跨城方案。','現在の資源と通行権で利用できる経路がありません。')}</p>`;
    list.innerHTML=quotes.map((q,index)=>{
     const inTime=q.timely===null?'':q.timely?t('可趕在缺糧前送達','不足前に到着見込み'):t('無法在缺糧前送達','不足前の到着は見込めません');
     const mode={land:['陸路','陸路'],river:['水路','水路'],sea:['海路','海路'],special:['特殊路線','特殊経路']};
     const path=q.route.map(localCity).join(' → ');
     const risk=flags?t('依目前天氣估算，冰情及通行權可能變化。','現在の天候を基に推定。結氷や通行権は変わることがあります。'):t('運輸時間和途耗為估算，通行權可能變化。','所要時間と荷損は見込みです。通行権は変わることがあります。');
     return `<li><p><strong>${path}</strong> · ${q.route_types.map(key=>t(...(mode[key]||[key,key]))).join('／')} ${inTime}</p>
      <p class="small">${t(`押運 ${name(q.actor)} · 採購 ${number(q.cargo)} 糧／${number(q.gold)} 金（每千糧 ${q.rate} 金） · 去程 ${q.days} 日，返程 ${q.return_days} 日`,`護送 ${name(q.actor)}・購入 ${number(q.cargo)} 糧／${number(q.gold)} 金（1,000糧当たり ${q.rate} 金）・往路 ${q.days} 日、復路 ${q.return_days} 日`)}</p>
      <p class="small">${t(`備糧 ${number(q.escort_rations)}（返程預留 ${number(q.return_rations)}） · 預計途耗 ${number(q.estimated_loss)} · 淨送達 ${number(q.net)} · 每千糧到岸 ${(q.landed_cents/100).toFixed(2)} 金`,`準備する口糧 ${number(q.escort_rations)}（復路用 ${number(q.return_rations)}）・推定荷損 ${number(q.estimated_loss)}・到着見込み ${number(q.net)}・到着費用 ${(q.landed_cents/100).toFixed(2)} 金／1,000糧`)}</p>
      ${purpose==='trade'?`<p class="small">${t(`估計賣價 ${q.sale_rate} 金／千糧 · 現金收益 ${q.estimated_revenue-q.gold} 金 · 扣除預估 ${q.expected_rations} 糧口糧後 ${(q.economic_result_milli/1000).toFixed(2)} 金，實際收入按抵達後成交價結算。`,`見込み売値 ${q.sale_rate} 金／1,000糧・現金差額 ${q.estimated_revenue-q.gold} 金・推定口糧 ${q.expected_rations} 糧を差し引くと ${(q.economic_result_milli/1000).toFixed(2)} 金。売却は到着後の価格で精算します。`)}</p>`:''}
      <p class="small">${risk}</p><button type="button" data-market-quote="${index}">${t('確認購糧並發運','購入と発送を確定')}</button></li>`;
    }).join('');
    for(const button of list.querySelectorAll('[data-market-quote]')){
     const quote=quotes[Number(button.dataset.marketQuote)];
     button.onclick=()=>send({action:'buy',source:quote.source,target:initialCity,token:quote.token,qty,purpose});
    }
    GameI18n.apply?.();
   }catch(error){if(active()&&marker===serial)status.textContent=GameI18n.t(error.message,GameI18n.locale);}
  };
 }
 const refreshLanguage=()=>{
  if(!active())return;
  $('#dialog-title').textContent=battlePlain('區域市場','地域市場');
  const purpose=$('#regional-purpose');
  if(purpose){purpose.options[0].textContent=battlePlain('官倉補糧','官倉への補給');purpose.options[1].textContent=battlePlain('運抵後出售','輸送後に売却');}
  const source=$('#regional-source');
  if(source)source.options[0].textContent=battlePlain('所有本方可行市場','自勢力で利用可能な全市場');
 };
 $('#dialog-language').addEventListener('change',()=>queueMicrotask(refreshLanguage));
 refreshLanguage();
 GameI18n.apply?.();
 dialog.scrollTop=0;
}

// Keep every officer choice comparable without opening a separate profile.
function officerAttributes(id){
 const o=view.game.officers[id],p=o.profile;
 return `統${p.leadership??'—'} · 武${p.martial_strength} · 知${p.intellect} · 政${p.politics??'—'} · 德${p.virtue} · 经验${GameOfficerChoices.experience(o.experience)}`;
}
function hasCommandBook(kind){return typeof GameCommandBooks!=='undefined'&&GameCommandBooks.can(view,kind);}
function commandBookHint(kind){return typeof GameCommandBooks!=='undefined'?GameCommandBooks.html(view,{kind,locale:GameI18n.locale}):'';}
function commandBookReason(kind){return typeof GameCommandBooks!=='undefined'?GameCommandBooks.reason(view,kind,GameI18n.locale):'命令書資料尚未就緒。';}
function foodIncome(id,income){
 const f=!setupPreview&&view.catalog.city_food?.[id];
 return f?cityCommandText('糧','穀物')+f.grain+' / 肉'+(f.meat-f.retained)+' / 魚'+f.fish:'粮'+income.grain;
}
function factionIdentityHtml(owner,city){
 if(owner==='neutral'&&city&&view.catalog.city_history?.[city]?.authority_184?.owner===owner)
  return escapeHtml(view.catalog.city_history[city].neutral_label);

 const row=view.catalog.factions?.find(f=>f.id===owner);
 const face=row?.ruler_person_id&&typeof GamePortraits!=='undefined'?GamePortraits.html(row.ruler_person_id,row.captain||'',{size:'detail'}):'';
 const label=faction(owner);
 // Keep country titles separate from the current ruler's personal mark.
 const personal=face&&row.captain&&label===row.captain;
 return `<span class="faction-ruler-identity" data-current-faction="${escapeHtml(owner)}">${face}<span data-current-faction-label${personal?' data-personal-label':''}>${escapeHtml(label)}</span></span>`;
}
function allocationCompatibilityNotice(){
 if(typeof GameCommandBooks!=='undefined'&&GameCommandBooks.allocationSupported(view))return '';
 return `<aside class="command-book-version-warning" role="status"><p data-l10n-native="zh-Hant" data-locale-only="zh-Hant">目前的遊戲引擎仍是舊版，尚不支援最後確認整批配兵。已暫停手動編兵，以免切換武將時逐將扣書。請先下載舊進度備份，保留舊服務。新功能請另開正式站或新版服務，並重新開始相符的新戰役；只重新整理網頁不會更新舊引擎。</p><p data-l10n-native="ja" data-locale-only="ja" hidden>現在のゲームエンジンは旧版で、最後の確定による一括編制に未対応です。武将の切替時に命令書が消費されるのを防ぐため、手動編制を停止しています。旧進行状況のバックアップをダウンロードし、この旧サーバーを残してください。新機能はオンライン最新版または新版サーバーで、新しい戦役として開始してください。ページの再読み込みだけでは旧エンジンは更新されません。</p><a href="https://kai987.github.io/Three-Kingdoms2-King-mainland/" target="_blank" rel="noopener noreferrer"><span data-l10n-native="zh-Hant" data-locale-only="zh-Hant">另開線上最新版</span><span data-l10n-native="ja" data-locale-only="ja" hidden>オンライン最新版を別に開く</span></a></aside>`;
}
function showAllocationCompatibility(){
 const warning=allocationCompatibilityNotice();if(!warning)return false;
 $('#inspector').innerHTML=warning;
 $('#save').disabled=!view?.game;
 $('#load').disabled=true;$('#main-menu').disabled=true;$('#restart').disabled=true;
 notice(GameI18n.locale==='ja'?'旧版のローカルサーバーです。旧進度をダウンロードし、最新版では新しい戦役を開始してください。':'目前連接舊版本機服務。請下載舊進度備份，另開最新版並開始新戰役。',true);
 GameI18n.apply();
 return true;
}
function cityOccupancy(city){return view.catalog.civil_staff?.cities?.[city?.id]?.occupancy??(city?.roster?.officer_ids?.length??capacity());}
function officerChoiceText(id,{loyalty=true}={}){
 const o=view.game.officers[id],b=view.game.battle,unit=[...(b?.attackers||[]),...(b?.defenders||[])].find(u=>u.id===GameOfficerChoices.ref(id));
 return GameOfficerChoices.label(name(id),o,{troops:unit?.troops??o.troops,health:b?.extended?.support?.[id]?.health??o.health,loyalty,isRuler:isRuler(id)});
}
function sortedOfficers(ids,attribute='martial_strength'){
 return GameOfficerChoices.sort(ids,id=>view.game.officers[id],attribute);
}
function officerUnavailable(id,{troops=false}={}){
 const o=view.game.officers[id];
 const staff=view.catalog.civil_staff?.people?.find(p=>String(p.id)===String(id));
 return !o||o.alive===false||o.health<=0||marching().has(GameOfficerChoices.ref(id))||staff&&(staff.working===false||staff.unpaid_months>0)||troops&&o.troops<=0;
}
function selectionStatus(id,count,limit,reason=''){
 $('#'+id+'-count').textContent=`已选择 ${count}/${limit}人。`;
 $('#'+id+'-reason').textContent=reason||(count>=limit?'已达人数上限，取消勾选后可继续选择。':'');
 GameI18n.apply();
}
// Number inputs expose limits as attributes and normalize pasted / typed values.
// An empty field remains editable until blur or confirmation, then uses its minimum.
function amountInput(key,max,value,min=1){
 return `<input id="${key}" type="number" min="${min}" max="${Math.max(min,max)}" value="${value}" required>`;
}
function clampNumberInput(input,commit=false){
 if(input.value===''&&!commit)return null;
 const minimum=Number.isFinite(Number(input.min))?Number(input.min):0,maximum=input.max!==''&&Number.isFinite(Number(input.max))?Number(input.max):Number.MAX_SAFE_INTEGER;
 const numeric=Number(input.value),value=Number.isFinite(numeric)?Math.trunc(numeric):minimum;
 const clamped=Math.max(minimum,Math.min(maximum,value));
 input.value=String(clamped);return clamped;
}
function bindNumberInput(input,refresh=()=>{}){
 const update=commit=>{clampNumberInput(input,commit);refresh();};
 input.oninput=()=>update(false);input.onchange=()=>update(true);input.onblur=()=>update(true);
}
function rosterRows(city){return city.roster.officer_ids.map(id=>{const o=view.game.officers[id],loyalty=GameOfficerChoices.loyalty(o,{isRuler:isRuler(id)});return `<tr title="体${o.health}，政${o.profile.politics??'—'}，德${o.profile.virtue}，忠${loyalty}，经验${GameOfficerChoices.experience(o.experience)}"><td><span class="officer-identity">${portraitHtml(id)}<span>${escapeHtml(name(id))} ${ageLabel(view.game.officers[id].age)}${marching().has(id)?'（在途）':''}</span></span>${typeof GameEquipment!=='undefined'?GameEquipment.summary(view,id,{locale:GameI18n.locale,bilingual:true,compact:true}):''}</td><td>${o.troops}</td><td>${o.profile.martial_strength}</td><td>${o.profile.intellect}</td><td>${o.profile.virtue}</td><td>${loyalty}</td><td>${GameOfficerChoices.experience(o.experience)}</td><td>${o.health}</td></tr>`;}).join('');}
const cityCommandGroups=new Map(),cityCommandOrder=['city','army','warehouse','town'];
function disasterAdviceDetails(item){
 const t=battleText;
 switch(item.kind){
 case 'trade_grain':
  return [t('市集補糧','兵糧の購入'),t(`減產 ${item.crop}% · 可用糧 ${item.free}，備糧目標 ${item.target}。買入 ${item.grain} 糧。`,`減収 ${item.crop}%・使用可能な兵糧 ${item.free}、備蓄目標 ${item.target}。${item.grain} を購入。`)];
 case 'epidemic_response':
  return item.payload.action==='care'?[t('設醫救治','医療救護'),t('未來三旬疫病減員減半。','次の三旬の疫病被害を半減。')]:
   [t('封城防疫','都市隔離'),t('未來三旬暫停流民出入，阻斷跨城傳疫，疫損減兩成。','次の三旬は避難民の移動と伝播を止め、被害を二割軽減。')];
 case 'relieve_city':
  return [t('開倉安置','避難民の救済'),t(`尚有 ${item.waiting} 人無家可歸。本次安置 ${item.grain} 人，保留一個月軍民口糧。`,`避難民は ${item.waiting} 人。軍民の食糧一か月分を残し、${item.grain} 人を受け入れます。`)];
 case 'rebuild_city':
  return [t('災後重建','震災復興'),[
   item.damage?t(`修復房舍損傷 ${item.damage} 點`,`家屋被害を ${item.damage} 回復`):'',
   item.wall<item.wall_after?t(`城牆 ${item.wall}% → ${item.wall_after}%`,`城壁 ${item.wall}% → ${item.wall_after}%`):''
  ].filter(Boolean).join(' · ')];
 case 'treat_officer':
  return [t('救治傷員','負傷者の治療'),`${escapeHtml(name(item.payload.officer))} · ${t('體力','体力')} ${item.health} / ${item.maximum}`];
 case 'improve_prevention':
  return [t('整備防災','防災の強化'),t(`提升防災，城內災損由 ${item.damage} 降至 ${item.after_min===item.after_max?item.after_min:item.after_min+'–'+item.after_max}。`,`防災を強化。被害 ${item.damage} → ${item.after_min===item.after_max?item.after_min:item.after_min+'–'+item.after_max}。`)];
 case 'develop_land':
 case 'develop_industry':
 case 'develop_population':
  return [item.kind==='develop_land'?t('復耕田地','農地の復旧'):
   item.kind==='develop_industry'?t('恢復產業','産業の復旧'):t('招徠居民','住民の誘致'),
   t(`現值 ${item.before}，低於開局的 ${item.baseline}。預計增加 ${item.gain_min}–${item.gain_max} 點。`,`現在 ${item.before}、開始時 ${item.baseline}。${item.gain_min}–${item.gain_max} の増加を見込みます。`)];
 case 'field_response':
  return [t('搶修道路','道路の応急復旧'),`${escapeHtml(cityName(item.origin))} → ${escapeHtml(cityName(item.target))} · ${t(`道路中斷，尚餘 ${item.turns} 旬`,`通行止めはあと ${item.turns} 旬`)}`];
 }
}
function showDisasterAdvice(){
 const snapshot=view,advice=snapshot.catalog.disaster_advice;
 if(!advice||busy)return;
 const t=battleText;
 const rows=advice.items.map((item,index)=>{
  const [title,reason]=disasterAdviceDetails(item);
  const expense=item.kind==='relieve_city'?t(`${item.grain} 糧`,`兵糧 ${item.grain}`)+(item.gold?t(` · ${item.gold} 金`,` · 資金 ${item.gold}`):''):
    `${item.gold_min&&item.gold_min!==item.gold?item.gold_min+'–':''}${item.gold} 金`;
  const actor=item.payload.actor;
  return `<li data-advice-kind="${item.kind}" data-advice-city="${escapeHtml(item.city)}">
   <div><strong>${escapeHtml(cityName(item.city))} · ${title}</strong><p>${reason}</p>
   <small>${actor!=null?`${t('執行','担当')} ${escapeHtml(name(actor))} · `:''}${expense}</small>${item.cost_basis?GameFacilities.disasterCost(item.cost_basis,GameI18n.locale):''}</div>
   <button type="button" data-adopt="${index}">${t(`採納 · ${item.books} 張命令書`,`採用・命令書 ${item.books} 枚`)}</button>
  </li>`;
 }).join('');
 const body=`<section class="disaster-advice"><div class="advice-heading">${portraitHtml(advice.civil,'roster')}
  <div><strong>民政官 ${escapeHtml(name(advice.civil))}</strong>
  <p>${t(`尚有 ${advice.remaining} 張命令書。請逐案決定，確認後才扣除。`,`命令書は残り ${advice.remaining} 枚。提案ごとに確認後、消費します。`)}</p></div></div>
  <ol>${rows}</ol></section>`;
 const title=['救災提案','救災の提案'];
 const generation=openDialog(battlePlain(...title),body,`<button data-cancel>${t('暫緩決定','保留する')}</button>`);
 if(generation===undefined)return;
 dialog.scrollTop=0;
 $('#dialog-language').addEventListener('change',()=>queueMicrotask(()=>{
  if(generation===dialogGeneration&&dialog.open)$('#dialog-title').textContent=battlePlain(...title);
 }));
 dialog.querySelectorAll('[data-adopt]').forEach(button=>button.onclick=async()=>{
  if(view!==snapshot||generation!==dialogGeneration||!dialog.open)return;
  const item=advice.items[Number(button.dataset.adopt)];
  if(await command(item.kind,item.payload)&&dialog.open&&generation===dialogGeneration)dialog.close();
 });
}

function cityCommandText(tc,ja){return `<span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">${escapeHtml(tc)}</span><span data-locale-only="ja" data-l10n-native="ja">${escapeHtml(ja)}</span>`;}
function cityTypeLabel(profile,fallback=''){
 return profile?.kind==='frontier_outpost'?(GameI18n.locale==='ja'?'辺境拠点':'邊塞據點'):profile?.label||fallback;
}
function frontierOutpostNote({monthly_maintenance:fee,sponsor_city:sponsor},owner){
 const name=sponsor&&cityName(sponsor);
 const payment=name
  ? [`${GameI18n.t(name,'zh-Hant')}負擔每月維護費 ${fee}（資金）。`,`${GameI18n.t(name,'ja')}が月額維持費 ${fee}（資金）を負担します。`]
  : owner==='neutral'
   ? [`佔領後由後方郡城負擔每月維護費 ${fee}（資金）。`,`占領後は後方の都市が月額維持費 ${fee}（資金）を負担します。`]
   : [`每月維護費 ${fee}（資金），目前無相通的後方郡城。`,`月額維持費 ${fee}（資金）。現在、陸路が通じる後方都市はありません。`];
 return `<p class="small" data-frontier-outpost>${cityCommandText(`${payment[0]}維護費隨人口變動。駐軍消耗據點庫存的兵糧。`,`${payment[1]}維持費は人口に応じて変動し、駐屯軍は拠点の兵糧を消費します。`)}</p>`;
}
function cityCommandKey(city){return JSON.stringify([view.catalog.scenario_id??'',view.game.player,view.game.seed??'',city.id]);}
function cityCommandGroup(city){return cityCommandGroups.get(cityCommandKey(city))||'army';}
function selectCityCommandGroup(city,group,focus=false){
 if(!cityCommandOrder.includes(group))return;
 cityCommandGroups.set(cityCommandKey(city),group);
 for(const key of cityCommandOrder){
  const tab=$('#city-command-tab-'+key),panel=$('#city-command-panel-'+key),selected=key===group;
  if(tab){tab.setAttribute('aria-selected',String(selected));tab.tabIndex=selected?0:-1;}
  if(panel)panel.hidden=!selected;
 }
 if(focus)$('#city-command-tab-'+group)?.focus();
}
function bindCityCommandGroups(city){
 for(const key of cityCommandOrder){
  const tab=$('#city-command-tab-'+key);if(!tab)continue;
  tab.onclick=()=>selectCityCommandGroup(city,key);
  tab.onkeydown=event=>{
   if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'].includes(event.key))return;
   event.preventDefault();
   const index=cityCommandOrder.indexOf(key),step={ArrowLeft:-1,ArrowRight:1,ArrowUp:-1,ArrowDown:1}[event.key];
   const next=event.key==='Home'?0:event.key==='End'?cityCommandOrder.length-1:(index+step+cityCommandOrder.length)%cityCommandOrder.length;
   selectCityCommandGroup(city,cityCommandOrder[next],true);
  };
 }
}
function cityCommandTabs(city){
 const selected=cityCommandGroup(city),labels={city:['城政','都市'],army:['軍務','軍務'],warehouse:['倉庫','倉庫'],town:['設施','町']};
 return `<span id="city-command-label" class="visually-hidden">${cityCommandText('都市命令','都市の命令')}</span><div class="city-command-tabs" role="tablist" aria-orientation="horizontal" aria-labelledby="city-command-label">${cityCommandOrder.map(key=>`<button type="button" id="city-command-tab-${key}" data-city-command-group="${key}" role="tab" aria-controls="city-command-panel-${key}" aria-selected="${selected===key}" tabindex="${selected===key?'0':'-1'}"><span class="command-icon">${typeof GameOriginalUI!=='undefined'?GameOriginalUI.icon('command-'+key,{locale:GameI18n.locale,decorative:true}):''}</span>${cityCommandText(...labels[key])}</button>`).join('')}</div>`;
}
function cityCommandPanel(city,key,body){return `<div class="city-command-panel actions" id="city-command-panel-${key}" role="tabpanel" aria-labelledby="city-command-tab-${key}"${cityCommandGroup(city)===key?'':' hidden'}>${body}</div>`;}
function submitThreeVisit(number){
 const progress=view?.catalog?.three_visits;
 if(!progress?.can_visit||progress.next_visit!==number)return false;
 return command('three_visits',{visit:number});
}
function threeVisitsPanel(progress){
 const {completed_visits:completed,next_visit:next,can_visit:ready,reason}=progress;
 const status={
  wait_turn:['本旬已拜訪，下旬可再來。','今旬は訪ねました。次の旬に再訪できます。'],
  leader_unavailable:['劉備目前無法親自前往。','現在、劉備は自ら訪ねられません。'],
  city_full:['請先為諸葛亮騰出一個武將名額。','先に諸葛亮のために武将の空きを1名分確保してください。'],
  plan_ready:['請在「歷史抉擇」聽取隆中對。','「歴史の岐路」で隆中対を聞けます。'],
  zhuge_unavailable:['目前無法在隆中拜見諸葛亮。','現在、隆中で諸葛亮に会うことはできません。']
 }[view.catalog.history_choices?.some(row=>row.kind==='historical_arc_longzhong')?'plan_ready':reason];
 return `<p class="small" id="three-visits-status" data-three-visits-progress="${escapeHtml(completed)}"><strong>${cityCommandText(`三顧茅廬 ${completed}/3`,`三顧の礼 ${completed}/3`)}</strong>${status?`<br>${cityCommandText(...status)}`:''}</p>${next===null?'':`<button type="button" id="visit-zhuge-liang" aria-describedby="three-visits-status"${ready?'':' disabled'}>${cityCommandText(`第${next}次拜訪諸葛亮`,`諸葛亮を訪ねる（第${next}回）`)}</button>`}`;
}
function showLuzonProject(){
 const project=view?.catalog?.southern_mission;
 if(!project||busy)return;
 const t=cityCommandText,status={
  survey:['朱應、康泰正在出海。抵達後可選擇是否築城。','朱応と康泰は航海中です。到着すると築城を選べます。'],
  declined:['已決定暫不築城。','築城を見送りました。'],
  closed:['呂宋已有城池，築城計畫已結束。','ルソンにはすでに都市があるため、築城計画は終了しました。'],
  built:['呂宋築城已完成。','ルソンの築城が完了しました。'],
 };
 const title=GameI18n.locale==='ja'?'ルソンの築城計画':'呂宋築城計畫';
 const back=`<button data-cancel>${t('返回戰役','戦役に戻る')}</button>`;
 const sources=()=>project.sources?.map(id=>escapeHtml(cityName(id))).join('、')||t('目前沒有可調撥的城池','現在、補給できる都市がありません');
 const stock=()=>`<p>${t('調撥城池','補給元')} ${sources()}</p><p>${t('可用金','利用可能な金')} ${project.stocks.gold} · ${t('可用兵糧','利用可能な兵糧')} ${project.stocks.grain}</p>`;
 if(project.stage!=='offer'){
  let body=status[project.stage]?`<p>${t(...status[project.stage])}</p>`:'';
  if(project.stage==='sailing'){
   const {arrival,storm_days:delay,wind_days:days}=project.fleet;
   const turns=Math.max(0,arrival-view.game.turn);
   body=`<p>${t(`船隊載兵 ${project.troops} 人。航程 ${days+delay} 日，風暴延誤 ${delay} 日，約 ${turns} 旬後抵達。`,`船団の兵は ${project.troops} 人。航程 ${days+delay} 日、暴風による遅延 ${delay} 日、到着まで約 ${turns} 旬です。`)}</p>`;
  }else if(project.stage==='building'){
   const days=Math.ceil(360*project.minimum/project.troops);
   body=`<p>${t(`施工 ${project.worked}／${days} 日。島上有 ${project.troops} 名士兵。`,`施工 ${project.worked}／${days} 日。島に兵が ${project.troops} 人います。`)}</p>${project.paused?`<p role="status">${t('補給不足。金與兵糧齊備後續工。','補給不足です。金と兵糧がそろうと工事を再開します。')}</p>`:''}${stock()}`;
  }
  openDialog(title,body,back);
  return;
 }
 const portOptions=project.routes.map(route=>`<option value="${escapeHtml(route.port)}">${escapeHtml(cityName(route.port))}</option>`).join('');
 const max=project.available_troops;
 openDialog(title,`<p>${t(`至少派遣 ${project.minimum} 名士兵。可動員 ${max} 人（優先調用預備兵，其次為未出征駐軍）。`,`最低 ${project.minimum} 人の派遣が必要です。動員可能 ${max} 人。予備兵を優先し、次に待機中の守備兵を動員します。`)}</p>${stock()}<label>${t('出航港','出航港')} <select id="luzon-port">${portOptions}</select></label> <label>${t('派遣士兵','派遣する兵数')} <input id="luzon-troops" type="number" required min="${project.minimum}" max="${max}" value="${project.minimum}" step="1"></label><p id="luzon-estimate" aria-live="polite"></p>`,
  `${back}<button type="button" id="luzon-decline">${t('不築城','築城しない')}</button><button type="button" class="primary" id="luzon-confirm">${t('派遣築城船隊','築城船団を派遣')}</button>`);
 const troops=$('#luzon-troops'),port=$('#luzon-port'),confirm=$('#luzon-confirm');
 function quote(){
  const count=troops.valueAsNumber,route=project.routes.find(item=>item.port===port.value);
  const valid=troops.validity.valid&&Number.isSafeInteger(count)&&count>=project.minimum&&count<=max&&!!route;
  confirm.disabled=!valid||!project.can_order;
  if(!valid){$('#luzon-estimate').innerHTML=t('目前兵力不足或尚無可用出航港。','兵数が不足しているか、出航できる港がありません。');return;}
  const days=Math.ceil(360*project.minimum/count),gold=Math.ceil(count/1000),grain=Math.ceil(2*count/(view.catalog.grain_people_per_day??1000));
  const low=route.wind_days,high=low+route.storm_max;
  const windLabels={tailwind:['順風','追い風'],headwind:['逆風','向かい風'],calm:['平穩','平穏']};
  const winds=language=>route.winds.map(wind=>windLabels[wind][language]).join(' → ');
  // When only part of the possible delay is affordable, allow the actual
  // weather-dependent transaction to decide whether the stores suffice.
  confirm.disabled||=project.stocks.gold<low*gold||project.stocks.grain<low*grain;
  const range=rate=>low===high?String(low*rate):`${low*rate}–${high*rate}`;
  $('#luzon-estimate').innerHTML=t(
   `海路 ${route.path.map(cityName).join(' → ')}（${winds(0)}），約 ${range(1)} 日，季風與颱風只改變天數。出航需金 ${range(gold)}、兵糧 ${range(grain)}。抵達後施工 ${days} 日（${Math.ceil(days/10)} 旬），每旬調撥金 ${gold*10}、兵糧 ${grain*10}，末旬按實際日數結算。`,
   `航路 ${route.path.map(cityName).join(' → ')}（${winds(1)}）、約 ${range(1)} 日。季節風と台風は日数だけに影響します。出航費は金 ${range(gold)}、兵糧 ${range(grain)}。到着後の工事は ${days} 日（${Math.ceil(days/10)} 旬）。各旬に金 ${gold*10}、兵糧 ${grain*10} を補給し、最終旬は日割りです。`);
 }
 troops.oninput=port.onchange=quote;
 $('#luzon-decline').disabled=view.game.phase!=='city';
 $('#luzon-decline').onclick=async()=>{if(await command('southern_mission',{action:'decline'}))dialog.close();};
 confirm.onclick=async()=>{if(await command('southern_mission',{action:'build',port:port.value,troops:troops.valueAsNumber}))showLuzonProject();};
 quote();
}
function cityPortraitStats(city){
 const t=view.catalog,governor=t.treasury?.cities?.[city.id]?.governor;
 const population=t.city_development?.cities?.[city.id]?.population??view.game.extension?.city_development?.cities?.[city.id]?.population;
 const troops=city.roster.officer_ids.reduce((n,i)=>n+(view.game.officers[i]?.troops||0),0);
 const items=[
  [localCommandLabel(city.id,view.game.year,t.city_history?.[city.id],city.owner),governor!=null&&view.game.officers[governor]?escapeHtml(name(governor)):'—'],
  [battleText('人口','人口'),population?.toLocaleString('en-US')??'—'],
  [battleText('駐軍','駐屯兵'),troops.toLocaleString('en-US')]
 ];
 return `<dl class="court-stats">${items.map(([key,value])=>`<div><dt>${key}</dt><dd>${value}</dd></div>`).join('')}</dl>`;
}
function renderCity(){
 const game=view.game,city=game.cities[selectedCity],owned=city.owner===game.player;
 const available=city.roster.officer_ids.filter(i=>!officerUnavailable(i)),fighters=available.filter(i=>game.officers[i].troops>0);
 let noDepartureFood=false;
 if(owned&&fighters.length){
  if(view.catalog.travel_rules){
   const quotes=routeQuotes(),modes=routeModes();
   const routes=Object.values(game.cities).filter(isDepartureTarget).flatMap(target=>
    modes.map(mode=>travelQuote(city.id,target.id,mode,quotes)).filter(Boolean));
   noDepartureFood=fighters.every(id=>routes.every(quote=>city.grain<marchGrain([id],quote)));
  }else{
   noDepartureFood=fighters.every(id=>city.grain<legacyDepartureCost(game.officers[id].troops));
  }
 }
 const departUnavailable=!hasCommandBook('depart')||!fighters.length||noDepartureFood;
 const scale=view.catalog.city_profiles[city.id],income=view.catalog.city_income[city.id],naming=view.catalog.map_presentation.city_names[city.id],training=view.catalog.domestic?.cities?.[city.id]?.morale;
 const outpost=view.catalog.frontier_outposts?.[city.id];
 const visits=view.catalog.three_visits,showVisits=owned&&visits?.city===city.id;
 const expedition=view.catalog.southern_mission;
 const showExpedition=expedition&&(city.id===expedition.site||owned&&city.id===expedition.survey.port);
 const unavailable=`<p class="small city-command-unavailable">${cityCommandText('非本方城池，無法執行都市命令。','自勢力の都市ではないため、都市の命令は実行できません。')}</p>`;
 const panels={
  city:owned?`${showVisits?threeVisitsPanel(visits):''}${view.catalog.city_development?`<button id="city-development">${cityCommandText('城池開發','都市の開発')}</button>`:''}${view.catalog.facilities?`<button id="city-civic">${cityCommandText('設施整備與防災','施設整備・防災')}</button>`:''}${view.catalog.domestic?`<button id="city-domestic">${cityCommandText('勢力內政委任','勢力の内政担当')}</button>`:''}<button id="recruit-officer" ${(!hasCommandBook('recruit_officer')&&!hasCommandBook('persuade_officer'))||!available.length||cityOccupancy(city)>=capacity()||city.gold<60?'disabled':''}>招募 / 劝降</button>${view.catalog.civil_staff?'<button id="civil-staff">地方文吏</button>':''}`:unavailable,
  army:owned?`<div class="action-pair"><button id="allocate" class="primary" ${!hasCommandBook('allocate')||!city.roster.officer_ids.some(i=>!marching().has(i))?'disabled':''}>编兵</button><button id="depart"${departUnavailable?'':' class="primary"'}>${departUnavailable?cityCommandText('查看行軍路線','行軍経路を確認'):'出征'}</button></div>${GameCommandBooks.activeAllocation(view,city.id)?`<button id="continue-allocation">${cityCommandText('繼續上次配兵','前回の編制を続ける')}</button>`:''}<div class="action-pair"><button id="transfer" ${!hasCommandBook('transfer')||!available.length?'disabled':''}>调动武将</button><button id="recruit" ${!hasCommandBook('recruit')||city.gold<20||city.grain<(view.catalog.rules?.recruit_grain_per_100??30)?'disabled':''}>征募预备兵</button></div>`:unavailable,
  warehouse:owned?`${view.catalog.diplomacy?.targets.some(t=>t.trade?.some(q=>q.city===city.id))?`<button id="city-trade" aria-controls="dialog">${cityCommandText('友好貿易','友好交易')}</button>`:''}${view.catalog.treasury?`<button id="city-treasury">${cityCommandText('寶庫與賞賜','宝庫・褒美')}</button>`:''}${view.catalog.domestic?'<button id="city-logistics">前線支援</button>':''}`:unavailable,
  town:owned?view.catalog.facilities?`<button id="city-facilities">${cityCommandText('進入城內設施','町の施設へ')}</button>`:`<p class="small">${cityCommandText('本城的設施資料尚未提供。','この都市の施設情報は未登録です。')}</p>`:unavailable
 };
 $('#inspector').innerHTML=`<div class="inspector-heading"><h2>${escapeHtml(cityName(city.id))}</h2></div>
 <div class="court-city"><div class="owner">${factionIdentityHtml(city.owner,city.id)}</div><div class="city-brief">${cityPortraitStats(city)}
 <p class="small city-command-overview">${escapeHtml(cityTypeLabel(scale))}${Number.isFinite(training)?` · ${cityCommandText('訓練度','練度')} ${training}/100`:''}</p>
 <p class="small" data-city-occupancy="${cityOccupancy(city)}" data-city-capacity="${capacity()}">驻城 ${cityOccupancy(city)}/${capacity()}；每方出战上限10人。</p></div></div>
 ${outpost?frontierOutpostNote(outpost,city.owner):''}
 ${showExpedition?`<button type="button" id="luzon-project">${cityCommandText('呂宋築城計畫','ルソンの築城計画')}</button>`:''}
 <dl class="resources"><div class="resource-pair"><dt>資金</dt><dd>${city.gold}</dd></div><div class="resource-pair"><dt>兵糧</dt><dd>${city.grain}</dd></div><div class="resource-pair"><dt>預備兵</dt><dd>${city.reserves}</dd></div></dl>
 ${cityGrainWarning(city.id)||cityGrainWarning(Object.values(view.catalog.diplomacy?.grain_relief||{})[0]?.id,{showCity:true})}
 ${grainRecoveryNotice(city.id,{faction:true})||grainRecoveryNotice(city.id)}
 ${commandBookHint()}${owned?allocationCompatibilityNotice():''}
 <div class="city-information-entry">
 ${view.catalog.disaster_advice?`<button type="button" id="disaster-advice" aria-controls="dialog">${battleText('民政官 · 救災提案','民政官・救災の提案')} <b>${view.catalog.disaster_advice.items.length}</b></button>`:''}
 <div class="strategy-entry"><button type="button" id="strategy-open" aria-controls="dialog">軍議</button><button id="city-information">${cityCommandText('都市情報','都市情報')}</button></div></div>
 <div class="court-orders">${cityCommandTabs(city)}
 <button type="button" id="court-diplomacy" aria-controls="dialog" disabled>${cityCommandText('外交','外交')}</button>
 <button type="button" id="court-supply" aria-controls="dialog" ${owned&&view.catalog.domestic?'':'disabled'}>${cityCommandText('支援','支援')}</button>
 </div>${cityCommandOrder.map(key=>cityCommandPanel(city,key,panels[key]||`<p class="small">${cityCommandText('目前沒有可用命令。','現在、利用できる命令はありません。')}</p>`)).join('')}
 <details class="city-roster-summary"><summary>${cityCommandText(`武將名冊（${city.roster.officer_ids.length}人）`,`武将一覧（${city.roster.officer_ids.length}人）`)}</summary><ul class="city-roster-list">${city.roster.officer_ids.map(id=>`<li><button type="button" id="city-roster-${escapeHtml(id)}" data-city-roster-officer="${escapeHtml(id)}"><span class="officer-identity">${portraitHtml(id)}<span>${escapeHtml(name(id))} ${ageLabel(view.game.officers[id].age)}${marching().has(id)?'（在途）':''}</span></span><span>${view.game.officers[id].troops}${cityCommandText('兵','兵')}</span></button></li>`).join('')||`<li>${cityCommandText('暫無駐軍','駐屯する武将はいません')}</li>`}</ul></details>
 <details class="city-background"><summary><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">城池背景與收入</span><span data-locale-only="ja" data-l10n-native="ja">都市の背景・収入</span></summary>
 ${city.owner!=='neutral'?`<p class="small faction-total">${escapeHtml(faction(city.owner))}合计：${resourceSummary(city.owner,null)}</p>`:''}
 ${naming?.detail?`<p class="small city-name-detail">${escapeHtml(naming.detail)}</p>`:''}
 <p class="small city-scale">${scale&&income?`${escapeHtml(cityTypeLabel(scale))} · ${city.owner==='neutral'?(view.catalog.city_history?.[city.id]?.authority_184?.owner==='neutral'?cityCommandText('本地自理，未向勢力繳納。','現地管理のため勢力への納入なし。'):'无主城暂无月收入'):`每月金${income.gold} / ${foodIncome(city.id,income)} / 预备兵${income.reserves}`}`:'本城资源资料待载入。'}</p>
 ${cityEconomyNote(scale)}</details><div class="city-command-footer actions" id="city-command-footer">${owned?'':'<button id="home">返回本城</button>'}<button id="end-turn">${cityCommandText('下一旬','次の旬へ')}</button></div>`;
 if(game.extension?.observer_control?.includes(game.player)){
  $('#inspector').insertAdjacentHTML('afterbegin',`<div class="observer-return"><strong>${escapeHtml(faction(game.player))}</strong>
   <button id="observer-return">${battleText('交還 AI，返回觀戰','AIに任せて観戦に戻る')}</button></div>`);
  $('#observer-return').onclick=()=>command('observer_control',{faction:'observer'});
 }
 bindCityCommandGroups(city);
 if($('#city-trade'))$('#city-trade').onclick=()=>diplomacyInterface()?.open({tradeCity:city.id});
 if($('#disaster-advice'))$('#disaster-advice').onclick=showDisasterAdvice;
 bindCityGrainWarning($('#inspector'));
 const visitButton=showVisits&&$('#visit-zhuge-liang');
 if(visitButton)visitButton.onclick=()=>submitThreeVisit(visits.next_visit);
 if(showExpedition)$('#luzon-project').onclick=showLuzonProject;
 $('#city-information').onclick=()=>showCityInformation(city.id);
 for(const id of city.roster.officer_ids){const button=$('#city-roster-'+id);if(button)button.onclick=()=>showPerson(id,{fromList:true});}
 if(owned){$('#allocate').onclick=()=>allocate(city);if($('#continue-allocation'))$('#continue-allocation').onclick=()=>{const flow=GameCommandBooks.activeAllocation(view,city.id);if(flow)allocate(city,null,flow.id);};$('#depart').onclick=()=>beginMapAction('depart',city);$('#recruit').onclick=()=>{openDialog('征募预备兵',`<p>花费20金钱、${view.catalog.rules?.recruit_grain_per_100??30}粮食，征募100名预备兵。</p>${commandBookHint('recruit')}`,'<button data-cancel>取消</button><button id="confirm-recruit" class="primary">确认征募</button>');$('#confirm-recruit').disabled=!hasCommandBook('recruit');$('#confirm-recruit').onclick=async()=>{if(!hasCommandBook('recruit'))return notice(commandBookReason('recruit'),true);if(await command('recruit',{city:city.id,allocation_flow:true})){const flow=GameCommandBooks.activeAllocation(view,city.id);allocate(view.game.cities[city.id],null,flow?.id??null);}};};}
 else $('#home').onclick=()=>{selectedCity=Object.values(game.cities).find(c=>c.owner===game.player)?.id||selectedCity;render();};
 if($('#recruit-officer'))$('#recruit-officer').onclick=()=>beginMapAction('recruit',city);
 if($('#transfer'))$('#transfer').onclick=()=>transferCity(city);
 if(view.catalog.civil_staff&&$('#civil-staff'))$('#civil-staff').onclick=()=>showCivilStaff(city.id);
 const strategyButton=$('#strategy-open');
 if(strategyButton)strategyButton.onclick=()=>openCouncilAt(city.id);
 if($('#city-domestic'))$('#city-domestic').onclick=()=>delegationInterface()?.open(city.id,'domestic');
 const logistics=$('#city-logistics'),supply=$('#court-supply'),diplomacy=$('#court-diplomacy');
 if(logistics)logistics.onclick=()=>delegationInterface()?.open(city.id,'logistics');
 supply.onclick=()=>logistics?.click();
 const entry=$('#faction-diplomacy');
 diplomacy.disabled=!entry||entry.disabled;
 diplomacy.onclick=()=>entry?.click();
 if($('#city-treasury'))$('#city-treasury').onclick=()=>treasuryInterface()?.open(city.id);
 if($('#city-facilities'))$('#city-facilities').onclick=()=>facilitiesInterface()?.open(city.id);
 if($('#city-development'))$('#city-development').onclick=()=>cityDevelopmentInterface()?.open(city.id);
 if($('#city-civic'))$('#city-civic').onclick=()=>facilitiesInterface()?.open(city.id,{section:'civic'});
 if(view.catalog.history_choices?.length){
  const button=document.createElement('button');
  button.id='history-decide';
  button.innerHTML=battleText('歷史抉擇','歴史の岐路')+' · '+view.catalog.history_choices.length;
  button.onclick=showHistoryChoices;
  $('#end-turn').before(button);
 }
 $('#end-turn').onclick=()=>command('end_turn');
 // City-only map navigation also replaces the inspector. Keep its live faction
 // ledger here rather than relying on the outer full-campaign render.
 if(Array.isArray(view.catalog.factions))$('#city-command-footer').insertAdjacentHTML('beforebegin',factionLedger());
 if(typeof tutorial!=='undefined')tutorial?.observe(view);
}
function allocate(city,preferred=null,flow=null){
 if(typeof GameCommandBooks==='undefined'||!GameCommandBooks.allocationSupported(view))return openDialog('编兵',allocationCompatibilityNotice(),'<button data-cancel>返回战役</button>');
 const ids=sortedOfficers(city.roster.officer_ids.filter(i=>!marching().has(i)));
 if(!ids.length)return notice('本城武将均在行军。');
 let selected=ids.includes(preferred)?preferred:ids[0],submitting=false;
 const original=new Map(ids.map(id=>[id,view.game.officers[id].troops])),draft=new Map(original),reserve=city.reserves;
 const options={kind:'allocate',locale:GameI18n.locale,city:city.id,flow};
 const balance=()=>reserve+ids.reduce((sum,id)=>sum+original.get(id)-draft.get(id),0);
 const maximum=()=>Math.min(view.catalog.rules?.officer_troop_capacity??1000,draft.get(selected)+balance());
 const changes=()=>ids.filter(id=>draft.get(id)!==original.get(id)).map(officer=>({officer,troops:draft.get(officer)}));
 const generation=openDialog('编兵',`<p>${cityCommandText('本城預備兵 '+reserve,'都市の予備兵 '+reserve)}</p><p class="small">${cityCommandText('下一位與切換武將只保存本頁草稿，不消耗命令書。最後確認才整批提交；取消關閉會捨棄未提交的草稿。','次の武将・武将の切替は画面内の下書きのみ保存し、命令書を消費しません。最後の確定で一括反映し、閉じると未確定の下書きは破棄されます。')}</p><p class="small">${flow?cityCommandText('本次流程已付費，整批確認不再扣命令書。','この編制は支払済みです。一括確定に追加の命令書は不要です。'):cityCommandText('整批有效確認只使用1本命令書。關閉後重新開始另計1本。','有効な一括確定で命令書1枚を使用します。終了後の新規編制は再び1枚です。')}</p>${GameCommandBooks.html(view,options)}<label class="field" for="allocation-officer">武将<select id="allocation-officer">${ids.map(i=>`<option value="${i}" ${i===selected?'selected':''}>${escapeHtml(officerChoiceText(i))}</option>`).join('')}</select></label><p class="small officer-choice-summary" id="allocation-officer-summary"></p><div class="allocation-value"><label class="field" for="allocation-troops">目标兵力<input id="allocation-troops" type="number" min="0" max="${maximum()}" step="1" value="${draft.get(selected)}"></label><button type="button" id="allocation-max">最大值</button></div><p class="small" id="allocation-preview"></p><p class="small" id="allocation-draft-status" role="status"></p>`, `<button data-cancel>${flow?cityCommandText('完成配兵','編制を終了'):'取消'}</button><button type="button" id="allocation-next" ${ids.length<2?'disabled':''}>${cityCommandText('下一位武將','次の武将')}</button><button id="confirm-allocation" class="primary">确认编兵</button>`,{allocation:{city:city.id,flow}});
 const input=$('#allocation-troops'),select=$('#allocation-officer');
 const preview=(fillMaximum=false)=>{
  input.max=String(maximum());if(fillMaximum===true)input.value=input.max;
  const n=clampNumberInput(input);if(n!==null)draft.set(selected,n);
  $('#allocation-officer-summary').textContent=officerChoiceText(selected);
  const pending=changes();
  $('#confirm-allocation').disabled=submitting||n===null||!pending.length||!GameCommandBooks.can(view,'allocate',options);
  $('#allocation-next').disabled=submitting||ids.length<2;select.disabled=submitting;input.disabled=submitting;$('#allocation-max').disabled=submitting;
  $('#allocation-preview').textContent=n===null?'':`确认后本城预备兵 ${balance()}。`;
  $('#allocation-draft-status').innerHTML=cityCommandText('草稿已調整 '+pending.length+'名；尚未提交。','変更した下書き '+pending.length+'人・未確定。');
 };
 const remember=()=>{input.max=String(maximum());draft.set(selected,clampNumberInput(input,true));};
 const switchOfficer=id=>{
  if(submitting){select.value=String(selected);return;}
  remember();selected=id;select.value=String(id);input.value=String(draft.get(id));preview();input.focus?.();input.select?.();
 };
 select.onchange=()=>switchOfficer(GameOfficerChoices.ref(select.value));bindNumberInput(input,preview);preview();
 $('#allocation-max').onclick=()=>{if(!submitting)preview(true);};
 $('#allocation-next').onclick=()=>{if(ids.length>1)switchOfficer(ids[(ids.indexOf(selected)+1)%ids.length]);};
 $('#confirm-allocation').onclick=async()=>{
  if(submitting)return;remember();preview();const allocations=changes();if(!allocations.length)return;
  if(!GameCommandBooks.can(view,'allocate',options))return notice(GameCommandBooks.reason(view,'allocate',GameI18n.locale,options),true);
  submitting=true;preview();
  try{
   if(await command('allocate',{city:city.id,allocations,flow})){
    const current=GameCommandBooks.activeAllocation(view,city.id);
    if(!dialog.open||generation!==dialogGeneration){queueAllocationClose(current?{city:city.id,flow:current.id}:null);return;}
    allocate(view.game.cities[city.id],selected,current?.id??null);
   }
  }finally{
   submitting=false;if(dialog.open&&generation===dialogGeneration)preview();
  }
 };
}

function departureLimit(id){
 return view.catalog.allied_attacks?.[id]?.remaining??view.catalog.rules.battle_officers_per_side;
}
function alliedAttackNote(id){
 const row=view.catalog.allied_attacks?.[id];
 if(!row)return '';
 const ally=faction(row.faction),cap=view.catalog.rules.battle_officers_per_side;
 const waiting=view.game.extension?.travel?.marches?.some(march=>march.target===id&&march.owner===row.faction&&march.reason==='allied_support_window');
 return battleText(
  `${waiting?GameI18n.t(ally,'zh-Hant')+'已抵達，正在等待援軍。':'與'+GameI18n.t(ally,'zh-Hant')+'聯合出征。'}聯軍已有${row.committed}/${cap}名武將，可增派${row.remaining}名。`,
  `${waiting?GameI18n.t(ally,'ja')+'は到着し、援軍を待っています。':GameI18n.t(ally,'ja')+'と共同出陣します。'}連合軍は${row.committed}/${cap}名で、あと${row.remaining}名派遣できます。`);
}
function actionTargetCities(kind,city){
 if(kind==='depart'){
  const modes=view.catalog.travel_hazards?routeModes():null,quotes=modes?routeQuotes():null;
  return Object.values(view.game.cities).filter(c=>isDepartureTarget(c)&&departureLimit(c.id)>0&&(modes
   ?modes.some(mode=>travelQuote(city.id,c.id,mode,quotes))
   :view.catalog.links.some(e=>e.includes(city.id)&&e.includes(c.id)))).map(c=>c.id);
 }
 const free=new Set((view.catalog.recruitable?.[city.id]||[]).map(i=>view.game.extension.free_locations[i]));
 const enemy=new Set(view.catalog.persuadable?.[city.id]||[]);
 return Object.values(view.game.cities).filter(c=>free.has(c.id)||c.roster.officer_ids.some(i=>enemy.has(i))).map(c=>c.id);
}
function isDepartureTarget(city){
 const player=view.game.player;
 const truces=view.game.extension?.diplomacy?.truce;
 return !!city&&city.owner!==player&&!truces?.[[player,city.owner].sort().join('|')]&&!view.catalog.non_aggression?.some(pair=>pair.includes(player)&&pair.includes(city.owner));
}
function rejectDepartureTarget(){
 return notice(GameI18n.locale==='ja'?'この都市には出陣できません。':'目前不能向這座城出征。',true);
}
function beginMapAction(kind,city){
 if(busy||view.game?.phase!=='city'||city.owner!==view.game.player)return;
 if(kind==='recruit'){
  const commandKind=hasCommandBook('recruit_officer')?'recruit_officer':'persuade_officer';
  if(!hasCommandBook(commandKind))return notice(commandBookReason(commandKind),true);
 }
 const targets=actionTargetCities(kind,city);
 if(kind==='recruit'&&!targets.length)return notice('附近暂无可招募的在野武将或可劝降的敌将。可在“人物库”查看年代与配置。');
 if(kind==='recruit'&&targets.length===1&&targets[0]===city.id){mapAction=null;notice();recruitOfficer(city,city.id);GameI18n.apply();return;}
 mapAction={kind,source:city.id,targets,revision:view.revision};notice();renderMap();GameI18n.apply();
 const stage=$('.march-map-board')||$('#stage'),rect=stage.getBoundingClientRect();
 if(rect.top<0||rect.bottom>window.innerHeight)stage.scrollIntoView({block:'center'});
 (document.querySelector('.city-hit.action-target')||$('#city-jump'))?.focus({preventScroll:true});
}
function cancelMapAction(){mapAction=null;notice();renderMap();GameI18n.apply();}
function finishMapAction(id,focusPreview=false){
 const choice=mapAction,city=view.game.cities[choice.source];
 if(choice.kind==='depart')return inspectMapMarch(id,focusPreview);
 if(!actionTargetCities(choice.kind,city).includes(id))return notice('请选择高亮的可操作城池。',true);
 mapAction=null;notice();renderMap();
 recruitOfficer(city,id);
 GameI18n.apply();
}
async function inspectMapMarch(id,focusPreview){
 const choice=mapAction;
 if(choice?.kind!=='depart'||!view.game.cities[id])return;
 const selection={id,state:'loading',result:null};
 choice.selection=selection;
 renderMapMarchPreview();
 if(focusPreview)$('#map-march-heading')?.focus({preventScroll:true});
 const current=()=>mapAction===choice&&choice.selection===selection&&view.revision===choice.revision;
 try{
  const query=new URLSearchParams({source:choice.source,target:id,revision:choice.revision});
  const result=await request('/api/march-preview?'+query);
  if(!current())return;
  if(result.source!==choice.source||result.target!==id||result.revision!==choice.revision)throw Error('Unexpected route reply');
  selection.state='ready';
  selection.result=result;
 }catch{
  if(!current())return;
  selection.state='error';
 }
 renderMapMarchPreview();
 if(selection.state==='ready')focusMapMarchRoutes();
}
function mapMarchPath(path){
 return path.map(id=>escapeHtml(cityName(id))).join(' → ');
}
function mapMarchKey(kind,segments){
 return segments?.length?`<span data-march-key="${kind}" aria-hidden="true"></span>`:'';
}
function mapMarchArrowMarker(id){
 return `<marker id="${escapeHtml(id)}" viewBox="0 0 12 12" refX="6" refY="6" markerWidth="4.5" markerHeight="4.5" orient="auto"><path d="M1 1L11 6L1 11L3 6Z" fill="#fff" stroke="#17232e" stroke-width="1.4" stroke-linejoin="round"/></marker>`;
}
function renderMapMarchRoutes(result,layer=$('#map-march-routes'),arrowId='map-march-arrow'){
 if(!layer)return;
 const survey=globalThis.GameMapRegistration?.gis;
 const project=r=>survey&&r?.segments?{...r,segments:survey.segments(r.segments)}:r;
 const options=(result?.options||[]).map(project),supplyDetour=project(result?.supplyDetour);
 const primaryKind=result?.supplyShortage?'supply-shortage':'available';
 const detourSegments=supplyDetour?.segments||[];
 const detourPaths=new Set(detourSegments.map(segment=>segment.d));
 const sharedPaths=new Set(options.flatMap(({segments=[]})=>segments.filter(segment=>detourPaths.has(segment.d)).map(segment=>segment.d)));
 const detourDirections=new Set(detourSegments.filter(segment=>segment.one_way).map(segment=>segment.d));
 const groups=[
  ['restricted',result?.restrictions?.filter(row=>row.reason==='one_way').map(project)||[]],
  ['detour',result?.detour?[project(result.detour)]:[]],
  [primaryKind,options],
  ['supply-detour',supplyDetour?[supplyDetour]:[]],
 ];
 const shapes=[],projected=new Map();
 for(const [kind,routes] of groups){
  // Keep restrictions, supply alternatives and one-way marks independent.
  const drawn=new Set(),land=new Set();
  for(const {segments=[]} of routes)for(const segment of segments){
   if(!segment.d||drawn.has(segment.d))continue;
   drawn.add(segment.d);
   const chart=globalThis.GameMapRegistration,key=segment.to+':'+segment.d;
   if(!projected.has(key))projected.set(key,segment.surveyed?segment.d:chart?.path(segment.d,segment.to)??segment.d);
   const full=projected.get(key);
   const line=segment.mode==='land'&&!segment.one_way?chart?.uniqueSegments?.(full,land)??full:full;
   if(!line)continue;
   const d=escapeHtml(line),from=escapeHtml(segment.from),to=escapeHtml(segment.to);
   const shared=sharedPaths.has(segment.d)&&(kind===primaryKind||kind==='supply-detour');
   const onTop=shared&&kind==='supply-detour';
   const directed=segment.one_way&&!(shared&&kind===primaryKind&&detourDirections.has(segment.d));
   const bed=onTop?'':`<path class="map-march-line-bed" d="${d}"/>`;
   shapes.push(`<g data-march-map-kind="${kind}" data-route-id="${escapeHtml(segment.route_id)}" data-from="${from}" data-to="${to}"${shared?' data-march-shared':''}${directed?' data-march-directed':''}>
    ${bed}<path class="map-march-line" d="${d}"/>
   </g>`);
  }
 }
 layer.innerHTML=shapes.join('');
 for(const directed of layer.querySelectorAll('[data-march-directed]')){
  const line=directed.querySelector('.map-march-line'),length=line.getTotalLength();
  if(length<=0)continue;
  const count=Math.min(4,Math.ceil(length/170)),arrows=[];
  for(let index=0;index<count;index++){
   const position=length*(index+0.5)/count,delta=Math.min(2,length/4);
   const tail=line.getPointAtLength(position-delta),tip=line.getPointAtLength(position+delta);
   arrows.push(`<path class="map-march-arrow" data-march-one-way data-from="${escapeHtml(directed.dataset.from)}" data-to="${escapeHtml(directed.dataset.to)}" d="M${tail.x} ${tail.y}L${tip.x} ${tip.y}" marker-end="url(#${escapeHtml(arrowId)})"/>`);
  }
  directed.insertAdjacentHTML('beforeend',arrows.join(''));
 }
}
function renderTransferSupplyMap(host,result){
 if(!host)return;
 const {catalog}=view;
 const campaignWorld=catalog.world||{x:0,y:0,width:1352,height:1024,background:catalog.map_presentation.background};
 const extent=globalThis.GameMapExtent,world=extent?.world(campaignWorld)??campaignWorld;
 const base=mapBackgroundHref(world.background),background=extent?.active?extent.asset():globalThis.GameMapTerrain?.controller?.resolve(base)??base;
 const arrowId='transfer-supply-map-arrow';
 const primary=result.options[0]?.path||[],endpoints=new Set([primary[0],primary.at(-1)]);
 const routeCities=new Set([...primary,...(result.supplyDetour.path||[])]);
 const cities=catalog.cities.filter(city=>routeCities.has(city.id)).map(city=>({id:city.id,position:cityPoint(city)}));
 const pins=cities.map(({id,position:[x,y]})=>`<circle data-transfer-supply-city="${escapeHtml(id)}" cx="${x}" cy="${y}" r="${endpoints.has(id)?6:4}"><title>${escapeHtml(cityName(id))}</title></circle>`).join('');
 const worldX=world.x??0,worldY=world.y??0;
 host.innerHTML=`<svg data-transfer-supply-svg aria-hidden="true" focusable="false" viewBox="${worldX} ${worldY} ${world.width} ${world.height}">
  <defs>${mapMarchArrowMarker(arrowId)}</defs>
  <image href="${escapeHtml(background)}" x="${worldX}" y="${worldY}" width="${world.width}" height="${world.height}"/>
  <g data-transfer-supply-layer></g><g class="transfer-supply-pins">${pins}</g>
 </svg>`;
 const svg=host.querySelector('[data-transfer-supply-svg]'),layer=svg.querySelector('[data-transfer-supply-layer]');
 renderMapMarchRoutes(result,layer,arrowId);
 if(!layer.firstElementChild){host.replaceChildren();return;}
 const bounds=layer.getBBox();
 const left=Math.min(bounds.x,...cities.map(city=>city.position[0]));
 const right=Math.max(bounds.x+bounds.width,...cities.map(city=>city.position[0]));
 const top=Math.min(bounds.y,...cities.map(city=>city.position[1]));
 const bottom=Math.max(bounds.y+bounds.height,...cities.map(city=>city.position[1]));
 const width=right-left,height=bottom-top,padding=Math.max(22,Math.max(width,height)*0.1);
 const boxHeight=height+2*padding,boxWidth=Math.max(width+2*padding,boxHeight*1.7);
 svg.setAttribute('viewBox',`${(left+right-boxWidth)/2} ${top-padding} ${boxWidth} ${boxHeight}`);
}

function focusMapMarchRoutes(){
 const layer=$('#map-march-routes');
 if(!layer?.firstElementChild||!mapNavigation||mapCamera.zoom<=1)return;
 mapNavigation.resize();
 const bounds=layer.getBBox(),box=$('#world-map').viewBox.baseVal;
 const padding=Math.min(box.width,box.height)*0.08;
 if(bounds.x>=box.x+padding&&bounds.y>=box.y+padding&&
    bounds.x+bounds.width<=box.x+box.width-padding&&bounds.y+bounds.height<=box.y+box.height-padding)return;
 const zoom=mapCamera.zoom*Math.min(1,box.width/(bounds.width+padding*2),box.height/(bounds.height+padding*2));
 mapNavigation.focus(bounds.x+bounds.width/2,bounds.y+bounds.height/2,zoom);
}
function mapMarchMode(quote){
 if(typeof namedRoutes!=="undefined"&&namedRoutes[quote.mode])return battleText(...namedRoutes[quote.mode]);
 if(quote.mode==='explore')return battleText('探索未知航路','未発見の航路を探索');
 if(quote.mode==='special')return battleText('險道','間道');
 const labels={land:['陸路','陸路'],river:['內河水路','内陸水路'],sea:['海路','海路']};
 const modes=quote.modes||[quote.mode],words=modes.map(mode=>labels[mode]).filter(Boolean);
 return words.length?battleText(words.map(word=>word[0]).join('＋'),words.map(word=>word[1]).join('＋')):battleText('行軍','行軍');
}
function mapMarchRestriction(row){
 const names=locale=>ids=>ids.map(id=>GameI18n.t(cityName(id),locale)).join(' → ');
 const tc=names('zh-Hant'),ja=names('ja');
 const date=row.date?`${row.date[0]}年${row.date[1]}月`:'';
 const phrasing={
  one_way:()=>battleText(`單向通行（僅限 ${tc([row.from,row.to])}）`,`一方通行（${ja([row.from,row.to])} のみ）`),
  garrison:()=>battleText(`關隘封鎖 · 剩 ${row.turns} 旬`,`関所封鎖・残り ${row.turns} 旬`),
  tsunami:()=>battleText(waterClosure(row,false),waterClosure(row,true)),
  lake:()=>battleText(waterClosure(row,false),waterClosure(row,true)),
  earthquake:()=>battleText(earthquakeTime(row.date,row.turns,false),earthquakeTime(row.date,row.turns,true)),
  closed:()=>date?battleText(`目前封閉，預計 ${date} 開放。`,`現在は通行止めです。${date}に再開予定です。`):battleText('目前封閉，無法通行。','現在は通行止めです。'),
  not_yet_open:()=>battleText(`尚未開通，預計 ${date} 開放。`,`まだ開通していません。${date}に開通予定です。`),
  river_frozen:()=>battleText('河段完全冰封，改走可通行的路線，或等解凍。','河川が全面結氷しています。通行可能な経路を使うか、解氷を待ちます。'),
  foreign_territory:()=>battleText(`途經 ${tc(row.via)} 轄區，沒有通行權，無法借道。`,`${ja(row.via)} の領内を通るには通行許可が必要です。`),
  requires_stop:()=>battleText(`必須在 ${tc(row.via||[])} 停靠，不能直接通行。`,`${ja(row.via||[])} を経由するため、直行できません。`)
 };
 return phrasing[row.reason]?`<li data-march-reason="${escapeHtml(row.reason)}">${mapMarchKey('restricted',row.segments)}${mapMarchMode(row)} · ${phrasing[row.reason]()}</li>`:'';
}
function citySortiesLeft(id){
 const books=view.catalog.command_books;
 return Math.max(0,(books?.city_departure_limit??9)-(books?.city_departures?.[id]??0));
}
function citySortieLimitText(){
 return battleText('本城本旬的出陣名額已用完。','この都市は今旬の出陣枠を使い切りました。');
}
function mapDepartureBlock(city,id){
 if(!citySortiesLeft(city.id))return citySortieLimitText();
 if(departureLimit(id)===0)return battleText('聯軍攻方名額已滿。','連合軍の攻撃側に空きがありません。');
 if(!hasCommandBook('depart'))return battleText('命令書不足，無法出征。','出陣に必要な命令書がありません。');
 const fighters=city.roster.officer_ids.filter(i=>!officerUnavailable(i,{troops:true}));
 if(!fighters.length)return battleText('本城沒有可出征的帶兵武將。','この都市に出陣できる部隊がいません。');
 if(!actionTargetCities('depart',city).includes(id))return battleText('正在準備出征資料。','出陣に必要な経路情報を準備しています。');
 if(fighters.every(i=>city.grain<departureBudget(city,id,[i])))return battleText('本城的兵糧不足，無法出征。','出陣に必要な兵糧が不足しています。');
 return '';
}
function continueMapDeparture(){
 const choice=mapAction,selection=choice?.selection;
 if(busy||choice?.kind!=='depart'||choice.revision!==view.revision||selection?.result?.status!=='available')return;
 const source=view.game.cities[choice.source];
 if(mapDepartureBlock(source,selection.id))return;
 mapAction=null;notice();renderMap();
 departure(source,selection.id);
 GameI18n.apply();
}
function renderMapMarchPreview(){
 const pane=$('#map-march-preview'),selection=mapAction?.selection;
 if(!pane||!selection)return;
 const {id,state,result}=selection,source=view.game.cities[mapAction.source];
 const jump=$('#city-jump');
 if(jump)jump.value=id;
 $('#world-map .march-preview-target')?.classList.remove('march-preview-target');
 $(`#world-map [data-city="${id}"]`)?.classList.add('march-preview-target');
 pane.hidden=false;pane.dataset.state=state;pane.dataset.target=id;
 renderMapMarchRoutes(result);
 const titles={
  available:()=>battleText('可出征路線','出陣に使える経路'),
  own_city:()=>battleText('目的地為本方城池，請使用調動武將。','自勢力の都市です。武将の移動を使います。'),
  non_aggression:()=>battleText('同盟或停戰期間，不能向此城出征。','同盟・停戦中のため、この都市には出陣できません。'),
  no_direct_route:()=>battleText('目前沒有可直達此城的出征路線。','この都市へ直接出陣できる経路はありません。'),
  same_city:()=>battleText('出發地與目的地相同。','出発地と同じ都市です。別の都市を選んでください。')
 };
 const option=row=>`<li data-march-option="${escapeHtml(row.mode)}"><strong>${mapMarchKey('available',row.segments)}${mapMarchMode(row)} · ${escapeHtml(row.days)}日</strong><span class="map-march-path">${mapMarchPath(row.path)}</span>${plateauRisk(row)}</li>`;
 const detour=result?.detour;
 const detourHeading=detour?.kind==='transfer'?battleText('調動武將的替代路線','武将の移動に使える迂回路'):battleText('經本方城池分段出征','自勢力の都市を経由する出陣案');
 const detourNote=detour?.kind==='staged_attack'?battleText(
  `先調動武將至${GameI18n.t(cityName(detour.via),'zh-Hant')}，抵達後另下出征命令。日數為目前估算。`,
  `${GameI18n.t(cityName(detour.via),'ja')}へ武将を移動させ、到着後に出陣命令を出します。日数は現在の概算です。`):'';
 const block=result?.status==='available'?mapDepartureBlock(source,id):'';
 const allied=result?.status==='available'?alliedAttackNote(id):'';
 const detail=result?`<p class="map-march-status" data-march-status="${escapeHtml(result.status)}">${titles[result.status]?.()||''}</p>
  ${result.options.length?`<ul class="map-march-options">${result.options.map(option).join('')}</ul>`:''}
  ${result.restrictions.length?`<ul class="map-march-restrictions">${result.restrictions.map(mapMarchRestriction).join('')}</ul>`:''}
  ${detour?`<div data-march-detour="${escapeHtml(detour.kind)}"><strong>${mapMarchKey('detour',detour.segments)}${detourHeading} · ${escapeHtml(detour.days)}日</strong><span class="map-march-path">${mapMarchMode(detour)} · ${mapMarchPath(detour.path)}</span>${detourNote?`<span class="map-march-note">${detourNote}</span>`:''}</div>`:''}
  ${result.status==='own_city'&&!result.options.length&&!detour?`<p class="map-march-note">${battleText('目前沒有可調動武將的路線。','現在は武将の移動に使える経路がありません。')}</p>`:''}
  ${allied?`<p class="map-march-note" data-allied-attack>${allied}</p>`:''}
  ${block?`<p class="map-march-note">${block}</p>`:''}`
  :state==='loading'?battleText('正在計算行軍路線…','行軍経路を計算しています…'):battleText('無法讀取行軍路線。請重新選擇目的地。','行軍経路を取得できませんでした。行き先を選び直してください。');
 const heading=$('#map-march-heading'),content=$('#map-march-detail'),next=$('#continue-map-departure');
 const previousScroll=state==='loading'?0:content.scrollTop;
 heading.innerHTML=mapMarchPath([source.id,id]);
 content.innerHTML=detail;
 content.scrollTop=previousScroll;
 next.parentElement.hidden=result?.status!=='available';
 next.disabled=next.parentElement.hidden||!!block||busy;
 next.onclick=continueMapDeparture;
}
function marchStatusHtml(row){
 const s=row.supply,arrived=s?(s.route_days??s.elapsed_days??0)>=row.quote.days:row.arrival_turn<=view.game.turn,
  message=s?.winter?.blocked?['河段冰封，等待解凍，仍每日耗糧','河川が結氷中。解氷を待ち、兵糧は毎日消費']:row.reason==='allied_rendezvous'?['已抵達，等待盟軍會合','到着済み・同盟軍との合流待ち']:row.reason==='allied_support_window'?['已抵達，等待援軍','到着済み・援軍待ち']:row.status==='returning'||row.returning||row.retreating||s?.retreat_requested?['撤退返程中','撤退・帰還中']:s?.waiting?['等待補給／接收','補給・受け入れ待ち']:arrived?['已抵達，等待處理','到着済み・処理待ち']:[`預計還需${Math.max(1,row.arrival_turn-view.game.turn)}旬`,`到着まで推定${Math.max(1,row.arrival_turn-view.game.turn)}旬`];
 const weather=view.catalog.weather?.marches?.[row.id],expected=weather?.expected?.join('/')??'—';
 const remaining=weather?Number((weather.remaining_work/view.catalog.weather.work_per_day).toFixed(1)):0;
 const detail=weather?'<br>'+battleText(
  `按目前天氣預計 ${expected} 抵達 · 剩餘平時路程 ${remaining} 日 · 下段缺糧 ${weather.shortage}`,
  `現在の天候での到着見込み ${expected}・平時換算で残り ${remaining} 日・次の区間の兵糧不足 ${weather.shortage}`)+
  (weather.alternative?'<br>'+battleText('可行陸路','利用可能な陸路')+' '+mapMarchPath(weather.alternative):''):'';
 return `<span data-march-status><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">${message[0]}</span><span data-locale-only="ja" data-l10n-native="ja" hidden>${message[1]}</span></span>${detail}`;
}
function marchPositionHtml(row){
 if(!row?.quote||typeof GameMarchSupply.position!=='function')return '';
 const travelled=row.supply?.winter?row.supply.winter.work/view.catalog.weather.work_per_day:row.supply?.route_days??row.supply?.elapsed_days??0,
  progress=GameMarchSupply.position(row.quote,travelled),
  next=GameMarchSupply.nextStop(row.quote,row.supply?.route_days??0,view.game.cities,row.owner),
  place=progress.city?escapeHtml(cityName(progress.city)):progress.from&&progress.to?`${escapeHtml(cityName(progress.from))} → ${escapeHtml(cityName(progress.to))}（${Number(progress.progress_days.toFixed(1))}/${progress.leg_days}日）`:'—',
  stop=next?`${escapeHtml(cityName(next.city))}（${next.days}日）`:'—';
 return `<br><span data-march-position><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">目前位置：${place} · 下一補給點：${stop}</span><span data-locale-only="ja" data-l10n-native="ja" hidden>現在地：${place}・次の補給地：${stop}</span></span>`;
}
function marchSupplyHtml(s,history=[]){
 if(!s)return '';
 const route=s.route_days??s.elapsed_days??0,waiting=Math.max(0,(s.elapsed_days??0)-route),received=s.received??0,lost=s.lost??0,shortage=s.shortage_days??0,streak=s.shortage_streak??0,
  total=history.reduce((sum,row)=>({consumed:sum.consumed+(row.supply?.consumed??0),lost:sum.lost+(row.supply?.lost??0)}),{consumed:s.consumed,lost});
 const highLoss=(s.altitude||[]).reduce((total,r)=>total+r.lost,0);
 const high=s.altitude?.length?'<br>'+battleText(`高原減員 ${highLoss}`,`高地での損耗 ${highLoss}`):'';
 const coast=[...(s.refills||[]).filter(r=>r.kind==='coast'),...(s.coastal_raids||[])].sort((a,b)=>a.tick-b.tick).map(r=>{
  const name=escapeHtml(cityName(r.coast||r.source));
  return '<br>'+name+' · '+(r.coast?battleText(`沿岸遇襲，損兵 ${r.lost}`,`沿岸で襲撃、兵 ${r.lost} 名を喪失`):battleText(`靠泊補給 ${r.grain} 糧，休整一日`,`寄港して兵糧 ${r.grain} を補給、1 日休養`));
 }).join('');
 return `<span data-supply-loaded="${s.loaded}" data-supply-consumed="${s.consumed}" data-supply-remaining="${s.remaining}" data-supply-route-days="${route}" data-supply-waiting-days="${waiting}" data-supply-shortage="${streak}"><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">本程隨軍糧：初裝${s.loaded} · 途中補給${received} · 已耗${s.consumed} · 剩餘${s.remaining}<br>前進${route}日 · 等待${waiting}日 · 缺糧${shortage}日（連續${streak}日） · 斷糧減員${lost}${s.retreat_requested?' · 已觸發撤退':''}${history.length?`<br>往返累計耗糧${total.consumed} · 斷糧減員${total.lost}`:''}</span><span data-locale-only="ja" data-l10n-native="ja" hidden>現在の行程の兵糧：初期積載${s.loaded}・途中補給${received}・消費${s.consumed}・残り${s.remaining}<br>前進${route}日・待機${waiting}日・食糧不足${shortage}日（連続${streak}日）・飢餓損耗${lost}${s.retreat_requested?'・撤退が発動':''}${history.length?`<br>往復の累計消費${total.consumed}・飢餓損耗${total.lost}`:''}</span>${coast}${high}</span>`;
}
function marchSupplyRuleHtml(){
 return '<p class="small"><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">出發只預裝至下一座本方城的口糧，途中由本方城池補給；沿途沒有本方城池時預裝全程。等待也每日耗糧，缺糧會暫停前進並每日損兵1%，連續10日於旬末撤退。可從本方城派運輸隊向在途部隊送糧。兵糧按兵數、隨行人數與實際日數累計取整。</span><span data-locale-only="ja" data-l10n-native="ja" hidden>次の自勢力都市までの兵糧を積み、途中は自勢力の都市から補給します。経由地に自勢力の都市がなければ全行程分を積みます。待機中も毎日消費し、不足時は前進を止め、1日1%の兵を失います。10日連続で不足すると旬末に撤退します。自勢力の都市から行軍部隊へ兵糧を届けられます。兵数・同行人数・実際の日数に基づき累計で切り上げます。</span></p>';
}
function marchGrain(ids,quote){return quote.logistics?.weather?quote.logistics.initial_grain:GameMarchSupply.estimate(view.game.officers,ids,quote,0,view.game.cities,view.game.cities[quote.path?.[0]]?.owner??view.game.player,view.catalog.grain_people_per_day);}
function logisticsPreviewForDialog(element,purpose){
 let previous=null;
 return (source,target,ids,mode,refresh,{cargo=0,reserves=0}={})=>{
  if(!usesLogisticsV2()||!ids.length)return null;
  const body={source,target,officers:ids,route_mode:mode,purpose,cargo,reserves,revision:view.revision};
  const key=JSON.stringify(body);
  if(previous?.key===key)return previous.result;
  const query={key,result:undefined},generation=dialogGeneration;
  previous=query;
  const current=()=>dialog.open&&element?.isConnected&&dialogGeneration===generation&&view.revision===body.revision&&previous===query;
  fetch('/api/logistics-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:key})
   .then(response=>{if(!response.ok)throw Error('Logistics preview');return response.json();})
   .then(result=>{if(current()){query.result=result.revision===body.revision?result:null;refresh();}})
   .catch(()=>{if(current()){query.result=null;refresh();}});
  return undefined;
 };
}
function seasonalForecastHtml(outlook){
 if(!outlook)return '';
 const risk=value=>Math.round(value/100)+'%';
 const time=battleText(
  `季節預估 ${outlook.expected_arrival_days} 日 · 保守預估 ${outlook.conservative_arrival_days} 日 · 平時 ${outlook.base_days} 日`,
  `季節予報 ${outlook.expected_arrival_days} 日・慎重な見積り ${outlook.conservative_arrival_days} 日・平時 ${outlook.base_days} 日`);
 const rations=outlook.extra_grain===undefined?'':battleText(
  `額外口糧 ${outlook.extra_grain} · 預計送達糧 ${outlook.expected_net_grain}`,
  `追加兵糧 ${outlook.extra_grain}・到着時の推定兵糧 ${outlook.expected_net_grain}`);
 const ice=battleText(`冰封風險 ${risk(outlook.seasonal_freeze_risk)}`,`結氷リスク ${risk(outlook.seasonal_freeze_risk)}`);
 const returning=outlook.return_freeze_risk===undefined?'':battleText(
  `返程冰封風險 ${risk(outlook.return_freeze_risk)}`,`帰路の結氷リスク ${risk(outlook.return_freeze_risk)}`);
 const closed=outlook.currently_blocked?battleText('目前河段封凍','現在は河川区間が結氷中'):'';
 return `<p class="small" data-seasonal-forecast>${[time,rations,ice,returning,closed].filter(Boolean).join(' · ')}</p>`;
}
function logisticsTiming(timings,ticksPerDay,percent){
 const labels={plain:['平原','平地'],mountain:['山地','山地'],desert:['沙漠','砂漠'],river_downstream:['順流','下り'],river_still:['靜水','静水'],river_upstream:['逆流','上り'],sea:['海路','海路'],embark:['登船','乗船'],node_wait:['等待','待機']};
 return Object.entries(timings).map(([mode,ticks])=>battlePlain(...(labels[mode]||[mode,mode]))+' '+
  String(ticks/ticksPerDay)+battlePlain('日','日')+(percent[mode]?' ('+percent[mode]+'%)':'')).join(' · ');
}
function terrainBreakdown(quote){
 const legs=quote?.routes?.filter(r=>r.terrain_time);
 if(!legs?.length)return '';
 const names={plain:['平原','平原'],steppe:['草原','草原'],farm:['農田','農地'],hill:['丘陵','丘陵'],gobi:['戈壁','ゴビ'],
  desert:['沙漠','砂漠'],forest:['森林','森林'],mountain:['山地','山地'],wetland:['沼澤濕地','湿地'],gorge:['棧道險峽','桟道・峡谷']};
 const [lead,tier,cav,arch,load]=legs[0].column;
 const composition=battleText(`統率 ${lead} · 經驗 ${tier+1} · 騎 ${cav}% · 弓 ${arch}% · 輜重負擔 ${load}%`,
  `統率 ${lead}・経験 ${tier+1}・騎兵 ${cav}%・弓兵 ${arch}%・輜重負担 ${load}%`);
 return '<details data-terrain-time><summary>'+battleText('陸路分段耗時','陸路の区間別日数')+'</summary><p>'+composition+'</p>'+
 legs.map(r=>{
  const fixed=(r.bridge_days||0)+(r.transfer_days||0);
  const rows=Object.entries(r.terrain_time).map(([kind,[m,d]])=>battleText(...names[kind])+' '+(m/1000).toFixed(1)+' km · '+(d/1000).toFixed(2)+' 日');
  if(fixed)rows.push(battleText('橋津與轉運','渡河・積替')+' '+fixed+' 日');
  return '<p>'+escapeHtml(mapCityName(r.from))+' → '+escapeHtml(mapCityName(r.to))+' · '+r.days+' 日<br>'+rows.join('<br>')+'</p>';
 }).join('')+'<p>'+battleText('各段已計道路、地勢及季節，同一路段合計後進位。天氣延誤另計。','道路、地勢、季節を反映し、街道ごとに合算して切り上げます。天候による遅れは別計算です。')+'</p></details>';
}
function logisticsQuoteHtml(quote,comparison){
 const q=quote?.logistics;
 if(!q)return terrainBreakdown(quote);
 const times=logisticsTiming(q.time_ticks,q.ticks_per_day,q.percent);
 const line=(value,title)=>value?title+' '+(value.logistics.weather?.days??value.days)+battleText('日 · ','日・')+value.logistics.total_grain+battleText('糧','兵糧'):'';
 const winter=q.weather?'<p data-weather-route-quote>'+battleText(
  `按目前天氣估算 ${q.weather.days} 日（平時 ${q.weather.normal_days} 日） · 冬季另需 ${q.weather.extra_grain} 糧 · 預計貨損 ${q.weather.cargo_loss_estimate}。`,
  `現在の天候で ${q.weather.days} 日（平時 ${q.weather.normal_days} 日）・冬季の追加兵糧 ${q.weather.extra_grain}・推定荷損 ${q.weather.cargo_loss_estimate}。`)+
  '<br>'+battleText(`時間增加 ${q.weather.winter_delay_grain??0} · 禦寒 ${q.weather.winter_warmth??0} · 道路後勤 ${q.weather.winter_route_overhead??0}`,
   `日数増加 ${q.weather.winter_delay_grain??0}・防寒 ${q.weather.winter_warmth??0}・経路の追加補給 ${q.weather.winter_route_overhead??0}`)+'</p>':'';
 return '<div class="small" data-logistics-quote data-march-grain="'+q.total_grain+'"><p>'+battleText(
  '基礎口糧 '+q.base_grain+' · 額外後勤 '+q.extra_grain+' · 返程糧（現況） '+(q.return_grain??'無法估算'),
  '基本兵糧 '+q.base_grain+'・追加補給 '+q.extra_grain+'・帰路兵糧（現況） '+(q.return_grain??'見積もり不可'))+'</p><p>'+times+'</p>'+
  terrainBreakdown(quote)+winter+seasonalForecastHtml(q.weather?.outlook)+(comparison?'<p>'+[line(comparison.fastest,battleText('最快','最速')),line(comparison.minimum,battleText('最低耗糧','最小消費'))].filter(Boolean).join('　')+'</p>':'')+'</div>';
}
function marchRefillForecastHtml(quote,ids,loaded,owner,rows){
 if(!quote||!ids.length)return '';
 rows??=GameMarchSupply.refillForecast(view.game.officers,ids,quote,loaded,view.game.cities,owner,view.catalog.grain_people_per_day);
 const title=battleText('途中補給預估','途中の補給見通し');
 if(!rows.length)return `<p class="small" data-march-refill-preview><strong>${title}</strong><br>${battleText('這條路線沒有途中的本方補給城池。','この経路に途中の補給都市はありません。')}</p>`;
 const stops=rows.map(({city,next,days,stock,required,shortfall,conditional,protected:protectedRations})=>{
  const name=cityName(city),destination=cityName(next);
  const route=locale=>`${GameI18n.t(name,locale)} → ${GameI18n.t(destination,locale)}（${days}日）`;
  const summary=protectedRations?battleText(
   `${route('zh-Hant')}：保留城糧後估計可領 ${stock}，需補給 ${required}。`,
   `${route('ja')}・都市の食糧を確保した後の補給見込み ${stock}・必要な補給 ${required}`):battleText(
   `${route('zh-Hant')}：現有兵糧${stock}，需補給${required}。`,`${route('ja')}・現在庫 ${stock}・必要な補給 ${required}`);
  const gap=shortfall?`<br><strong>${battleText(`目前缺${shortfall}糧，部隊可能在此等待補給。`,`現在の在庫では ${shortfall} 不足し、ここで補給待ちになる可能性があります。`)}</strong>`:'';
  const after=conditional?`<br>${battleText('以上一站能補足兵糧為前提。','手前の不足を補えた場合の見通しです。')}`:'';
  return `<li data-march-refill-stop="${escapeHtml(city)}" data-current-grain="${stock}" data-required-grain="${required}" data-grain-shortfall="${shortfall}">${summary}${gap}${after}</li>`;
 }).join('');
 return `<div class="small" data-march-refill-preview><strong>${title}</strong><ul>${stops}</ul><p>${battleText('按目前兵力、庫存及攜行兵糧估算。途中在本方城池補給。','現在の兵力・在庫・携行兵糧での試算です。途中の補給は自勢力の都市で行います。')}</p></div>`;
}
function legacyDepartureCost(troops){return Math.max(1,Math.floor(troops/25))*(view.catalog.grain_scale??1);}
function departureBudget(city,destination,ids){
 if(!view.catalog.travel_rules)return legacyDepartureCost(ids.reduce((sum,id)=>sum+view.game.officers[id].troops,0));
 const quotes=routeQuotes();
 const routes=routeModes().map(mode=>travelQuote(city.id,destination,mode,quotes)).filter(Boolean);
 return Math.min(Infinity,...routes.map(quote=>marchGrain(ids,quote)));
}
function departure(city,targetCity=null){
 if(!citySortiesLeft(city.id))return notice(citySortieLimitText(),true);
 const targets=actionTargetCities('depart',city).filter(id=>!targetCity||id===targetCity).map(id=>view.game.cities[id]);
 if(!targets.length)return notice(view.catalog.travel_hazards?'没有可出征的陆路或沿海城池。':'没有相邻的敌方城池。');
 const draft={source:city.id,target:targets[0].id,officers:[],route_mode:'fastest'};
 const pick=()=>{
  const cap=view.catalog.rules.battle_officers_per_side;
  openDialog('选择出征名单',`<label class="field" for="departure-target">目标城池<select id="departure-target">${targets.map(c=>`<option value="${c.id}" ${draft.target===c.id?'selected':''}>${escapeHtml(cityName(c.id))} · ${escapeHtml(faction(c.owner))}</option>`).join('')}</select></label><p>选择1—${cap}名武将，第一位为主将。</p><p id="departure-allied" class="small" role="status" hidden></p>${commandBookHint('depart')}<p class="small" data-city-sorties-left>${battleText(`本城本旬還可出陣 ${citySortiesLeft(city.id)} 隊。`,`この都市から今旬あと${citySortiesLeft(city.id)}部隊を出陣できます。`)}</p><div class="selection-status"><p id="departure-count" role="status" aria-live="polite"></p><p class="small" id="departure-reason"></p></div><div class="officer-picker">${sortedOfficers(city.roster.officer_ids).map(i=>`<label><input type="checkbox" name="depart-officer" value="${i}" ${draft.officers.includes(i)?'checked':''} ${officerUnavailable(i,{troops:true})?'disabled':''}>${escapeHtml(officerChoiceText(i))}</label>`).join('')}</div>`, '<button data-cancel>取消出征</button><button id="review-departure" class="primary">下一步</button>');
  const destination=$('#departure-target'),allied=$('#departure-allied');
  let limit=departureLimit(destination.value);
  const update=({ids,count,limit})=>{
   const poor=city.grain<departureBudget(city,destination.value,ids),note=alliedAttackNote(destination.value);
   allied.innerHTML=note;allied.hidden=!note;
   selectionStatus('departure',count,limit,poor?'当前兵粮不足，请减少出阵兵数。':'');
   $('#review-departure').disabled=!hasCommandBook('depart')||count===0||poor;
  };
  const selection=GameOfficerSelection.bind(dialog.querySelectorAll('input[name=depart-officer]'),{limit,onChange:update});
  destination.onchange=()=>{
   const nextLimit=departureLimit(destination.value);
   if(nextLimit===limit){
    const ids=selection.selectedIds();update({ids,count:ids.length,limit});
   }else{
    limit=nextLimit;selection.setLimit(limit);
   }
  };
  $('#review-departure').onclick=()=>{
   if(!hasCommandBook('depart'))return notice(commandBookReason('depart'),true);
   const nextTarget=destination.value;
   if(!isDepartureTarget(view.game.cities[nextTarget]))return rejectDepartureTarget();
   if(draft.target!==nextTarget)draft.route_mode='fastest';
   draft.target=nextTarget;
   draft.officers=[...dialog.querySelectorAll('input[name=depart-officer]:checked')].map(x=>GameOfficerChoices.ref(x.value));
   if(!draft.officers.length||draft.officers.length>departureLimit(nextTarget))return notice('请选择符合攻方人数上限的有兵力武将。',true);
   if(draft.officers.some(i=>officerUnavailable(i,{troops:true})))return notice('请选择本城健康的武将。',true);
   if(city.grain<departureBudget(city,draft.target,draft.officers))return notice('行军粮食不足。',true);
   confirm();
  };
 };
 const confirm=()=>{
  let battleGrainEdited=false;
  const founding=unbuiltSettlement(draft.target);
  const title=founding?(GameI18n.locale==='ja'?'渡海して築城':'渡海設城'):'出征确认';
  const reserveLabel=founding?battleText('登陸備糧','上陸用の備糧'):battleText('戰鬥備糧','戦闘用の備糧');
  const arrival=founding?battleText('部隊抵達後設城，登陸備糧存入新城。若途中據點已易手，按抵達時的歸屬處理。','到着すると築城し、残った兵糧を備蓄します。航行中に拠点が占領された場合は、到着時の所属に従います。'):
   (view.catalog.travel_rules?'确认后部队进入行军，到达后才战斗。':'确认后才出征。');
  const submit=founding?battleText('確認出航','出航する'):'确认出征';
  const troops=draft.officers.reduce((n,i)=>n+view.game.officers[i].troops,0),cost=legacyDepartureCost(troops),allied=alliedAttackNote(draft.target);
  openDialog(title,`<p>${escapeHtml(cityName(city.id))}出发，目标${escapeHtml(cityName(draft.target))}。</p>${allied?`<p class="small" data-allied-attack>${allied}</p>`:''}${commandBookHint('depart')}<p>${draft.officers.map(i=>escapeHtml(officerChoiceText(i))).join('<br>')}，共${troops}兵${view.catalog.travel_rules?'':`，耗粮${cost}`}。</p>${view.catalog.travel_rules?routeModeSelect(draft.route_mode)+'<div id="departure-estimate"></div><p id="departure-supply"></p><label class="field">'+reserveLabel+'<span class="departure-provisions-input"><input id="departure-battle-grain" type="number" min="0" step="1" inputmode="numeric"><button type="button" id="departure-battle-grain-max">'+battleText('最大','最大')+'</button></span></label><p id="departure-battle-budget" role="status"></p><div id="departure-refill-forecast"></div>'+marchSupplyRuleHtml():''}<p class="small">${arrival}现在取消不会扣粮或消耗行动。</p>`,`<button data-cancel>取消出征</button><button id="back-to-pick">返回名单</button><button id="confirm-departure" class="primary">${submit}</button>`);
  const readLogistics=logisticsPreviewForDialog($('#departure-estimate'),'attack');
  let confirmedRoute=null;
  const refresh=()=>{
   draft.route_mode=syncRouteModes(city.id,draft.target,draft.route_mode);
   const estimate=$('#departure-estimate'),answer=readLogistics(city.id,draft.target,draft.officers,draft.route_mode,refresh,
    {cargo:view.game.extension.terrain_march&&battleGrainEdited?Math.max(0,Math.min(100000000,Math.floor(Number(draft.battle_grain)||0))):0});
   const quote=usesLogisticsV2()?answer?.primary:travelQuote(city.id,draft.target,draft.route_mode);
   confirmedRoute=quote;
   if(usesLogisticsV2()&&!quote){
    estimate.innerHTML='<p role="status">'+(answer===undefined?battleText('正在計算後勤…','兵站を計算中…'):battleText('目前無可補給的路線。','補給可能な経路がありません。'))+'</p>';
    $('#departure-supply').innerHTML=$('#departure-battle-budget').innerHTML=$('#departure-refill-forecast').innerHTML='';
    $('#confirm-departure').disabled=true;return;
   }
   estimate.innerHTML=travelEstimate(city.id,draft.target,draft.route_mode,quote)+logisticsQuoteHtml(quote,answer);previewSurvivors(estimate,quote,draft.officers);
   let loaded=quote?marchGrain(draft.officers,quote):0;
   const segmentLoaded=loaded,food=$('#departure-battle-grain'),budget=$('#departure-battle-budget');
   if(food&&quote&&typeof GameBattleSupply!=='undefined'){
    const provision=GameBattleSupply.departure(view,city,draft.officers,quote,battleGrainEdited?draft.battle_grain:null);
    draft.battle_grain=provision.battle_grain;food.value=provision.battle_grain;food.max=provision.battle_grain_max;
    loaded=provision.total_grain;
    budget.innerHTML=founding?battleText(`航行口糧 ${provision.march_grain} ＋ 登陸備糧 ${provision.battle_grain} ＝ 裝載 ${loaded}。`, `航行用 ${provision.march_grain} ＋ 上陸用 ${provision.battle_grain} ＝ 積載 ${loaded}。`):
     battleText(`首段行軍糧 ${provision.march_grain} + 戰鬥備糧 ${provision.battle_grain} = 裝載 ${loaded}；戰鬥日耗約 ${provision.daily_grain}，可支撐 ${provision.days_supported} 日。`, `最初の区間 ${provision.march_grain} + 戦闘用 ${provision.battle_grain} = 積載 ${loaded}。戦闘の一日消費は約 ${provision.daily_grain}、維持可能 ${provision.days_supported} 日。`)+(!provision.battle_grain?battleText(' 備糧為0時可能在首日斷糧撤退。',' 備糧0では初日に兵糧不足で撤退する可能性があります。'):'');
   }
   $('#departure-supply').innerHTML=quote?marchSupplyHtml({loaded:segmentLoaded,consumed:0,remaining:segmentLoaded,elapsed_days:0}):'';
   $('#departure-refill-forecast').innerHTML=marchRefillForecastHtml(quote,draft.officers,loaded,city.owner,quote?.logistics?.weather?quote.logistics.refills:undefined);
   $('#confirm-departure').disabled=!hasCommandBook('depart')||!quote||city.grain<loaded;
   if(quote&&typeof tutorial!=='undefined')tutorial?.routePreview();
   GameI18n.apply();
  };
  if($('#route-mode')){$('#route-mode').onchange=()=>{draft.route_mode=$('#route-mode').value;refresh();};watchRouteDialog(refresh);refresh();}
  if($('#departure-battle-grain')){
   $('#departure-battle-grain').oninput=()=>{battleGrainEdited=true;draft.battle_grain=$('#departure-battle-grain').value;refresh();};
   $('#departure-battle-grain-max').onclick=()=>{battleGrainEdited=true;draft.battle_grain=Number($('#departure-battle-grain').max);refresh();};
  }
  $('#back-to-pick').onclick=pick;
  $('#confirm-departure').disabled=$('#confirm-departure').disabled||!hasCommandBook('depart');
  $('#confirm-departure').onclick=async()=>{
   if(!citySortiesLeft(city.id))return notice(citySortieLimitText(),true);
   if(!hasCommandBook('depart'))return notice(commandBookReason('depart'),true);
   if(!isDepartureTarget(view.game.cities[draft.target]))return rejectDepartureTarget();
   if(draft.officers.length>departureLimit(draft.target))return notice('联军攻方的可用名额已变化，请返回名单调整武将人数。',true);
   if(view.catalog.travel_rules){refresh();const quote=confirmedRoute;if(!quote)return notice('没有符合条件的路线。',true);if(city.grain<marchGrain(draft.officers,quote))return notice('行军粮食不足。',true);}
   actor=target=null;if(await command('depart',draft))dialog.close();
  };
 };
 pick();
}

function recruitOfficer(city,targetCity=null){
 const free=(view.catalog.recruitable?.[city.id]||[]).filter(i=>!targetCity||view.game.extension.free_locations[i]===targetCity),enemy=(view.catalog.persuadable?.[city.id]||[]).filter(i=>!targetCity||view.game.cities[targetCity].roster.officer_ids.includes(i));
 if(!free.length&&!enemy.length)return notice('附近暂无可招募的在野武将或可劝降的敌将。可在“人物库”查看年代与配置。');
 openDialog('招募与劝降',`${targetCity?`<p data-recruit-city="${targetCity}">寻访城池：${escapeHtml(cityName(targetCity))}</p>`:''}<label class="field">人事方式<select id="recruit-mode"><option value="recruit_officer" ${!free.length?'disabled':''}>在野招募 · 60金</option><option value="persuade_officer" ${!enemy.length?'disabled':''} ${!free.length?'selected':''}>邻城劝降 · 100金</option></select></label><p>对方可能拒绝。取消不扣资源或命令书；君主不能直接劝降。</p><label class="field">执行武将<select id="recruit-actor">${sortedOfficers(city.roster.officer_ids,'virtue').map(i=>`<option value="${i}" ${officerUnavailable(i)?'disabled':''}>${escapeHtml(officerChoiceText(i,{loyalty:true}))}</option>`).join('')}</select></label><p class="small officer-choice-summary" id="recruit-actor-summary"></p><label class="field">目标武将<select id="recruit-person"></select></label><p class="small officer-choice-summary" id="recruit-person-summary"></p><div id="personnel-dialogue-guidance"></div><div id="personnel-command-books"></div><p class="small" id="personnel-boundary" role="status"></p><p class="small">最多${capacity()}人。转属成功后保留体力、带兵、装备和经验；忠诚按本作招募规则重新结算。</p>`,'<button data-cancel>取消</button><button id="confirm-officer" class="primary">确认寻访</button>');
 const summary=()=>{for(const kind of ['actor','person']){const id=$('#recruit-'+kind).value;$('#recruit-'+kind+'-summary').textContent=view.game.officers[id]?officerChoiceText(id,{loyalty:true}):'';}
  const actorId=$('#recruit-actor').value,targetId=$('#recruit-person').value,full=cityOccupancy(city)>=capacity(),poor=city.gold<($('#recruit-mode').value==='recruit_officer'?60:100),unavailable=actorId===''||officerUnavailable(actorId);
  const kind=$('#recruit-mode').value,books=!hasCommandBook(kind);
  $('#confirm-officer').disabled=books||full||poor||unavailable||!targetId;
  $('#personnel-command-books').innerHTML=commandBookHint(kind);
  $('#personnel-boundary').textContent=books?commandBookReason(kind):full?'本城已满，无法招募或劝降。':poor?'金钱不足，无法执行本次寻访。':unavailable?'本城没有可行动的武将。':'';refreshPersonnelDialogue();GameI18n.apply();
 };
 const draw=()=>{$('#recruit-person').innerHTML=sortedOfficers($('#recruit-mode').value==='recruit_officer'?free:enemy,'virtue').map(i=>`<option value="${i}">${escapeHtml(officerChoiceText(i,{loyalty:true}))}</option>`).join('');summary();};
 $('#recruit-mode').onchange=draw;$('#recruit-actor').onchange=summary;$('#recruit-person').onchange=summary;draw();
 $('#confirm-officer').onclick=async()=>{if(!hasCommandBook($('#recruit-mode').value))return notice(commandBookReason($('#recruit-mode').value),true);if(await command($('#recruit-mode').value,{city:city.id,actor:GameOfficerChoices.ref($('#recruit-actor').value),officer:GameOfficerChoices.ref($('#recruit-person').value)}))dialog.close();};
}
function transferDetourHtml(preview){
 if(preview.state==='loading')return `<p class="small" role="status">${battleText('正在查找可補給的繞行路線…','補給できる迂回路を探しています…')}</p>`;
 if(preview.state==='error')return `<p class="small" role="status">${battleText('無法讀取補給繞行路線。','補給できる迂回路を取得できませんでした。')}</p>`;
 const {primary,detour}=preview.result;
 if(!detour)return `<p class="small" role="status">${battleText('以目前庫存，沒有可補給的繞行路線。','現在の在庫で補給できる迂回路はありません。')}</p>`;
 return `<div class="transfer-route-comparison">
  <p class="small"><strong data-transfer-primary-days="${escapeHtml(primary.days)}">${mapMarchKey('supply-shortage',primary.segments)}${battleText('補給不足的路線','補給が不足する経路')} · ${escapeHtml(primary.days)}日</strong><span class="map-march-path">${mapMarchPath(primary.path)}</span></p>
  <p class="small"><strong data-transfer-detour-days="${escapeHtml(detour.days)}">${mapMarchKey('supply-detour',detour.segments)}${battleText('可補給的繞行路線','補給できる迂回路')} · ${escapeHtml(detour.days)}日</strong><span class="map-march-path">${mapMarchPath(detour.path)}</span></p>
 </div><div data-transfer-supply-map></div>
 <button type="button" id="use-transfer-detour" aria-pressed="false">${battleText('採用補給繞行路線','この迂回路を使う')}</button>`;
}
function transferCity(city){
 const destinations=Object.values(view.game.cities).filter(c=>c.id!==city.id&&c.owner===view.game.player);
 if(!destinations.length)return notice('没有其他本方城池可接收武将。');
 const introduction=view.catalog.travel_rules?`<p><span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">可經相通的本方城池、無主城和同盟領地調任。目的城須屬本方，上限${capacity()}人；使用全勢力共用命令書。</span><span data-locale-only="ja" data-l10n-native="ja" hidden>自勢力の都市、空白都市、同盟領を経由して移動できます。目的都市は自勢力、定員${capacity()}人まで。勢力全体で共有する命令書を使います。</span></p>${marchSupplyRuleHtml()}`:`<p>可经过相通的本方城池及无主城，不能穿过敌城；目的城必须属本方。费用为每人每段道路5粮。使用全势力共用命令书，目的城仍最多${capacity()}人。</p>`;
 openDialog('调动武将',`${introduction}${commandBookHint('transfer')}${view.catalog.travel_rules?routeModeSelect()+'<div id="transfer-estimate"></div><p id="transfer-supply"></p><div id="transfer-refill-forecast"></div>':''}<label class="field">目的城<select id="transfer-city">${destinations.map(c=>`<option value="${c.id}">${escapeHtml(cityName(c.id))} · ${cityOccupancy(c)}/${capacity()}人</option>`).join('')}</select></label><div class="selection-status"><p id="transfer-count" role="status" aria-live="polite"></p><p class="small" id="transfer-reason"></p></div><div class="officer-picker">${sortedOfficers(city.roster.officer_ids).map(i=>`<label><input type="checkbox" name="transfer-officer" value="${i}" ${officerUnavailable(i)?'disabled':''}>${escapeHtml(officerChoiceText(i,{loyalty:true}))}</label>`).join('')}</div>${view.catalog.travel_rules?'<section id="transfer-supply-detour" hidden></section>':''}`,'<button data-cancel>取消</button><button id="confirm-transfer" class="primary">确认调动</button>');
 const detourPanel=$('#transfer-supply-detour');
 const readLogistics=logisticsPreviewForDialog($('#transfer-estimate'),'transfer');
 let selection,updating=false,limit=0,quote=null,baseQuote=null;
 let supplyPreview=null,renderedPreview=null,useDetour=false,previewTimer;
 const syncSupplyPreview=(destination,mode,ids,rows)=>{
  if(!detourPanel)return null;
  const body=rows.some(row=>row.shortfall>0)?{source:city.id,target:destination,route_mode:mode,officers:ids,revision:view.revision}:null;
  const key=body?JSON.stringify(body):null;
  if(key===(supplyPreview?.key??null))return supplyPreview?.result?.detour??null;
  clearTimeout(previewTimer);
  useDetour=false;
  supplyPreview=body?{key,state:'loading',result:null}:null;
  if(!body)return null;
  const pending=supplyPreview;
  const current=()=>dialog.open&&detourPanel.isConnected&&supplyPreview===pending&&view.revision===body.revision;
  previewTimer=setTimeout(async()=>{
   if(!current())return;
   try{
    const response=await fetch('/api/transfer-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:key});
    if(!response.ok)throw Error('Transfer preview failed');
    const result=await response.json();
    if(!current())return;
    if(result.source!==body.source||result.target!==body.target||result.revision!==body.revision||result.route_mode!==body.route_mode)throw Error('Unexpected transfer preview');
    supplyPreview={...pending,state:'ready',result};
   }catch{
    if(!current())return;
    supplyPreview={...pending,state:'error'};
   }
   updateEstimate();
  },120);
  return null;
 };
 const renderSupplyPreview=()=>{
  if(!detourPanel)return;
  if(renderedPreview!==supplyPreview){
   renderedPreview=supplyPreview;
   detourPanel.hidden=!supplyPreview;
   detourPanel.innerHTML=supplyPreview?transferDetourHtml(supplyPreview):'';
   const result=supplyPreview?.result;
   if(result?.detour){
    renderTransferSupplyMap($('[data-transfer-supply-map]'),{options:[result.primary],supplyShortage:true,supplyDetour:result.detour});
    $('#use-transfer-detour').onclick=()=>{useDetour=!useDetour;updateEstimate();};
   }
  }
  if(supplyPreview?.result?.detour)$('#use-transfer-detour').setAttribute('aria-pressed',String(useDetour));
 };
 const updateEstimate=()=>{
  if(updating)return;updating=true;
  try{
   const destination=$('#transfer-city').value,slots=Math.max(0,capacity()-cityOccupancy(view.game.cities[destination])),mode=$('#route-mode')?syncRouteModes(city.id,destination,$('#route-mode').value):'fastest';
   baseQuote=view.catalog.travel_rules?travelQuote(city.id,destination,mode==='minimum_grain'?'fastest':mode):null;
   const available=city.roster.officer_ids.filter(i=>!officerUnavailable(i)),eligible=available.length;
   limit=Math.min(slots,eligible);selection?.setLimit(limit);
   let ids=[...dialog.querySelectorAll('input[name=transfer-officer]:checked')].map(e=>GameOfficerChoices.ref(e.value));
   while(!usesLogisticsV2()&&selection&&baseQuote&&ids.length&&marchGrain(ids,baseQuote)>city.grain){selection.setLimit(ids.length-1);ids=selection.selectedIds();}
   selection?.setLimit(limit);
   const answer=ids.length?readLogistics(city.id,destination,ids,mode,updateEstimate):null;
   if(usesLogisticsV2()&&ids.length)baseQuote=answer?.primary??null;
   const baseLoaded=baseQuote?marchGrain(ids,baseQuote):0;
   const baseRefills=baseQuote?(baseQuote.logistics?.weather?baseQuote.logistics.refills:GameMarchSupply.refillForecast(view.game.officers,ids,baseQuote,baseLoaded,view.game.cities,city.owner,view.catalog.grain_people_per_day)):[];
   const detour=syncSupplyPreview(destination,mode,ids,baseRefills);
   quote=useDetour&&detour?detour:baseQuote;
   const unarmed=mode==='explore'&&ids.length>0&&!ids.some(id=>view.game.officers[id].troops>0),poor=!!quote&&!available.some(id=>marchGrain([id],quote)<=city.grain);
   selectionStatus('transfer',ids.length,limit,slots===0?'目的城已满，无法再调入武将。':eligible===0?'本城没有可行动的武将。':view.catalog.travel_rules&&!quote?'没有符合条件的路线。':unarmed?'探索航行至少需要一名带兵武将。':poor?'行军粮食不足。':'');
   const estimate=$('#transfer-estimate');if(estimate){estimate.innerHTML=usesLogisticsV2()&&ids.length&&answer===undefined?'<p role="status">'+battleText('正在計算後勤…','兵站を計算中…')+'</p>':travelEstimate(city.id,destination,mode,quote)+logisticsQuoteHtml(quote,answer);previewSurvivors(estimate,quote,ids);}
   const loaded=quote===baseQuote?baseLoaded:marchGrain(ids,quote);
   if($('#transfer-supply'))$('#transfer-supply').innerHTML=quote?marchSupplyHtml({loaded,consumed:0,remaining:loaded,elapsed_days:0}):'';
   if($('#transfer-refill-forecast'))$('#transfer-refill-forecast').innerHTML=marchRefillForecastHtml(quote,ids,loaded,city.owner,quote===baseQuote?baseRefills:quote?.logistics?.refills);
   renderSupplyPreview();
   $('#confirm-transfer').disabled=!hasCommandBook('transfer')||ids.length===0||ids.length>limit||unarmed||view.catalog.travel_rules&&(!quote||loaded>city.grain);
   GameI18n.apply();
  }finally{updating=false;}
 };
 selection=GameOfficerSelection.bind(dialog.querySelectorAll('input[name=transfer-officer]'),{limit:capacity(),isEligible:input=>{if(!view.catalog.travel_rules||usesLogisticsV2())return true;if(!baseQuote)return false;if(input.checked)return true;const selected=[...dialog.querySelectorAll('input[name=transfer-officer]:checked')].map(e=>GameOfficerChoices.ref(e.value));return marchGrain([...selected,GameOfficerChoices.ref(input.value)],baseQuote)<=city.grain;},onChange:()=>{if(selection)updateEstimate();}});
 $('#transfer-city').onchange=updateEstimate;if($('#route-mode'))$('#route-mode').onchange=updateEstimate;watchRouteDialog(updateEstimate);updateEstimate();
 $('#confirm-transfer').onclick=async()=>{
  if(!hasCommandBook('transfer'))return notice(commandBookReason('transfer'),true);
  const selectedDetour=useDetour;
  updateEstimate();
  if(selectedDetour&&!useDetour)return notice(GameI18n.locale==='ja'?'進行状況が更新されました。経路を選び直してください。':'進度已更新，請重新選擇路線。',true);
  const ids=[...dialog.querySelectorAll('input[name=transfer-officer]:checked')].map(e=>GameOfficerChoices.ref(e.value));
  if(!ids.length||ids.length>limit||ids.some(i=>officerUnavailable(i))||view.catalog.travel_rules&&!quote)return notice('请选择不同的目的城和不重复的调动名单。',true);
  const route_mode=$('#route-mode')?.value||'fastest';
  if(route_mode==='explore'&&!ids.some(id=>view.game.officers[id].troops>0))return notice('探索航行至少需要一名带兵武将。',true);
  const payload={source:city.id,target:$('#transfer-city').value,officers:ids,route_mode};
  if(useDetour)payload.supply_detour=true;
  if(await command('transfer',payload))dialog.close();
 };
}
// Classify actual runtime entry before consulting immutable opening plans.
function libraryEntryStatus(p){
 if(p.year_state==='uncommissioned')return p.year_state;
 if(p.alive===true)return p.prisoner?'captive':p.faction?'serving':'free';
 if(p.alive===false||p.year_state==='dead')return 'retired';
 if(p.year_state==='not_born'||p.year_state==='not_appeared')return p.year_state;
 if(p.missing.length)return 'missing';
 if(['pending_history','pending_capacity','pending_faction','scenario_excluded'].includes(p.era_assignment?.status))return p.era_assignment.status;
 if(p.year_state==='death_year_review'&&!p.era_assignment?.death_year_resolved)return 'death_review';
 return p.year_state==='unknown'?'unknown':'unentered';
}
function libraryEntryCounts(people){
 const counts={serving:0,free:0,captive:0,uncommissioned:0,not_born:0,not_appeared:0,retired:0,death_review:0,pending_history:0,pending_capacity:0,pending_faction:0,scenario_excluded:0,missing:0,unknown:0,unentered:0};
 for(const p of people)counts[libraryEntryStatus(p)]++;
 return counts;
}
function libraryPlacementFilter(p,filter){
 const status=libraryEntryStatus(p);
 return filter==='entry:not_yet'?['not_born','not_appeared'].includes(status):filter==='entry:unentered'?['missing','unknown','unentered'].includes(status):filter==='entry:'+status;
}
const libraryEntryLabels={serving:['已登場在籍','登場済み・仕官中'],not_yet:['未出生／未出仕','未出生・未登場'],pending_history:['歸屬待考','所属未確定'],pending_capacity:['容量不足未入局','定員不足で未登場'],pending_faction:['本篇勢力待配置','所属勢力が未設定'],scenario_excluded:['本劇本排除','本シナリオ対象外'],death_review:['卒年邊界待核','没年の境界を要確認'],retired:['已退出／已過卒年','退場済み・没年経過'],unentered:['其他尚未入局','その他の未登場']};
const libraryFilterLabels={own:['我方勢力武將','自勢力の武将'],serving:['已登場在籍','登場済み・仕官中'],free:['已登場在野','登場済み・在野'],uncommissioned:['已登場未入仕','登場済み・未仕官'],unentered:['未登場','未登場'],retired:['已退出','退場済み']};
function libraryEntryOptions(player=null){
 return Object.entries(libraryFilterLabels).map(([key,labels])=>`<option value="${key}" data-library-choice="${key}" data-l10n-native="${GameI18n.locale}" ${key==='own'&&!player?'disabled':''}>${escapeHtml(labels[GameI18n.locale==='ja'?1:0])}</option>`).join('');
}
function libraryFilterMatches(p,filter,player=null){
 const status=libraryEntryStatus(p);
 if(filter==='all')return true;
 if(filter==='own')return !!player&&p.alive===true&&p.faction===player;
 if(filter==='unentered')return !['serving','free','captive','retired','uncommissioned'].includes(status);
 return ['serving','free','retired','uncommissioned'].includes(filter)&&status===filter;
}
function refreshLibraryEntryLabels(){
 for(const option of document.querySelectorAll('#library-filter [data-library-entry]')){
  option.dataset.l10nNative=GameI18n.locale;
  option.textContent=libraryEntryLabels[option.dataset.libraryEntry][GameI18n.locale==='ja'?1:0];
 }
 for(const option of document.querySelectorAll('#library-filter [data-library-choice]')){
  option.dataset.l10nNative=GameI18n.locale;
  option.textContent=libraryFilterLabels[option.dataset.libraryChoice][GameI18n.locale==='ja'?1:0];
 }
}
function libraryEntrySummary(people,game){
 if(!game)return '<div class="small" data-locale-only="zh-Hant" data-l10n-native="zh-Hant">尚未開始戰役。總人物庫與開局規劃不等於實際駐城；開始後可查看本局在籍與在野人數。</div><div class="small" data-locale-only="ja" data-l10n-native="ja">戦役はまだ始まっていません。人物総数と開始時の配置計画は、実際の所属人数とは異なります。開始後に仕官中・在野の人数を確認できます。</div>';
 const c=libraryEntryCounts(people),actual=c.serving+c.free+c.captive+c.uncommissioned,other=c.missing+c.unknown+c.unentered;
 return `<div class="library-entry-summary" data-locale-only="zh-Hant" data-l10n-native="zh-Hant"><p>${game.year}年${game.month}月本局：在籍 <strong data-entry-count="serving">${c.serving}</strong> 人，在野 <strong data-entry-count="free">${c.free}</strong> 人，未入仕 ${c.uncommissioned} 人${c.captive?`，俘虜 ${c.captive} 人`: ''}；已登場 ${actual}／總庫 ${people.length} 人。</p><details class="small"><summary>登場狀態詳情</summary><p>未出生 ${c.not_born}、未出仕 ${c.not_appeared}、已退出／過卒年 ${c.retired}、卒年待核 ${c.death_review}；歸屬待考 ${c.pending_history}、勢力待配置 ${c.pending_faction}、容量不足 ${c.pending_capacity}、劇本排除 ${c.scenario_excluded}、其他未入局 ${other}。</p><p class="small">在籍包含行軍中的武將。在野武將有所在地，但不佔城內名冊。</p></details></div><div class="library-entry-summary" data-locale-only="ja" data-l10n-native="ja"><p>${game.year}年${game.month}月の戦役：仕官中 <strong data-entry-count="serving">${c.serving}</strong> 人、在野 <strong data-entry-count="free">${c.free}</strong> 人、未仕官 ${c.uncommissioned} 人${c.captive?`、捕虜 ${c.captive} 人`: ''}。登場済み ${actual}／人物総数 ${people.length} 人。</p><details class="small"><summary>登場状況の詳細</summary><p>未出生 ${c.not_born}、登場前 ${c.not_appeared}、退場・没年経過 ${c.retired}、没年要確認 ${c.death_review}。所属未確定 ${c.pending_history}、勢力未設定 ${c.pending_faction}、定員不足 ${c.pending_capacity}、シナリオ対象外 ${c.scenario_excluded}、その他未登場 ${other}。</p><p class="small">仕官中には行軍中の武将も含まれます。在野武将には現在地があり、都市の所属名簿には入りません。</p></details></div>`;
}
document.addEventListener('game-language-change',refreshLibraryEntryLabels);
document.addEventListener('game-language-change',()=>$('#library-results')?.dispatchEvent(new Event('library-language-change')));
function personStatus(p){
 if(p.year_state==='uncommissioned')return battleText('未入仕','未仕官')+' · '+cityName(p.location);
 if(p.missing.length)return '待补：'+p.missing.map(k=>({health_max:'体力',martial_strength:'武',intellect:'知',virtue:'德',terrain_affinity:'适性'})[k]).join('、');
 if(p.retirement_reason==='whereabouts_unknown')return battleText('下落不明','消息不明');
 if(p.alive===false)return '已退出';
 if(p.prisoner)return battleText('俘虜','捕虜')+' · '+cityName(p.prisoner.city);
 if(p.alive)return p.faction?faction(p.faction):'在野 · '+cityName(p.location);
 if(missionAway(p.era_assignment?.appearance_plan,view.game?.year))return battleText('出使中','使節として派遣中');
 const labels={not_born:'未出生',not_appeared:'未出仕',available:'年代合格',death_year_review:'卒年待核',dead:'已过卒年',unknown:'年代待核'};
 if(['not_born','not_appeared','dead'].includes(p.year_state))return labels[p.year_state];
 return {pending_history:'归属待考',pending_faction:'势力待接入',pending_capacity:'容量不足，尚未登场',scenario_excluded:'本剧本不登场'}[p.era_assignment?.status]||labels[p.year_state];
}
const libraryColumns=[
 ['name','武將','武将','ascending'],
 ['birth','生年','生年','ascending'],
 ['service','出仕年','仕官年','ascending'],
 ['death','卒年','没年','ascending'],
 ['leadership','統','統','descending'],
 ['martial','武','武','descending'],
 ['intellect','知','知','descending'],
 ['politics','政','政','descending'],
 ['virtue','魅','魅','descending'],
 ['experience','經','経','descending'],
 ['status','狀態','状態','ascending']
];
function sortLibraryPeople(people,order,officers,locale){
 if(!order)return people;
 const {column,direction}=order;
 const collator=new Intl.Collator(locale,{numeric:true});
 const records=people.map(person=>{
  const value=column==='experience'?GameOfficerChoices.experience(officers?.[person.id]?.experience)
   :column==='status'?GameI18n.t(personStatus(person)||'',locale)
   :column==='name'?GameI18n.t(person.name,locale):person[column];
  return {person,key:typeof value==='number'&&Number.isFinite(value)?value
   :typeof value==='string'&&value&&value!=='—'?value:null};
 });
 records.sort((a,b)=>{
  // Keep unknown values last in both directions and break ties by stable ID.
  if(a.key===null||b.key===null)return Number(a.key===null)-Number(b.key===null)||a.person.id-b.person.id;
  const comparison=typeof a.key==='number'&&typeof b.key==='number'?a.key-b.key:collator.compare(a.key,b.key);
  return (direction==='ascending'?comparison:-comparison)||a.person.id-b.person.id;
 });
 return records.map(row=>row.person);
}
function showLibrary({search='',filter='all',page=0,focus=null,scroll=0,tableScroll=0,order=null}={}){
 if(!view.catalog.library)return notice('请进入扩展战役查看人物配置状态。');
 const total=view.catalog.library.length;
 const intro=battleText(
  '可依姓名、別名或人物編號搜尋。點選欄名排序，再點一次切換順序。點選武將姓名可查看人物介紹、能力來源與本劇本的登場安排。',
  '名前・別名・人物IDで検索できます。列見出しを押すと並べ替わり、もう一度押すと昇順と降順が切り替わります。武将名から人物紹介、能力の出典、シナリオでの登場予定を確認できます。');
 const headings=libraryColumns.map(([key,tc,ja])=>`<th scope="col"><button type="button" class="library-sort" data-library-sort="${key}">${battleText(tc,ja)}<span class="library-sort-indicator" aria-hidden="true"></span></button></th>`).join('');
 const chronology=view.catalog.library.some(p=>p.chronology_design?.historical_death_year===null)
  ?battleText('＊為本作退場年。', '＊は本作での退場年です。'):'';
 const defaultVirtue=view.catalog.library.some(p=>p.virtue_design?.status==='configured_default')
  ?battleText(' † 為缺少魅力資料時採用的預設德值。',' † は魅力の資料がない場合に使う既定の徳の値です。'):'';
 openDialog(`${total}人武将库`,`<p>${intro}</p><p class="small">${battleText('統、武、知、政、魅依次為統率、武力、智力、政治、魅力（德）。* 表示估算，— 表示缺資料。','統・武・知・政・魅は統率・武力・知力・政治・魅力（徳）です。* は推定値、— は資料なしです。')}</p>${libraryEntrySummary(view.catalog.library,view.game)}<div class="library-tools"><input id="library-search" aria-label="检索武将" placeholder="姓名、别名或人物编号"><select id="library-filter" aria-label="人物筛选"><option value="all">全部${total}人</option>${libraryEntryOptions(isObserver()?null:view.game?.player)}</select></div><div id="library-results" class="library-table-scroll" tabindex="0" role="region" aria-label="武将库"><table class="library-table"><thead><tr>${headings}</tr></thead><tbody></tbody></table></div>${chronology||defaultVirtue?`<p class="small">${chronology}${defaultVirtue}</p>`:''}<div class="library-tools"><button id="library-prev">上一页</button><span id="library-count" aria-live="polite"></span><button id="library-next">下一页</button></div>`,`<button data-cancel>返回战役</button>${view.game&&view.catalog.civil_staff&&!setupPreview?'<button id="library-staff">地方文吏名册</button>':''}`);
 if($('#library-staff'))$('#library-staff').onclick=()=>staffInterface()?.openRegistry();
 const searchInput=$('#library-search'),filterInput=$('#library-filter'),results=$('#library-results');
 const body=results.querySelector('tbody'),sortButtons=results.querySelectorAll('[data-library-sort]');
 searchInput.value=search;
 filterInput.value=filter;
 function draw(){
  const q=searchInput.value.trim(),filter=filterInput.value;
  const people=view.catalog.library.filter(p=>(!q||[p.name,p.person_id,...p.aliases].some(s=>[s,GameI18n.t(s,'zh-Hant'),GameI18n.t(s,'ja')].some(label=>label.includes(q))))&&libraryFilterMatches(p,filter,view.game?.player));
  const sorted=sortLibraryPeople(people,order,view.game?.officers,GameI18n.locale);
  const max=Math.max(0,Math.ceil(people.length/12)-1);
  page=Math.min(page,max);
  for(const button of sortButtons){
   if(button.dataset.librarySort===order?.column)button.parentElement.setAttribute('aria-sort',order.direction);
   else button.parentElement.removeAttribute('aria-sort');
  }
  const yearText=(p,k)=>p.chronology_basis==='historical_estimates'
   ?escapeHtml(p.configuration.history[k].replace('?', '＊')):p[k]??'—';
  body.innerHTML=sorted.slice(page*12,(page+1)*12).map(p=>`<tr><td><span class="officer-identity">${portraitHtml(p.id,'library',false,p.person_id,p.name)}<button type="button" class="person-detail" data-person="${p.id}">${escapeHtml(p.name)}</button>${view.game?.officers?.[p.id]?.alive?ageLabel(view.game.officers[p.id].age):''}</span></td><td>${yearText(p,'birth')}</td><td>${p.service??'—'}</td><td>${yearText(p,'death')}${p.chronology_design?.historical_death_year===null?'＊':''}</td><td>${p.leadership??'—'}</td><td>${p.martial??'—'}</td><td>${p.intellect??'—'}</td><td title="${p.politics_source==='estimated'?battleText('本作估算','本作の推定値'):'政治'}">${p.politics??'—'}${p.politics_source==='estimated'?'*':''}</td><td>${p.virtue??'—'}${p.virtue_design?.status==='configured_default'?'†':''}</td><td>${GameOfficerChoices.experience(view.game?.officers?.[p.id]?.experience)}</td><td>${escapeHtml(personStatus(p)||'—')}</td></tr>`).join('');
  body.querySelectorAll('[data-person]').forEach(el=>el.onclick=()=>{
   const selection={search:searchInput.value,filter:filterInput.value,page,focus:el.dataset.person,scroll:dialog.scrollTop,tableScroll:results.scrollLeft,order};
   showPerson(Number(el.dataset.person),{back:()=>showLibrary(selection)});
  });
  $('#library-count').innerHTML=battleText(`${people.length} 人 · ${page+1}/${max+1} 頁`,`${people.length}人 · ${page+1}/${max+1}ページ`);
  $('#library-prev').disabled=page===0;
  $('#library-next').disabled=page===max;
 }
 for(const button of sortButtons)button.onclick=()=>{
  const column=button.dataset.librarySort;
  const initial=libraryColumns.find(([key])=>key===column)[3];
  const direction=order?.column===column?(order.direction==='ascending'?'descending':'ascending'):initial;
  order={column,direction};
  page=0;
  draw();
 };
 results.addEventListener('library-language-change',draw);
 searchInput.oninput=filterInput.onchange=()=>{page=0;draw();};
 $('#library-prev').onclick=()=>{page--;draw();};
 $('#library-next').onclick=()=>{page++;draw();};
 draw();
 if(focus!==null){
  dialog.scrollTop=scroll;
  results.scrollLeft=tableScroll;
  dialog.querySelector(`[data-person="${focus}"]`)?.focus({preventScroll:true});
 }
}
function sourceEvidence(body,japanese){return `<div data-locale-only="zh-Hant">${body}</div><div data-locale-only="ja" data-l10n-native="ja"><p>${japanese}</p><details class="source-original"><summary>原資料（繁体字中国語）</summary><div data-l10n-original lang="zh-Hant">${body}</div></details></div>`;}
function sourceReference(value){
 if(typeof value!=='string'||value.trim()!==value||!value.startsWith('https://'))return null;
 try{const url=new URL(value);return url.protocol==='https:'&&url.hostname&&!url.username&&!url.password?url.href:null;}catch{return null;}
}
function missionAway(plan,year){
 return plan?.mission_departure_year<=year&&year<plan.start?.[0];
}
function personPlacementEvidence(assignment,showWindow=true){
 const review=assignment?.placement_review,plan=assignment?.appearance_plan;
 if(!review&&!plan)return '';
 const sources=[...new Set((Array.isArray(review?.source_urls)?review.source_urls:[]).map(sourceReference).filter(Boolean))];
 const date=(value,language)=>Array.isArray(value)&&value.length===2&&Number.isInteger(value[0])&&value[0]>0&&Number.isInteger(value[1])&&value[1]>=1&&value[1]<=12?`${value[0]}年${value[1]}月`:language==='ja'?'未確定':'待考';
 const categories={game_reference:['公開遊戲配置參考','公開ゲームの配置資料を参考にした設定'],bounded_career_inference:['有年代界限的生涯推定','年代を限定した経歴に基づく推定'],authorial_region_placement:['本作區域防務配置','本作独自の地域・防衛配置'],historical_career_with_opening_station_inference:['依史料仕履推定開局駐地','史料上の経歴をもとに開始時の駐屯先を推定'],fictional_scenario_adaptation:['假想劇本配置','仮想シナリオの配置']};
 const excluded=['本劇本不登場','本シナリオでは登場しない'];
 const statuses={serving:['開局在籍','開始時に仕官中'],free:['開局在野','開始時に在野'],future_free:['到期於歸城在野待訪','登場期間に指定都市で在野となり、登用を待つ'],excluded,scenario_excluded:excluded};
 if(plan?.status==='future'&&plan.faction){
  const year=view.game?.year??review?.reference_date?.[0];
  statuses.future=missionAway(plan,year)?[`出使中，${plan.start[0]}年歸隊`,`使節として派遣中。${plan.start[0]}年に復帰`]
   :['到期於指定勢力出仕','登場期間に指定勢力へ仕官'];
 }
 return ['zh-Hant','ja'].map(language=>{
  const ja=language==='ja',index=ja?1:0,heading=ja?'配置根拠と初登場の予定':'歸城依據與首次登場安排';
  const category=(categories[review?.historical_certainty]||['本作歸城複核','本作の配置確認'])[index];
  const referenceTitle=typeof review?.title==='string'?review.title:typeof review?.reference_scenario==='string'?review.reference_scenario:null;
  const reference=review?`<p>${ja?'配置根拠':'歸城依據'}：${category}。</p>${review.reference_date?`<p>${ja?'参照年月':'參考年月'}：${date(review.reference_date,language)}。</p>`:''}${referenceTitle?`<p>${ja?'参照シナリオ':'參考劇本'}：${escapeHtml(GameI18n.t(referenceTitle,language))}。</p>`:''}${review.note?(ja?`<details class="source-original"><summary>配置メモの原文（繁体字中国語）</summary><p data-l10n-original lang="zh-Hant">${escapeHtml(GameI18n.t(review.note,'zh-Hant'))}</p></details>`:`<p>${escapeHtml(GameI18n.t(review.note,'zh-Hant'))}</p>`):''}${sources.length?`<p class="small">${sources.map((url,n)=>`<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${ja?'出典':'來源'}${n+1}</a>`).join(' · ')}</p>`:''}`:'';
  const entry=plan?`<p data-appearance-status="${escapeHtml(plan.status||'')}">${ja?'登場区分':'登場方式'}：${(statuses[plan.status]||['安排待考','登場予定は未確定'])[index]}。</p><p>${showWindow?(ja?'初登場の対象期間':'首次登場窗口'):(ja?'初登場の開始月':'首次登場起月')}：${date(plan.start,language)}${showWindow?' — '+date(plan.end,language):''}。</p>${plan.city?`<p>${ja?'予定都市':'安排歸城'}：${escapeHtml(GameI18n.t(cityName(plan.city),language))}。</p>`:''}${['future_free','free'].includes(plan.status)?`<p class="small">${ja?'在野の場所は本作の登場設定です。史実の辞官・下野を示すものではなく、その都市の勢力へ自動的に仕官することもありません。':'在野所在地是本作登場安排，不代表史實退仕，也不會按該城顏色自動改投勢力。'}</p>`:''}`:'';
  return `<section class="person-placement-evidence" data-locale-only="${language}" data-l10n-native="${language}" data-placement-basis="${escapeHtml(review?.basis||'')}"><h3>${heading}</h3>${reference}${entry}<p class="small">${ja?'本作の防衛上の配置は、史料に記録された駐屯を意味しません。実際の所属・現在地は進行中の戦役を基準にしてください。':'本作防務分配不等於史載駐軍；實際在籍與所在地以目前戰局為準。'}</p></section>`;
 }).join('');
}
function virtueDescription(p){
 const d=p.virtue_design;
 if(p.review_547?.charisma)return sourceEvidence(`<p>德${p.virtue} · 採用本作校訂後的魅力值。</p>`,`徳${p.virtue}には本作で調整した魅力を使用します。`);
 if(d?.status==='san14_charisma')return sourceEvidence(`<p><strong>德${p.virtue} · 《三国志14》魅力转换</strong></p><p>有来源魅力数值者将魅力转为本作的德，原始能力值 100 保留。此为游戏属性对应，不是史实品德评分。</p>`,`徳${p.virtue}は『三国志14』の魅力から変換した値です。魅力100もそのまま反映します。ゲームの能力値の対応であり、史実の道徳評価ではありません。`);
 if(d?.status==='configured_default')return sourceEvidence(`<p><strong>德60 · 用户指定默认值</strong></p><p>没有可对应的《三国志14》魅力资料，采用指定默认60。此为本作补充设定，不是史实品德评分。</p>`,`対応する『三国志14』の魅力資料がないため、指定された初期値の徳60を使います。本作の補完設定であり、史実の道徳評価ではありません。`);
 return sourceEvidence('<p>德的来源资料尚未载入，请核对人物库配置。</p>','徳の出典情報を読み込めていません。人物データの設定を確認してください。');
}
function initialStatDescription(p,runtime){
 const initial=p.initialization,source=initial?.source_loyalty;
 const health=Number.isInteger(initial?.health)?initial.health:'—',maximum=p.health_max??'—';
 const sourceLoyalty=source?String(source.display??source.value??'—'):'—';
 const currentLoyalty=runtime?GameOfficerChoices.loyalty(runtime,{isRuler:isRuler(p.id)}):null;
 const affinity={0:['平地','平地'],1:['山地','山地'],2:['水地','水地']}[p.affinity]||['待配置','未設定'];
 const armySource=p.affinity_source?.source_kind||'fallback_design';
 const armyName={0:['平軍','平軍'],1:['山軍','山軍'],2:['水軍','水軍']}[p.affinity]||['待配置','未設定'];
 const armyEvidence={verified_original_rom:['原版ROM資料','原作ROMの資料'],original_table_transcription:['原版公開表轉錄','原作公開表の転記'],design_trait_inference:['生涯特性推定（本作配置）','経歴・特性からの推定（本作設定）'],design_region_inference:['出場地域推定（本作配置）','登場地域からの推定（本作設定）'],retained_design:['沿用本作配置','既存の本作設定を継続'],fallback_design:['本作預設（資料不足）','本作の初期設定（資料不足）'],generated_design:['地方文吏生成配置','地方文吏の生成時設定']}[armySource]||['本作配置','本作設定'];
 return ['zh-Hant','ja'].map((language,index)=>{
  const ja=index===1,sourceFaction=source?.source_faction_label;
  const armyLine=`<p class="small" data-officer-affinity-source="${escapeHtml(armySource)}" data-officer-affinity-code="${p.affinity??''}" data-person-id="${escapeHtml(p.person_id)}">軍種：${armyName[index]} · ${armyEvidence[index]}。</p>`;
  return `<section class="person-initial-stats" data-initial-stat-source="${escapeHtml(p.person_id)}" data-locale-only="${language}" data-l10n-native="${language}">${armyLine}<p>${ja?'初期体力':'初始體力'} <strong data-initial-health="${health}">${health}</strong> · ${ja?'体力上限':'體力上限'} <strong data-health-maximum="${maximum}">${maximum}</strong> · ${ja?'適性':'適性'} ${affinity[index]}。</p>${runtime?`<p>${ja?'現在の体力':'目前體力'} <span data-current-health>${runtime.health}</span> · ${ja?'現在の忠誠':'目前忠誠'} <span data-current-loyalty>${currentLoyalty}</span>。</p>`:''}<p class="small">${source?(ja?'初期体力は原作の公開能力表を転記した値です。':'初始體力採公開原版能力表的轉寫值。'):(ja?'体力の資料が未対応のため、本作の初期値80を使います。':'體力資料尚未對應，採本作初始值80。')}${ja?'上限は従来の設定と初期体力の大きい方を使う本作の設定で、原作の最大体力を表す値ではありません。':'上限採原有上限與初始體力的較大值，是本作設定，不代表原版最大體力。'}</p>${source?`<p>${ja?'原作資料の忠誠':'原版來源表的忠'} <strong data-source-loyalty>${escapeHtml(sourceLoyalty)}</strong>${sourceFaction?` · ${ja?'資料の所属':'來源勢力'} ${escapeHtml(GameI18n.t(sourceFaction,language))}`:''}。</p>`:''}<p class="small">${ja?'初登場時の忠誠は、原作資料で数値と対応勢力が確認でき、同じ勢力に属する場合だけその値を使います。他勢力や資料の「--」の基準値は80、在野は0、現在の君主は「--」です。確認済みの親族・信頼関係があれば、本作の任用時の忠誠基準を別途適用します。登用・勧誘・捕虜の所属変更は人事ルールで計算し、同勢力内の移動とロードでは体力・忠誠を初期化しません。':'首次登場時，只有來源表的忠為數值且明確對應本局同一勢力時才採該值。其他勢力或來源表「--」的基準值採80，在野為0；目前君主顯示「--」。如有已核實的親緣或信任關係，再依本作任用忠誠基準處理。登用、勸誘與俘虜轉屬依人事規則計算；同勢力移動及讀檔不會重置體力與忠誠。'}</p></section>`;
 }).join('');
}
function showPerson(id,{back=showLibrary,fromCity=false,fromList=false,fromTree=false}={}){
 const p=view.catalog.library?.find(x=>x.id===id),runtime=view.game?.officers?.[id];
 const current=view.game?Object.values(view.game.cities).find(c=>c.roster.officer_ids.includes(id))?.id:null;
 if(!p){
  if(!runtime)return;
  const {martial_strength:martial,intellect,politics,virtue}=runtime.profile;
  const nameLabel=name(id),identity={name:nameLabel,person_id:runtime.person_id,martial,intellect,politics,virtue,leadership:runtime.profile.leadership,politics_source:'generated'};
  openPersonDialog(`${nameLabel} · 人物配置`,personProfileHead(id,identity,'live',runtime)+
   (typeof GameEquipment!=='undefined'?GameEquipment.summary(view,id,{locale:GameI18n.locale,bilingual:true}):'')+
   personRosterStats(runtime,isRuler(id))+
   `<p>${battleText('當前戰局','現在の戦役')} · ${escapeHtml(faction(runtime.faction_id))}${current?' · '+escapeHtml(cityName(current)):''}</p>`,
   {back,fromCity,fromList,fromTree});
  return;
 }
 const a=p.era_assignment,experience=GameOfficerChoices.experience(runtime?.experience);
 const abilityKind=p.ability_source?.kind;
 const abilityNote=p.review_547
  ?battleText('以《三國志14》轉錄值為基礎，依史傳校訂部分能力。','『三國志14』の転記値をもとに、史書に照らして一部の能力を調整しました。')
  :{
  historical_authorial_game_design:'武知为参考生涯的本作设计值，并非《三国志14》原始能力。年代含游戏估计，详见来源。',
  san14_dlc_user_screenshot:battleText('五項能力取自《三國志14》196年6月 DLC 畫面。生卒年代含本作估計。','能力値は『三國志14』196年6月のDLC画面から転記。生没年には推定を含みます。')
 }[abilityKind]||(p.politics_source==='san14'
  ?battleText('能力值取自《三國志14》第三方轉錄，年代為遊戲設定。','能力は第三者による『三國志14』の転記値です。年代はゲーム上の設定です。')
  :battleText('缺少可核對的《三國志14》資料，沿用本作設定。','『三國志14』で照合できる資料がないため、本作の設定を使用しています。'));
 const sourceLinks=(p.ability_source?.source_urls||[]).filter(url=>typeof url==='string'&&url.startsWith('https://')).map(url=>`<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">查看人物史料</a>`).join(' · ');
 let reviewLine='';
 if(p.review_547){
  const labels={leadership:['統率','統率'],martial_strength:['武力','武力'],intellect:['智力','知力'],politics:['政治','政治'],charisma:['魅力','魅力']};
  const changes=Object.entries(p.review_547).map(([key,[from,to]])=>
   battleText(...labels[key])+' '+Number(from)+' → '+Number(to));
  const version=p.review_version==='5.50'?'5.50':'5.47';
  reviewLine='<p class="ability-review">Map '+version+' · '+battleText('基礎能力校訂','基本能力の調整')+'　'+changes.join(' · ')+'</p>';
 }
 let abilityEvidence='';
 if(abilityKind==='historical_authorial_game_design'){
  abilityEvidence=sourceEvidence(`<p>${escapeHtml(p.ability_source.notes||'事迹参考与本作能力设计。')}</p>${sourceLinks?`<p>${sourceLinks}</p>`:''}`,'能力は事績を参考にした独自設定です。年代の一部はゲーム用の推定です。採用根拠と出典は原資料で確認できます。');
 }
 if(abilityKind==='san14_dlc_user_screenshot'){
  abilityEvidence=sourceLinks?`<p>${sourceLinks}</p>`:'';
 }
 const pendingNote=p.alive==null?{pending_capacity:'本剧本所属势力的城内容量不足，本人尚未加入战局，不计入在籍人数。',scenario_excluded:'本剧本明确设为不登场，不会在后续月份自动加入。',pending_history:'本剧本的所属或驻城尚待考证，未自动加入战局。',pending_faction:'本剧本尚未接入所属势力，未自动加入战局。'}[a?.status]:null;
 openPersonDialog(`${officerDetailName(p)} · 人物配置`,`${personProfileHead(id,p,runtime?'live':'catalog',runtime)}${reviewLine}${typeof GameEquipment!=='undefined'?(runtime?GameEquipment.summary(view,id,{locale:GameI18n.locale,bilingual:true}):GameEquipment.render(p.equipment,{id:p.id,locale:GameI18n.locale,bilingual:true})):''}${initialStatDescription(p,runtime)}<p class="small">${p.review_547?battleText('政治','政治は'):p.politics_source==='estimated'?battleText('政治由知力與德值按 2 比 1 估算。','政治は知力と徳を 2 対 1 で加重した推定値です。'):battleText('五項基礎能力採用《三國志14》數值。','基本能力5項目は『三國志14』の値です。')}${battleText('影響農商開發、旬糧、親善、同盟、勸誘及策反。','農業・商業開発、旬ごとの兵糧、親善、同盟、勧誘と寝返りに影響します。')}</p>${p.career||p.study_gain?`<p class="small" data-career>${battleText(
  `本年基礎知 ${p.career?.base??p.base_intellect} · 修學 ＋${p.study_gain||0} · 目前知 ${p.intellect}`,
  `本年の基礎知 ${p.career?.base??p.base_intellect}・修学 ＋${p.study_gain||0}・現在の知 ${p.intellect}`)}
  ${p.career?.next_year?battleText(`下次成長 ${p.career.next_year} 年 · 成熟值 ${p.career.final}`,`次の成長は${p.career.next_year}年・最終基礎値 ${p.career.final}`):''}</p>`:''}${runtime?sourceEvidence(`<p>经 ${experience} · 原始经验 ${runtime.experience} · 经验等级 ${runtime.tier}。经沿用原版显示规则：原始经验每50点显示1；战斗等级单独按经验门槛判定。</p>`,`経 ${experience}・累積経験値 ${runtime.experience}・経験段階 ${runtime.tier}。原作と同じく累積経験値50点を「経」1として表示し、戦闘の段階は別の経験値境界で判定します。`):''}<p>${abilityNote}</p>${abilityEvidence}${pendingNote?`<p class="person-entry-status">${pendingNote}</p>`:''}${virtueDescription(p)}${p.debut?sourceEvidence(`<p>${p.debut} 年滿 13 歲登場，可婚配。${p.service} 年滿 15 歲起可入仕。</p>`,`<p>${p.debut}年に13歳で登場し、縁組可能。${p.service}年に15歳で仕官可能。</p>`):''}${a?.placement_review||a?.appearance_plan?personPlacementEvidence(a,false):''}${p.alive?`<p>当前战局：${escapeHtml(p.year_state==='uncommissioned'?battleText('未入仕','未仕官'):p.faction?faction(p.faction):'在野')} · ${escapeHtml(cityName(current||p.location||'待归城'))}</p>`:''}`,{back,fromCity,fromList,fromTree});
 if(typeof GameDialogue!=='undefined'){
  const notes=['zh-Hant','ja'].map(language=>{
   const basis=GameDialogue.relation(view,id,language);
   if(!basis)return '';
   const metadata=view.catalog.officer_relations?.officers?.[String(id)];
   const sources=(metadata?.sources||[]).filter(url=>typeof url==='string'&&/^https?:\/\//.test(url)).map((url,index)=>`<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">史料 ${index+1}</a>`).join(' · ');
   return `<aside class="dialogue-identity-note" data-officer-relation="${id}" data-locale-only="${language}" data-l10n-native="${language}"${GameI18n.locale===language?'':' hidden'}><p>${escapeHtml(basis)}</p>${sources?`<p>${sources}</p>`:''}</aside>`;
  }).join('');
  if(notes){dialog.querySelector('.person-profile-head')?.insertAdjacentHTML('afterend',notes);GameI18n.apply();}
 }
}
let officerBiographyRequest;
function requestOfficerBiographies(){
 if(!officerBiographyRequest){
  officerBiographyRequest=Promise.resolve().then(async()=>{
   const path='/assets/officer-biographies.json';
   const response=await fetch(globalThis.GamePaths?.asset(path)||path);
   if(!response.ok)throw new Error('Biography data unavailable');
   const body=await response.json(),people=body?.people;
   if(body?.schema!=='tk2-officer-biographies-v1'||!people||typeof people!=='object'||Array.isArray(people))throw new Error('Invalid biography data');
   return people;
  }).catch(()=>{officerBiographyRequest=null;return null;});
 }
 return officerBiographyRequest;
}
function officerBiographySection(personId){
 const generated=/^clerk-(?:\d{6}|1000000)$/.test(personId||'')&&personId!=='clerk-000000';
 const child=generated&&view?.game?.extension?.households?.children?.[personId];
 const content=generated?`<p data-biography-kind="generated">${child?battleText('此人物出生於本局，親屬紀錄見家譜。','この戦役で生まれた人物です。親族は家系図で確認できます。'):battleText('此人物是本作在戰役中生成的文吏。','この文吏は本作の戦役中に生成された人物です。')}</p>`:
  `<p data-biography-kind="loading">${battleText('正在載入人物資料…','人物資料を読み込み中…')}</p>`;
 return `<section class="person-biography" data-officer-biography="${escapeHtml(personId||'')}"${generated?'':' aria-busy="true"'}><h3>${battleText('人物介紹','人物紹介')}</h3><div data-biography-content>${content}</div></section>`;
}
function officerBiographyDetails(entry,unavailable){
 const labels={historical:['史料記載','史料に記載'],literary:['文學人物','文学上の人物'],unverified:['史料待核','史料未確認']};
 const kind=Object.hasOwn(labels,entry?.kind)?entry.kind:null,zh=typeof entry?.zh==='string'&&entry.zh.trim(),ja=typeof entry?.ja==='string'&&entry.ja.trim();
 if(!kind||!zh)return unavailable?`<p data-biography-kind="unavailable">${battleText('暫時無法載入人物介紹。','人物紹介を読み込めませんでした。')}</p>`:
  `<p data-biography-kind="unverified">${battleText('目前缺少已核實的人物生平資料。','確認済みの人物資料はまだありません。')}</p>`;
 const profileText=ja?battleText(zh,ja):`<span data-locale-only="zh-Hant" data-l10n-native="zh-Hant" ${GameI18n.locale==='ja'?'hidden':''}>${escapeHtml(zh)}</span><span data-locale-only="ja" data-l10n-native="ja" ${GameI18n.locale==='ja'?'':'hidden'}><span class="small">紹介文（繁体字中国語）：</span><span data-l10n-original lang="zh-Hant">${escapeHtml(zh)}</span></span>`;
 const refs=new Map();
 for(const source of Array.isArray(entry.sources)?entry.sources:[]){
  const url=sourceReference(source?.url),title=typeof source?.title==='string'&&source.title.trim();
  if(url&&title&&!refs.has(url))refs.set(url,title);
 }
 const links=[...refs].map(([url,title])=>`<a data-biography-source href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer" data-l10n-original lang="zh-Hant">${escapeHtml(title)}</a>`).join('');
 return `<p class="small person-biography-kind" data-biography-kind="${kind}">${battleText(...labels[kind])}</p><p data-biography-text>${profileText}</p>${links?`<div class="person-biography-sources small">${battleText('資料來源：','出典：')}${links}</div>`:''}`;
}
async function loadOfficerBiography(section){
 if(!section?.hasAttribute?.('aria-busy'))return;
 const personId=section.dataset.officerBiography;
 const people=personId?await requestOfficerBiographies():{};
 if(!section.isConnected)return;
 const entry=people&&Object.hasOwn(people,personId)?people[personId]:null;
 section.querySelector('[data-biography-content]').innerHTML=officerBiographyDetails(entry,!people);
 section.removeAttribute('aria-busy');
}
function ageLabel(age){
 const valid=Number.isInteger(age)&&age>=0;
 return `<small data-person-age="${valid?age:''}">${valid?battleText(age+'歲',age+'歳'):'—'}</small>`;
}
function personProfileHead(id,p,mode,record){
 const age=record?.age??(p.birth&&view.game?view.game.year-p.birth:null);
 const short=mode==='pending'||mode==='reference';
 const experience=GameOfficerChoices.experience(record?.experience);
 const abilities=[
  ['leadership','統率',p.leadership],['martial','武力',p.martial],
  ['intellect',battleText('智力','知力'),p.intellect],['politics','政治',p.politics],['charisma','魅力',p.virtue]
 ];
 const ratings=abilities.map(([key,title,value])=>{
  const estimated=key==='politics'&&p.politics_source==='estimated';
  return `<div data-rating="${key}"><dt>${title}</dt><dd>${escapeHtml(value??'—')}${estimated?'<sup>*</sup>':''}</dd></div>`;
 }).join('');
 const troops=record?.troops!=null?`兵力 <strong data-officer-profile-troops>${escapeHtml(record.troops)}</strong> · `:'';
 const note=p.politics_source==='estimated'?battleText('* 政治為本作估算。','* 政治は本作の推定値です。'):'';
 const ceremony=mode==='live'&&GamePortraits.ceremonyAvailable?.(p.person_id)?
  `<details class="court-dress"><summary>${battleText('大典冕服','大典の冕服')}</summary>${GamePortraits.html(p.person_id,p.name,{size:'detail',enthroned:true})}</details>`:'';
 return `<div class="person-profile-head" tabindex="-1" data-officer-profile="${escapeHtml(id)}" data-officer-profile-mode="${mode}">${mode==='pending'?GamePortraits.civilHtml(record.portrait,p.name):portraitHtml(id,'detail',true,p.person_id,p.name)}<div class="person-profile-summary">
  <button type="button" data-lineage-open="${escapeHtml(p.person_id)}">${battleText('家譜','家系図')}</button>
  <dl class="person-abilities">${ratings}</dl>
  <p>${battleText('年齡','年齢')} ${ageLabel(age)}${short?'':` · ${troops}<span>经</span> ${experience} ${note}`}</p>${mode==='live'?personPayroll(record):''}
  ${short?'':`<p class="small">${battleText('統率 50 時攻軍、攻城與防禦為 100%，每 10 點增減 6%，不影響機動與破城。太守統率強化反擊與城門耐久。武力影響戰法傷害、單挑與募兵。','統率 50 で対部隊攻撃・攻城・防御は 100％、10 ごとに 6％増減します。機動・破城は変わりません。太守の統率は反撃と城門の耐久に、武力は戦法の威力・一騎討ち・募兵に影響します。')}</p>`}
 </div></div>${ceremony}${officerBiographySection(p.person_id)}`;
}
function personRosterStats(record,ruler,opening=false){
 const health=escapeHtml(record.health??'—'),loyalty=escapeHtml(GameOfficerChoices.loyalty(record,{isRuler:ruler}));
 return `<p>${opening?battleText('開局體力','開始時の体力'):battleText('目前體力','現在の体力')} <span data-current-health>${health}</span> · ${opening?battleText('開局忠誠','開始時の忠誠'):battleText('目前忠誠','現在の忠誠')} <span data-current-loyalty>${loyalty}</span></p>`;
}
function personPayroll(record){
 if(!record?.alive||!record.faction_id||record.faction_id==='neutral')return '';
 if(isRuler(record.runtime_id))return `<p data-officer-payroll>${battleText('君主免領月俸','君主の俸給なし')}</p>`;
 const staff=view.catalog?.civil_staff?.rules,clerk=String(record.runtime_id).startsWith('clerk-');
 const payroll=view.catalog?.payroll;
 const band=Math.floor(record.experience/payroll?.experience_per_band);
 const wage=clerk?{gold:staff?.monthly_salary,grain:staff?.monthly_salary_grain}:payroll?.officer_wages?.[band];
 if(!Number.isInteger(wage?.gold)||!Number.isInteger(wage?.grain))return '';
 const shortage=view.game?.extension?.payroll?.shortfalls?.[record.runtime_id];
 const received=shortage?battleText(
  ` · 本月實發 ${shortage.gold_paid}/${shortage.gold} 金、${shortage.grain_paid}/${shortage.grain} 糧，連續 ${shortage.turns} 旬`,
  `・今月の支給は金 ${shortage.gold_paid}/${shortage.gold}、兵糧 ${shortage.grain_paid}/${shortage.grain}、連続 ${shortage.turns} 旬`):'';
 return `<p data-officer-payroll>${battleText(`月俸 ${wage.gold} 金、${wage.grain} 糧`,`月俸は金 ${wage.gold}、兵糧 ${wage.grain}`)}${received}</p>`;
}
function officerDetailName(person){
 const title=person.regnal_title?.['zh-Hans'];
 return title?`${person.name}（${title}）`:person.name;
}
function lineageProfile(p,back,preview){
 if(!preview&&(p.record||p.live))return showPerson(p.slot,{back,fromTree:true});
 const [leadership,martial,intellect,politics,virtue]=p.stats;
 const profile={person_id:p.key,name:p.name,leadership,martial,intellect,politics,virtue};
 const age=p.age??(p.birth&&preview?preview.year-p.birth:null);
 const state=p.pending?(p.alive?battleText('未入仕','未仕官'):battleText('已故','故人')):preview?battleText('劇本開局預覽','シナリオ開始時'):battleText('家譜人物 · 未列入本局武將名冊','家系図の人物・今戦役の武将名簿外');
 const child=p.child;
 const date=child?Math.floor(child.birth/12)+'年'+(child.birth%12+1)+'月':'';
 const birth=child?' · '+battleText(date+'出生',date+'生まれ'):'';
 const multiple=child?.multiple?' · '+battleText(child.multiple+'胞胎 · 第'+child.order+'人',child.multiple+'つ子・'+child.order+'人目'):'';
 openPersonDialog(p.name+' · '+battlePlain('武將情報','武将情報'),
  personProfileHead(p.key,profile,p.pending?'pending':'reference',{age,portrait:p.portrait})+
  '<p>'+state+birth+multiple+'</p>',{back,fromTree:true,opening:!!preview});
}
function openPersonDialog(title,body,{back,fromCity,fromList,fromTree=false,opening=false,officer}){
 const button=fromTree?'<button type="button" id="back-lineage">'+battleText('返回家譜','家系図に戻る')+'</button>':fromCity?`<button type="button" id="back-city-roster">${battleText('返回都市情報','都市情報に戻る')}</button>`:fromList?'':'<button type="button" id="back-library">返回武将库</button>';
 openDialog(title,body,button+`<button data-cancel>${opening?'关闭资料':'返回战役'}</button>`);
 const returnButton=!fromList&&$(fromTree?'#back-lineage':fromCity?'#back-city-roster':'#back-library');
 if(returnButton)returnButton.onclick=back;
 const entry=$('[data-lineage-open]');
 if(entry&&typeof GameLineage!=='undefined')entry.onclick=fromTree?back:()=>{
  const preview=opening?setupPreview:null;
  const key=entry.dataset.lineageOpen;
  GameLineage.open({view,preview,key,dialog,openDialog,current:()=>view,faction,
   request:path=>request(path,undefined,{refreshOnConflict:false}),
   opening:officer&&{key,name:officer.name,record:officer,age:officer.age,
    stats:[officer.leadership,officer.martial_strength,officer.intellect,officer.politics,officer.virtue]},
   restore:()=>loadOfficerBiography($('[data-officer-biography]')),
   profile:(p,reopen)=>lineageProfile(p,reopen,preview)});
 };
 $('.person-profile-head[data-officer-profile]')?.focus?.();
 GameI18n.apply?.();
 void loadOfficerBiography($('[data-officer-biography]'));
}
function showOpeningOfficer(officer,{year,month,city,cityName:place,back}){
 const profile={...officer,martial:officer.martial_strength};
 openPersonDialog(`${officerDetailName(officer)} · 人物配置`,personProfileHead(officer.id,profile,'preview',officer)+
  `<p>${battleText('劇本開局預覽','シナリオ開始時')} · ${GameCalendar.text({year,month,day:1})} · ${escapeHtml(city.owner_name)} · ${escapeHtml(place)}</p>`+
  personRosterStats(officer,officer.is_ruler,true)+
  (typeof GameEquipment!=='undefined'?GameEquipment.render(officer.equipment,{id:officer.id,locale:GameI18n.locale,bilingual:true}):''),
  {back,fromCity:true,opening:true,officer});
}
function battleText(tc,ja){return `<span data-locale-only="zh-Hant" data-l10n-native="zh-Hant" ${GameI18n.locale==='ja'?'hidden':''}>${escapeHtml(tc)}</span><span data-locale-only="ja" data-l10n-native="ja" ${GameI18n.locale==='ja'?'':'hidden'}>${escapeHtml(ja)}</span>`;}
function battlePlain(tc,ja){return GameI18n.locale==='ja'?ja:tc;}
function journalRows(entries){
 if(!entries.length)return '';
 // Resolve each city once per rendering, so a new scenario or renamed seat
 // never reuses another view's labels. Keep the historical replacement order.
 const changes=[];
 for(const city of view.catalog.cities){
  const label=cityName(city.id);
  if(city.administrative_name&&city.administrative_name!==label)changes.push([city.administrative_name,label]);
 }
 return entries.map(entry=>{
  const line=changes.reduce((s,[before,after])=>s.replaceAll(before,after),entry);
  const date=/^(\d+年\d+月(?:[上中下]旬)?)　/u.exec(line);
  const stamp=date?`<span class="journal-date">${escapeHtml(date[1])}</span>`:'';
  return `<li>${stamp}<span class="journal-text">${escapeHtml(date?line.slice(date[0].length):line)}</span></li>`;
 }).join('');
}
function expandJournal(){
 if(busy||!view?.game||dialog.open)return;
 const rows=view.game.log.slice().reverse();
 const body=rows.length?`<ol class="journal-history" tabindex="0">${journalRows(rows)}</ol>`
  :`<p class="journal-history" tabindex="0">${battleText('尚無戰報。','報告はまだありません。')}</p>`;
 openDialog('',body,`<button type="button" data-cancel>${battleText('關閉','閉じる')}</button>`);
 $('#dialog-title').innerHTML=battleText('戰報','報告')+` <small>${rows.length} ${battleText('則','件')}</small>`;
 dialog.querySelector('.journal-history').focus({preventScroll:true});
}
function battleTactical(){return typeof GameBattleScene==='undefined'?null:GameBattleScene.tacticalView(view);}
function battlePlacement(){const p=battleTactical()?.placement;return p?.pending?p:null;}
function placementPoint(){return battleDestination||battlePosition(battlePlacement()?.actor);}
function placementAllowed(point){return !!point&&battlePlacement()?.cells?.some(p=>p.x===point.x&&p.y===point.y)===true;}
function battlePosition(id){return typeof GameBattleScene==='undefined'?null:GameBattleScene.unitPosition(view,id);}
function battleActor(){return battleTactical()?.actors?.[String(actor)]||null;}
function battlePlayerSide(){
 return typeof GameBattleView==='undefined'?(view.game.battle.attacker===view.game.player?'attackers':'defenders'):GameBattleView.playerSide(view);
}
function battleOfficerControllable(id){
 return typeof GameBattleView==='undefined'||GameBattleView.canCommandOfficer(view,id);
}
function battleCoalitionAffiliation(id){
 const extended=view.game.battle.extended;
 if(!extended?.coalition&&!extended?.reinforcements)return '';
 const owner=view.game.officers[String(id)]?.faction_id;
 return owner?`<small data-battle-unit-faction="${escapeHtml(owner)}">${escapeHtml(faction(owner))}</small>`:'';
}
function battleClaimant(battle){
 const extended=battle.extended, owners=extended.coalition?.provisions;
 const owner=id=>view.game.officers[String(id)]?.faction_id;
 const eligible=battle.attackers.filter(unit=>owner(unit.id)&&(!owners||Object.hasOwn(owners,owner(unit.id)))
  &&view.game.officers[String(unit.id)]?.alive&&!Object.hasOwn(extended.surrenders,unit.id));
 const claimants=[extended.occupation?.actor,extended.capture_actor];
 const ident=claimants.find(id=>eligible.some(unit=>unit.id===id))??eligible.find(unit=>unit.troops>0)?.id;
 return owner(ident)||battle.attacker;
}
function openBattleReinforcements(){
 const options=view.catalog.battle_reinforcements;
 if(!options?.sources.length)return;
 const battleId=view.game.battle.id;
 openDialog(battlePlain('調派援軍','援軍の派遣'),
  `<label>${battleText('出發城池','出発都市')} <select id="battle-reinforce-source">${options.sources.map(row=>`<option value="${escapeHtml(row.city)}">${escapeHtml(cityName(row.city))}</option>`).join('')}</select></label><div id="battle-reinforce-options"></div><p id="battle-reinforce-quote" role="status"></p>`,
  `<button data-cancel>${battleText('取消','取消')}</button><button id="battle-reinforce-confirm" class="primary" disabled>${battleText('確認派兵','派遣を確定')}</button>`);
 const source=$('#battle-reinforce-source'), confirm=$('#battle-reinforce-confirm');
 let request=null;
 function renderSource(){
  const row=options.sources.find(row=>row.city===source.value);
  const modes={land:['陸路','陸路'],river:['水路','水路'],sea:['海路','海路']};
  const shortcuts=usesLogisticsV2()&&row.routes.length>1?`<button type="button" id="reinforce-fastest">${battleText('最快','最速')}</button><button type="button" id="reinforce-minimum">${battleText('最低耗糧','最小消費')}</button>`:'';
  $('#battle-reinforce-options').innerHTML=`<label>${battleText('行軍路線','行軍経路')} <select id="battle-reinforce-route">${row.routes.map(route=>`<option value="${escapeHtml(route.id)}">${battlePlain(...(modes[route.mode]||[route.mode,route.mode]))} · ${route.days} ${battlePlain('日','日')}</option>`).join('')}</select></label>${shortcuts}<fieldset><legend>${battleText(`選擇武將（最多 ${options.remaining} 名）`,`武将を選択（最大 ${options.remaining} 名）`)}</legend>${row.officers.map(id=>`<label class="domestic-toggle"><input type="checkbox" data-reinforce-officer="${escapeHtml(id)}">${escapeHtml(officerChoiceText(id))}</label>`).join('')}</fieldset>`;
  const routeSelect=$('#battle-reinforce-route');
  const checks=[...document.querySelectorAll('#battle-reinforce-options [data-reinforce-officer]')];
  let fastest,cheapest;
  function update(){
   const route=row.routes.find(route=>route.id===routeSelect.value);
   const ids=checks.filter(input=>input.checked).map(input=>GameOfficerChoices.ref(input.dataset.reinforceOfficer));
   const troops=ids.reduce((sum,id)=>sum+view.game.officers[String(id)].troops+100,0);
   const rationCost=plan=>plan.provisions?Math.ceil(troops*(plan.provisions.outbound+plan.provisions.returning)/plan.provisions.denominator):Math.ceil(troops*2*plan.days/options.denominator);
   fastest=row.routes[0];
   cheapest=row.routes.reduce((best,current)=>rationCost(current)<rationCost(best)?current:best,fastest);
   const grain=rationCost(route);
   const short=grain>row.grain;
   const allowed=ids.length>0&&ids.length<=options.remaining&&!short&&view.game.battle?.id===battleId;
   confirm.disabled=!allowed;
   request=allowed?{battle_id:battleId,source:row.city,route:route.id,officers:ids}:null;
   const p=route.provisions;
   const base=Math.ceil(troops*route.days/options.denominator);
   const outbound=p?Math.ceil(troops*p.outbound/p.denominator):base;
   const detail=p?.modes?battlePlain(
    ` · ${route.distance_km}km · 基礎 ${base} · 額外 ${outbound-base} · 預留返程 ${grain-outbound} · `,
    `・${route.distance_km}km・基本 ${base}・追加 ${outbound-base}・帰路 ${grain-outbound}・`)+
    logisticsTiming(p.modes,p.ticks_per_day,p.percent):'';
   $('#battle-reinforce-quote').textContent=battlePlain(
    `預計第${route.arrival}日抵達 · 往返備糧 ${grain}／庫存 ${row.grain} · 最快 ${fastest.days}日／${rationCost(fastest)}糧 · 最低耗糧 ${cheapest.days}日／${rationCost(cheapest)}糧 · 1 本命令書${short?' · 糧不足':''}`,
    `第${route.arrival}日到着予定・往復の糧 ${grain}／備蓄 ${row.grain}・最速 ${fastest.days}日／${rationCost(fastest)}糧・最小 ${cheapest.days}日／${rationCost(cheapest)}糧・命令書1冊${short?'・糧不足':''}`)+detail;
  }
  routeSelect.onchange=update;
  for(const input of checks)input.onchange=update;
  update();
  if(shortcuts){
   $('#reinforce-fastest').onclick=()=>{routeSelect.value=fastest.id;update();};
   $('#reinforce-minimum').onclick=()=>{routeSelect.value=cheapest.id;update();};
  }
 }
 source.onchange=renderSource;
 confirm.onclick=async()=>{if(request&&await command('battle_reinforce',request))dialog.close();};
 renderSource();
 GameI18n.apply();
}
function battleTargetAllowed(kind){return view.game?.phase==='battle'&&battleActor()?.can_act===true&&(battleActor()?.[kind+'_targets']||[]).some(id=>String(id)===String(target));}
function battleActionReason(kind){const row=battleActor();return row?.[kind+'_reasons']?.[String(target)]||row?.reason||battlePlain('目前無法執行此行動。','現在、この行動は実行できません。');}
function battleMoveQuote(){return battleActor()?.reachable?.find(p=>p.x===battleDestination?.x&&p.y===battleDestination?.y)||null;}
function selectBattleUnit(side,id){
 if(busy||view.game?.phase!=='battle')return;
 if(battlePlacement()||side==='actor'&&!battleOfficerControllable(id))return;
 if(side==='actor')actor=id;else target=id;
 battleDestination=null;gameAudio.play('click');renderBattle();
}
function selectBattleCell(point){
 if(busy||view.game?.phase!=='battle'||!Number.isInteger(point?.x)||!Number.isInteger(point?.y)||point.x<0||point.x>=31||point.y<0||point.y>=19)return;
 if(battlePlacement()&&!placementAllowed(point))return;
 battleDestination={x:point.x,y:point.y};renderBattle();
}
function navigateBattleCell(dx,dy){
 const point=battleDestination||battlePosition(actor);if(!point)return;
 selectBattleCell({x:Math.max(0,Math.min(30,point.x+dx)),y:Math.max(0,Math.min(18,point.y+dy))});
}
function battleKeyboard(event){
 if(battlePlacement()){
  if(event.defaultPrevented||event.isComposing||event.ctrlKey||event.metaKey||event.altKey||busy||dialog.open||document.querySelector('dialog[open]'))return;
  const focus=event.target||document.activeElement;if(focus?.isContentEditable||focus?.closest?.('input,select,textarea,[contenteditable],[data-language-picker]'))return;
  if(focus?.closest?.('button,a,summary,[role="button"]')&&!focus.closest?.('#stage,#inspector'))return;
  const direction={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[event.key];
  if(direction){event.preventDefault();navigateBattleCell(...direction);}
  else if(event.key==='Enter'||event.key.toLowerCase()==='a'){event.preventDefault();if(!event.repeat)void confirmBattlePlacement();}
  return;
 }
 if(view?.game?.battle?.extended?.siege&&!view.game.battle.extended.duel){siegeUI?.keyboard(event);return;}
 if(event.defaultPrevented||event.isComposing||event.ctrlKey||event.metaKey||event.altKey||busy||(typeof battleScene!=='undefined'&&battleScene?.playing)||view?.game?.phase!=='battle'||view.game.battle?.extended?.duel||!battleActor()?.can_act)return;
 if(dialog.open||$('#event-dialog')?.open||document.querySelector('dialog[open]'))return;
 const focus=event.target||document.activeElement;
 if(focus?.isContentEditable||focus?.closest?.('input,select,textarea,[contenteditable]:not([contenteditable="false"]),[role="textbox"],[data-language-picker]'))return;
 // A selected roster row or direction button retains focus after redraws.
 // Arrow navigation must work there as well as on the canvas, without taking
 // over the language picker, main menu or unrelated native button activation.
 if(focus?.closest?.('button,a,summary,[role="button"]')&&!focus.closest?.('#stage,#inspector'))return;
 const direction={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[event.key];
 if(direction){event.preventDefault();navigateBattleCell(...direction);}
 else if(event.key==='Enter'&&!event.repeat&&battleMoveQuote()&&(!focus?.closest?.('button,a,summary,[role="button"]')||focus.closest?.('[data-battle-nav],#battle-move,[data-actor],[data-target]'))){event.preventDefault();void confirmBattleMove();}
 else if(event.key==='Escape'&&battleDestination){event.preventDefault();battleDestination=null;renderBattle();}
}
async function confirmBattlePlacement(){const p=battlePlacement(),point=placementPoint();if(busy||!p||!placementAllowed(point))return false;return command('battle_place',{battle_id:view.game.battle.id,actor:p.actor,x:point.x,y:point.y});}
async function confirmBattleMove(){
 if(battlePlacement())return confirmBattlePlacement();
 if(busy||view.game?.phase!=='battle'||!battleMoveQuote()||!battleActor()?.can_act)return false;
 const b=view.game.battle,point={...battleDestination};return command('battle_move',{battle_id:b.id,actor,x:point.x,y:point.y});
}
function tacticUnavailable(t,b){
 const board=view.catalog.battle_tactical,row=board?.actors?.[String(actor)],targets=row?.tactic_targets?.[String(t.id)]||[];
 if(board?.schema!=='tk2-battle-tactical-view-v1'||board.battle_id!==b.id)return '戰場行動資料尚未就緒。';
 return targets.some(id=>String(id)===String(target))?'':row?.tactic_reasons?.[String(t.id)]?.[String(target)]||row?.reason||'目前無法施放此計略。';
}
function tactics(b){
 const board=battleTactical(),choices=view.catalog.tactics.map(t=>({...t,unavailable:tacticUnavailable(t,b)}));
 const points=board?.points?.[board.side]??'—',maximum=board?.caps?.[board.side]??'—';
 openDialog('选择计略',`<p>${escapeHtml(officerChoiceText(actor))}<br>目标：${escapeHtml(officerChoiceText(target))}</p><p>${battleText(`本方共用機動力 ${points}/${maximum}。`,`自軍共通の機動力 ${points}/${maximum}。`)}</p><label class="field">${battleText('計略','計略')}<select id="tactic-choice">${choices.map(t=>`<option value="${t.id}" ${t.unavailable?`disabled title="${escapeHtml(GameI18n.t(t.unavailable))}"`:''}>${escapeHtml(GameI18n.t(t.name))} · ${board?.tactic_costs?.[t.id]??'—'}${battlePlain('機動','機動')}${t.unavailable?battlePlain('（不可用）','（使用不可）'):''}</option>`).join('')}</select></label><p id="tactic-description"></p><div id="tactic-effect-preview" role="status" aria-live="polite"></div><p class="small">${battleText('射程、地形、擾亂與機動力條件由實際戰場判定；確定前不扣機動力或抽取結果。','射程・地形・混乱・機動力の条件は実際の戦場で判定します。確定前に機動力の消費や抽選は起こりません。')}</p>`,'<button data-cancel>取消</button><button id="confirm-tactic" class="primary">施放计略</button>');
 $('#tactic-choice').value=String(choices.find(t=>!t.unavailable)?.id??'');
 const change=()=>{const selected=choices.find(t=>String(t.id)===$('#tactic-choice').value);$('#tactic-description').textContent=selected?.id===11&&b.extended.field_ambushes?battlePlain('確認設伏支出100兵。伏點固定在本格，敵軍進入周圍兩格森林可觸發，第五個戰日結束時失效。','設置時に兵100を消費します。伏兵はこのマスに留まり、周囲2マスの森林で敵に発動し、5回目の戦闘日終了で失効します。'):selected?.description||battlePlain('目前沒有可施放的計略。','現在、使用できる計略はありません。');$('#confirm-tactic').disabled=!selected||!!tacticUnavailable(selected,b);$('#tactic-effect-preview').innerHTML=selected&&typeof GameTacticEffects!=='undefined'?GameTacticEffects.summary(view,actor,target,selected.id):'';GameI18n.apply();};$('#tactic-choice').onchange=change;change();
 $('#confirm-tactic').onclick=async()=>{const t=choices.find(t=>String(t.id)===$('#tactic-choice').value);if(!t)return;const reason=tacticUnavailable(t,view.game.battle);if(reason)return notice(reason,true);if(await command('tactic',{battle_id:b.id,actor,target,tactic:t.id}))dialog.close();};
}
function battleFacilityName(kind){return ({hospital:battlePlain('醫館','医館'),market:battlePlain('米屋','米屋'),armory:battlePlain('武器屋','武器屋')})[kind]||battlePlain('戰場設施','戦場施設');}
function openBattleFacility(){
 const b=view.game?.battle,ident=actor,site=battleActor()?.facility;
 if(busy||view.game?.phase!=='battle'||!b||!site||!battleActor()?.can_act)return;
 const header=`<div class="battle-facility-art">${typeof GameOriginalUI==='undefined'?'':site.kind==='hospital'?GameOriginalUI.icon('facility-hospital',{locale:GameI18n.locale}):GameOriginalUI.scene(site.kind,{locale:GameI18n.locale})}</div><p>${escapeHtml(officerChoiceText(ident))}</p><p class="small">${battleText('移動至原版戰場村落後可使用；不消耗戰略命令書。','原作の戦場の村へ移動すると利用できます。戦略の命令書は使いません。')}</p><p class="battle-facility-resources"><span>${battleText('資金','資金')} ${site.gold}</span><span>${battleText('隨軍糧','携行兵糧')} ${site.grain}</span><span>${battleText('體力','体力')} ${site.health}/${site.max_health}</span></p>`;
 let body='',footer='';
 if(site.kind==='hospital'){
  body=`<p>${battleText(`療傷費用：資金 ${site.medical_gold}。`,`治療費：資金 ${site.medical_gold}。`)}</p>`;
  footer=`<button id="battle-facility-treat" class="primary" ${site.health>=site.max_health||site.gold<site.medical_gold?'disabled':''}>${battleText('療傷','治療')}</button>`;
 }else if(site.kind==='market'){
  const trade=site.trade;
  const shared=trade.market_stock===undefined?'':battleText(
   `與城內及雙方共用市場庫存 ${trade.market_stock} 糧 · 可買 ${trade.max_batches} 批`,
   `都市と両軍の共通市場在庫 ${trade.market_stock} 糧 ・ 購入上限 ${trade.max_batches} 口`);
  body=`${shared?`<p id="battle-market-inventory">${shared}</p>`:''}<label class="field">${battleText('交易批數','取引する口数')}<input id="battle-facility-batches" type="number" min="1" max="${trade.max_batches}" value="${trade.max_batches?1:0}" step="1" ${trade.max_batches?'':'disabled'}></label><p id="battle-facility-trade-preview"></p>`;
  footer=`<button id="battle-facility-buy-grain" class="primary" ${trade.max_batches?'':'disabled'}>${battleText('購入兵糧','兵糧を購入')}</button>`;
 }else if(site.kind==='armory'){
  body=`<label class="field">${battleText('裝備部位','装備部位')}<select id="battle-facility-slot"><option value="weapon">${battlePlain('武器','武器')}</option><option value="armor">${battlePlain('防具','防具')}</option></select></label><label class="field">${battleText('出售裝備','販売装備')}<select id="battle-facility-item"></select></label><div id="battle-facility-equipment-preview"></div>`;
  footer=`<button id="battle-facility-buy-equipment" class="primary">${battleText('確認購買','購入を確定')}</button>`;
 }
 openDialog(battleFacilityName(site.kind),header+body,`<button data-cancel>${battleText('返回戰場','戦場に戻る')}</button>${footer}`);
 const submit=async(action,extra={})=>{if(await command('battle_facility',{battle_id:b.id,actor:ident,action,...extra}))dialog.close();};
 if(site.kind==='hospital')$('#battle-facility-treat').onclick=()=>submit('treat');
 if(site.kind==='market'){
  const input=$('#battle-facility-batches'),preview=$('#battle-facility-trade-preview'),trade=site.trade;
  const update=()=>{const count=Math.min(trade.max_batches,Math.max(1,Math.trunc(Number(input.value)||1)));input.value=String(count);preview.textContent=GameFacilities.marketConstraint(trade.blocked_reason,GameI18n.locale)||battlePlain(`花費資金 ${count*trade.rate}，購入兵糧 ${count*trade.batch_grain}。`,`資金 ${count*trade.rate}を使い、兵糧 ${count*trade.batch_grain}を購入します。`);return count;};input.oninput=update;update();
  $('#battle-facility-buy-grain').onclick=()=>submit('buy_grain',{batches:update()});
 }
 if(site.kind==='armory'){
  const slot=$('#battle-facility-slot'),choice=$('#battle-facility-item'),preview=$('#battle-facility-equipment-preview'),buy=$('#battle-facility-buy-equipment');
  const selected=()=>site.stock[slot.value]?.find(item=>String(item.id)===choice.value);
  const update=()=>{const item=selected();preview.innerHTML=item?`${typeof GameOriginalUI==='undefined'?'':GameOriginalUI.equipment(slot.value,item,{locale:GameI18n.locale})}<p>${battleText(`資金 ${item.price} · 強度 ${item.power} · 重量 ${item.weight}`,`資金 ${item.price}・強さ ${item.power}・重量 ${item.weight}`)}</p>`:`<p>${battleText('目前沒有可購買的裝備。','現在、購入できる装備はありません。')}</p>`;buy.disabled=!item||!item.eligible||item.price>site.gold;};
  const stock=()=>{choice.innerHTML=(site.stock[slot.value]||[]).filter(item=>item.eligible).map(item=>`<option value="${item.id}">${escapeHtml(GameI18n.locale==='ja'?item.name_ja:item.name_tc)}</option>`).join('');update();};slot.onchange=stock;choice.onchange=update;stock();
  buy.onclick=()=>{const item=selected();if(item&&!buy.disabled)return submit('buy_equipment',{slot:slot.value,item:item.id});};
 }
 GameI18n.apply();
}
function renderDuel(b){
 const d=b.extended.duel,a=b.extended.support[d.actor],t=b.extended.support[d.target];
 const picture=typeof battleScene==='undefined'?'':battleScene?.html()||'';
 const restoreBattleView=updateBattleStage('duel',`<div class="arena battle-duel-arena"><div class="arena-heading"><h2>阵前单挑</h2><span>第${d.round}合</span></div><div class="battle-layout">${picture||`<div class="duel-fighters"><div><div class="duel-fighter-head">${portraitHtml(d.actor,'duel')}<h3>${escapeHtml(name(d.actor))}</h3></div><p>${escapeHtml(officerAttributes(d.actor))} · 体${a.health}</p><progress aria-label="本方体力" max="100" value="${a.health}"></progress></div><div><div class="duel-fighter-head">${portraitHtml(d.target,'duel')}<h3>${escapeHtml(name(d.target))}</h3></div><p>${escapeHtml(officerAttributes(d.target))} · 体${t.health}</p><progress aria-label="对方体力" max="100" value="${t.health}"></progress></div></div>`}<details class="battle-army-menu battle-duel-record" ><summary>交锋记录</summary><ul class="battle-log">${d.log.map(l=>`<li>${escapeHtml(l)}</li>`).join('')}</ul></details></div></div>`);
 if(typeof battleScene!=='undefined')battleScene?.mount($('#stage [data-battle-scene]'),view,{actor:d.actor,target:d.target});
 updateBattleControls(`<div class="inspector-heading"><h2>选择招式</h2></div><p data-l10n-native="${GameI18n.locale}">${escapeHtml(GameI18n.message?GameI18n.message('battle.duel.instructions'):battlePlain('突擊直攻；防守減傷；佯攻克制防守，但易受突擊。捨命一擊有30%機會造成雙倍基礎傷害，失敗自損10～30體力。負傷者敗退，二十合仍未分勝負則返回戰場。','突撃は直接攻撃、防御は被害軽減、牽制は防御に強く突撃に弱い。捨て身の攻撃は30%の確率で基礎ダメージが2倍、失敗時は体力10～30を失う。負傷者は退き、20合で決着しなければ戦場へ戻る。'))}</p><div class="actions"><button id="duel-strike" class="primary">突击</button><button id="duel-guard">防守</button><button id="duel-feint">佯攻</button><button id="duel-desperate">舍命一击</button><button id="duel-withdraw">退出单挑</button></div>`);
 for(const move of ['strike','guard','feint','desperate','withdraw'])$('#duel-'+move).onclick=()=>command('duel_action',{battle_id:b.id,move});
 restoreBattleView();
}
function updateBattleStage(mode,html){
 const stage=$('#stage'),controller=typeof battleView==='undefined'?null:battleView;
 if(controller)return controller.render(stage,html,{key:[view.catalog.scenario_id,view.game.battle.id].join(':'),mode,inspector:$('#inspector')});
 stage.innerHTML=html;return ()=>{};
}
function updateBattleControls(html){
 const node=$('#inspector'),controller=typeof battleView==='undefined'?null:battleView;
 if(typeof GameBattleSupply!=='undefined')html=GameBattleSupply.summary(view,GameI18n.locale)+html;
 if(controller)controller.controls(node,html);else node.innerHTML=html;
}
function renderSiege(b){
 battleDestination=null;
 const row=b.extended.siege;
 const draft=siegeUI?.state();
 const restoreBattleView=updateBattleStage('siege',`<div class="arena"><div class="arena-heading"><h2>${escapeHtml(cityName(b.target))} · ${row.mode==='field'?battleText('野戰','野戦'):battleText('城戰','城内戦')}</h2><span>${battleText('第'+row.round+'巡','第'+row.round+'巡')}</span></div><div class="battle-layout siege-layout">${battleScene?.html()||''}<details class="battle-army-menu siege-army-menu" open><summary>${battleText('交戰部隊 · 每隊人數','交戦部隊・各隊の兵数')}</summary><div class="siege-armies">${siegeUI?.armies()||''}</div></details></div></div>`);
 battleScene?.mount($('#stage [data-battle-scene]'),view,{actor:row.actor,target:row.target,siegeFormation:draft?.formation,siegeSelectedPiece:draft?.selectedPiece,siegeOrders:draft?.pieceOrders,siegeAssault:draft?.assault});
 updateBattleControls(siegeUI?.controls()||`<p>${battleText('城戰介面尚未載入，請先儲存進度。','城内戦の画面を読み込めません。進行状況を保存してください。')}</p>`);
 siegeUI?.bind($('#inspector'));
 const quick=$('#stage [data-company-bar]');
 if(quick){quick.innerHTML=siegeUI?.quick()||'';siegeUI?.bindQuick(quick);}
 GameI18n.apply();
 restoreBattleView();
}
function renderBattlePlacement(board){
 const game=view.game,b=game.battle,p=board.placement,own=p.side,foe=own==='attackers'?'defenders':'attackers',automatic=board.auto_deployment?.sides?.[foe];
 actor=p.actor;target=b[foe][0]?.id??null;
 const point=placementPoint(),legal=placementAllowed(point),current=String(actor),picture=battleScene?.html()||'';
 const ownOfficers=b[own].filter(u=>battleOfficerControllable(u.id));
 const roster=b[own].map(u=>{
  const index=ownOfficers.indexOf(u),status=index<0?battleText('盟軍已布陣','同盟軍・配置済み'):battleText(index<p.confirmed?'已確認':index===p.confirmed?'正在布陣':'待布陣',index<p.confirmed?'確定済み':index===p.confirmed?'配置中':'未配置');
  return `<div class="unit ${String(u.id)===current?'selected':''}" data-placement-unit="${u.id}" aria-current="${String(u.id)===current?'step':'false'}"><span class="officer-identity">${portraitHtml(u.id,'battle')}<span>${escapeHtml(name(u.id))}${battleCoalitionAffiliation(u.id)}<small>${status}</small></span></span><span class="troops">${u.troops}兵</span></div>`;
 }).join('');
 const restore=updateBattleStage('tactical',`<div class="arena"><div class="arena-heading"><h2>${escapeHtml(cityName(b.target))} · ${battleText('戰前布陣','戦前配置')}</h2><span>${battleText('第1日','第1日')}</span></div><div class="battle-layout">${picture}<details class="battle-army-menu" open><summary>${battleText('布陣順序','配置順')}</summary><div class="armies"><section class="army"><h3>${battleText('本方','自軍')}</h3><div class="unit-list" data-placement-roster>${roster}</div></section><section class="army"><h3 data-ai-deployment="${automatic?'strategy':'legacy'}">${battleText(automatic?'對方已依武力與陣型布陣':'對方已按預設布陣',automatic?'相手は武力と陣型に応じて配置済み':'相手は初期配置済み')}</h3><p class="small">${battleText('尚未輪到的本方武將不會占位。','未配置の自軍武将はマスを占有しません。')}</p></section></div></details></div></div>`);
 battleScene?.mount($('#stage [data-battle-scene]'),view,{actor,target,destination:point});
 updateBattleControls(`<h2>${battleText('戰前布陣','戦前配置')}</h2><p class="battle-ap" data-placement-progress="${p.confirmed}" data-placement-total="${p.total}" role="status" aria-live="polite">${battleText(`已確認 ${p.confirmed}/${p.total} · 當前 ${p.confirmed+1}/${p.total}`,`確定済み ${p.confirmed}/${p.total}・現在 ${p.confirmed+1}/${p.total}`)}</p><p class="battle-selection">${portraitHtml(actor,'battle')} ${escapeHtml(name(actor))}</p><p>${battleText('選擇亮格，可用方向鍵或滑鼠／觸控調整目前武將的位置。山地與水格也可布陣。','明るいマスを選び、方向キー・マウス・タッチで現在の武将を配置します。山地や水上も配置可能です。')}</p><p class="small" role="status" data-placement-point>${point?battleText(`位置 ${point.x+1},${point.y+1}`,`位置 ${point.x+1},${point.y+1}`):'—'}</p><div class="battle-move-controls">${[['left','←',-1,0],['up','↑',0,-1],['down','↓',0,1],['right','→',1,0]].map(([id,label,dx,dy])=>`<button type="button" data-placement-nav="${id}" aria-label="${battlePlain('調整位置：','配置先を調整：')+label}" ${!point||!placementAllowed({x:point.x+dx,y:point.y+dy})?'disabled':''}>${label}</button>`).join('')}</div><button type="button" id="battle-place-confirm" class="primary" ${!legal?'disabled':''}>${battleText('確認此將位置 · Enter／A','この位置で確定・Enter／A')}</button><p class="small">${battleText('布陣不消耗機動力、命令書或額外兵糧；最後一將確認後開始戰鬥。','配置で機動力・命令書・追加の兵糧は消費しません。最後の武将を確定すると戦闘開始です。')}</p><p class="small">${battleText('每將確認後保存進度；未確認的位置預覽不會寫入存檔。','武将ごとの確定時点を保存します。未確定の配置プレビューは保存しません。')}</p>`);
 document.querySelectorAll('[data-placement-nav]').forEach(button=>button.onclick=()=>navigateBattleCell(...({left:[-1,0],up:[0,-1],down:[0,1],right:[1,0]}[button.dataset.placementNav])));
 $('#battle-place-confirm').onclick=confirmBattlePlacement;GameI18n.apply();restore();
}
function battleExperienceHtml(report, {details = false} = {}){
 if(report?.version!==1||!report.sides?.attackers||!report.sides?.defenders)return '';
 const tr=battlePlain, number=value=>Number.isFinite(value)?value.toLocaleString(GameI18n.locale):'—';
 const points=value=>Number.isFinite(value)?(value/100).toFixed(2)+'%':'—';
 const metric=value=>{
  const score=typeof value==='string'&&value?Number(value):value;
  return Number.isFinite(score)?score.toLocaleString(GameI18n.locale,{maximumFractionDigits:4}):'—';
 };
 const labels=[
  tr('實際參戰','実戦参加'),tr('參戰兵力','参加兵力'),tr('擊殺','敵兵撃破'),tr('單挑','一騎討ち'),
  tr('離間','離間'),tr('兵力保存','兵力温存'),tr('承傷','被害引受')
 ];
 const sideName=key=>key==='attackers'?tr('攻方','攻撃側'):tr('守方','防御側');
 const sides=Object.entries(report.sides).map(([key,side])=>{
  const summary=tr(
   `${sideName(key)}：初始 ${number(side.opening)} 將 · 損兵 ${number(side.losses)} · 離間 ${number(side.converts)} 將／${number(side.converted_troops)} 兵 · 戰果分 ${metric(side.score)} · 經 ${number(side.experience)}（${points(side.basis_points)}）`,
   `${sideName(key)}：初期 ${number(side.opening)} 名・損失 ${number(side.losses)} 兵・離間 ${number(side.converts)} 名／${number(side.converted_troops)} 兵・戦果点 ${metric(side.score)}・経験 ${number(side.experience)}（${points(side.basis_points)}）`);
  const officers=details?side.officers.map(row=>{
   const officer=escapeHtml(name(row.id));
   if(!row.eligible)return `<li>${officer} · ${escapeHtml(tr('未參戰 · 經 0','実戦参加なし・経験 0'))}</li>`;
   const stats=tr(
    `參戰 ${number(row.troops)} 兵 · 擊殺 ${number(row.kills)} · 損兵 ${number(row.losses)}（普通攻擊承傷 ${number(row.ordinary)}）· 單挑造成／承受 ${number(row.duel_hp)}／${number(row.received_hp)} HP · 離間 ${number(row.converts)} 將／${number(row.converted_troops)} 兵`,
    `参加 ${number(row.troops)} 兵・撃破 ${number(row.kills)}・損失 ${number(row.losses)}（通常攻撃による損失 ${number(row.ordinary)}）・一騎討ちの与／被ダメージ ${number(row.duel_hp)}／${number(row.received_hp)} HP・離間 ${number(row.converts)} 名／${number(row.converted_troops)} 兵`);
   const dimensions=labels.map((label,i)=>`<li>${escapeHtml(label)} ${metric(row.raw[i])} / ${metric(row.normalized[i])} / ${metric(row.weighted[i])}</li>`).join('');
   return `<li><details><summary>${officer} · ${escapeHtml(tr('經','経験'))} ${number(row.experience)}（${points(row.basis_points)}）</summary><p>${escapeHtml(stats)}</p><p>${escapeHtml(tr('各項原始分／正規化分／加權分','各項目の素点／正規化点／加重点'))}</p><ul>${dimensions}</ul></details></li>`;
  }).join(''):'';
  return `<div class="battle-experience-side"><p>${escapeHtml(summary)}</p>${officers?`<details><summary>${escapeHtml(tr(`${sideName(key)}武將戰功`,`${sideName(key)}の武将別戦功`))}</summary><ul>${officers}</ul></details>`:''}</div>`;
 }).join('');
 const limited=report.applied?Object.entries(report.applied).filter(([id, applied])=>{
  const earned=Object.values(report.sides).reduce((sum, side)=>sum+(side.officers.find(row=>String(row.id)===id)?.experience??0),0);
  return applied<earned;
 }).map(([id, applied])=>tr(`${name(id)}實際入帳 ${number(applied)} 經`,`${name(id)}に加算された経験は ${number(applied)}`)):[];
 const applied=limited.length?`<p>${escapeHtml(tr('已達累計經驗上限：','累積経験の上限：')+limited.join(tr('、','・')))}</p>`:'';
 const summary=tr(`實際參戰 ${number(report.participants)} 將、${number(report.total_troops)} 兵 · 總經驗 ${number(report.experience)}`,
  `実戦参加 ${number(report.participants)} 名、${number(report.total_troops)} 兵・総経験 ${number(report.experience)}`);
 return `<section class="battle-experience" data-battle-experience data-l10n-native="${escapeHtml(GameI18n.locale)}"><h3>${escapeHtml(tr('戰役經驗','戦闘経験'))}</h3><p>${escapeHtml(summary)}</p>${sides}${applied}</section>`;
}
function surveyReport(game,battle){
 const all=[...battle.attackers,...battle.defenders];
 const rows=['attackers','defenders'].map((side,index)=>{
  const initial=all.filter(u=>(battle.extended.defections?.[u.id]?.original_side||(
   battle.attackers.includes(u)?'attackers':'defenders'))===side);
  const start=initial.reduce((n,u)=>n+u.start,0);
  const left=initial.reduce((n,u)=>n+u.troops,0);
  return battleText(`${index?'守':'攻'}方 · 參戰 ${start} · 損失 ${start-left} · 餘 ${left}`,
   `${index?'守備':'攻撃'}側 · 参戦 ${start} · 損失 ${start-left} · 残兵 ${left}`);
 });
 const loot=(game.extension?.events?.items||[]).filter(e=>e.kind==='equipment_acquired'&&e.details?.battle_id===battle.id).length;
 return `<div class="small" data-survey-report>${rows.join('<br>')}<br>${battleText(`戰日 ${battle.round} · 單挑繳獲 ${loot} 件`,`戦闘日数 ${battle.round} · 一騎討ちで獲得 ${loot} 点`)}</div>`;
}
function renderBattle(){
 disasterMap=null;
 if(mapNavigation){mapNavigation.destroy();mapNavigation=null;}
 const game=view.game,b=game.battle;
 if(b.extended?.duel){battleDestination=null;if(typeof siegeUI!=='undefined')siegeUI?.stop();return renderDuel(b);}
 if(b.extended?.siege)return renderSiege(b);
 if(typeof siegeUI!=='undefined')siegeUI?.reset();
 const key=[view.catalog.scenario_id,b.id,view.revision].join(':');if(key!==battleViewKey){battleViewKey=key;battleDestination=null;}
 const board=battleTactical();
 if(board?.placement?.pending)return renderBattlePlacement(board);
 const own=battlePlayerSide(),foe=own==='attackers'?'defenders':'attackers',friendly=b[own],hostile=b[foe],coalition=b.extended?.coalition;
 const ownLabel=coalition&&own==='attackers'?battleText('聯軍（攻方）','連合軍（攻撃側）'):`本方${own==='defenders'?'（守方）':'（攻方）'}`;
 const foeLabel=coalition&&foe==='attackers'?battleText('敵方聯軍（攻方）','敵の連合軍（攻撃側）'):`对方${own==='defenders'?'（攻方）':'（守方）'}`;
 const available=u=>{const q=board?.actors?.[String(u.id)];return(q?.reachable?.length||0)+(q?.attack_targets?.length||0)+Object.values(q?.tactic_targets||{}).reduce((sum,ids)=>sum+ids.length,0);};
 const usable=friendly.filter(u=>u.troops>0&&battleOfficerControllable(u.id)&&board?.actors?.[String(u.id)]?.can_act).sort((a,b)=>Number(available(b)>0)-Number(available(a)>0)),enemies=hostile.filter(u=>u.troops>0);
 if(!friendly.some(u=>u.troops>0&&u.id===actor&&battleOfficerControllable(u.id)))actor=usable[0]?.id??friendly.find(u=>u.troops>0&&battleOfficerControllable(u.id))?.id??null;
 if(!enemies.some(u=>u.id===target))target=enemies[0]?.id??null;
 const unitStatus=(u,side)=>{const support=b.extended?.support?.[u.id],ready=board?.actors?.[String(u.id)]?.can_act,kind=u.troops===0?'routed':support?.stunned?'stunned':support?.guard?'guard':side==='actor'?(battleOfficerControllable(u.id)?(ready?'ready':'waiting'):'ally'):'enemy',labels={ally:['盟軍自行行動','同盟軍が行動'],routed:['潰散','敗走'],waiting:['暫不可行動','現在行動不可'],stunned:['受擾亂','混乱中'],guard:['防備中','防御中'],ready:['可行動','行動可能'],enemy:['敵方','敵軍']};const condition=b.extended?.conditions?.units?.[String(u.id)],count=condition?.remaining,locked=['chain','qimen'].includes(condition?.kind)?condition.kind:'phantom';return `<span class="battle-unit-status" data-unit-status="${kind}">${battleText(...labels[kind])}</span>`+(Number.isInteger(count)&&count>0&&count<=({phantom:3,chain:5,qimen:9}[locked])?`<span class="battle-unit-status" data-${locked}-count="${count}" title="${escapeHtml(battlePlain('限制移動；剩餘日界掃描次數，仍可攻擊或施計。','移動を封鎖。日界で減る残数です。攻撃や計略は可能です。'))}">${locked==='qimen'?battleText('奇門遁甲','奇門遁甲'):locked==='chain'?battleText('連環','連環'):battleText('虛兵','虚兵')} ${count}</span>`:'');};
 const combatStats=id=>{
  const panel=board?.command_panels?.[id],power=panel?.power;
  const synergy=panel?.synergy?' · '+battleText('協同','共闘')+' '+escapeHtml(name(panel.ally))+' +'+panel.synergy+'%':'';
  return Number.isInteger(power)?`<small class="battle-command">${battleText('攻軍・攻城・防禦','対部隊・攻城・防御')} ${power/10}%${synergy}</small>`:'';
 };
 const unitList=(units,side)=>units.map(u=>{const p=battlePosition(u.id);return `<button class="unit ${u.troops===0?'routed':''}" data-${side}="${u.id}" aria-pressed="${(side==='actor'?actor:target)===u.id}" ${game.phase!=='battle'||u.troops===0||side==='actor'&&!battleOfficerControllable(u.id)?'disabled':''}><span class="officer-identity">${portraitHtml(u.id,'battle')}<span>${escapeHtml(name(u.id))}${battleCoalitionAffiliation(u.id)}${unitStatus(u,side)}<small>${escapeHtml(officerAttributes(u.id))}</small></span></span><span class="troops">${u.troops}兵${b.extended?`<small>${battleText('體','体')}${b.extended.support[u.id].health}${p?` · ${p.x+1},${p.y+1}`:''}</small>`:''}</span>${combatStats(u.id)}</button>`;}).join('');
 const picture=typeof battleScene==='undefined'?'':battleScene?.html()||'';
 const restoreBattleView=updateBattleStage('tactical',`<div class="arena"><div class="arena-heading"><h2>${escapeHtml(cityName(b.target))}之战</h2><span>${battleText(`第${b.round}日`,`第${b.round}日`)}</span></div><div class="battle-layout">${picture}<details class="battle-army-menu" open><summary>部队名单 · 本方${friendly.length}人 · 对方${hostile.length}人</summary><div class="armies"><section class="army"><h3>${ownLabel}</h3><div class="unit-list" data-unit-list="friendly">${unitList(friendly,'actor')}</div></section><section class="army"><h3>${foeLabel}</h3><div class="unit-list" data-unit-list="hostile">${unitList(hostile,'target')||'<p>无守军</p>'}</div></section></div></details></div></div>`);
 if(typeof battleScene!=='undefined')battleScene?.mount($('#stage [data-battle-scene]'),view,{actor,target,destination:battleDestination});
 document.querySelectorAll('[data-actor]').forEach(el=>el.onclick=()=>selectBattleUnit('actor',GameOfficerChoices.ref(el.dataset.actor)));document.querySelectorAll('[data-target]').forEach(el=>el.onclick=()=>selectBattleUnit('target',GameOfficerChoices.ref(el.dataset.target)));
 const roster=$('#stage .battle-army-menu');
 if(roster){
  const wide=()=>roster.closest('.battle-layout')?.clientWidth>660;
  if(wide())roster.open=true;
  roster.querySelector('summary').onclick=event=>{if(wide())event.preventDefault();};

 }
 const allowed=battleTargetAllowed('attack'),duelAllowed=battleTargetAllowed('duel'),tacticsAllowed=Object.values(battleActor()?.tactic_targets||{}).some(ids=>ids.some(id=>String(id)===String(target))),move=battleMoveQuote(),position=battlePosition(actor),ready=battleActor()?.can_act===true;
 const destination=battleDestination?battleText(`落點 ${battleDestination.x+1},${battleDestination.y+1}${move?` · 消耗${move.cost}機動`:''}`,`移動先 ${battleDestination.x+1},${battleDestination.y+1}${move?` · 機動力${move.cost}を消費`:''}`):battleText('選擇亮格預覽落點與機動消耗。','明るいマスを選ぶと移動先と必要な機動力を確認できます。');
 const moveReason=battleActor()?.move_reason?escapeHtml(GameI18n.t(battleActor().move_reason)):battleDestination&&!move?battleText('此格目前不可達，請另選亮格。','このマスへは移動できません。明るいマスを選んでください。'):ready&&actor!==null&&!available(friendly.find(unit=>unit.id===actor))?battleText('本隊受占位或地形移動費限制，請先移動周圍友軍或結束本方行動。','占有マスや地形の移動費により、この部隊は行動できません。周囲の味方を先に動かすか、自軍の行動を終了してください。'):'';
 const ownTrap=b.extended?.field_ambushes?.[own];
 const tile=battleDestination||position;
 const terrainIndex=tile&&tile.y*31+tile.x;
 const ground=board?.survey&&tile?(board.survey.crossings.includes(terrainIndex)?['橋梁','橋']:
  [['林地','森林'],['旱地','荒地'],['平原','平地'],['水域','水域'],['山地','山地'],['城砦','城砦']][board.survey.tiles[terrainIndex]]):null;
 const ambushStatus=game.phase==='battle'&&ownTrap?`<p class="small" data-field-ambush-remaining="${ownTrap.remaining}">${battleText(`本方伏兵（${ownTrap.x+1},${ownTrap.y+1}）· 剩餘 ${ownTrap.remaining} 個戰日`,`自軍の伏兵（${ownTrap.x+1},${ownTrap.y+1}）・残り ${ownTrap.remaining} 戦闘日`)}</p>`:'';
 const ownPoints=board?.points?.[own]??'—',ownCap=board?.caps?.[own]??'—',foePoints=board?.points?.[foe]??'—',foeCap=board?.caps?.[foe]??'—';
 const movement=game.phase==='battle'?`<div class="battle-movement" data-battle-movement><p class="small" id="battle-move-preview" role="status" aria-live="polite" data-battle-move-x="${battleDestination?.x??''}" data-battle-move-y="${battleDestination?.y??''}" data-battle-move-cost="${move?.cost??''}">${ground?battleText(...ground)+' · ':''}${destination}</p><div class="battle-move-controls">${[['left','←',-1,0],['up','↑',0,-1],['down','↓',0,1],['right','→',1,0]].map(([id,label,dx,dy])=>`<button type="button" data-battle-nav="${id}" data-dx="${dx}" data-dy="${dy}" aria-label="${battlePlain('調整落點：','移動先を調整：')+label}" ${!position||!ready?'disabled':''}>${label}</button>`).join('')}<button id="battle-move" class="primary" ${!ready||!move?'disabled':''}>${battleText('移動','移動')}</button><button id="battle-cancel-move" ${!battleDestination?'disabled':''}>${battleText('取消','取消')}</button></div><p class="small battle-move-reason" role="status">${moveReason}</p></div>`:'';
 const labels={victory:own==='attackers'?(coalition?battleText('聯軍獲勝','連合軍の勝利'):'本方胜利'):'本方城池失守',defeat:own==='attackers'?'本方败退':'本方守城成功',retreat:'攻方退却'};
 const claim=coalition&&b.outcome==='victory'?battleClaimant(b):null;
 const captureNotice=claim?`<p data-coalition-captor="${escapeHtml(claim)}">${battleText(`城池由${GameI18n.t(faction(claim),'zh-Hant')}占領。`,`${GameI18n.t(faction(claim),'ja')}が都市を占領します。`)}</p>`:'';
 updateBattleControls(`<h2 class="battle-title">${game.phase==='result'?'战果':battleText('本方行動','自軍の行動')}</h2>${game.phase==='result'?`<p class="outcome">${labels[b.outcome]}</p>${captureNotice}${board?.survey?surveyReport(game,b):''}${battleExperienceHtml(view.catalog.battle_experience,{details:true})}<p>接收战果后，兵员、名册与城池资源一起结算。</p>`:`<p class="phase-description">本方${friendly.length}人，对方${hostile.length}人。</p><p class="battle-ap" data-battle-ap="${ownPoints}" data-battle-ap-cap="${ownCap}">${battleText(`共用機動：本方 ${ownPoints}/${ownCap} · 對方 ${foePoints}/${foeCap}`,`共有機動力：自軍 ${ownPoints}/${ownCap}・敵軍 ${foePoints}/${foeCap}`)}</p><p class="battle-selection">${battleText('選擇','選択')}：${actor===null?'—':escapeHtml(name(actor))} → ${target===null?'—':escapeHtml(name(target))}</p>`}${ambushStatus}${movement}<ul class="battle-log">${journalRows(b.log.slice(-8))}</ul><div class="actions">${game.phase==='result'?'<button id="settle" class="primary">接收战果</button>':`<p class="small battle-action-reason" role="status">${!allowed?escapeHtml(GameI18n.t(battleActionReason('attack'))):battleText('已接觸敵軍，可普通攻擊。','敵に接触しており、通常攻撃できます。')}</p><button id="attack" class="primary" ${!allowed?'disabled':''}>${battleText(`攻擊 · ${board?.attack_cost??'—'}機動`,`攻撃・機動力${board?.attack_cost??'—'}`)}</button>${b.extended?`<div class="action-pair"><button id="tactic" ${!tacticsAllowed?'disabled':''}>${battleText('計略','計略')}</button><button id="duel" ${!duelAllowed?'disabled':''}>${battleText(`單挑 · ${board?.duel_cost??'—'}機動`,`一騎討ち・機動力${board?.duel_cost??'—'}`)}</button></div>`:''}<div class="action-pair"><button id="battle-wait" ${!board?.can_end?'disabled':''} title="${escapeHtml(battlePlain('結束整個本方的行動，隨後由敵方行動。','自軍全体の行動を終え、敵軍に手番を渡します。'))}">${battleText('結束本方行動','自軍の行動終了')}</button><button id="retreat">退却</button></div>${board?.survey?`<button type="button" id="battle-quick" ${board.can_end?'':'disabled'}>${battleText('委任本戰','戦闘を委任')}</button>`:''}`}</div>`);
 if(game.phase==='result')$('#settle').onclick=async()=>{
  let next=own==='defenders'||b.outcome==='victory'?b.target:b.source;
  if(coalition&&own==='attackers'){
   const ownUnit=b.attackers.find(unit=>battleOfficerControllable(unit.id));
   const home=coalition.sources[String(ownUnit?.id)];
   if(home&&(b.outcome!=='victory'||claim!==game.player))next=home;
  }
  const prisoners=new Set(Object.keys(game.extension?.diplomacy?.prisoners||{}));
  if(await command('settle',{battle_id:b.id})){
   const receipt=view.game.extension?.events?.items?.find(row=>row.kind==='battle_result'&&row.details.battle_id===b.id)?.details?.coalition;
   if(receipt?.captor===game.player)next=b.target;
   if(receipt?.ally===game.player&&receipt.returns.length)next=receipt.returns[0];
   selectedCity=next;render();
   if(board?.survey){
    const held=view.game.extension?.diplomacy?.prisoners||{};
    const count=hostile.filter(u=>!prisoners.has(String(u.id))&&held[u.id]?.captor===game.player).length;
    if(count)notice(battlePlain(`本戰俘獲 ${count} 人`,`捕虜 ${count} 人`));
   }
  }
 };
 else{
  const site=board?.actors?.[String(actor)]?.facility;
  if(site){
   const icon=typeof GameOriginalUI==='undefined'?'':GameOriginalUI.icon('facility-'+site.kind,{locale:GameI18n.locale});
   $('#inspector .battle-movement')?.insertAdjacentHTML('afterend',`<div class="battle-facility-entry"><button type="button" id="battle-facility-open">${icon}<span>${escapeHtml(battleFacilityName(site.kind))}</span></button></div>`);
   $('#battle-facility-open').onclick=openBattleFacility;
  }
  const reinforcement=view.catalog.battle_reinforcements;
  if(reinforcement?.pending.length||reinforcement?.sources.length||reinforcement?.can_decline){
   const pending=reinforcement.pending.map(row=>`<li>${escapeHtml(cityName(row.source))} · ${row.officers.length} ${battleText('名武將','名')} · ${battleText(`第${row.arrival}日抵達`,`第${row.arrival}日到着予定`)}</li>`).join('');
   const decline=reinforcement.can_decline?`<button type="button" id="battle-decline-support">${battleText('不派援軍，交由電腦結算','援軍を送らず自動決着')}</button>`:'';
   $('#inspector .battle-movement')?.insertAdjacentHTML('afterend',`<div data-battle-reinforcements>${reinforcement.sources.length?`<button type="button" id="battle-reinforce-open">${battleText('調派援軍','援軍の派遣')}</button>`:''}${decline}${pending?`<ul aria-label="${battlePlain('在途援軍','行軍中の援軍')}">${pending}</ul>`:''}</div>`);
   if($('#battle-reinforce-open'))$('#battle-reinforce-open').onclick=openBattleReinforcements;
   if($('#battle-decline-support'))$('#battle-decline-support').onclick=()=>command('battle_decline_support',{battle_id:b.id});
  }
  if(reinforcement?.supporting)$('#retreat').hidden=true;
  document.querySelectorAll('[data-battle-nav]').forEach(button=>button.onclick=()=>navigateBattleCell(Number(button.dataset.dx),Number(button.dataset.dy)));
  $('#battle-move').onclick=confirmBattleMove;$('#battle-cancel-move').onclick=()=>{battleDestination=null;renderBattle();};
  if($('#battle-quick'))$('#battle-quick').onclick=()=>{
   if(!busy&&confirm(battlePlain('由軍師指揮至本戰結束？戰果仍需確認。','戦闘終了まで軍師に委ねますか？戦果は後で確認できます。')))command('battle_quick',{battle_id:b.id});
  };
  $('#battle-wait').onclick=()=>{if(battleTactical()?.can_end)command('battle_wait',{battle_id:b.id});};
  if($('#tactic'))$('#tactic').onclick=()=>tactics(view.game.battle);
  if($('#duel'))$('#duel').onclick=()=>{if(!battleTargetAllowed('duel'))return notice(battleActionReason('duel'),true);openDialog('单挑挑战',`<p>${escapeHtml(officerChoiceText(actor))}<br>目标：${escapeHtml(officerChoiceText(target))}</p><p>${battleText(`挑戰消耗本方共用機動力${board.duel_cost}；對手可能拒絕。`,`挑戦には自軍共通の機動力${board.duel_cost}を使い、相手が拒否する場合があります。`)}</p>`,'<button data-cancel>取消</button><button id="confirm-duel" class="primary">确认挑战</button>');$('#confirm-duel').onclick=async()=>{if(!battleTargetAllowed('duel'))return notice(battleActionReason('duel'),true);if(await command('duel_start',{battle_id:b.id,actor,target}))dialog.close();};};
  $('#attack').onclick=()=>{if(battleTargetAllowed('attack'))command('attack',{battle_id:b.id,actor,target});};
  $('#retreat').onclick=()=>{openDialog('退却确认','<p>保留已发生的兵损。攻方返回原城；守方撤离会失去城池，武将优先退往相邻本方城，无法退往时转在野。</p>','<button data-cancel>继续作战</button><button id="confirm-retreat" class="primary">确认退却</button>');$('#confirm-retreat').onclick=async()=>{if(await command('retreat',{battle_id:b.id}))dialog.close();};};
 }
 GameI18n.apply();
 restoreBattleView();
}
function openRecruitSuccession(pending){
 const {officer,city}=pending.recruit;
 const question=(locale,format)=>format(...[name(pending.previous),name(officer),cityName(city)].map(value=>GameI18n.t(value,locale)));
 const tc=question('zh-Hant',(previous,heir,location)=>`君主${previous}已去世。${heir}是在野武將，現居本方城池${location}。是否徵召其繼任君主？`);
 const ja=question('ja',(previous,heir,location)=>`君主の${previous}が亡くなりました。${heir}は自勢力の${location}に在野で滞在しています。登用して新しい君主に迎えますか？`);
 const body=`<p data-recruit-succession>${battleText(tc,ja)}</p><p class="small">${battleText('若無其他繼承人，勢力將退出戰役。','ほかに後継者がいない場合、勢力は戦役から退場します。')}</p>`;
 const actions=`<button id="decline-recruit-successor">${battleText('不徵召','登用しない')}</button><button id="recruit-successor" class="primary">${battleText('徵召並繼任','登用して継承')}</button>`;
 const generation=openDialog('徵召繼承人',body,actions);
 if(generation===undefined)return;
 shownRecruitOffers.add(pending);
 const heading=$('#dialog-title');
 heading.innerHTML=battleText('徵召繼承人','後継者の登用');
 heading.tabIndex=-1;
 heading.focus({preventScroll:true});
 const submit=async decline=>{
  if(await command('choose_successor',decline?{officer,decline_recruit:true}:{officer})&&generation===dialogGeneration&&dialog.open)dialog.close();
 };
 $('#decline-recruit-successor').onclick=()=>submit(true);
 $('#recruit-successor').onclick=()=>submit(false);
 GameI18n.apply();
}
function maybeOpenRecruitSuccession(){
 const pending=view?.game?.extension?.pending_succession?.[view.game.player];
 if(busy||setupPreview||view?.game?.phase!=='city'||!pending?.recruit||shownRecruitOffers.has(pending)
  ||!$('#open-recruit-successor')||document.querySelector('dialog[open]'))return;
 const events=gameEvents?.snapshot();
 if(!events?.active&&!events?.pending.length)openRecruitSuccession(pending);
}
function renderSuccession(){
 const pending=view.game.extension.pending_succession[view.game.player],ids=pending.candidates;
 if(pending.recruit){
  $('#inspector').innerHTML=`<div class="inspector-heading"><h2>${battleText('君主繼承','君主の継承')}</h2></div><div class="actions"><button id="open-recruit-successor" class="primary">${battleText('查看徵召提議','登用を確認')}</button></div>`;
  $('#open-recruit-successor').onclick=()=>openRecruitSuccession(pending);
  maybeOpenRecruitSuccession();
  return;
 }
 $('#inspector').innerHTML=`<div class="inspector-heading"><h2>选择继承人</h2></div><p>${battleText('君主已退場，依序從符合條件的史定繼承人、在籍血親及其他在籍武將中選擇。請確認繼承後繼續下達都市命令。','君主が退場しました。史実の継承者、所属する血族、その他の所属武将の順で候補が選ばれます。継承を確定すると都市の命令を再開できます。')}</p><label class="field">继承人<select id="successor-officer">${ids.map(id=>`<option value="${id}" ${id===pending.provisional?'selected':''}>${escapeHtml(officerChoiceText(id,{loyalty:true}))}</option>`).join('')}</select></label><p class="small" id="successor-summary"></p><div class="actions"><button id="choose-successor" class="primary">确认继承</button></div>`;
 const update=()=>{$('#successor-summary').textContent=officerChoiceText(GameOfficerChoices.ref($('#successor-officer').value),{loyalty:true});GameI18n.apply();};$('#successor-officer').onchange=update;update();
 $('#choose-successor').onclick=()=>command('choose_successor',{officer:GameOfficerChoices.ref($('#successor-officer').value)});
}
function isObserver(){return view?.game?.player==='observer';}
function canObserve(){return isObserver()&&!setupPreview&&view.game.phase==='city';}
function refreshObserverSpeedLabels(){
 for(const option of document.querySelectorAll('#observer-speed option')){
  option.dataset.l10nNative=GameI18n.locale;
  option.textContent=battlePlain(...OBSERVER_SPEEDS[option.value].labels);
 }
}
function refreshObserverControls(){
 const toggle=$('#observer-toggle'),step=$('#observer-step');
 if(!toggle||!step)return;
 toggle.disabled=busy&&!observerPlaying;
 toggle.innerHTML=observerPlaying?battleText('暫停觀戰','観戦を一時停止'):battleText('繼續觀戰','観戦を再開');
 step.disabled=busy||observerPlaying||observerYearSaving;
 for(const id of ['#observer-faction','#observer-enter'])if($(id))$(id).disabled=step.disabled;
 const status=$('#observer-status');
 status.dataset.observerState=observerPlaying?'playing':'paused';
 status.innerHTML=observerPlaying?battleText('自動推進中','自動進行中'):battleText('已暫停','一時停止中');
}
function scheduleObserver(){
 if(observerTimer!==null||!observerPlaying||busy||observerYearSaving||!canObserve()||document.hidden)return;
 const delay=OBSERVER_SPEEDS[observerSpeed].delay;
 const waitingForDialog=delay===0&&document.querySelector('dialog[open]');
 observerTimer=setTimeout(async()=>{
  observerTimer=null;
  if(!observerPlaying||!canObserve()||document.hidden)return;
  if(!busy&&!observerYearSaving&&!document.querySelector('dialog[open]')){
   if(!await command('observe_turn'))setObserverPlaying(false);
  }
  scheduleObserver();
 },waitingForDialog?180:delay);
}
function setObserverPlaying(value){
 observerPlaying=value&&canObserve();
 clearTimeout(observerTimer);
 observerTimer=null;
 refreshObserverControls();
 scheduleObserver();
}
function renderObserver(){
 const inspector=$('#inspector'),game=view.game,city=game.cities[selectedCity];
 const focused=inspector.contains(document.activeElement)?document.activeElement.id:null;
 const open=[...inspector.querySelectorAll('details[open]')].map(node=>node.id||node.className);
 const oldLedger=inspector.querySelector('.faction-ledger-scroll');
 const ledgerScroll=oldLedger&&{top:oldLedger.scrollTop,left:oldLedger.scrollLeft};
 const active=canObserve();
 // Keep the speed selector mounted when a turn refreshes the battle reports.
 if(!$('#observer-details')||Boolean($('#observer-speed'))!==active){
  inspector.innerHTML=`<div class="inspector-heading"><h2>${battleText('第三方觀戰','第三者観戦')}</h2></div>
  <p class="small">${battleText('各勢力由 AI 行動。可查看城池、行軍和戰果。','各勢力はAIで行動します。都市・行軍・戦闘結果を確認できます。')}</p>
  <p class="small">${battleText('每逢跨年，自動儲存至此瀏覽器。','年が変わるたび、このブラウザーに自動保存します。')}</p>
  ${active?`<p id="observer-status" role="status"></p>
  <label class="field" for="observer-speed">${battleText('觀戰速度','観戦速度')}<select id="observer-speed">${Object.keys(OBSERVER_SPEEDS).map(id=>`<option value="${id}"></option>`).join('')}</select></label>
  <div class="actions action-pair observer-actions"><button id="observer-toggle" class="primary"></button><button id="observer-step">${battleText('推進一旬','1旬進める')}</button></div>`:''}
  ${active?`<div class="observer-transfer"><label class="field" for="observer-faction">${battleText('暫停後接管勢力','一時停止して勢力を操作')}<select id="observer-faction"></select></label>
  <button id="observer-enter">${battleText('接管','操作する')}</button></div>`:''}
  <div id="observer-details"></div>`;
  if(active){
   const speed=$('#observer-speed');
   speed.value=observerSpeed;
   refreshObserverSpeedLabels();
   speed.onchange=()=>{
    if(!Object.hasOwn(OBSERVER_SPEEDS,speed.value)||speed.value===observerSpeed)return;
    observerSpeed=speed.value;
    setObserverPlaying(observerPlaying);
   };
   $('#observer-toggle').onclick=()=>setObserverPlaying(!observerPlaying);
   $('#observer-step').onclick=()=>{
    if(canObserve()&&!observerPlaying&&!busy&&!observerYearSaving&&!document.querySelector('dialog[open]'))void command('observe_turn');
   };
  }
 }
 if(active){
  const picker=$('#observer-faction'),owners=new Set(Object.values(game.cities).map(c=>c.owner));
  const previous=picker.value;
  picker.innerHTML=view.catalog.factions.filter(f=>owners.has(f.id)&&f.id!=='neutral')
   .map(f=>`<option value="${escapeHtml(f.id)}">${escapeHtml(factionDisplayName(f))}</option>`).join('');
  if(owners.has(previous))picker.value=previous;
  else if(city.owner!=='neutral')picker.value=city.owner;
  $('#observer-enter').onclick=()=>{
   if(!canObserve()||busy||observerPlaying||observerYearSaving||!picker.value)return;
   setObserverPlaying(false);
   void command('observer_control',{faction:picker.value});
  };
 }
 const winner=view.catalog.observer_winner;
 const results=game.extension.events?.items.filter(row=>row.kind==='battle_result').slice(-6).reverse()||[];
 const outcomes={victory:['攻方獲勝','攻撃側の勝利'],defeat:['守方獲勝','防御側の勝利'],retreat:['攻方退卻','攻撃側の撤退']};
 const recent=results.length?`<ol class="observer-battles">${results.map(row=>{
  const [from,to]=row.city_ids,[attacker,defender]=row.factions;
  const outcome=outcomes[row.details.outcome]||['戰鬥結束','戦闘終了'];
  return `<li data-observer-battle="${row.id}"><time>${escapeHtml(GameCalendar.text(row))}</time> · ${escapeHtml(cityName(from))} → ${escapeHtml(cityName(to))}<br>${escapeHtml(faction(attacker))} · ${escapeHtml(faction(defender))} · ${battleText(...outcome)} · ${battleText('損兵','損兵')} ${escapeHtml(row.details.lost)}</li>`;
 }).join('')}</ol>`:`<p class="small">${battleText('尚無已結算的戰鬥。','精算済みの戦闘はまだありません。')}</p>`;
 $('#observer-details').innerHTML=`${active?'':
 `<p role="status">${winner?battleText(GameI18n.t(faction(winner),'zh-Hant')+'完成天下統一。',GameI18n.t(faction(winner),'ja')+'が天下を統一しました。'):battleText('觀戰已結束。','観戦が終了しました。')}</p>`}
 <div class="actions observer-actions"><button id="observer-city">${battleText('查看城池','都市情報')} · ${escapeHtml(cityName(city.id))}</button></div>
 ${transferDecision(city.id)}
 <h3>${battleText('近期戰果','最近の戦闘結果')}</h3>${recent}${renderMarches()}${roadSafetyPanel()}${factionLedger({observer:true})}`;
 for(const node of inspector.querySelectorAll('details'))node.open=open.includes(node.id||node.className);
 if(ledgerScroll){
  const ledger=inspector.querySelector('.faction-ledger-scroll');
  ledger.scrollTop=ledgerScroll.top;ledger.scrollLeft=ledgerScroll.left;
 }
 $('#observer-city').onclick=()=>showCityInformation(city.id);
 refreshObserverControls();
 if(focused)document.getElementById(focused)?.focus({preventScroll:true});
}
function render(){
 cancelChapter();
 try{
 if(!view)return;
 GamePortraits.registerGenerated?.(view.catalog.civil_staff);
 GamePortraits.registerReigns?.(view.catalog,view.game);
 if(typeof gameEvents!=='undefined')gameEvents?.pump();
 if($('#event-history'))$('#event-history').disabled=busy||!!setupPreview||!view.game?.extension?.events?.items?.length;
 if(mapAction&&(view.revision!==mapAction.revision||view.game?.phase!=='city'||setupPreview))mapAction=null;
 MarchCore.update(isObserver()?null:view);
 GameI18n.registerScenarios(view.catalog.scenarios);
 $('#inspector').classList.remove('setup-menu');
 if($('#court-era'))$('#court-era').replaceChildren();
 const game=view.game;
 $('#stage').classList.toggle('battle-stage',!!game&&['battle','result'].includes(game.phase)&&!setupPreview);
 if(!game||!['battle','result'].includes(game.phase)||setupPreview){battleScene?.leave();battleView?.reset();}
 gameAudio.setScene(setupPreview||!game?'menu':game.battle?.extended?.duel?'duel':['battle','result'].includes(game.phase)?'battle':'strategy');
 const outcomeKey=game?.phase==='result'?`battle:${game.battle.id}:${game.battle.outcome}`:game?.phase==='finished'?`campaign:${game.extension?.outcome}`:null;
 if(outcomeKey&&outcomeKey!==audioOutcome){
  const won=game.phase==='finished'?game.extension?.outcome==='victory':battlePlayerSide()==='attackers'?game.battle.outcome==='victory':game.battle.outcome!=='victory';
  if(busy&&battleScene?.state().queued)battleScene.deferOutcome(won?'victory':'defeat');else gameAudio.play(won?'victory':'defeat');
 }
 audioOutcome=outcomeKey;
 $('#library').disabled=!view.catalog.library;
 $('#save').disabled=!game;
 $('#restart').disabled=!game;
 $('#journal-expand').disabled=!game;
 $('#main-menu').disabled=busy||!game||!!setupPreview;
 $('#main-menu').setAttribute('aria-expanded',String(!!setupPreview));refreshDomesticButton();refreshDiplomacyButton();
 cloudSaveUI?.refreshButton();
 $('#date').textContent=game?`${GameCalendar.text(game)}　第${game.turn}回合 · 1旬10日 · ${difficultyName(game.extension?.difficulty)}`:'选择势力';
 if(!game){renderMap();selectFaction();return;}
 if(!selectedCity||!game.cities[selectedCity])selectedCity=Object.values(game.cities).find(c=>c.owner===game.player)?.id||view.catalog.active_cities[0];
 if(isObserver()){if(game.phase==='finished')setObserverPlaying(false);renderMap();renderObserver();}
 else if(game.phase==='battle'||game.phase==='result')renderBattle();
 else{renderMap();if(game.phase==='city')renderCity();else if(game.phase==='arrivals'){$('#inspector').innerHTML='<h2>行军到达</h2><p>部队已到达预计旬期。处理到达后入城或进入战斗；满城、易主和路线中断会重新核对。</p><div class="actions"><button id="process-arrivals" class="primary">处理到达部队</button></div>';$('#process-arrivals').onclick=()=>command('arrivals');}else if(game.phase==='ai'){$('#inspector').innerHTML='<div class="inspector-heading"><h2>电脑回合</h2></div><p>电脑处理人事、调兵和出征。遭到攻击时由本方操作守军；接收战果后继续电脑行动，再推进到下一旬。</p><div class="actions"><button id="run-ai" class="primary">执行电脑行动</button></div>';$('#run-ai').onclick=()=>command('ai',{turn:game.turn});}else{$('#inspector').innerHTML=`<h2>${game.extension?.outcome==='victory'?'天下归一':'战役结束'}</h2><p>本次战役已结算，可保存或重新选择势力。</p><div class="actions"><button id="play-again" class="primary">重新选择势力</button></div>`;$('#play-again').onclick=()=>selectFaction();}}
 if(game.extension?.pending_succession?.[game.player]&&game.phase==='city')renderSuccession();
 const appendInspector=html=>{const footer=$('#city-command-footer');if(footer)footer.insertAdjacentHTML('beforebegin',html);else $('#inspector').insertAdjacentHTML('beforeend',html);};
 if(game.extension?.travel&&!isObserver())appendInspector(renderMarches());
 if(game.extension?.logistics&&!isObserver())appendInspector(delegationInterface()?.convoyList()||'');
 if(view.catalog.route_safety&&['city','arrivals'].includes(game.phase)&&!isObserver())appendInspector(roadSafetyPanel());
 if($('#open-road-safety'))$('#open-road-safety').onclick=openRoadSafety;
 if(game.extension&&!$('#inspector .faction-ledger'))appendInspector(factionLedger());
 $('#journal').innerHTML=journalRows(game.log.slice(-5));
 refreshDialogueFeedback();
 }finally{
  if($('#tutorial'))$('#tutorial').disabled=typeof tutorial==='undefined'||!tutorial||!view?.game||!!setupPreview||isObserver();
  if(typeof tutorial!=='undefined')tutorial?.observe(view);
 }
}

$('#tutorial')?.addEventListener('click',()=>{if(!busy&&!setupPreview)tutorial?.start();});
$('#rules').onclick=()=>openDialog('规则说明',`<div class="rules-body"><p>每回合为1旬，固定10日；每月上旬、中旬、下旬，各势力每旬行动。月结只在进入下月上旬时执行。</p><p>每城${capacity()}人；每方出战最多10人，包含主将。</p><p><span data-l10n-native="zh-Hant" data-locale-only="zh-Hant">每名武將最多帶兵${view.catalog.rules.officer_troop_capacity??1000}人。</span><span data-l10n-native="ja" data-locale-only="ja" hidden>武将1人の兵力上限は${view.catalog.rules.officer_troop_capacity??1000}人です。</span></p>${commandBookHint()}<p><span data-l10n-native="zh-Hant" data-locale-only="zh-Hant">命令書由全勢力共用，可全部投入同一城。每旬開始重置，未用完不累積。確定執行才消耗；取消、查看及任命不消耗；手動編兵整次流程僅用1本，可連續切換本城多名武將配兵，直到選擇「完成配兵」。</span><span data-l10n-native="ja" data-locale-only="ja" hidden>命令書は勢力全体で共有し、同じ都市へ集中できます。毎旬の開始時に更新し、余りは持ち越しません。実行確定時に消費し、取消・閲覧・任命では消費しません。手動編制は一連の手続き全体で1枚です。同じ都市の複数武将へ切り替えて配分でき、「編制を終了」で終了します。</span></p><ul>${view.catalog.notes.map(t=>`<li>${escapeHtml(t)}</li>`).join('')}</ul><p>总人物库${view.catalog.library_count}人。仅已登场且配置齐全的人物进入本局。随机种子决定招募、战斗等判定的随机序列；相同种子与操作可重现战局，保存会保留随机序列进度。</p></div>`,'<button data-cancel>返回战役</button>');
$('#library').onclick=showLibrary;
$('#event-history').onclick=()=>gameEvents?.history();
$('#audio-settings').onclick=()=>{
 const settings=gameAudio.getSettings();
 const row=(id,label,value)=>`<label class="audio-volume" for="${id}"><span>${label}</span><output id="${id}-value" for="${id}">${Math.round(value*100)}%</output><input id="${id}" type="range" min="0" max="100" step="1" value="${Math.round(value*100)}"></label>`;
 if(openDialog(battlePlain('介面與音樂','画面・音楽'),`${GameCampaignUI.appearance(battleText)}<p>優先播放原版標題、戰略、戰鬥與單挑配樂；無原曲時使用原創像素風配樂。</p><label><input id="audio-muted" type="checkbox" ${settings.muted?'checked':''}>全部靜音</label>${row('audio-bgm','背景音樂',settings.bgmVolume)}${row('audio-sfx','操作音效',settings.sfxVolume)}<p class="small">操作音效優先使用原版錄音；選擇、取消等網頁操作復用原版短提示音，無對應音效時才使用本作補充音效。</p><p class="small">點擊或按鍵後開始播放。切換到其他分頁時暫停；音量設定保存在本機。</p>${gameAudio.getStatus().supported?'':'<p>此瀏覽器不支援音訊播放。</p>'}`,'<button id="audio-test">試聽音效</button><button data-cancel>關閉</button>')===undefined)return;
 GameCampaignUI.bindAppearance(dialog);
 $('#audio-muted').onchange=()=>gameAudio.configure({muted:$('#audio-muted').checked});
 for(const [id,key]of [['audio-bgm','bgmVolume'],['audio-sfx','sfxVolume']]){
  const input=$('#'+id);
  bindNumberInput(input,()=>{$('#'+id+'-value').value=input.value+'%';gameAudio.configure({[key]:Number(input.value)/100});});
 }
 $('#audio-test').onclick=()=>gameAudio.play('confirm');
};
$('#main-menu').onclick=()=>{if(!busy)selectFaction();};
$('#faction-domestic').onclick=()=>delegationInterface()?.open(null,'domestic');
$('#faction-diplomacy')?.addEventListener('click',()=>diplomacyInterface()?.open());
$('#restart').onclick=()=>selectFaction();
$('#journal-expand').onclick=expandJournal;
$('#save').onclick=async()=>{
 if(busy)return;
 try{
  const save=await request('/api/save?compact=1',undefined,{text:true});
  let savedInBrowser=true;
  try{localStorage.setItem('three-kingdoms-save',save);}catch{savedInBrowser=false;}
  const link=document.createElement('a');
  link.download=GameI18n.t(view.catalog.title)+' '+GameI18n.t('存档')+'.tk2.json';
  const url=URL.createObjectURL(new Blob([save],{type:'application/json'}));
  try{
   link.href=url;
   link.click();
  }finally{
   setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  notice(savedInBrowser
   ?'进度已保存。可用“读取进度”恢复，也可保留下载的存档文件。'
   :'JSON存档已下载，但无法保存到此浏览器。');
 }catch(e){notice(e.message,true);}
};
function showSaveLoadError(message){
 notice(message,true);
 const alert=dialog.open&&dialog.querySelector('#load-save-error');
 if(alert){
  alert.textContent=message;
  alert.hidden=false;
 }
}
async function loadSave(save,guard=()=>true){
 if(busy||observerYearSaving||!guard())return false;
 const alert=dialog.open&&dialog.querySelector('#load-save-error');
 if(alert)alert.hidden=true;
 clearDialogueFeedback();
 setObserverPlaying(false);
 if(typeof siegeUI!=='undefined')siegeUI?.stop();
 const resumeAutosave=localAutosave?.status().state==='saving';
 localAutosave?.invalidate();let loaded=false;setBusy(true);
 try{view=await request('/api/load',SaveTransfer.loadBody(save,view.revision),{raw:true});globalThis.GameStrategy?.clearPreferences?.();if(typeof resetAllocationDialogs==='function')resetAllocationDialogs();if(typeof siegeUI!=='undefined')siegeUI?.reset();battleScene?.reset();if(typeof battleView!=='undefined')battleView?.reset();if(typeof tutorial!=='undefined')tutorial?.loaded();gameEvents?.observe(view,{baseline:true});if(typeof resetMapTopics==='function')resetMapTopics();setupPreview=null;selectedCity=null;actor=target=null;dialog.close();render();notice('进度已恢复。');loaded=true;return true;}
 catch(e){showSaveLoadError(e.message);return false;}
 finally{await new Promise(resolve=>setTimeout(resolve,180));setBusy(false);if(view.game?.player!=='observer'&&(loaded||resumeAutosave))void localAutosave?.checkpoint(loaded?'load':'progress');}
}
function confirmAutosave(metadata,message){
 return new Promise(resolve=>{
  const finish=value=>{dialog.removeEventListener('cancel',cancel);dialog.removeEventListener('close',closed);resolve(value);};
  const cancel=()=>finish(false),closed=()=>finish(false);
  const both=(zh,ja)=>`<span data-locale-only="zh-Hant" data-l10n-native="zh-Hant">${escapeHtml(zh)}</span><span data-locale-only="ja" data-l10n-native="ja">${escapeHtml(ja)}</span>`;
  openDialog('確認恢復',`<p>${both('恢復此自動存檔？目前未保存的進度將被取代。','この自動セーブを復元しますか？現在の未保存の進行は置き換えられます。')}</p><p>${both(GameI18n.t(metadata.title,'zh-Hant'),GameI18n.t(metadata.title,'ja'))}</p>`, '<button id="recover-cancel" data-cancel>'+both('取消','キャンセル')+'</button><button id="recover-confirm" class="primary">'+both('恢復存檔','復元する')+'</button>');
  $('#dialog-title').innerHTML=both('確認恢復','復元の確認');GameI18n.apply();
  dialog.addEventListener('cancel',cancel,{once:true});dialog.addEventListener('close',closed,{once:true});
  $('#recover-confirm').onclick=()=>{finish(true);dialog.close();};
  $('#recover-cancel').onclick=()=>{finish(false);showLoadDialog();};
 });
}
function showLoadDialog(){
 if(busy||observerYearSaving||!view)return;
 let saved=null;try{saved=localStorage.getItem('three-kingdoms-save');}catch{/* Recovery can explain blocked storage without interrupting play. */}
 openDialog('读取进度',`<div class="save-actions"><button id="load-local" ${saved?'':'disabled'}>读取本机保存</button><label class="field" for="save-file">选择存档文件<input id="save-file" type="file" accept=".json,application/json"></label></div><p id="load-save-error" role="alert" hidden></p><p class="small">存档无效时会保留当前进度。</p>${localAutosave?.statusHtml()||''}${localAutosave?.recoveryHtml()||''}`,'<button data-cancel>取消</button>');
 localAutosave?.bindRecovery(dialog,{confirm:confirmAutosave});
 $('#load-local').onclick=()=>loadSave(saved);
 $('#save-file').onchange=async()=>{try{const file=$('#save-file').files[0];if(!file)return;if(file.size>2*1024*1024)throw new Error('too large');await loadSave(await file.text());}catch{showSaveLoadError('存档无效，当前进度未改变。');}};
}
$('#load').onclick=showLoadDialog;
const utilityMenu=$('#utility-menu'),utilityTrigger=utilityMenu?.querySelector?.('summary');
if(utilityTrigger&&utilityMenu.addEventListener){
 utilityMenu.addEventListener('keydown',event=>{
  if(!utilityMenu.open||event.target.closest('select')||!['ArrowDown','ArrowUp','Home','End'].includes(event.key))return;
  const items=[...utilityMenu.querySelectorAll('.utility-panel button:enabled')].filter(el=>el.getClientRects().length);
  if(!items.length)return;
  event.preventDefault();
  const at=items.indexOf(event.target);
  const next=event.key==='Home'?0:event.key==='End'?items.length-1:
   event.key==='ArrowUp'?(at<=0?items.length-1:at-1):(at+1)%items.length;
  items[next].focus();
 });
 utilityMenu.addEventListener('click',event=>{const button=event.target.closest('button');if(button&&!button.disabled)utilityMenu.removeAttribute('open');});
 document.addEventListener('pointerdown',event=>{if(utilityMenu.open&&!utilityMenu.contains(event.target))utilityMenu.removeAttribute('open');});
 document.addEventListener('keydown',event=>{if(event.key==='Escape'&&utilityMenu.open){utilityMenu.removeAttribute('open');utilityTrigger.focus();event.preventDefault();}});
}
let appInitialized=false,appInitializing=false;
async function initializeApp(){
 if(appInitialized||appInitializing)return;
 appInitializing=true;
 try{
  await GameI18n.ready;
  if(typeof GameBrowserEngine!=='undefined'&&typeof GameBrowserEngine.whenReady==='function')await GameBrowserEngine.whenReady();
  const [value,positions,cloudConfig]=await Promise.all([request('/api/state'),request('/assets/city-positions.json'),request('/api/cloud-config').catch(()=>({enabled:false,slots:5}))]);
  view=value;mapPositions=positions;
  if(showAllocationCompatibility()){appInitialized=true;return;}
  $('#load').disabled=false;gameEvents?.observe(view,{baseline:true});render();if(view.game)selectFaction();
  cloudSave=CloudSave.create(cloudConfig);
  const cloudRecovery=CloudRecovery.create(cloudConfig);
  cloudSaveUI=CloudSaveUI.create({cloud:cloudSave,recovery:cloudRecovery,getView:()=>view,getRawSave:()=>request('/api/save',undefined,{text:true}),loadRawSave:loadSave,openDialog,notice,isBusy:()=>busy});
  cloudSave.init().catch(()=>cloudSaveUI.refreshButton());
  cloudRecovery.init().then(async state=>{if(state.hasCallback){await window.GameLoadingCover?.whenEntered?.();cloudSaveUI.open();}}).catch(()=>cloudSaveUI.refreshButton());
  void GamePortraits.load();void battleScene?.load();appInitialized=true;
 }catch(error){if(typeof GameBrowserEngine!=='undefined'&&GameBrowserEngine.failed)notice();else notice(GameI18n.locale==='ja'?'ゲームを読み込めません。ページを再読み込みしてください。':'遊戲無法載入，請重新整理頁面後重試。',true);}
 finally{appInitializing=false;}
}
document.addEventListener('game-language-change',refreshObserverSpeedLabels);
document.addEventListener('game-language-change',refreshLifespanLabels);
document.addEventListener('game-engine-ready',()=>{if(!appInitialized)void initializeApp();});
void initializeApp();
