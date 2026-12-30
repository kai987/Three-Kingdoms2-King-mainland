/* Facility visits and prevention use committed server quotes, never preview RNG. */
'use strict';
(function(root){
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const choose=(locale,tc,ja)=>locale==='ja'?ja:tc;
 const warnings={lake:['堰塞湖阻航','土砂ダムで運休'],port:['海嘯封港','津波で港閉鎖'],slope:['山坡鬆動','斜面不安定'],embers:['餘火','残り火'],water:['水源受損','水源被害']};
 function disasterCost(b,locale){
  if(!b)return '';
  const ja=locale==='ja',tier={normal:ja?'通常都市':'普通城',large:ja?'大都市':'大城',giant:ja?'巨大都市':'巨城'}[b.tier];
  const area=b.district_cells?`${b.affected_cells}/${b.district_cells} ${ja?'マス':'格'} (${b.coverage}%)`:'—';
  const city=`${tier} · 人口 ${b.population}`;
  const context=ja?`被害段階 ${b.level}/3 · 推定被災面積 ${area}`:`災級 ${b.level}/3 · 估算受災面積 ${area}`;
  const official=ja?`行政能力 ${b.skill}（政治75%・知力25%） · 費用補正 ${b.rate}%`:`治理能力 ${b.skill}（政治75%、知力25%） · 官員費率 ${b.rate}%`;
  return '<p class="small disaster-cost">'+escape(city+' · '+context)+'<br>'+escape(official)+'</p>';
 }
 function aftermath(r,locale,detail=false){
  if(r?.wall===undefined)return '';
  const text=(a,b)=>choose(locale,a,b);
  const watch=Object.entries(r.timers).filter(([k])=>Object.hasOwn(warnings,k)).map(([k,n])=>text(...warnings[k])+' '+escape(n)+' 旬');
  const wall=text('城牆耐久','城壁耐久')+' '+escape(r.wall)+'/100';
  const deaths=r.dead?text(' · 累計死亡 ',' · 累計死者 ')+escape(r.dead)+text(' 人',' 人'):'';
  const repair=detail&&r.wall<100?text(` · 守軍士氣 −${r.spirit} 點，重建後耐久 ${r.wall_after}`,` · 守備側の士気 −${r.spirit}、復旧後の耐久 ${r.wall_after}`):'';
  return `<p class="small" data-seismic-status>${wall}${deaths}${escape(repair)}</p>${watch.length?`<p class="small">${watch.join(' · ')}</p>`:''}`;
 }
 const marketMessages=Object.freeze({
  market_empty:['當地市場庫存不足。','現地の市場在庫が不足しています。'],
  market_full:['當地市場剩餘容量不足。','現地市場の空き容量が不足しています。'],
  insufficient_gold:['購糧所需的金錢不足。','食糧購入に必要な資金が不足しています。'],
  warehouse_full:['倉庫剩餘容量不足。','倉庫の空き容量が不足しています。'],
  insufficient_grain:['官倉可出售的糧食不足。','売却できる官倉の食糧が不足しています。'],
  treasury_full:['金庫剩餘容量不足。','金庫の空き容量が不足しています。'],
 });
 const marketConstraint=(reason,locale)=>marketMessages[reason]?choose(locale,...marketMessages[reason]):'';
 const marketBands=Object.freeze({severe:['嚴重短缺','深刻な不足'],tight:['緊缺','不足'],lean:['偏緊','やや不足'],normal:['正常','標準'],ample:['充裕','潤沢'],surplus:['大量富餘','大幅な余剰']});
 const marketBand=(band,locale)=>choose(locale,...(marketBands[band]||['—','—']));
 const defaults=Object.freeze({enabled:false,gold_budget:200,gold_floor:100,grain_floor:200,grain_target:2000,target_preparedness:70,heal_below:60,auto_prevent:true,auto_treat:true,auto_develop:false,auto_study:false,auto_trade:false,auto_equip:false});
 const limits=Object.freeze({gold_budget:[0,1000000],gold_floor:[0,100000000],grain_floor:[0,100000000],grain_target:[0,100000000],target_preparedness:[0,100],heal_below:[1,100]});
 const services=Object.freeze({hospital:['醫館','医館'],market:['市場','市場'],school:['學問所','学問所'],armory:['武器屋','武器屋']});
 const bounded=(value,max,min=0)=>Math.max(min,Math.min(max,Number.isFinite(Number(value))?Math.trunc(Number(value)):min));
 function ref(value){
  if(root.GameOfficerChoices?.ref)return root.GameOfficerChoices.ref(value);
  if(typeof value==='number')return Number.isSafeInteger(value)&&value>=0&&value<=65534?value:null;
  if(typeof value!=='string')return null;
  if(/^clerk-[0-9]{6,12}$/.test(value)){const n=Number(value.slice(6));return n>=1&&n<=1000000&&value===`clerk-${String(n).padStart(6,'0')}`?value:null;}
  return /^(?:0|[1-9][0-9]*)$/.test(value)&&Number.isSafeInteger(Number(value))&&Number(value)<=65534?Number(value):null;
 }
 const data=view=>view?.catalog?.facilities||null,city=(view,id)=>data(view)?.cities?.[id]||null;
 const same=(a,b)=>String(a)===String(b);
 const person=(view,id)=>view?.game?.officers?.[id];
 const name=(view,id)=>view?.catalog?.names?.[String(id)]||view?.catalog?.library?.find(p=>same(p.id,id))?.name||String(id??'');
 const stable=(a,b)=>String(a).localeCompare(String(b),undefined,{numeric:true});
 function sortActors(ids,view){return [...new Map((ids||[]).map(id=>[String(ref(id)),ref(id)]).filter(([,id])=>id!==null)).values()].sort((a,b)=>{
  for(const key of ['intellect','virtue','martial_strength','health','experience','troops']){const first=['health','experience','troops'].includes(key)?person(view,a)?.[key]:person(view,a)?.profile?.[key],second=['health','experience','troops'].includes(key)?person(view,b)?.[key]:person(view,b)?.profile?.[key],diff=(second??-1)-(first??-1);if(diff)return diff;}
  return stable(a,b);
 });}
 function attributes(view,id,locale='zh-Hant'){
  const officer=person(view,id),p=officer?.profile||{},shown=value=>Number.isFinite(value)?String(value):'—',ruler=root.GameOfficerChoices?.isRuler?.(id,view?.game?.extension?.leaders)===true,loyalty=ruler?'--':shown(officer?.loyalty),experience=root.GameOfficerChoices?.experience?.(officer?.experience)??'—';
  return choose(locale,`兵${shown(officer?.troops)} · 武${shown(p.martial_strength)} · 知${shown(p.intellect)} · ${p.politics==null?'':'政'+shown(p.politics)+' · '}德${shown(p.virtue)} · 忠${loyalty} · 體${shown(officer?.health)} · 經${experience}`,`兵${shown(officer?.troops)}・武${shown(p.martial_strength)}・知${shown(p.intellect)}・${p.politics==null?'':'政'+shown(p.politics)+'・'}徳${shown(p.virtue)}・忠${loyalty}・体力${shown(officer?.health)}・経${experience}`);
 }
 function normalizePolicy(value={}){const result={...defaults};for(const key of Object.keys(defaults))if(typeof defaults[key]==='boolean')result[key]=value[key]===undefined?defaults[key]:value[key]===true;for(const[key,[min,max]]of Object.entries(limits))result[key]=bounded(value[key]??defaults[key],max,min);result.grain_target=Math.max(result.grain_floor,result.grain_target);return result;}
 function sortEquipment(ids,view){return sortActors(ids,view).sort((a,b)=>{for(const key of ['martial_strength','intellect','virtue','health','experience','troops']){const first=['health','experience','troops'].includes(key)?person(view,a)?.[key]:person(view,a)?.profile?.[key],second=['health','experience','troops'].includes(key)?person(view,b)?.[key]:person(view,b)?.profile?.[key],diff=(second??-1)-(first??-1);if(diff)return diff;}return stable(a,b);});}
 const shown=value=>Number.isFinite(value)?String(value):'—';
 const range=(min,max)=>Number.isFinite(min)&&Number.isFinite(max)?min===max?String(min):`${min}–${max}`:'—';
 function summary(view,id,{locale='zh-Hant',bilingual=true}={}){
  const row=city(view,id);if(!row)return '';
  if(bilingual)return ['zh-Hant','ja'].map(language=>`<div data-locale-only="${language}" data-l10n-native="${language}">${summary(view,id,{locale:language,bilingual:false})}</div>`).join('');
  const tc=`設施等級 ${row.town}/3 · 防災 ${row.preparedness}/100 · 災害損傷 ${row.damage}/50`,ja=`施設等級 ${row.town}/3・防災 ${row.preparedness}/100・災害損傷 ${row.damage}/50`;
  const g=row.granary,stock=view.game?.cities?.[id]?.grain;
  const storage=g?`<p class="small" data-public-granary="${escape(id)}">${escape(choose(locale,`官倉 ${g.grade} 級`,`官倉 ${g.grade} 級`))} · ${escape(stock)} / ${escape(g.capacity)}${g.headquarters?' · 本拠 +50%':''}${g.over?' · '+choose(locale,'超額，只可支取','超過・引出のみ'):''}</p>`:'';
  const r=row.recovery;
  const recovery=r?`<p class="small" data-city-recovery="${escape(id)}">${choose(locale,'震損','震災被害')} ${escape(r.damage)} · ${choose(locale,'待安置','要受け入れ')} ${escape(r.waiting)} · ${choose(locale,'遷入','転入')} ${escape(r.received)}</p>`:'';
  return `<p class="small facility-city-summary" data-l10n-native="${locale}" data-city-facilities="${escape(id)}">${escape(choose(locale,tc,ja))}</p>${storage}${recovery}${aftermath(r,locale)}`;
 }
 function create(options={}){
  const doc=options.document||root.document,dialog=options.dialog||doc?.querySelector?.('#dialog'),i18n=options.i18n||root.GameI18n,getView=options.getView||(()=>null),cityName=options.cityName||(id=>id),openDialog=options.openDialog,command=options.command,isBusy=options.isBusy||(()=>false),isPreview=options.isPreview||(()=>false);
  let active=null,pending=false,disposed=false;
  const locale=()=>i18n?.locale==='ja'?'ja':'zh-Hant',text=(tc,ja)=>choose(locale(),tc,ja),label=value=>i18n?.t?i18n.t(String(value??''),locale()):String(value??'');
  const query=selector=>dialog?.querySelector?.(selector),row=()=>city(getView(),active?.city);
  const identity=()=>{const v=getView();return JSON.stringify([v?.catalog?.scenario_id,v?.game?.player,v?.game?.seed,v?.game?.turn]);};
  const showing=()=>!!active&&dialog?.open!==false&&!!query('[data-facilities-dialog]');
  const matches=token=>!disposed&&active===token&&identity()===token.identity&&getView()?.game?.player===token.faction&&getView()?.game?.cities?.[token.city]?.owner===token.faction&&row()?.owner===token.faction;
  const canWrite=()=>!!active&&matches(active)&&!isBusy()&&!isPreview()&&!pending&&getView()?.game?.phase==='city'&&row()?.can_manage===true;
  const actors=()=>sortActors(row()?.eligible_actors,getView());
  const actorReady=()=>actors().some(id=>same(id,active.actor));
  const record=()=>getView()?.game?.cities?.[active?.city];
  const affordable=gold=>Number.isSafeInteger(gold)&&gold>=0&&(record()?.gold??-1)>=gold;
  const canPayGrain=grain=>Number.isSafeInteger(grain)&&grain>=0&&(record()?.grain??-1)>=grain;
  const townUpgradeReady=quote=>quote?.can_develop===true&&affordable(quote.gold)&&canPayGrain(quote.grain);
  const tradeMaximum=()=>{const quote=row()?.trade?.[active.direction];if(!quote||!Number.isSafeInteger(quote.rate)||quote.rate<1||!Number.isSafeInteger(quote.batch_grain)||quote.batch_grain<1)return 0;return Math.max(0,Math.min(quote.max_batches??0,active.direction==='buy'?Math.floor((record()?.gold??0)/quote.rate):Math.floor((record()?.grain??0)/quote.batch_grain),active.direction==='buy'?Math.floor(((row()?.granary?.capacity??100000000)-(record()?.grain??100000000))/quote.batch_grain):Math.floor((100000000-(record()?.gold??100000000))/quote.rate)));};
  const recoveryKind=()=>active.recoveryAction==='rebuild'?'rebuild_city':'relieve_city';
  const commandKind=()=>active.section==='civic'&&active.civicAction==='recovery'?recoveryKind():active.section==='civic'?(active.civicAction==='policy'?'set_facility_policy':active.civicAction==='granary'?'expand_granary':active.civicAction==='prevention'?'improve_prevention':'develop_town'):({hospital:'treat_officer',school:'study_officer',market:'trade_grain',armory:active.equipmentMode==='owned'?'equip_owned':'buy_equipment'})[active.service];
  const bookReady=kind=>root.GameCommandBooks?.can(getView(),kind)===true;
  const bookHint=kind=>root.GameCommandBooks?.html(getView(),{kind,locale:locale()})||'';
  const canAct=(kind=commandKind())=>canWrite()&&actorReady()&&row()?.can_act===true&&bookReady(kind);
  const officerLabel=id=>`${label(name(getView(),id))} · ${attributes(getView(),id,locale())}`;
  const select=(id,caption,value,choices)=>`<label class="field">${caption}<select id="${id}" aria-describedby="facility-disabled-reason">${choices.map(([key,title])=>`<option value="${escape(key??'')}" ${same(value??'',key??'')?'selected':''}>${escape(title)}</option>`).join('')||`<option value="">${text('沒有可選項目','選択できる項目がありません')}</option>`}</select></label>`;
  const number=(id,caption,value,max,min=0)=>`<label class="field">${caption}<input id="${id}" type="number" min="${min}" max="${max}" step="1" aria-describedby="facility-disabled-reason" value="${value===''?'':bounded(value,max,min)}"></label>`;
  const check=(id,caption,value)=>`<label class="domestic-toggle"><input id="${id}" type="checkbox" ${value?'checked':''}>${caption}</label>`;
  function reconcile(){
   const source=row(),available=actors(),availableServices=(source.services||[]).filter(id=>Object.hasOwn(services,id));
   if(!available.some(id=>same(id,active.actor)))active.actor=available[0]??null;
   if(!availableServices.includes(active.service))active.service=availableServices[0]??null;
   const pick=(field,rows,key='id')=>{if(!rows.some(p=>same(p[key],active[field])))active[field]=(rows.find(p=>p.can_treat===true||p.can_study===true)||rows[0])?.[key]??null;};
   pick('patient',[...(source.patients||[])].sort((a,b)=>a.before-b.before||stable(a.id,b.id)));pick('student',[...(source.students||[])].sort((a,b)=>b.before-a.before||stable(a.id,b.id)));
   const equipment=sortEquipment(source.equipment_targets,getView());if(!equipment.some(id=>same(id,active.equipmentOfficer)))active.equipmentOfficer=equipment[0]??null;
   const stock=source.stock?.[active.slot]||[];if(!stock.some(p=>same(p.id,active.item)))active.item=(stock.find(p=>(p.eligible_targets||[]).some(id=>same(id,active.equipmentOfficer)))||stock[0])?.id??null;
   const quote=source.trade?.[active.direction];if(active.batches!=='')active.batches=bounded(active.batches,tradeMaximum(),tradeMaximum()>0?1:0);
  }
  const targetQuote=(kind,id)=>(row()?.[kind]||[]).find(p=>same(p.id,id));
  const equipmentQuote=()=>(row()?.stock?.[active.slot]||[]).find(p=>same(p.id,active.item));
  const equipmentPreview=()=>equipmentQuote()?.preview_by_officer?.[String(active.equipmentOfficer)];
  const equipmentAllowed=()=>equipmentQuote()?.can_buy===true&&equipmentPreview()?.eligible!==false&&(equipmentQuote()?.eligible_targets||[]).some(id=>same(id,active.equipmentOfficer));
  const ownedOffers=()=>{const person=root.GameEquipment?.row?.(getView(),active.equipmentOfficer);return (person?.owned||[]).filter(item=>item.slot===active.slot&&item.item!==person?.[active.slot]?.id);};
  const ownedAllowed=()=>ownedOffers().some(item=>same(item.item,active.ownedItem))&&(row()?.equipment_targets||[]).some(id=>same(id,active.equipmentOfficer));
  const preventionQuote=()=>row()?.prevention_quotes?.[String(active.actor)];
  function reliefQuote(){
   const r=row()?.recovery;
   return r?.relief_quotes?r.relief_quotes[String(active.actor)]:{gold:r?.relief_gold??0,can_relieve:r?.can_relieve};
  }
  function boundary(){
   if(!matches(active)||isPreview())return text('目前無法操作這座城池。','現在、この都市では操作できません。');
   if(getView()?.game?.phase!=='city')return text('請在戰略階段操作。','戦略段階で操作してください。');
   if(!bookReady(commandKind()))return root.GameCommandBooks?.reason(getView(),commandKind(),locale())||text('命令書資料尚未就緒。','命令書の情報を読み込めません。');
   if(!actors().length)return text('本城沒有健康、已付薪的在場執行者。','この都市に健康で俸給支給済みの実行武将がいません。');
   return '';
  }
  function update(){
   if(!showing())return;
   const source=row(),ready=canAct(),set=(id,disabled)=>{if(!id)return;const el=query('#'+id);if(el)el.disabled=disabled;};
   set('facility-rebuild',!ready||!source?.recovery?.can_rebuild);
   set('facility-relieve',!ready||!reliefQuote()?.can_relieve||!affordable(reliefQuote()?.gold));
   set('facility-warehouse-work',!ready||!source?.granary?.safety?.can_service);
   set('facility-granary',!ready||!source?.granary?.can_expand);
   set('facility-develop',!ready||!townUpgradeReady(source?.develop));
   const patient=targetQuote('patients',active.patient),student=targetQuote('students',active.student),equipment=equipmentQuote(),prevent=preventionQuote(),trade=source?.trade?.[active.direction];
   set('facility-treat',!ready||!source?.services?.includes('hospital')||!patient?.can_treat||!affordable(patient?.gold));
   set('facility-study',!ready||!source?.services?.includes('school')||!student?.can_study||!affordable(student?.gold));
   set('facility-equipment-buy',!ready||!source?.services?.includes('armory')||!equipmentAllowed()||!affordable(equipment?.price));
   set('facility-equip-owned',!ready||!source?.services?.includes('armory')||!ownedAllowed());
   set('facility-prevent',!ready||!prevent?.can_prevent||!affordable(prevent?.gold_max));set('facility-save-policy',!canWrite());
   if(active.batches!=='')active.batches=bounded(active.batches,tradeMaximum(),tradeMaximum()>0?1:0);
   const amount=query('#facility-trade-batches');if(amount){amount.max=String(tradeMaximum());amount.min=String(tradeMaximum()>0?1:0);amount.value=String(active.batches);}
   set('facility-trade-max',pending||!trade||tradeMaximum()<1);
   set('facility-trade',!ready||!source?.services?.includes('market')||active.batches<1||active.batches>tradeMaximum());
   const tradePreview=query('#facility-trade-preview');if(tradePreview)tradePreview.textContent=trade?text(`${active.direction==='buy'?'購入':'出售'}兵糧 ${active.batches*trade.batch_grain}，${active.direction==='buy'?'花費':'收入'}金錢 ${active.batches*trade.rate}。`,`兵糧${active.batches*trade.batch_grain}を${active.direction==='buy'?'購入':'売却'}し、資金${active.batches*trade.rate}を${active.direction==='buy'?'支出':'取得'}します。`):text('目前沒有可交易的報價。','現在、取引できる見積りがありません。');
   const prices=query('#facility-market-prices');
   if(prices&&source?.trade?.buy&&source.trade.sell){
    const {buy,sell}=source.trade,month=getView()?.game?.month;
    prices.textContent=text(`${shown(month)} 月糧價 · 每批 ${shown(buy.batch_grain)} 糧 · 買入 ${shown(buy.rate)} 金 · 賣出 ${shown(sell.rate)} 金`,
     `${shown(month)}月の相場 ・ 1口 ${shown(buy.batch_grain)} 糧 ・ 買値 ${shown(buy.rate)} 金 ・ 売値 ${shown(sell.rate)} 金`);
   }
   const inventory=query('#facility-market-inventory'),constraints=query('#facility-market-constraints');
   if(inventory&&source?.market){
    const {stock,capacity,monthly_supply,next_restock_year,next_restock_month}=source.market;
    inventory.textContent=text(
     `市場庫存（糧） ${shown(stock)} / ${shown(capacity)} · 本月供應（糧） ${shown(monthly_supply)} · 下次補貨 ${next_restock_year} 年 ${next_restock_month} 月上旬`,
     `市場在庫（糧） ${shown(stock)} / ${shown(capacity)} ・ 今月の供給（糧） ${shown(monthly_supply)} ・ 次回補充 ${next_restock_year}年${next_restock_month}月上旬`);
   }
   const pricing=query('#facility-market-price-basis'),basis=source?.market?.price;
   if(pricing&&basis){
    const ratio=basis.supply>0?`${(100*basis.snapshot_stock/basis.supply).toFixed(1)}%`:'—';
    const delta=value=>value>=0?`+${value}`:String(value);
    pricing.textContent=text(
     `町${basis.town} · 旬初充裕度 ${ratio}（${marketBand(basis.band,locale())}） · 基本買／賣 ${basis.base_buy}／${basis.base_sell} 金 · 季節 ${delta(basis.season)} · 庫存 ${delta(basis.adjustment)}`,
     `町${basis.town}・旬初在庫率 ${ratio}（${marketBand(basis.band,locale())}）・基本買値／売値 ${basis.base_buy}／${basis.base_sell} 金・季節 ${delta(basis.season)}・在庫 ${delta(basis.adjustment)}`);
   }
   if(constraints&&source?.market){
    const buying=source.trade.buy;
    constraints.textContent=text(
     `資金可買 ${shown(buying.affordable_batches)} 批 · 官倉空位 ${shown(buying.warehouse_free)} 糧 · 實際可買 ${shown(buying.max_batches)} 批`,
     `資金で購入可能 ${shown(buying.affordable_batches)} 口 ・ 官倉の空き ${shown(buying.warehouse_free)} 糧 ・ 実際の購入上限 ${shown(buying.max_batches)} 口`);
   }
   const prevention=query('#facility-prevention-preview');if(prevention)prevention.textContent=prevent?text(`費用：金${range(prevent.gold_min,prevent.gold_max)}；防災 +${range(prevent.gain_min,prevent.gain_max)} → ${range(prevent.preparedness_min,prevent.preparedness_max)}；損傷 → ${range(prevent.damage_min,prevent.damage_max)}。`,`費用：資金${range(prevent.gold_min,prevent.gold_max)}。防災+${range(prevent.gain_min,prevent.gain_max)} → ${range(prevent.preparedness_min,prevent.preparedness_max)}、損傷 → ${range(prevent.damage_min,prevent.damage_max)}。`):text('請選擇可執行防災的武將。','防災を実行できる武将を選択してください。');
   const actorSummary=query('#facility-actor-summary');if(actorSummary)actorSummary.textContent=active.actor===null?'':officerLabel(active.actor);
   const status=query('#facility-boundary');if(status)status.textContent=boundary();
   const state=selectedAction(),reason=query('#facility-disabled-reason'),total=query('#facility-total');if(reason)reason.textContent=state.reason;if(total)total.textContent=state.cost;set(state.id,!!state.reason);
   const resources=query('#facility-resource-summary');if(resources)resources.textContent=text(`本城金 ${shown(record()?.gold)} · 兵糧 ${shown(record()?.grain)}`,`都市の資金 ${shown(record()?.gold)}・兵糧 ${shown(record()?.grain)}`);
   const maximum=query('#facility-trade-limit');if(maximum)maximum.textContent=text(`可交易 0–${tradeMaximum()} 批；超限數量會自動調整。`,`取引可能：0〜${tradeMaximum()}口。上限を超える数量は自動調整します。`);
   i18n?.apply?.();
  }
  function serviceBody(){
   const source=row();
   if(active.service==='hospital'){
    const quote=targetQuote('patients',active.patient);
    return `<fieldset><legend>${text('醫館診療','医館での治療')}</legend>${select('facility-patient',text('受診武將（體力低者優先）','治療対象（体力の低い順）'),active.patient,[...(source.patients||[])].sort((a,b)=>a.before-b.before||stable(a.id,b.id)).map(p=>[p.id,officerLabel(p.id)]))}<p class="small" id="facility-treat-preview">${quote?text(`花費金${shown(quote.gold)}；體力 ${shown(quote.before)} → ${range(quote.after_min,quote.after_max)}（回復${range(quote.heal_min,quote.heal_max)}，不超過上限）。`,`資金${shown(quote.gold)}を使い、体力${shown(quote.before)} → ${range(quote.after_min,quote.after_max)}（回復${range(quote.heal_min,quote.heal_max)}、上限まで）。`):text('本城沒有可受診的武將。','この都市に治療できる武将はいません。')}</p></fieldset>`;
   }
   if(active.service==='school'){
    const quote=targetQuote('students',active.student);
    const cost=quote?.tier===undefined?'':text(`經驗等級 ${shown(quote.tier)} · 基本費 ${shown(quote.tuition)} ＋ ${shown(quote.gold-quote.tuition)}`,
     `経験段階 ${shown(quote.tier)}・基本料 ${shown(quote.tuition)} ＋ ${shown(quote.gold-quote.tuition)}`);
    const change=quote?text(`花費金${shown(quote.gold)} · 知 ${shown(quote.before)} → ${range(quote.after_min,quote.after_max)}`,
     `資金${shown(quote.gold)}・知 ${shown(quote.before)} → ${range(quote.after_min,quote.after_max)}`):
     text('本城沒有可求學的武將。','この都市に学べる武将はいません。');
    return `<fieldset><legend>${text('學問所求學','学問所で学ぶ')}</legend>${select('facility-student',text('求學武將','学ぶ武将'),active.student,[...(source.students||[])].sort((a,b)=>b.before-a.before||stable(a.id,b.id)).map(p=>[p.id,officerLabel(p.id)]))}
     <p class="small" id="facility-study-preview">${change}${cost?`<br>${cost}`:''}</p>
     <p class="small">${text('知未滿 85 可報名，修學最高至 85。經驗每升一級多收 10 金。','知が85未満の武将が対象です。修学の上限は85で、経験が1段階上がるごとに資金10が加算されます。')}</p></fieldset>`;
   }
   if(active.service==='market'){
    const regional=row()?.market?.price&&options.openRegional?`<p class="small" id="facility-market-price-basis"></p><button type="button" id="facility-regional-market">${text('區域市場與調糧','地域市場・兵糧輸送')}</button>`:'';
    return `<fieldset><legend>${text('市場兵糧買賣','市場で兵糧を売買')}</legend><p class="small" id="facility-market-prices"></p>${row()?.market?'<p class="small" id="facility-market-inventory" role="status" aria-live="polite"></p><p class="small" id="facility-market-constraints"></p>':''}${regional}${select('facility-trade-direction',text('交易方向','取引の種類'),active.direction,[['buy',text('買進兵糧','兵糧を購入')],['sell',text('出售兵糧','兵糧を売却')]])}<div class="facility-amount">${number('facility-trade-batches',text('交易批數','取引口数'),active.batches,tradeMaximum(),tradeMaximum()>0?1:0)}<button type="button" id="facility-trade-max">${text('最大值','最大')}</button></div><p class="small" id="facility-trade-limit"></p><p id="facility-trade-preview" role="status" aria-live="polite"></p></fieldset>`;
   }
   if(active.service==='armory'){
    const quote=equipmentQuote(),stock=source.stock?.[active.slot]||[];
    const owned=ownedOffers();if(!owned.some(item=>same(item.item,active.ownedItem)))active.ownedItem=owned[0]?.item??null;
    const current=root.GameEquipment?.summary?.(getView(),active.equipmentOfficer,{locale:locale(),bilingual:false})||'';
    const comparison=root.GameEquipment?.comparison?.(getView(),active.equipmentOfficer,quote,{locale:locale(),bilingual:false})||'';
    const ownedBody=owned.length?`<fieldset class="facility-owned"><legend>${text('本人持有的備用裝備','本人が持つ予備の装備')}</legend>${select('facility-owned-equipment',text('選擇備用裝備','予備の装備を選択'),active.ownedItem,owned.map(item=>[item.item,`${locale()==='ja'?item.name_ja:item.name_tc}`]))}<p class="small">${text('只能重新裝備本人的持有物，不收購置金錢；仍使用全勢力共用命令書。','本人の所持品だけを再装備できます。購入代金は不要ですが、勢力共通の命令書を使います。')}</p></fieldset>`:'';
    return `<fieldset><legend>${text('武器屋購置裝備','武器屋で装備を購入')}</legend>${select('facility-equipment-officer',text('裝備武將','装備する武将'),active.equipmentOfficer,sortEquipment(source.equipment_targets,getView()).map(id=>[id,officerLabel(id)]))}${current}${owned.length?select('facility-equipment-mode',text('裝備方式','装備の方法'),active.equipmentMode,[['buy',text('購置新裝備','新しい装備を購入')],['owned',text('重新裝備本人持有物（免費）','本人の所持品を再装備（無料）')]]):''}${select('facility-equipment-slot',text('裝備部位','装備部位'),active.slot,[['weapon',text('兵器','武器')],['armor',text('防具','防具')]])}${select('facility-equipment-item',text('出售裝備','販売装備'),active.item,stock.map(p=>[p.id,`${locale()==='ja'?p.name_ja:p.name_tc}`]))}<div class="facility-selected-equipment" data-facility-selected-equipment>${quote?root.GameEquipment?.item?.(quote,active.slot,{locale:locale()})||'':''}</div><p class="small" id="facility-equipment-preview">${quote?text(`花費金${shown(quote.price)}；購買後替換本部位現有裝備，不退回舊裝備價款。`,`資金${shown(quote.price)}を使い、この部位の装備を交換します。以前の装備代は払い戻しません。`):text('本城目前沒有可購買的裝備。','現在、この都市で購入できる装備はありません。')}</p>${comparison}<p class="small" data-facility-appearance-note>${text('兵器演出對應目前實際裝備；坐騎外觀獨立設定。名將的初始專屬兵器也登記為實際裝備。','武器の演出は現在の実装備に対応し、騎馬の外見は別に設定します。名将の初期専用武器も実際の装備として記録します。')}</p>${active.equipmentMode==='owned'?ownedBody:''}${root.GameEquipment?.acquisition?.(getView(),{locale:locale(),bilingual:false,open:active.equipmentGuideOpen})||''}</fieldset>`;
   }
   return `<p class="small">${text('目前沒有可訪問的設施。','現在、訪問できる施設がありません。')}</p>`;
  }
  function policyBody(){
   const p=active.policy,labels={gold_budget:['全勢力每旬預算','勢力全体・1旬の予算'],gold_floor:['各城保留金錢','各都市に残す資金'],grain_floor:['各城保留兵糧','各都市に残す兵糧'],grain_target:['各城兵糧目標','各都市の兵糧目標'],target_preparedness:['目標防災值','防災の目標'],heal_below:['低於此體力時受診','この体力未満で治療']},jobs={auto_prevent:['自動防災／修復','自動防災・復旧'],auto_treat:['自動診療','自動治療'],auto_trade:['自動兵糧買賣','自動で兵糧を売買'],auto_equip:['自動購置裝備','自動で装備を購入'],auto_develop:['自動發展城町','自動で町を発展'],auto_study:['自動求學','自動で学習']};
   return `<details class="facility-policy" ${active.policyOpen?'open':''}><summary>${text('全勢力自動設施與防災方針','勢力全体の施設・防災方針')}</summary><fieldset><legend>${text('自動方針','自動方針')}</legend>${check('facility-policy-enabled',text('啟用全勢力自動執行','勢力全体の自動実行を有効にする'),p.enabled)}<div class="domestic-input-grid">${Object.entries(labels).map(([key,captions])=>number('facility-policy-'+key,text(...captions),p[key],limits[key][1],limits[key][0])).join('')}</div>${Object.entries(jobs).map(([key,captions])=>check('facility-policy-'+key,text(...captions),p[key])).join('')}<p class="small">${text('金錢預算為全勢力每旬合計。依防災／修復、診療、兵糧交易、裝備、發展、求學的順序，使用全勢力剩餘命令書與符合資格的在場武將。玩家和AI共用實際費用與行動限制。','資金予算は勢力全体の1旬の合計です。防災・復旧、治療、兵糧取引、装備、施設等級、学習の順に、勢力全体の残り命令書を使い、条件を満たす在籍武将が実行します。プレイヤーとAIは同じ費用と行動制限を使います。')}</p></fieldset></details>`;
  }
  function feedback(){return active.error?`<p class="staff-command-error" role="alert">${text('操作未完成，請核對最新資源、設施與武將後重試。','操作を完了できませんでした。最新の資源・施設・武将を確認して再度お試しください。')}</p>`:active.saved?`<p class="domestic-saved" role="status">${text('操作已完成，預覽已更新。返回戰役可查看圖文事件。','操作が完了し、予測を更新しました。戦役に戻ると画像付きイベントを確認できます。')}</p>`:'';}
  const icon=id=>typeof GameOriginalUI!=='undefined'?GameOriginalUI.icon('facility-'+id,{locale:locale(),label:text(...services[id]),className:'facility-service-icon'}):'';
  const missingService=()=>text('本城尚未設置','この都市には未設置');
  function selectedAction(){
   const source=row()||{},patient=targetQuote('patients',active.patient),student=targetQuote('students',active.student),equipment=equipmentQuote(),prevent=preventionQuote();
   let id='',caption='',gold=null,grain=null,reason='',income=false;
   if(active.section==='civic'){
    if(active.civicAction==='policy'){id='facility-save-policy';caption=text('儲存自動方針','自動方針を保存');gold=0;}
    else if(active.civicAction==='recovery'){
     const r=source.recovery;
     if(recoveryKind()==='rebuild_city'){
      id='facility-rebuild';caption=text('確認重建','復興を確定');gold=r?.gold;
      if(!r?.repair)reason=text('震損已修復。','震災による被害は復旧済みです。');
      else if(!affordable(gold))reason=text('重建金不足。','復興資金が不足しています。');
     }else{
      id='facility-relieve';caption=text('開倉賑濟','救済を確定');grain=r?.grain;gold=reliefQuote()?.gold;
      if(!r?.waiting)reason=text('本城已無待安置災民。','受け入れ待ちの住民はいません。');
      else if(!r.places)reason=text('本城人口已達上限。','人口に空きがありません。');
      else if(!affordable(gold))reason=text('安置金不足。','救済資金が不足しています。');
      else if(!grain&&r.batch)reason=text('沒有可用糧。','使用できる兵糧がありません。');
      else if(!grain)reason=text('可用糧不足 100，請先補糧或釋放預留。','使用可能な兵糧が 100 未満です。補給か予約の解除が必要です。');
     }
    }
    else if(active.civicAction==='granary'){
     const g=source.granary;
     if(g?.safety?.work&&selectedWork(g.safety)!=='expand'){
      const plan=g.safety;
      id='facility-warehouse-work';gold=plan.gold;
      caption=plan.work==='repair'?text('修繕官倉','官倉の修繕'):text('加固官倉','官倉の補強');
      if(!plan.material)reason=text('需要木材或工具一批。','木材か工具が1口必要です。');
      else if(plan.free<plan.workers)reason=text('本旬人手不足。','今旬は人手不足です。');
      else if(!affordable(gold))reason=text('金錢不足。','資金不足です。');
      else if(!plan.can_service)reason=text('本旬無法施工。','今旬は施工できません。');
     }else{
      id='facility-granary';gold=g?.gold;
      caption=g?.next_capacity==null?text('糧倉已滿級','穀倉は最高段階'):g.level?text('升級糧倉','穀倉を増築'):text('修建糧倉','穀倉を建設');
      if(gold==null)reason=text('已無可擴建空間。','これ以上は増築できません。');
      else if(!affordable(gold))reason=text('金錢不足。','資金不足です。');
     }
    }
    else if(active.civicAction==='prevention'){id='facility-prevent';caption=text('確認防災整備','防災整備を確定');gold=range(prevent?.gold_min,prevent?.gold_max);if(prevent&&!affordable(prevent.gold_max))reason=text(`金錢不足，請備妥 ${prevent.gold_max} 金。`,`資金不足です。最大費用${prevent.gold_max}が必要です。`);else if(!prevent?.can_prevent)reason=text('防災已到上限且無待修復損傷，或執行者不符合條件。','防災が上限で復旧対象がないか、実行武将が条件を満たしていません。');}
    else{
     const upgrade=source.develop;
     id='facility-develop';caption=text('確認設施等級','施設等級を確定');
     if(upgrade&&upgrade.from_town<upgrade.to_town){
      ({gold,grain}=upgrade);
      if(!affordable(gold))reason=text(`金錢不足，需要金${shown(gold)}。`,`資金不足です。資金${shown(gold)}が必要です。`);
      else if(!canPayGrain(grain))reason=text(`糧不足，需要糧${shown(grain)}。`,`兵糧不足です。兵糧${shown(grain)}が必要です。`);
     }
     if(!reason&&!upgrade?.can_develop)reason=text('已達最高城町等級，或目前無法發展。','町が最高段階に達しているか、現在は発展できません。');
    }
   }else if(active.service==='hospital'){
    id='facility-treat';caption=text('確認診療','治療を確定');gold=patient?.gold;
    if(patient&&!affordable(gold))reason=text(`金錢不足；需要金${gold}。`,`資金不足です。資金${gold}が必要です。`);else if(!patient?.can_treat)reason=text('沒有需要治療且符合條件的受診武將。','治療が必要で条件を満たす武将がいません。');else if(!affordable(gold))reason=text(`金錢不足；需要金${gold}。`,`資金不足です。資金${gold}が必要です。`);
   }else if(active.service==='school'){
    id='facility-study';caption=text('確認求學','学習を確定');gold=student?.gold;
    if(student&&!affordable(gold))reason=text(`金錢不足；需要金${gold}。`,`資金不足です。資金${gold}が必要です。`);else if(!student?.can_study)reason=text('所選武將無法求學；請確認知、健康與在場狀態。','選んだ武将は学べません。知力・健康・在籍状態を確認してください。');else if(!affordable(gold))reason=text(`金錢不足；需要金${gold}。`,`資金不足です。資金${gold}が必要です。`);
   }else if(active.service==='market'){
    const trade=source.trade?.[active.direction];id='facility-trade';caption=text('確認交易','取引を確定');gold=trade&&active.batches!==''?active.batches*trade.rate:null;income=active.direction==='sell';
    if(!trade||tradeMaximum()<1)reason=marketConstraint(trade?.blocked_reason,locale())||text('資金、兵糧庫存或容量不足，無法完成一批交易。','資金・兵糧の在庫、または容量が足りず、1口も取引できません。');else if(active.batches===''||active.batches<1||active.batches>tradeMaximum())reason=text('請輸入可交易範圍內的整數批數。','取引可能な範囲の整数を入力してください。');
   }else if(active.service==='armory'){
    if(active.equipmentMode==='owned'&&ownedOffers().length){id='facility-equip-owned';caption=text('確認重新裝備','再装備を確定');gold=0;if(!ownedAllowed())reason=text('請選擇本人的可用備用裝備。','本人が持つ、利用可能な予備の装備を選んでください。');}
    else{id='facility-equipment-buy';caption=text('確認購買','購入を確定');gold=equipment?.price;if(equipment&&!affordable(gold))reason=text(`金錢不足；需要金${shown(gold)}。`,`資金不足です。資金${shown(gold)}が必要です。`);else if(!equipmentAllowed())reason=equipmentPreview()?.[locale()==='ja'?'reason_ja':'reason_tc']||text('這件裝備無庫存，或所選武將不符合購買條件。','在庫がないか、選んだ武将が購入条件を満たしていません。');else if(!affordable(gold))reason=text(`金錢不足；需要金${shown(gold)}。`,`資金不足です。資金${shown(gold)}が必要です。`);}
   }else reason=text('本城沒有可訪問的設施。','訪問できる施設がありません。');
   if(active.section==='town'&&!source.services?.includes(active.service))reason=missingService();
   const management=active.section==='civic'&&active.civicAction==='policy';
   if(pending)reason=text('指令處理中…','指令を処理中…');else if(!canWrite())reason=boundary()||text('目前無法執行指令。','現在、指令を実行できません。');else if(!management&&!canAct())reason=boundary()||text('本城或執行武將目前無法行動。','都市または実行武将は現在、行動できません。');
   const cost=text(`${income?'收入':'總費用'}：金${gold??'—'}${grain==null?'':`、糧${grain}`}`,
        `${income?'収入':'合計費用'}：資金${gold??'—'}${grain==null?'':`、兵糧${grain}`}`);
   return {id,caption,cost,reason,management};
  }
  function footer(){
   const action=selectedAction();
   return `<div class="facility-footer" data-l10n-native="${locale()}"><div class="facility-footer-summary"><strong id="facility-total">${escape(action.cost)}</strong>${bookHint(commandKind())}<p class="small" id="facility-disabled-reason" role="status" aria-live="polite">${escape(action.reason)}</p></div><div class="facility-footer-buttons"><button type="button" data-cancel>${text('取消／返回','取消・戻る')}</button>${action.id?`<button type="button" id="${action.id}" class="primary" data-facility-confirm aria-describedby="facility-disabled-reason" ${action.reason?'disabled':''}>${escape(action.caption)}</button>`:''}</div></div>`;
  }
  function serviceTabs(){
   return `<div class="facility-service-tabs" role="tablist" aria-label="${text('町內設施','町の施設')}">${['armory','hospital','school','market'].map(id=>{
    const available=row()?.services?.includes(id),selected=active.section==='town'&&active.service===id;
    return `<button type="button" id="facility-tab-${id}" data-facility-service="${id}" role="tab" aria-controls="facility-service-panel" aria-selected="${selected}" tabindex="${selected||(active.section==='civic'&&id===(['armory','hospital','school','market'].find(key=>row()?.services?.includes(key))))?'0':'-1'}" ${available?'':`disabled aria-describedby="facility-unavailable-${id}"`} ${available?'':`title="${missingService()}"`}>${icon(id)}<span>${text(...services[id])}</span>${available?'':`<small id="facility-unavailable-${id}">${missingService()}</small>`}</button>`;
   }).join('')}</div>`;
  }
  function sceneBody(){
   const id=active.service,target=id==='hospital'?active.patient:id==='school'?active.student:id==='armory'?active.equipmentOfficer:active.actor;
   const scene=['armory','market'].includes(id)&&typeof GameOriginalUI!=='undefined'?GameOriginalUI.scene(id,{locale:locale(),className:'facility-scene-image'}):'';
   const portrait=target===null?'':root.GamePortraits?.html?.(root.GamePortraits?.personId?.(getView()?.catalog,target)||person(getView(),target)?.person_id,label(name(getView(),target)),{size:'detail'})||'';
   return `<aside class="facility-visual" aria-label="${escape(text(...services[id]))}">${scene||`<div class="facility-symbol">${icon(id)}</div>`}<div class="facility-visitor">${portrait}<div><strong>${target===null?text('尚未選擇武將','武将は未選択'):escape(label(name(getView(),target)))}</strong><p class="small">${id==='hospital'?text('體力回復','体力を回復'):id==='school'?text('學問增知','学問で知を高める'):id==='armory'?text('選擇實際裝備','実際の装備を選ぶ'):text('依本城即期報價交易','この都市の見積りで取引')}</p></div></div></aside>`;
  }
  function townAgriculture(projection){
   if(!projection)return '';
   const rows=[
    projection.fields?['population_cap','月糧可養人口','月間扶養人口','']:['population_cap','產糧人口上限','生産人口上限',''],
    ['town_bonus_percent','町產糧加成','町の収穫補正','%'],
    ['civilian_grain','居民月耗糧','住民の月間消費',''],
    ['regular_grain','常規月產糧','月間の通常収穫',''],
    ['net_grain','月淨糧（含月俸）','兵糧月間収支（俸給込み）','']
   ];
   return '<dl class="development-stats" data-town-agriculture>'+rows.map(([key,tc,ja,unit])=>
    '<div><dt>'+text(tc,ja)+'</dt><dd data-town-'+key+'>'+shown(projection.before[key])+unit+' → '+shown(projection.after[key])+unit+'</dd></div>'
   ).join('')+'</dl>';
  }
  function selectedWork(s){
   return active.warehouseChoice==='expand'||!s.work?'expand':s.work;
  }
  function granarySafety(s){
   if(!s)return '';
   const name={
    spread:text('餘火蔓延','延焼'),quake_fire:text('震後火災','震災火災'),quake_flood:text('震後洪水','震災洪水'),fire:text('城火','火災'),arson:text('縱火','放火'),quake:text('地震','地震'),flood:text('洪水','洪水'),
    tsunami:text('海嘯','津波'),typhoon:text('颱風','台風'),snow:text('雪災','雪害'),hail:text('雹災','雹害'),
    grain:text('糧','兵糧'),meat:text('肉脯','保存肉'),fish:text('魚乾','干魚'),salt:text('鹽','塩'),timber:text('木材','木材'),
    cloth:text('布帛','布帛'),iron:text('鐵器','鉄器'),weapons:text('兵器','兵器'),livestock:text('活畜','家畜'),tools:text('工具','工具')
   };
   const amount=n=>escape(shown(n)),last=s.last;
   let damage='',work='';
   if(last?.turn){
    const causes=Object.keys(last.causes).map(k=>name[k]).join('、');
    const lost=Object.entries(last.loss).filter(([,n])=>n).map(([k,n])=>name[k]+' '+amount(n)).join(' · ');
    damage=`<p class="small">${text('最近受災','直近の被害')} · 第${amount(last.turn)}旬 ${causes} · ${text('耐久','耐久')} −${amount(last.wear)}<br>${lost||text('庫存無損','在庫損失なし')}${last.saved?' · '+text('搶救糧','救出した兵糧')+' '+amount(last.saved):''}${last.rescued?' · '+text('搶回糧','回収した兵糧')+' '+amount(last.rescued):''}</p>`;
   }
   if(s.work){
    const title=s.work==='repair'?text('修繕官倉','官倉の修繕')+' +'+amount(s.gain):text('加固官倉','官倉の補強')+' +1';
    const material=name[s.material]||text('木材或工具','木材か工具');
    work=select('facility-warehouse-choice',text('本次工程','今回の工事'),selectedWork(s),
     [[s.work,title],['expand',text('擴建糧倉','穀倉の増築')]]);
    if(selectedWork(s)!=='expand'){
     work+=`<p>${material} 1 · ${text('本旬人力','今旬の人手')} ${amount(s.workers)} / ${amount(s.free)}</p>`;
     if(s.salvage)work+=`<p>${text('本旬修繕可搶回散糧，上限','今旬の修繕で回収できる兵糧の上限')} ${amount(s.salvage)}</p>`;
    }
   }else work=`<p class="small">${s.busy?text('本旬已施工。','今旬は施工済みです。'):text('官倉完好，已加固至最高級。','官倉は健全で補強済みです。')}</p>`;
   return `<div class="warehouse-safety"><strong>${text('耐久','耐久')} ${amount(s.durability)} / 100</strong> · ${text('加固','補強')} ${amount(s.fort)} / 3 · ${text('每旬失火率','毎旬の失火率')} ${(s.fire_risk/100).toFixed(2)}%
    <p class="small">${text('破損會降低倉容與防潮、防火能力。每級加固減損 15%。','破損で容量と防湿・防火性能が低下します。補強一段階で被害を15%軽減します。')}</p>${damage}${work}</div>`;
  }
  function granaryBody(g){
   const amount=n=>escape(shown(n));
   const protectedStock=[3,4,5].includes(getView()?.game?.extension?.road_disasters?.version)?
    `<p class="small" id="granary-quake-protection">${text('地震時每級糧倉減少一成糧損，目前可減少','地震時の兵糧損失を一段階ごとに 10% 軽減。現在の軽減率')} ${amount(g.level*10)}%</p>`:'';
   const room=g.over?text(`超額 ${amount(g.over)}，用完超額前只可支取。`,`${amount(g.over)} 超過。解消するまで引き出しのみ可能です。`):text(`尚可入庫 ${amount(g.free)}`,`空き ${amount(g.free)}`);
   return `<fieldset id="facility-granary-info"><legend>${text('官倉','官倉')} ${amount(g.grade)} / 9${g.headquarters?` · 本拠 +${amount(g.bonus)}%`:''}</legend>
    <p><strong>${text('存糧','貯蔵量')} ${amount(record().grain)} / ${amount(g.capacity)}</strong> · ${room}</p>
    <p>${text('基礎容量','基本容量')} ${amount(g.base)} · ${text('糧倉','穀倉')} ${amount(g.level)} / ${amount(g.max_level)}${g.next_capacity==null?'':` · ${text('擴建後','増築後')} ${amount(g.next_capacity)}`}</p>
    <p class="small">${text('城池規模與設施等級決定基礎容量。每次擴建增加基礎容量的 25%，本拠另加 50%。','都市規模と施設等級で基本容量が決まります。増築ごとに基本容量の 25%、本拠にはさらに 50% 加算します。')}</p>
    ${g.undamaged_capacity?`<p class="small">${text('受損後倉容暫減，完全修復後可存','被害により容量低下。復旧後の容量')} ${amount(g.undamaged_capacity)}</p>`:''}
    ${protectedStock}${granarySafety(g.safety)}
    <p class="small">${text('滿倉時多餘收成無法入庫。累計未入庫','満杯時の余剰収穫は入りません。未収蔵の累計')} ${amount(g.uncollected)}</p></fieldset>`;
  }
  function recoveryBody(r,g){
   const amount=value=>escape(shown(value));
   const stat=(name,n)=>`<div><dt>${name}</dt><dd>${amount(n)}</dd></div>`;
   const moves=Object.entries(r.moved).map(([key,n])=>`${escape(cityName(key))} ${amount(n)}`).join('、');
   const rebuild=recoveryKind()==='rebuild_city';
   const destination=moves?`<p>${text('已遷往','転出先')} ${moves}</p>`:'';
   const message=r.waiting?(r.damage?text('下旬起，災民可沿暢通陸路遷至有餘糧和空間的己方鄰城。無路則留下等候。','次の旬から、通れる陸路で食糧と空きのある自勢力の隣接都市に移ります。道がなければ待機します。'):text('民居已修復，下旬可返鄉。','家屋の復旧が完了し、次の旬から帰郷できます。')):'';
   return `<section id="facility-recovery-info" aria-live="polite">
    <dl class="recovery-census">${stat(text('待安置','待機中'),r.waiting)}${stat(text('已賑濟','救済済'),r.assisted)}${stat(text('已返鄉','帰郷済'),r.returned)}${stat(text('鄰城遷入','転入'),r.received)}</dl>
    ${destination}${aftermath(r,locale(),true)}
    <div class="recovery-actions" role="group" aria-label="${text('災後處置','震災対策')}">
     <button type="button" id="recovery-select-relieve" aria-pressed="${!rebuild}">${text('就地安置','現地救済')}<small>${text('本次安置','受け入れ')} ${amount(r.grain)} ${text('人','人')}</small></button>
     <button type="button" id="recovery-select-rebuild" aria-pressed="${rebuild}">${r.wall===undefined?text('重建民居','家屋の復旧'):text('重建民居與城牆','家屋・城壁の復旧')}<small>${text('震損','震災被害')} ${amount(r.damage)} → ${amount(Math.max(0,r.damage-r.repair))}</small></button>
    </div>
    ${!rebuild&&r.relief_quotes?disasterCost(preventionQuote()?.cost_basis,locale()):''}
    ${g&&r.penalty?`<p>${text('官倉容量','官倉容量')} −${amount(r.penalty)}% · ${text('重建後','復興後')} ${r.after_penalty?`−${amount(r.after_penalty)}%`:text('恢復全額','全容量に回復')}</p>`:''}
    ${r.next_repair?`<p class="small">${text('距自行修復 1 點還有','自然復旧 1 点まであと')} ${amount(r.next_repair)} ${text('旬','旬')}</p>`:''}
    <p class="small">${rebuild&&r.wall!==undefined?text('每點 40 金，民居修復 1 點、城牆恢復 5 點耐久，每次最多 3 點。','資金 40 ごとに家屋 1 点、城壁耐久 5 点を回復します。1 回につき最大 3 点です。'):rebuild?text('每點花費 40 金，每次最多修復 3 點，同時恢復生產。','被害 1 点につき資金 40。1 回で最大 3 点まで修復し、生産も回復します。'):r.relief_quotes?text(`每人 1 糧，本次上限 ${r.batch} 人。安置費按實際人數計算，預留糧不動用。`,`1人につき兵糧1、上限${r.batch}人。費用は実際の受け入れ人数で計算し、予約済みの兵糧は使いません。`):r.batch?text(`每人 1 糧，每滿或不足百人收 1 金。本次上限 ${r.batch} 人，不動用預留糧。`,`1 人につき兵糧 1、100 人ごとに資金 1（端数切り上げ）。上限 ${r.batch} 人。予約済みの兵糧は使いません。`):text('每人耗糧 1，以百人為單位，每次最多 500 人，不動用預留糧。','1 人につき兵糧 1。100 人単位で最大 500 人まで。予約済みの兵糧は使いません。')}</p>
    ${message?`<p class="small">${message}</p>`:''}
   </section>`;
  }
  function civicBody(){
   const source=row(),develop=source.develop;
   const tabs=[['development',text('設施等級','施設の整備')],['prevention',text('防災與修復','防災・復旧')],['policy',text('自動方針','自動方針')]];
   if(source.granary)tabs.splice(1,0,['granary',text('糧倉','穀倉')]);
   if(source.recovery)tabs.unshift(['recovery',text('賑災重建','救済・復興')]);
   let content=active.civicAction==='policy'?policyBody():active.civicAction==='prevention'?`<fieldset><legend>${text('防災與災後修復','防災と被災後の復旧')}</legend><p class="small" id="facility-prevention-preview"></p>${disasterCost(preventionQuote()?.cost_basis,locale())}<p class="small">${text('防災值最多100、損傷最低0。費用與效果會在確認後，依顯示的參考範圍決定。','防災は100まで、損傷は0までです。費用と効果は、表示した参考範囲から確定時に決まります。')}</p></fieldset>`:`<fieldset><legend>${text('設施等級','施設の整備')}</legend><p>${develop&&develop.from_town===develop.to_town?text('已達最高城町等級3。醫館、市場、學問所與武器屋均已開放。','施設の整備段階は上限の3です。医館・市場・学問所・武器屋を利用できます。'):develop?text(`發展 ${shown(develop.from_town)} → ${shown(develop.to_town)}。町等級2開放學問所與武器屋，最高級提供進階商品。`,`発展 ${shown(develop.from_town)} → ${shown(develop.to_town)}。段階2で学問所・武器屋が開き、最高段階では上級商品が並びます。`):text('目前無法發展。','現在は発展できません。')}</p>${townAgriculture(develop?.agriculture)}</fieldset>`;
   if(active.civicAction==='recovery'&&source.recovery)content=recoveryBody(source.recovery,source.granary);
   if(active.civicAction==='granary'&&source.granary)content=granaryBody(source.granary);
   return `<nav class="facility-civic-tabs" aria-label="${text('城政指令','都市の指令')}">${tabs.map(([id,title])=>`<button type="button" id="facility-civic-${id}" data-facility-civic="${id}" aria-pressed="${active.civicAction===id}">${title}</button>`).join('')}</nav>${content}`;
  }
  function render(){
   if(!active||!matches(active)||!row()||typeof openDialog!=='function')return false;
   const panelScroll=query('[data-facilities-dialog]')?.scrollTop||0,focusedId=doc?.activeElement?.id;
   const existingPolicy=query('.facility-policy');if(existingPolicy)active.policyOpen=existingPolicy.open===true;
   const existingGuide=query('[data-equipment-guide]');if(existingGuide)active.equipmentGuideOpen=existingGuide.open===true;
   reconcile();
   const body=`<div class="facilities-panel" data-facilities-dialog data-facilities-city="${escape(active.city)}" data-l10n-native="${locale()}"><div class="facility-heading-summary">${summary(getView(),active.city,{locale:locale(),bilingual:false})}<p class="small" id="facility-resource-summary"></p></div>${serviceTabs()}<div class="facility-section-switch"><button type="button" id="facility-civic-entry" aria-pressed="${active.section==='civic'}">${text('城政：發展・防災・自動方針','都市：発展・防災・自動方針')}</button></div><p id="facility-boundary" class="small" role="status"></p>${feedback()}<div class="facility-actor">${select('facility-actor',text('執行武將（知較高者優先）','実行武将（知の高い順）'),active.actor,actors().map(id=>[id,officerLabel(id)]))}<p class="small" id="facility-actor-summary"></p></div>${active.section==='civic'?civicBody():active.service?`<div class="facility-service-layout" id="facility-service-panel" role="tabpanel" aria-labelledby="facility-tab-${active.service}">${sceneBody()}<div class="facility-service-form">${serviceBody()}</div></div>`:serviceBody()}<details class="facility-action-notes"><summary>${text('行動與對象說明','行動・対象について')}</summary><p class="small">${text('發展、設施訪問和防災使用全勢力共用命令書，可連續投入同一城。武將健康、在場及薪俸等資格仍需符合條件；醫館可為體力0者治療。查看、取消、切換語言與儲存自動方針不消耗命令書。','発展・施設訪問・防災は勢力共通の命令書を使い、同じ都市で続けて実行できます。健康・在籍・俸給などの条件は必要です。医館では体力0の武将も治療できます。閲覧・取消・言語切替・自動方針の保存では命令書を使いません。')}</p></details></div>`;
   if(openDialog(text(`${label(cityName(active.city))} · 町與城政`,`${label(cityName(active.city))}・町と都市`),body,footer())===undefined)return false;
   const rerender=(focusId=null)=>{const scroll=dialog.scrollTop;render();dialog.scrollTop=scroll;if(focusId)query('#'+focusId)?.focus?.();};
   query('#facility-actor').onchange=()=>{if(!pending){active.actor=ref(query('#facility-actor').value);rerender('facility-actor');}};
   for(const id of ['armory','hospital','school','market']){
    const tab=query('#facility-tab-'+id);if(!tab)continue;
    tab.onclick=()=>{if(!pending&&row()?.services?.includes(id)){active.section='town';active.service=id;rerender('facility-tab-'+id);}};
    tab.onkeydown=event=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;event.preventDefault();const ids=['armory','hospital','school','market'].filter(key=>row()?.services?.includes(key)),index=ids.indexOf(id),next=event.key==='Home'?ids[0]:event.key==='End'?ids.at(-1):ids[(index+(event.key==='ArrowRight'?1:-1)+ids.length)%ids.length];query('#facility-tab-'+next)?.onclick?.();};
   }
   query('#facility-civic-entry').onclick=()=>{if(!pending){active.section='civic';rerender('facility-civic-'+active.civicAction);}};
   for(const id of ['development','granary','recovery','prevention','policy'])if(query('#facility-civic-'+id))query('#facility-civic-'+id).onclick=()=>{if(!pending){active.civicAction=id;rerender('facility-civic-'+id);}};
   for(const mode of ['relieve','rebuild']){
    const id='recovery-select-'+mode,chooseMode=query('#'+id),confirm=query('#facility-'+mode);
    if(chooseMode)chooseMode.onclick=()=>{if(!pending){active.recoveryAction=mode;rerender(id);}};
    if(confirm)confirm.onclick=()=>submit(mode+'_city',()=>({city:active.city,actor:ref(active.actor)}),()=>mode==='relieve'?reliefQuote()?.can_relieve&&affordable(reliefQuote().gold):row()?.recovery?.can_rebuild);
   }
   if(query('#facility-warehouse-choice'))query('#facility-warehouse-choice').onchange=event=>{
    if(!pending){active.warehouseChoice=event.target.value;rerender('facility-warehouse-choice');}
   };
   if(query('#facility-warehouse-work'))query('#facility-warehouse-work').onclick=()=>submit('expand_granary',
    ()=>({city:active.city,actor:ref(active.actor),work:row().granary.safety.work}),()=>row()?.granary?.safety?.can_service);
   if(query('#facility-granary'))query('#facility-granary').onclick=()=>submit('expand_granary',()=>({city:active.city,actor:ref(active.actor)}),()=>row()?.granary?.can_expand);
   if(query('#facility-develop'))query('#facility-develop').onclick=()=>submit('develop_town',()=>({city:active.city,actor:ref(active.actor)}),()=>townUpgradeReady(row()?.develop));
   if(query('#facility-patient'))query('#facility-patient').onchange=()=>{if(!pending){active.patient=ref(query('#facility-patient').value);rerender('facility-patient');}};
   if(query('#facility-treat'))query('#facility-treat').onclick=()=>submit('treat_officer',()=>({city:active.city,actor:ref(active.actor),officer:ref(active.patient)}),()=>row()?.services?.includes('hospital')&&targetQuote('patients',active.patient)?.can_treat===true&&affordable(targetQuote('patients',active.patient)?.gold));
   if(query('#facility-student'))query('#facility-student').onchange=()=>{if(!pending){active.student=ref(query('#facility-student').value);rerender('facility-student');}};
   if(query('#facility-study'))query('#facility-study').onclick=()=>submit('study_officer',()=>({city:active.city,actor:ref(active.actor),officer:ref(active.student)}),()=>row()?.services?.includes('school')&&targetQuote('students',active.student)?.can_study===true&&affordable(targetQuote('students',active.student)?.gold));
   if(query('#facility-trade-direction'))query('#facility-trade-direction').onchange=()=>{if(!pending){active.direction=query('#facility-trade-direction').value==='sell'?'sell':'buy';rerender('facility-trade-direction');}};
   if(query('#facility-trade-batches')){const input=query('#facility-trade-batches');input.oninput=()=>{if(!pending){active.batches=input.value;update();}};input.onchange=input.onblur=()=>{if(!pending){active.batches=input.value===''?(tradeMaximum()>0?1:0):input.value;update();}};}
   if(query('#facility-trade-max'))query('#facility-trade-max').onclick=()=>{if(!pending){active.batches=tradeMaximum();update();}};
   if(query('#facility-regional-market'))query('#facility-regional-market').onclick=()=>options.openRegional(active.city);
   if(query('#facility-trade'))query('#facility-trade').onclick=()=>submit('trade_grain',()=>{
    const token=row()?.trade?.[active.direction]?.price_token;
    return {city:active.city,actor:ref(active.actor),direction:active.direction,batches:active.batches,...(token?{price_token:token}:{})};
   },()=>row()?.services?.includes('market')&&active.batches>=1&&active.batches<=tradeMaximum());
   for(const[id,field,parse]of [['facility-equipment-officer','equipmentOfficer',ref],['facility-equipment-slot','slot',value=>value==='armor'?'armor':'weapon'],['facility-equipment-item','item',value=>Number(value)],['facility-equipment-mode','equipmentMode',value=>value==='owned'?'owned':'buy']])if(query('#'+id))query('#'+id).onchange=()=>{if(!pending){active[field]=parse(query('#'+id).value);rerender(id);}};
   if(query('#facility-equipment-buy'))query('#facility-equipment-buy').onclick=()=>submit('buy_equipment',()=>({city:active.city,actor:ref(active.actor),officer:ref(active.equipmentOfficer),slot:active.slot,item:active.item}),()=>row()?.services?.includes('armory')&&equipmentAllowed()&&affordable(equipmentQuote()?.price));
   if(query('#facility-owned-equipment'))query('#facility-owned-equipment').onchange=()=>{if(!pending){active.ownedItem=Number(query('#facility-owned-equipment').value);update();}};
   if(query('#facility-equip-owned'))query('#facility-equip-owned').onclick=()=>submit('equip_owned',()=>({city:active.city,actor:ref(active.actor),officer:ref(active.equipmentOfficer),slot:active.slot,item:active.ownedItem}),()=>row()?.services?.includes('armory')&&ownedAllowed());
   if(query('#facility-prevent'))query('#facility-prevent').onclick=()=>submit('improve_prevention',()=>({city:active.city,actor:ref(active.actor)}),()=>preventionQuote()?.can_prevent===true&&affordable(preventionQuote()?.gold_max));
   for(const key of Object.keys(defaults)){const input=query('#facility-policy-'+key);if(!input)continue;if(typeof defaults[key]==='boolean')input.onchange=()=>{if(!pending)active.policy[key]=input.checked;};else input.oninput=input.onchange=input.onblur=()=>{if(!pending){active.policy[key]=bounded(input.value,limits[key][1],limits[key][0]);active.policy=normalizePolicy(active.policy);for(const field of Object.keys(limits))if(query('#facility-policy-'+field))query('#facility-policy-'+field).value=String(active.policy[field]);}};}
   if(query('#facility-save-policy'))query('#facility-save-policy').onclick=()=>submit('set_facility_policy',()=>({faction:active.faction,policy:normalizePolicy(active.policy)}),()=>true,{management:true});
   update();const panel=query('[data-facilities-dialog]');if(panel)panel.scrollTop=panelScroll;if(focusedId)query('#'+focusedId)?.focus?.({preventScroll:true});return true;
  }
  async function submit(kind,payload,guard,{management=false}={}){
   if(!canWrite())return false;update();if(!(management?canWrite():canAct(kind))||!guard())return false;
   const token=active,request=payload();pending=true;update();
   for(const button of dialog?.querySelectorAll?.('[data-facility-confirm]')||[])button.disabled=true;
   let success=false;try{success=await command(kind,request)!==false;}catch{success=false;}finally{pending=false;}
   if(!matches(token)||!showing())return success;
   token.error=!success;token.saved=success;
   if(success&&kind==='set_facility_policy')token.policy=normalizePolicy(data(getView())?.factions?.[token.faction]?.policy);
   const scroll=dialog.scrollTop;render();dialog.scrollTop=scroll;return success;
  }
  function refresh(){if(!disposed&&!pending&&showing()&&matches(active)){const scroll=dialog.scrollTop;render();dialog.scrollTop=scroll;}}
  function open(id,{section='town',action='development',service=null}={}){
   const view=getView(),record=view?.game?.cities?.[id],source=city(view,id);
   if(disposed||pending||isBusy()||isPreview()||view?.game?.phase!=='city'||!record||record.owner!==view.game.player||!source?.can_manage)return false;
   active={city:id,faction:view.game.player,identity:identity(),actor:null,service:source.services?.includes(service)?service:null,section:section==='civic'?'civic':'town',recoveryAction:source.recovery?.waiting?'relieve':'rebuild',civicAction:['development','granary','recovery','prevention','policy'].includes(action)?action:'development',equipmentMode:'buy',patient:null,student:null,equipmentOfficer:null,slot:'weapon',item:null,direction:'buy',batches:1,policy:normalizePolicy(data(view)?.factions?.[view.game.player]?.policy)};
   const opened=render();if(opened)dialog.scrollTop=0;return opened;
  }
  doc?.addEventListener?.('game-language-change',refresh);
  return {open,refresh,dispose(){disposed=true;active=null;doc?.removeEventListener?.('game-language-change',refresh);}};
 }
 const api=Object.freeze({create,data,city,summary,disasterCost,attributes,sortActors,sortEquipment,normalizePolicy,bounded,ref,range,marketConstraint,marketBand});
 if(typeof module!=='undefined'&&module.exports)module.exports=api;
 if(root)root.GameFacilities=api;
})(typeof window!=='undefined'?window:globalThis);
