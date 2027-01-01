/* Two faction-wide offices and city-based frontline support. Drafts are local; only confirm writes. */
'use strict';
(function(root){
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const clone=value=>JSON.parse(JSON.stringify(value));
 const choose=(locale,tc,ja)=>locale==='ja'?ja:tc;
 const resources=[['gold','金錢','資金'],['grain','兵糧','兵糧'],['reserves','預備兵','予備兵'],['treasure','寶','宝']];
 const staffStatus={outbound:['運送中','輸送中'],returning:['押運返程中','護送隊の帰還中'],waiting:['等待補給／接收','補給・受け入れ待ち'],arrived:['已抵達','到着済み'],delivered:['已抵達','到着済み'],returned:['已返回','帰還済み'],lost:['運輸失敗','輸送失敗']};
 const reasons={disabled:['請先啟用並儲存支援方針，才會計算運輸預覽。','支援方針を有効にして保存すると、輸送予測を計算します。'],not_owned:['僅能操作本方城池。','自勢力の都市でのみ操作できます。'],wrong_phase:['請在戰略階段設定。','戦略段階で設定してください。'],command_books:['本勢力命令書不足。','この勢力の命令書が不足しています。'],no_target:['尚未指定前線城池。','前線の都市を指定してください。'],no_friendly_target:['目的城必須屬於本方。','目的都市は自勢力の都市を指定してください。'],no_route:['兩城沒有可用的已知道路。','両都市を結ぶ既知の経路がありません。'],dangerous_route:['目前路線超出允許的風險設定。','現在の経路は許可した危険度を超えています。'],no_spare_officer:['沒有可派出的閒置武將；保留手動任命的委任官及守軍。','派遣できる武将がいません。手動で任命した担当官と守備隊を残します。'],target_full:['目的城人員容量已滿。','目的都市の人数が定員に達しています。'],no_surplus:['目前沒有超過保留量的物資或人員。','保持量を超える物資・人員がありません。'],insufficient_resources:['本城資源低於保留量。','出発都市の資源が保持量を下回っています。'],insufficient_grain:['兵糧不足以支付運輸消耗。','輸送に必要な兵糧が不足しています。'],route_capacity:['實際路線容量不足以裝下口糧與貨物。','経路の積載上限内に携行兵糧と貨物を収められません。'],policy_capacity:['此次貨物超過城市方針上限。','今回の貨物が都市の方針上限を超えています。'],in_transit:['已有運輸隊在途中。','すでに輸送隊が移動中です。'],already_dispatched:['本旬已派出運輸隊。','今旬はすでに輸送隊を派遣しました。']};
 const convoyBlock={
  target_changed:['目的地已易主','目的地の所属が変わりました'],
  route_blocked:['前方無法通行，確認其他路線','進行先を通行できず、別経路を確認中'],
  no_return_route:['等待可通行的返程','帰還経路が開くまで待機'],
  unsafe_return:['返程口糧不足','帰還用の兵糧が不足'],
  insufficient_grain:['等待補給，每日仍耗糧','補給待ち。待機中も毎日兵糧を消費'],
 };
 const limits={min_chance:95,budget:1000000,recruit_budget:1000000,reserve_target:100000000,gold_floor:100000000,grain_floor:100000000};
 const moneyFields=['reserve_gold','reserve_grain','reserve_reserves','target_gold','target_grain','target_reserves','max_gold','max_grain','max_reserves'];
 const personFields=['reserve_officers','target_officers','max_officers'];
 function bounded(value,max=100000000,min=0){const n=Number(value);return Math.max(min,Math.min(max,Number.isFinite(n)?Math.trunc(n):min));}
 function ref(value){return root.GameOfficerChoices?.ref?root.GameOfficerChoices.ref(value):/^clerk-[0-9]{6,12}$/.test(String(value))?value:/^(?:0|[1-9][0-9]*)$/.test(String(value))?Number(value):null;}
 const officeRef=value=>value==='auto'?'auto':ref(value);
 const officeValue=(post,kind)=>post.manual_offices&&!post.manual_offices.includes(kind)?'auto':post[kind]??null;
 const domesticDraft=post=>({civil:officeValue(post,'civil'),military:officeValue(post,'military'),policy:clone(post.policy)});
 const officeConflict=draft=>draft.civil!==null&&draft.civil!=='auto'&&String(draft.civil)===String(draft.military);
 function summary(view,id){
  const row=view?.catalog?.domestic?.cities?.[id];if(!row)return '';
  const owner=view?.game?.cities?.[id]?.owner??row.owner,posts=view?.catalog?.domestic?.factions?.[owner];
  return ['zh-Hant','ja'].map(locale=>{const text=(tc,ja)=>choose(locale,tc,ja),name=ref=>ref===null||ref===undefined?text('空缺','空席'):root.GameI18n?.t?root.GameI18n.t(view.catalog.names?.[String(ref)]||String(ref),locale):view.catalog.names?.[String(ref)]||String(ref);return `<p class="small domestic-city-summary" data-locale-only="${locale}" data-l10n-native="${locale}">${text('訓練度','練度')} ${row.morale}/100${posts?` · ${text('勢力民政官','勢力の民政官')} ${escape(name(posts.civil))} · ${text('勢力軍備官','勢力の軍備官')} ${escape(name(posts.military))}`:''}</p>`;}).join('');
 }
 function logisticsSummary(view,id){
  const row=view?.catalog?.military_logistics?.[id];
  if(!row)return '';
  return ['zh-Hant','ja'].map(locale=>{
   const t=(tc,ja)=>choose(locale,tc,ja);
   const cells=[
    [t('官倉／市場現貨','官倉／市場在庫'),row.stock+' / '+row.market_stock],
    [t('月產糧＋已累計民政收入','月産出＋確定内政加算'),row.regular+' + '+row.earned],
    [t('月固定支出','月固定支出'),row.fixed],
    [t('月淨收支','月収支'),row.net],
    [t('按目前庫存可維持','備蓄で維持可能'),row.stock_months===null?'—':row.stock_months+t('個月','か月')],
    [t('估計耗盡','枯渇見込み'),row.depletion_months===null?t('目前無淨缺口','現在の純不足なし'):row.depletion_months+t('個月','か月')],
    [t('戰略儲糧目標','戦略備蓄目標'),row.target+' ('+row.months+t('個月','か月')+')'],
    [t('已裝載出征／輸送糧','出陣積載済み／輸送中'),row.march_grain+' / '+row.convoy_grain],
    [t('在途貨糧預計送達','輸送の到着見込み'),row.inbound],
    [t('現有條件下可購','現条件で購入可能'),row.market_affordable],
    [t('每增100預備兵的月口糧','予備兵100人増の月兵糧'),row.additional_reserve_rations_100],
   ];
   if(row.minimum_reserve!==undefined){
    cells.push(
     [t('最低生存儲糧','最低生活備蓄'),row.minimum_reserve],
     [t('安全儲糧','安全備蓄'),row.safety_reserve],
     [t('實駐現役／超出供養','駐屯兵／供養超過'),row.active+' / '+row.excess_troops],
     [t('本地／綜合供養上限','都市単独／総合維持兵力'),row.sustainable_local+' / '+row.sustainable_combined],
     [t('下一次預計缺糧','次の不足見込み'),row.zero_in===null?'—':row.zero_in===0?t('本旬','今旬'):row.zero_in+t('旬後','旬後')],
     [t('已預留軍糧','出陣のために確保した兵糧'),row.reserved_grain],
     [t('近期到貨','直近の輸送'),row.deliveries?.length?row.deliveries.map(([eta,n])=>eta+t('旬後','旬後')+' '+n).join(' · '):'—']
    );
    if(new URLSearchParams(globalThis.location?.search||'').has('debugLogistics')){
     cells.push([t('下旬未覆蓋支出','次旬の未充足支出'),row.current_shortfall],
      [t('預計自然徵集預備兵','自然増加の予備兵見込み'),row.next_natural_reserves],
      [t('派糧安全底線','輸送後の最低備蓄'),row.minimum_export_floor],
      [t('預留出征目的地','出陣の予約先'),row.offense?.join(' · ')||'—']);
    }
   }
   return '<details class="city-logistics-summary" data-city-logistics data-locale-only="'+locale+'" data-l10n-native="'+locale+'"'+
    (locale==='ja'?' hidden':'')+'><summary>'+t('後勤與儲糧','兵站と備蓄')+(row.threatened?' · '+t('敵軍逼近','敵軍接近'):'')+
    '</summary><dl>'+cells.map(([label,value])=>'<dt>'+escape(label)+'</dt><dd>'+escape(value)+'</dd>').join('')+'</dl></details>';
  }).join('');
 }
 function create(options={}){
  const doc=options.document||root.document,dialog=options.dialog||doc?.querySelector?.('#dialog'),i18n=options.i18n||root.GameI18n;
  const getView=options.getView||(()=>null),cityName=options.cityName||(id=>id),openDialog=options.openDialog,command=options.command,isBusy=options.isBusy||(()=>false),isPreview=options.isPreview||(()=>false);
  let active=null,pending=false,disposed=false,roleLocations=new Map();
  const bookReady=kind=>root.GameCommandBooks?.can(getView(),kind)===true,bookHint=kind=>root.GameCommandBooks?.html(getView(),{kind,locale:locale()})||'';
  const locale=()=>i18n?.locale==='ja'?'ja':'zh-Hant',text=(tc,ja)=>choose(locale(),tc,ja),label=value=>i18n?.t?i18n.t(String(value??''),locale()):String(value??'');
  const query=selector=>dialog?.querySelector?.(selector),row=kind=>kind==='domestic'?getView()?.catalog?.domestic?.factions?.[active?.faction]:getView()?.catalog?.[kind]?.cities?.[active?.city];
  const ownedCities=()=>Object.values(getView()?.game?.cities||{}).filter(c=>c.owner===getView()?.game?.player);
  const treasureCampaign=()=>{const view=getView();return JSON.stringify([view?.catalog?.scenario_id,view?.game?.player,view?.game?.seed]);};
  const treasureIdentity=()=>{const view=getView();return JSON.stringify([view?.catalog?.scenario_id,view?.game?.player,view?.game?.seed,view?.game?.turn]);};
  const contextCity=()=>ownedCities().find(c=>c.id===active?.city)?.id||ownedCities()[0]?.id;
  const canWrite=()=>!isPreview()&&!isBusy()&&!pending&&getView()?.game?.phase==='city'&&(active?.kind==='domestic'?active.faction===getView()?.game?.player&&!!row('domestic')&&ownedCities().length>0:getView()?.game?.cities?.[active?.city]?.owner===getView()?.game?.player);
  const factionName=id=>{const factions=getView()?.catalog?.factions,row=Array.isArray(factions)?factions.find(f=>f.id===id):factions?.[id];return row?.display_name||row?.name||id;};
  const showing=()=>!!active&&dialog?.open!==false&&!!query('[data-domestic-dialog]');
  function name(id){return getView()?.catalog?.names?.[String(id)]||String(id);}
  function officerLabel(id){const view=getView(),officer=view?.game?.officers?.[id];return root.GameOfficerChoices?.label?root.GameOfficerChoices.label(label(name(id)),officer,{loyalty:true,isRuler:root.GameOfficerChoices.isRuler?.(id,view?.game?.extension?.leaders)===true}):label(name(id));}
  function sorted(ids,kind='civil'){
   const fields=kind==='military'?['martial_strength','intellect','virtue']:kind==='envoy'?['virtue','intellect','martial_strength']:['politics','intellect','virtue','martial_strength'];
   return [...new Set(ids)].sort((a,b)=>{for(const field of fields){const d=(getView()?.game?.officers?.[b]?.profile?.[field]??-1)-(getView()?.game?.officers?.[a]?.profile?.[field]??-1);if(d)return d;}return String(a).localeCompare(String(b),undefined,{numeric:true});});
  }
  function select(id,caption,value,choices){return `<label class="field">${caption}<select id="${id}">${choices.map(([key,title])=>`<option value="${escape(key??'')}" ${String(value??'')===String(key??'')?'selected':''}>${escape(title)}</option>`).join('')}</select></label>`;}
  function number(id,caption,value,max=100000000,min=0){return `<label class="field domestic-number">${caption}<input id="${id}" type="number" min="${min}" max="${max}" step="1" value="${bounded(value,max,min)}"></label>`;}
  function check(id,caption,value){return `<label class="domestic-toggle"><input id="${id}" type="checkbox" ${value?'checked':''}>${caption}</label>`;}
  function officerSelect(id,caption,value,ids,kind,automatic=null){
   const all=sorted(ids,kind);
   if(value!==null&&value!=='auto'&&!all.includes(value))all.unshift(value);
   const choices=automatic===null?[]:[['auto',automatic]];
   const officers=all.map(key=>[key,officerLabel(key)+(roleLocations.has(String(key))?' · '+label(cityName(roleLocations.get(String(key)))):'')]);
   return select(id,caption,value,[...choices,[null,text('暫不任命','任命しない')],...officers]);
  }
  function bindNumber(id,set,max=100000000,min=0){const input=query('#'+id);if(!input)return;input.oninput=input.onchange=input.onblur=()=>{const value=bounded(input.value,max,min);input.value=String(value);set(value);};}
  function feedback(){if(active.saved&&active.savedKind==='dispatch_transport')return `<p class="domestic-saved" role="status">${text('運輸隊已出發；物資及隨隊武將已計入在途。','輸送隊が出発しました。物資と同行武将は輸送中として計上されます。')}</p>`;return active.error?`<p class="staff-command-error" role="alert">${text('操作未完成，請核對最新資源、委任與人員後重試。','操作を完了できませんでした。最新の資源・担当・人員を確認して再度お試しください。')}</p>`:active.saved?`<p class="domestic-saved" role="status">${text('方針已儲存，於結束本旬後依條件執行。','方針を保存しました。今旬終了後、条件を満たす場合に実行します。')}</p>`:'';}
  function reportText(report){
   const d=report.details||{};
   if(report.kind?.startsWith('transport_')){
    const returning=d.reason==='empty_closed'?['空運隊已結案','空の輸送隊は任務終了']:
     d.reason==='returned'?['已返抵','帰還済み']:
     d.reason==='no_friendly_city'?['無接收城，運輸結束','受入先なし・輸送終了']:['開始返程','帰還を開始'];
    const titles={transport_departed:['運輸出發','輸送出発'],transport_arrived:['運輸抵達','輸送到着'],
     transport_returned:returning,transport_weather:['運輸天候損耗','輸送の天候損耗']};
    const title=titles[report.kind]||['運輸報告','輸送報告'];
    return `${escape(label(cityName(report.source)))} → ${escape(label(cityName(report.target)))} · ${title[locale()==='ja'?1:0]} ·
     ${escape(cargoText(d))}${d.lost?` · ${text('減員','損耗')} ${d.lost}`:''}`;
   }
   const names={income:['商農成果','商農の成果'],training:['訓練','訓練'],recruit:['募兵','募兵'],recruitment:['募兵','募兵'],personnel:['人才尋訪','人材登用'],recruit_officer:['在野登用','在野登用'],persuade_officer:['勸誘','勧誘'],assigned:['委任更新','担当変更']},title=names[report.kind]?.[locale()==='ja'?1:0]||text('內政報告','内政報告');
   if(report.kind==='policy')return `${escape(label(factionName(report.owner)))} · ${text('委任更新','担当変更')}：${text('民政官','民政官')} ${escape(d.civil===null?text('空缺','空席'):label(name(d.civil)))} · ${text('軍備官','軍備官')} ${escape(d.military===null?text('空缺','空席'):label(name(d.military)))}`;
   if(report.kind==='personnel')return `${escape(label(cityName(report.city)))} · ${escape(label(name(d.actor)))} → ${escape(label(name(d.id)))} · ${d.success?text('成功','成功'):text('未獲同意','断られました')} · ${text('花費','支出')} ${d.gold??0}${text('金','資金')}`;
   if(report.kind==='allocation')return `${escape(label(cityName(report.city)))} · ${text('自動配兵','自動配兵')} · ${text(`${d.officers??0}名武將補兵${d.soldiers??0}`,`武将${d.officers??0}人へ${d.soldiers??0}兵を補充`)}`;
   const entries=Object.entries(d).filter(([key,value])=>['gold','grain','reserves','soldiers','gain','spirit_gain','morale','chance','success'].includes(key)&&(typeof value==='number'||typeof value==='boolean')).map(([key,value])=>`${({gold:text('金','資金'),grain:text('糧','兵糧'),reserves:text('預備兵','予備兵'),soldiers:text('兵','兵'),gain:text('訓練度增加','練度上昇'),spirit_gain:text('士氣增加','士気上昇'),morale:text('訓練度','練度'),chance:text('成功率','成功率'),success:text('成功','成功')})[key]||key}:${typeof value==='boolean'?text(value?'是':'否',value?'はい':'いいえ'):value}`).join(' · ');
   return `${escape(label(cityName(report.city)))} · ${title}${entries?' · '+escape(entries):''}`;
  }
  function reports(kind){const reports=(getView()?.catalog?.[kind]?.reports||[]).filter(r=>kind==='logistics'?r.source===active.city||r.target===active.city:r.owner===active.faction).slice(-5);return reports.length?`<details class="domestic-reports"><summary>${text('最近執行報告','最近の実行報告')}</summary>${reports.map(r=>`<p class="small">${reportText(r)}</p>`).join('')}</details>`:'';}
  function allocationPreview(preview={}){
   const assignments=preview.assignments||[];
   return `<span>${text(`自動配兵：${preview.officers??0}名武將補兵${preview.soldiers??0}，剩餘預備兵${preview.remaining_reserves??0}。`,`自動配兵：武将${preview.officers??0}人へ${preview.soldiers??0}兵を補充、残り予備兵${preview.remaining_reserves??0}。`)}</span>${assignments.length?`<details><summary>${text('配兵明細（依分配順序）','配兵内訳（補充順）')}</summary><ul>${assignments.map(a=>`<li>${escape(label(name(a.id)))} · ${text('兵','兵')} ${a.from} → ${a.to}（+${a.added}）</li>`).join('')}</ul></details>`:''}`;
  }
  function renderDomestic(){
   const state=row('domestic');if(!state||active.faction!==getView()?.game?.player||!ownedCities().length){openDialog(text('勢力內政委任','勢力の内政担当'),`<p data-domestic-dialog="unavailable" data-l10n-native="${locale()}">${text('本勢力目前無法設定內政委任，請返回戰役。','現在、この勢力の内政担当を設定できません。戦役へ戻ってください。')}</p>`,`<button data-cancel>${text('返回戰役','戦役へ戻る')}</button>`);return;}const d=active.draft,p=d.policy,ids=state.eligible_officers||[];
   const cities=(state.city_ids||[]).filter(id=>getView()?.game?.cities?.[id]?.owner===active.faction),cityRows=getView()?.catalog?.domestic?.cities||{};
   const winter=getView()?.catalog?.weather?.seasonal||{};
   const winterCities=cities.filter(id=>winter[id]);
   const winterTotals=winterCities.reduce((sum,id)=>{
    const estimate=winter[id];
    sum.extra+=estimate.extra;sum.committed+=estimate.committed;sum.incoming+=estimate.projected_delivery;
    return sum;
   },{extra:0,committed:0,incoming:0});
   const winterSummary=winterCities.length?`<details data-faction-winter-logistics><summary>${text('冬季後勤','冬季の後方支援')} ·
    ${text('需額外備糧','追加備蓄の必要量')} ${winterTotals.extra}</summary><p>
    ${text('已承諾用糧','引当済み')} ${winterTotals.committed} · ${text('受天候影響的預計到貨','天候の影響を受ける到着見込み')} ${winterTotals.incoming}</p>
    <ul>${winterCities.map(id=>`<li>${escape(label(cityName(id)))} · ${text('冬季缺口','冬季の不足')} ${winter[id].winter}
     · ${text('追加需求','追加需要')} ${winter[id].extra}</li>`).join('')}</ul></details>`:'';
   roleLocations=new Map(Object.values(getView()?.game?.cities||{}).flatMap(c=>(c.roster?.officer_ids||[]).map(id=>[String(id),c.id])));
   const marketRevenue=!!getView()?.game?.extension?.city_revenue;
   function civilPreview(gain){
    if(!gain)return '';
    if(marketRevenue)return '<span class="civil-yield">'+text('本旬預計　農業 +','今旬の見込　農業 +')+gain.land+' · '+text('軍糧 +','兵糧 +')+gain.grain+'</span>';
    return `<span class="civil-yield">${text(`本旬預計　農業 +${gain.land} · 商業 +${gain.industry} · 軍糧 +${gain.grain}`,`今旬の見込　農業 +${gain.land}・商業 +${gain.industry}・兵糧 +${gain.grain}`)}</span>`;
   }
   const cityPreview=`<details class="domestic-city-previews"><summary>${text(`各城執行預覽（${cities.length}城）`,`都市ごとの実行予測（${cities.length}都市）`)}</summary><ul>${cities.map(id=>{const c=cityRows[id]||{},income=c.monthly_bonus_preview||{},recruit=c.recruit_preview||{},training=c.training_preview||{};return `<li><strong>${escape(label(cityName(id)))}</strong>${civilPreview(c.civil_turn)}<span>${text(`月加成：金${income.gold??0}・糧${income.grain??0}；募兵${recruit.soldiers??0}人。`,`月収加算：資金${income.gold??0}・兵糧${income.grain??0}。募兵${recruit.soldiers??0}人。`)}</span>${allocationPreview(c.allocation_preview)}<span>${text(`訓練度 ${c.morale??70}/100；訓練增加${training.gain??0}，士氣 +${training.spirit_gain??0}，花費${training.gold??0}金・${training.grain??0}糧。`,`練度${c.morale??70}/100。訓練で${training.gain??0}上昇、士気 +${training.spirit_gain??0}、費用は資金${training.gold??0}・兵糧${training.grain??0}。`)}</span></li>`;}).join('')}</ul></details>`;
   const roleStatus=(ident,active)=>ident===null||ident===undefined?text('空缺','空席'):active?text('履職中','勤務中'):text('暫停履職（出征、行軍、負傷或欠薪）','休務中（出陣・行軍・負傷・給与不足）');
   const autoLabel=(id,stat)=>{
    const value=getView()?.game?.officers?.[id]?.profile?.[stat];
    const score=Number.isInteger(value)?' · '+(stat==='politics'?'政':'武')+value:'';
    const lead=stat==='martial_strength'&&id!=null?' · 統'+(getView()?.game?.officers?.[id]?.profile?.leadership??50):'';
    return '自動選任'+(id!=null?' · '+label(name(id)):'')+lead+score;
   };
   const roles=`<div class="domestic-role-grid">${officerSelect('office-civil',text('民政官：商業・農業・登用','民政官：商業・農業・登用'),d.civil,ids,'civil',autoLabel(state.civil,'politics'))}${officerSelect('office-military',text('軍備官：募兵・配兵・訓練','軍備官：募兵・配兵・訓練'),d.military,state.military_candidates??ids,'military',autoLabel(state.military,'martial_strength'))}</div>`;
   const income=state.monthly_bonus_preview||{},recruit=state.recruit_preview||{},allocation=state.allocation_preview||{},training=state.training_preview||{},targets=state.personnel_targets||[];
   const troopCap=getView()?.catalog?.rules?.officer_troop_capacity??1000;
   const body=`<div data-domestic-dialog="domestic" data-l10n-native="${locale()}">${bookHint()}<p>${text('整個勢力共兩名不同委任官。自動選任隨人員變動更新，民政官優先選政治高的人，軍備官優先選武力高的人。手動任命的人在行軍、出征、無體力或欠薪期間暫停履職。','勢力全体で異なる二人を任命します。自動選任は人員の変動に応じて更新され、民政官は政治、軍備官は武力を優先します。手動で任命した担当官は行軍・出陣中や体力切れ、給与不足の間は休務します。')}</p><p class="small domestic-scope">${text('管理範圍','管理範囲')}：${escape(label(factionName(active.faction)))} · ${text(`本勢力${cities.length}座城池`,`自勢力${cities.length}都市`)}</p>${winterSummary}${roles}<p class="small">${text('已儲存委任','保存済み担当')}：${text('民政官','民政官')} ${roleStatus(state.civil,state.civil_active)} · ${text('軍備官','軍備官')} ${roleStatus(state.military,state.military_active)}</p><p class="small domestic-role-warning" id="office-boundary" role="status"></p>
    <div class="domestic-preview"><p>${civilPreview(state.civil_turn)}</p><p class="small">${marketRevenue?text('農政官以政治改善農業，商運官以智力及當月出勤提高實際月金。產銷與稅額請見軍議的民市。','農政官は政治で農業を改善し、商運官は知力と勤務日数で月収を増やします。生産と税収は軍議の市で確認できます。'):text('政治越高，農業越容易提升，旬糧越多。商業以知力為主。當旬已行動者按半勤計算，糧滿停止入庫。','政治が高いほど農業が発展し、毎旬の兵糧が増えます。商業は知力を重視します。行動済みの場合は半勤となり、満倉時は入庫しません。')}</p><p>${text('全勢力已儲存委任的效果預覽','勢力全体の保存済み担当による効果予測')}</p><p>${text(`全勢力月收入加成：金${income.gold??0}、糧${income.grain??0}；各城按實際履職旬數折算。`,`勢力全体の月収加算：資金${income.gold??0}、兵糧${income.grain??0}。各都市の勤務旬数で計算します。`)}</p><p>${text(`全勢力募兵合計：${recruit.soldiers??0}人／${recruit.gold??0}金・${recruit.grain??0}糧。`,`勢力全体の募兵合計：${recruit.soldiers??0}人／資金${recruit.gold??0}・兵糧${recruit.grain??0}。`)}</p><p>${text(`全勢力自動配兵合計：${allocation.officers??0}名武將補兵${allocation.soldiers??0}。`,`勢力全体の自動配兵合計：武将${allocation.officers??0}人へ${allocation.soldiers??0}兵を補充。`)}</p><p class="small">${text('配兵預覽依目前各城兵力及預備兵計算；實際配兵以結算時的本城兵力與剩餘預備兵為準。','配兵予測は現在の各都市の兵数・予備兵で計算し、実際の配兵は精算時の兵数と残り予備兵に基づきます。')}</p><p>${text(`各城訓練度增加合計${training.gain??0}，士氣 +${training.spirit_gain??0}，花費${training.gold??0}金・${training.grain??0}糧；訓練度仍按城池分別記錄。`,`各都市の練度上昇合計${training.gain??0}。士気 +${training.spirit_gain??0}。費用は資金${training.gold??0}・兵糧${training.grain??0}。練度は都市ごとに記録します。`)}</p><p class="small">${text('軍備官兼任訓練官，統率占六成、武力占四成，訓練同時恢復駐軍士氣。訓練度70為普通攻擊基準，0為80%、100為110%；出征後不再受留守訓練影響。','軍備官が訓練も担当し、統率6割・武力4割で練度と守備兵の士気が上がります。練度70を通常攻撃の基準とし、0で80%、100で110%。出陣後は守備隊の訓練で変化しません。')}</p><p class="small">${text('未儲存的更改不會改寫戰局；儲存後更新效果預覽。','未保存の変更は戦況を書き換えません。保存すると効果予測が更新されます。')}</p>${cityPreview}</div>
    <fieldset><legend>${text('自動登用與勸誘','自動登用と勧誘')}</legend>${check('policy-auto-recruit',text('自動登用在野武將（每次60金）','在野武将を自動登用（1回資金60）'),p.auto_recruit)}${check('policy-auto-persuade',text('自動勸誘鄰城武將（每次100金）','隣接都市の武将を自動勧誘（1回資金100）'),p.auto_persuade)}${select('policy-priority',text('目標優先順序','対象の優先順位'),p.priority,[['best',text('綜合：武知德最高項優先','総合：武・知・徳の最大値を優先')],['martial',text('武優先','武力優先')],['intellect',text('知優先','知力優先')],['virtue',text('德優先','徳優先')]])}${officerSelect('policy-envoy',text('臨時使者（留空由委任官執行）','臨時の使者（未指定なら担当官が実行）'),p.envoy,ids,'envoy')}<div class="domestic-input-grid">${number('policy-min-chance',text('最低成功率 %','成功率の下限 %'),p.min_chance,95)}${number('policy-budget',text('每城每旬人才預算（金）','各都市・1旬の人事予算（資金）'),p.budget,1000000)}</div><label class="field">${text('不自動招募的目標（可複選）','自動登用しない対象（複数選択可）')}<select id="policy-excluded" multiple size="4">${[...new Set([...targets.map(t=>t.id),...(p.excluded_targets||[])])].map(id=>`<option value="${escape(id)}" ${(p.excluded_targets||[]).some(x=>String(x)===String(id))?'selected':''}>${escape(officerLabel(id))}</option>`).join('')}</select></label><p class="small">${text('同勢力同目標每旬最多一次；自動失敗後等待3旬再重試。','同一勢力から同じ対象への試行は1旬に1回まで。自動登用の失敗後は3旬待って再試行します。')}</p>${targets.length?`<details><summary>${text('目前合法目標與成功率','現在の有効な対象と成功率')}</summary>${targets.slice(0,12).map(t=>`<p class="small">${escape(label(name(t.id)))}${t.city?' · '+text('執行城','実行都市')+' '+escape(label(cityName(t.city))):''} · ${t.method==='persuade_officer'?text('勸誘','勧誘'):text('登用','登用')} ${t.chance}%</p>`).join('')}</details>`:''}</fieldset>
    <fieldset><legend>${text('募兵・配兵與訓練','募兵・配兵と訓練')}</legend><p class="small">${text(`軍備官履職時，每旬於自動登用、募兵及運輸後、訓練前，把各城剩餘預備兵分配給本城留守武將。依武→知→德→目前體力→經驗→人物ID排序，每人補滿${troopCap}兵再補下一人；出征、行軍及隨運輸隊出發者除外。只用本城預備兵，不另收金糧，也不額外消耗命令書。`,`軍備官の勤務中は毎旬、自動登用・募兵・輸送の後、訓練前に各都市の残り予備兵をその都市の留守武将へ補充します。武→知→徳→現在の体力→経験→人物IDの順に、一人を${troopCap}兵まで満たしてから次の武将へ配ります。出陣・行軍中や輸送隊の同行者は対象外です。その都市の予備兵だけを使い、追加の資金・兵糧や命令書は消費しません。`)}</p>${check('policy-recruit-enabled',text('自動額外募兵','追加募兵を自動実行'),p.recruit_enabled)}${check('policy-training-enabled',text('自動訓練駐軍','守備隊を自動訓練'),p.training_enabled)}<div class="domestic-input-grid">${number('policy-reserve-target',text('各城預備兵目標','各都市の予備兵目標'),p.reserve_target)}${number('policy-recruit-budget',text('每城每旬募兵預算（金）','各都市・1旬の募兵予算（資金）'),p.recruit_budget,1000000)}${number('policy-gold-floor',text('每城保留金錢','各都市に残す資金'),p.gold_floor)}${number('policy-grain-floor',text('每城保留兵糧','各都市に残す兵糧'),p.grain_floor)}</div></fieldset>${select('policy-task-order',text('自動工作的優先順序','自動業務の優先順位'),(p.task_order||['personnel','recruit','transport']).join(','),[['personnel,recruit,transport',text('人才 → 募兵 → 運輸','人事 → 募兵 → 輸送')],['recruit,personnel,transport',text('募兵 → 人才 → 運輸','募兵 → 人事 → 輸送')],['transport,personnel,recruit',text('運輸 → 人才 → 募兵','輸送 → 人事 → 募兵')],['personnel,transport,recruit',text('人才 → 運輸 → 募兵','人事 → 輸送 → 募兵')],['recruit,transport,personnel',text('募兵 → 運輸 → 人才','募兵 → 輸送 → 人事')],['transport,recruit,personnel',text('運輸 → 募兵 → 人才','輸送 → 募兵 → 人事')]])}<p class="small">${text('方針套用所有本方城池，資源與預算由各城分別支付及保留。手動命令優先；自動登用、勸誘、額外募兵和運輸使用全勢力剩餘命令書。健康且在場的武將可重複執行，仍保留同目標重試限制。商農、配兵與訓練為全勢力持續工作。','方針は自勢力の全都市に適用し、資源と予算は都市ごとに支払い・保持します。手動命令を優先し、自動登用・勧誘・追加募兵・輸送は勢力全体の残り命令書を使います。健康で在籍中の武将は繰り返し実行できますが、同一対象への再試行制限は残ります。商農・配兵・訓練は勢力全体の継続業務です。')}</p>${feedback()}${reports('domestic')}</div>`;
   if(openDialog(text(`勢力內政委任 · ${label(factionName(active.faction))}`,`勢力の内政担当・${label(factionName(active.faction))}`),body,`<button data-cancel>${text('返回戰役','戦役へ戻る')}</button><button id="open-logistics">${text('前線支援','前線支援')}</button><button id="save-domestic" class="primary" ${!canWrite()?'disabled':''}>${text('儲存委任與方針','担当と方針を保存')}</button>`)===undefined)return;
   query('#open-logistics').disabled=!contextCity();query('#open-logistics').onclick=()=>open(contextCity(),'logistics');
   const syncRoles=()=>{const conflict=officeConflict(d);query('#office-boundary').textContent=conflict?text('同一人不能兼任兩職，請更換其中一位。','同じ人物は兼任できません。どちらかを変更してください。'):'';query('#save-domestic').disabled=conflict||!canWrite();};
   query('#office-civil').onchange=()=>{d.civil=officeRef(query('#office-civil').value);syncRoles();};query('#office-military').onchange=()=>{d.military=officeRef(query('#office-military').value);syncRoles();};syncRoles();
   for(const [id,key]of [['policy-auto-recruit','auto_recruit'],['policy-auto-persuade','auto_persuade'],['policy-recruit-enabled','recruit_enabled'],['policy-training-enabled','training_enabled']])query('#'+id).onchange=()=>{p[key]=query('#'+id).checked;};
   query('#policy-task-order').onchange=()=>{p.task_order=query('#policy-task-order').value.split(',');};query('#policy-priority').onchange=()=>{p.priority=query('#policy-priority').value;};query('#policy-envoy').onchange=()=>{p.envoy=ref(query('#policy-envoy').value);};query('#policy-excluded').onchange=()=>{p.excluded_targets=[...query('#policy-excluded').selectedOptions].map(o=>ref(o.value));};
   for(const [id,key]of [['policy-min-chance','min_chance'],['policy-budget','budget'],['policy-reserve-target','reserve_target'],['policy-recruit-budget','recruit_budget'],['policy-gold-floor','gold_floor'],['policy-grain-floor','grain_floor']])bindNumber(id,value=>{p[key]=value;},limits[key]);
   query('#save-domestic').onclick=()=>{const current=row('domestic'),payload={faction:active.faction};for(const key of ['civil','military'])if(d[key]!==officeValue(current,key))payload[key]=d[key];const changed=Object.fromEntries(Object.entries(p).filter(([key,value])=>JSON.stringify(value)!==JSON.stringify(current.policy[key])));if(Object.keys(changed).length)payload.policy=clone(changed);return submit('set_domestic',payload);};i18n?.apply?.();
  }
  function cargoText(cargo){return resources.map(([key,tc,ja])=>`${text(tc,ja)}${cargo?.[key]??0}`).join(' · ');}
  const reliefReasons={
   army_supplied:['部隊已取得足夠糧食','部隊が必要な兵糧を確保済み'],
   unsafe_return:['返程口糧或路線不足，重新安排返程','帰路の兵糧・経路が不足し、帰還を再手配'],
   rendezvous_expired:['錯過會合時限','合流の期限を超過'],
   rendezvous_replanned:['已改往新的會合城','別の合流都市に変更済み'],
   army_missing:['目標部隊已離開行軍隊列','補給先は行軍を終了'],
   target_changed:['會合城已易主','合流都市の所属が変化'],
   route_blocked:['道路已無法通行','経路が通行不能'],
   rendezvous_wait:['在城內等待部隊會合','都市で部隊との合流を待機'],
   rendezvous_missed:['原會合城已接不到部隊','当初の合流都市で接触できず'],
   no_return_route:['等待可用的返回路線','帰還できる経路を確保中'],
   low_efficiency:['可送達的糧食過少','引き渡せる兵糧が少なすぎます'],
   heavy_escort:['目前無合適的輕裝押運武將','現在は軽装の護送武将を配置できません'],
   defence:['押運武將須留守本城','護送候補の武将は守備に必要です'],
  };
  function reliefText(plan,reason){
   if(!plan)return '';
   const g=getView()?.game;
   const serial=g?g.year*360+(g.month-1)*30+g.day-1+plan.eta_tick-(g.turn-1)*10:null;
   const eta=serial===null?'—':`${Math.floor(serial/360)}年${Math.floor(serial%360/30)+1}月${serial%30+1}日`;
   const note=reliefReasons[reason];
   return `<span class="small" data-relief-estimate>${text('會合','合流')} ${escape(eta)} · ${text('預計等待','待機見込み')} ${plan.wait_days}${text('日','日')} · ${text('裝載／預計送達','積載／到着見込み')} ${plan.cargo}／${plan.estimated_net} · ${text('效率','効率')} ${plan.efficiency}%</span><br><span class="small" data-relief-budget>${text('去程／等待／返程／備用口糧','往路／待機／帰還／予備の糧')} ${plan.outbound}／${plan.wait}／${plan.returning}／${plan.safety} · ${text('押運兵士','護送兵')} ${plan.escort_troops} · ${text('預計返抵','帰還先見込み')} ${escape(label(cityName(plan.return_city)))}</span>${note?`<br><span data-relief-reason>${escape(note[locale()==='ja'?1:0])}</span>`:''}`;
  }
  function journeyText(row){
   const journey=row.journeys?.at(-1),quote=journey?.quote||row.quote,s=journey?.supply||row.supply;
   if(!s)return '';
   const route=s.winter?s.winter.work/getView().catalog.weather.work_per_day:s.route_days??s.elapsed_days??0,waiting=Math.max(0,(s.elapsed_days??0)-route),
    position=root.GameMarchSupply?.position?.(quote,route),next=root.GameMarchSupply?.nextStop?.(quote,route,getView()?.game?.cities,row.owner),
    place=position?.city?label(cityName(position.city)):position?.from&&position?.to?`${label(cityName(position.from))} → ${label(cityName(position.to))}（${Number(position.progress_days.toFixed(1))}/${position.leg_days}${text('日','日')}）`:'—';
   const info=getView().catalog.weather?.convoys?.[row.id],safety=info?.safety;
   const block=convoyBlock[safety?.reason||row.reason];
   const safetyText=safety?`<br><span data-convoy-safety>${text('已過','経過')} ${safety.elapsed}${text('日','日')} ·
    ${text('剩餘路程','残りの行程')} ${Number((safety.remaining_work/getView().catalog.weather.work_per_day).toFixed(1))}${text('平時日','平時日')} ·
    ${text('原預計到達','当初の到着見込み')} ${escape(safety.original?.join('/')??'—')} ·
    ${text('目前估算','現在の見込み')} ${escape(safety.expected?.join('/')??text('未定','未定'))}<br>
    ${safety.blocked?text('解凍前短期預留','解氷までの短期予備'):text('剩餘口糧需求','残りの兵糧需要')} ${safety.required} · ${text('缺口','不足')} ${safety.shortfall}
    ${safety.return_legal===true?' · '+text('有合法返程','帰還経路あり'):safety.return_legal===false?' · '+text('目前無合法返程','現在は帰還経路なし'):' · '+text('返程待確認','帰還経路は確認中')}
    ${block?' · '+block[locale()==='ja'?1:0]:''}
    ${info.alternative?.length?' · '+text('可選陸路','代替陸路')+' '+escape(info.alternative.map(cityName).join(' → ')):''}</span>`:'';
   const frost=s.winter?.blocked?`<br><span data-convoy-weather-wait>${text('河段冰封，仍每日耗糧。解凍後重估送達日。','結氷で待機中。兵糧は毎日消費し、解氷後に到着を再見積もりします。')}</span>`:
    info&&!safety?`<br><span data-convoy-weather-eta>${text('按目前天氣估算','現在の天候での見込み')} ${escape(info.expected?.join('/')??'—')} · ${text('送達糧','到着時の兵糧')} ${info.expected_grain??'—'} · ${text('下段缺糧','次区間の不足')} ${info.shortage}</span>`:'';
   return `<br><span data-convoy-position>${text('目前位置','現在地')}：${escape(place)} · ${text('下一補給點','次の補給地')}：${escape(next?label(cityName(next.city)):'—')}</span><br><span data-convoy-supply data-supply-remaining="${s.remaining}" data-supply-shortage="${s.shortage_streak??0}">${text('隨軍糧：初裝','携行兵糧：初期積載')}${s.loaded} · ${text('途中補給','途中補給')}${s.received??0} · ${text('已耗','消費')}${s.consumed} · ${text('剩餘','残り')}${s.remaining}<br>${text('前進','前進')}${Number(route.toFixed(1))}${text('日，等待','日・待機')}${Number(waiting.toFixed(1))}${text('日；缺糧','日・不足')}${s.shortage_days??0}${text('日（連續','日（連続')}${s.shortage_streak??0}${text('日），斷糧減員','日）・飢餓損耗')}${s.lost??0}${s.retreat_requested?' · '+text('已觸發撤退','撤退が発動'):''}</span>${safetyText}${frost}`;
  }
  const emergencyStatus={
   evacuating:['正在撤離','退避中'],
   waiting_for_supply:['等待接濟','補給待ち'],
   waiting_for_thaw:['等待解凍','解氷待ち'],
   waiting_for_access:['等待通行恢復','通行再開待ち'],
   no_feasible_exit:['目前無可行退路','現在は実行可能な退路なし'],
   awaiting_terminal_resolution:['等待城池接收','都市での受け入れ待ち']
  };
  function emergencyText(row,view){
   const plan=row.emergency;
   const sender=(view.catalog.logistics?.convoys??[]).find(candidate=>
    candidate.convoy_relief?.target===row.id&&candidate.owner===row.owner&&!candidate.delivery_done&&
    candidate.status!=='returning'&&!candidate.journeys?.at(-1)?.supply?.retreat_requested);
   if(!plan&&!row.convoy_relief)return '';
   const labelPair=emergencyStatus[plan?.status];
   const block=convoyBlock[row.reason];
   const g=view.game;
   const b=row.journeys?.at(-1)?.supply;
   let eta=null;
   if(sender){
    const j=sender.journeys?.at(-1),remaining=j?.supply;
    const estimate=view.catalog.weather?.convoys?.[sender.id]?.safety?.expected;
    if(remaining&&g&&!remaining.waiting&&!remaining.winter?.blocked){
     if(remaining.winter){
      if(estimate){
       const offset=([y,m,d])=>y*360+(m-1)*30+d-1;
       const tick=(g.turn-1)*10+offset(estimate)-offset([g.year,g.month,g.day])+1;
       if(tick<=sender.convoy_relief.wait_until)eta=estimate.join('/');
      }
     }else{
      const tick=remaining.clock_tick+j.quote.days-remaining.route_days;
      const day=g.year*360+(g.month-1)*30+g.day-1+tick-(g.turn-1)*10-1;
      if(tick<=sender.convoy_relief.wait_until)eta=[Math.floor(day/360),Math.floor(day%360/30)+1,day%30+1].join('/');
     }
    }
   }
   return ['zh-Hant','ja'].map(language=>{
   const text=(zh,ja)=>choose(language,zh,ja);
   const read=pair=>pair?.[language==='ja'?1:0];
   const unknown=text('未定','未定');
   const duration=plan&&b&&plan.status!=='evacuating'?Math.max(0,b.clock_tick-plan.since):null;
   const node=plan?.target?escape(label(cityName(plan.target))):unknown;
   const reason=plan?.risk_margin_waived?text('口糧足以撤至安全點，未達建議備用量。','安全地点までは移動できますが、推奨予備量には届きません。'):'';
   return `<span data-locale-only="${language}" data-l10n-native="${language}" ${language!==locale()?'hidden':''}><br><span data-convoy-emergency data-emergency-status="${escape(plan?.status??'relief')}">
    ${labelPair?read(labelPair):text('接濟運輸隊','救援輸送隊')}${block?' · '+read(block):''}
    ${plan?`<br>${text('返抵原城口糧','出発都市までの兵糧')} ${plan.full_budget??unknown} ·
    ${text('安全節點','安全地点')} ${node} · ${text('撤離口糧','退避用の兵糧')} ${plan.route_budget??unknown}
    ${duration!==null?' · '+text('等待','待機')+' '+duration+text('日','日'):''}<br>
    ${sender?text('接濟預計到達','救援の到着見込み')+' '+escape(eta??unknown):text('目前無已發運接濟','発送済みの救援なし')}
    ${plan.status==='awaiting_terminal_resolution'?' · '+text('可由目前城池接收','現在の都市で受け入れ可能'):''}
    ${reason?'<br>'+reason:''}`:escape('#'+row.convoy_relief.target)}
   </span></span>`;
   }).join('');
  }
  function convoyList(city=null){
   const view=getView(),rows=(view?.catalog?.logistics?.convoys||[]).filter(r=>r.owner===view?.game?.player&&(!city||r.source===city||r.target===city||r.original_target===city));
   if(!rows.length)return '';
   const reports=rows.map(r=>{
    const weather=view.catalog.weather?.convoys?.[r.id],journey=r.journeys?.at(-1),quote=r.quote||journey?.quote;
    const frozen=Boolean(journey?.supply?.winter?.blocked);
    const status=frozen?['冰封等待','結氷で待機']:
     staffStatus[r.status]||staffStatus[r.state]||['運輸中','輸送中'];
    const phase=frozen?'frozen':weather?.safety?.phase||r.status;
    const destination=escape(label(cityName(r.target)));
    return `<p class="small" data-convoy="${escape(r.id)}" data-convoy-phase="${escape(phase)}">
     ${escape(label(cityName(r.source)))} → ${escape(label(cityName(r.original_target||r.target)))}
     ${r.target_march?' · '+text('在途送糧目標','行軍部隊への補給')+' #'+escape(r.target_march):''} · ${status[locale()==='ja'?1:0]}<br>
     ${escape(cargoText(r.cargo))}
     ${r.delivery_done?'<br>'+text('已卸貨','荷下ろし済み')+'：'+escape(cargoText(r.delivered))+' · '+text('返程目標','帰還先')+' '+destination:''}
     <br>${(r.officers||[]).map(id=>escape(label(name(id)))).join('、')}${quote?` · ${quote.days}${text('日','日')}`:''}
     ${journeyText(r)}${r.relief?'<br>'+reliefText(r.relief,r.reason):''}${emergencyText(r,view)}
     ${!weather?.safety&&r.reason==='insufficient_grain'?'<br>'+text('目前口糧不足，等待補給；等待期間仍每日耗糧。','携行兵糧が不足し、補給待ちです。待機中も毎日消費します。'):''}</p>`;
   });
   return `<div class="logistics-convoys" data-l10n-native="${locale()}"><h3>${text('運輸隊','輸送隊')}</h3>${reports.join('')}</div>`;

  }
  function rescueSelection(state){
   const targets=state.rescue_targets||[],previous=active.rescue,
    target=targets.find(row=>String(row.march_id)===String(previous?.march_id))||targets.find(row=>row.can_dispatch)||targets[0]||null;
   if(!target){active.rescue=null;return {targets,target:null,maximum:0};}
   const maximum=bounded(target.max_grain),suggested=Math.min(maximum,Math.max(1,bounded(target.relief?.cargo??target.needed_grain))),same=String(previous?.march_id)===String(target.march_id);
   active.rescue={march_id:target.march_id,grain:bounded(same&&Number.isSafeInteger(previous.grain)?previous.grain:suggested,maximum)};
   return {targets,target,maximum};
  }
  function rescueWritable(target){
   const march=(getView()?.game?.extension?.travel?.marches||[]).find(row=>row.id===target?.march_id);
   return canWrite()&&bookReady('resupply_march')&&target?.can_dispatch===true&&!!target.city&&Number.isSafeInteger(target.march_id)&&target.march_id>0&&
    march?.owner===getView()?.game?.player&&target.officers?.length>0&&['land','fastest','sea','special','river'].includes(target.route_mode);
  }
  function rescueControls(state){
   const {targets,target,maximum}=rescueSelection(state);
   if(!target)return `<fieldset data-rescue-panel><legend>${text('向在途部隊送糧','行軍部隊へ兵糧を輸送')}</legend><p class="small">${text('目前沒有本方在途部隊需要送糧。','現在、補給対象の自軍行軍部隊はいません。')}</p></fieldset>`;
   const reason=reliefReasons[target.blocked_reason]||reasons[target.blocked_reason],can=rescueWritable(target)&&maximum>0,
    army=(getView()?.game?.extension?.travel?.marches||[]).find(row=>row.id===target.march_id),
    position=root.GameMarchSupply?.position?.(army?.quote,army?.supply?.route_days??0),
    place=target.location_city?label(cityName(target.location_city)):position?.from&&position?.to?`${label(cityName(position.from))} → ${label(cityName(position.to))}（${Number(position.progress_days.toFixed(1))}/${position.leg_days}${text('日','日')}）`:'—',
    caption=row=>`#${row.march_id} · ${label(cityName(row.target_city||row.city))}${row.can_dispatch?'':' · '+text('目前不可派遣','現在派遣不可')}`;
   return `<fieldset data-rescue-panel><legend>${text('向在途部隊送糧','行軍部隊へ兵糧を輸送')}</legend>${select('rescue-target',text('本方在途部隊','自軍の行軍部隊'),target.march_id,targets.map(row=>[row.march_id,caption(row)]))}<p data-rescue-location>${text('目前位置','現在地')}：${escape(place)} · ${text('下一節點','次の地点')}：${escape(target.next_city?label(cityName(target.next_city)):'—')}</p><p>${text('實際會合城','合流する都市')}：${escape(target.city?label(cityName(target.city)):'—')}${target.quote?` · ${target.quote.days}${text('日','日')}`:''} · ${text('需要兵糧','必要兵糧')} ${target.needed_grain??0}</p><p>${text('押運武將','護送武将')}：${(target.officers||[]).map(id=>escape(label(name(id)))).join('、')||'—'} · ${target.relief?text('預裝口糧','携行兵糧'):text('首段口糧','最初の補給地までの兵糧')} ${target.cost_grain??0}</p>${target.relief?`<p>${reliefText(target.relief)}</p>`:''}<div class="allocation-value"><label class="field" for="rescue-grain">${text('送往部隊的兵糧','部隊へ届ける兵糧')}<input id="rescue-grain" type="number" min="0" max="${maximum}" step="1" value="${active.rescue.grain}" ${!can?'disabled':''}></label><button type="button" id="rescue-max" ${!can?'disabled':''}>${text('最大值','最大値')}</button></div><p class="small" data-rescue-rule>${text('送糧隊會實際行軍至會合城，接觸部隊後才交糧；不會遠端即時入帳。押運武將保留原城席位，卸貨後自動返原城；永久調任請使用調動。','輸送隊は合流都市まで実際に行軍し、部隊と接触してから引き渡します。遠隔で即時加算はしません。護送武将は出発都市の枠を保ち、荷下ろし後に帰還します。恒久的な異動は武将移動を使ってください。')}</p>${!target.can_dispatch?`<p class="staff-command-error" role="status">${reason?reason[locale()==='ja'?1:0]:text('目前無法派出送糧隊，請確認路線、物資及押運人員。','現在は補給隊を派遣できません。経路・物資・護送武将を確認してください。')}</p>`:''}${bookHint('resupply_march')}<button type="button" id="dispatch-rescue" ${!can||active.rescue.grain<1?'disabled':''}>${text('派出送糧隊','兵糧輸送隊を派遣')}</button></fieldset>`;
  }
  function bindRescue(state){
   if(!query('#rescue-target'))return;
   query('#rescue-target').onchange=()=>{active.rescue={march_id:Number(query('#rescue-target').value),grain:null};render();};
   const update=()=>{const {target,maximum}=rescueSelection(state);if(!target)return;const value=bounded(query('#rescue-grain').value,maximum);query('#rescue-grain').value=String(value);active.rescue.grain=value;query('#dispatch-rescue').disabled=!rescueWritable(target)||value<1;};
   query('#rescue-grain').oninput=update;query('#rescue-grain').onblur=update;
   query('#rescue-max').onclick=()=>{const {maximum}=rescueSelection(state);query('#rescue-grain').value=String(maximum);update();};
   query('#dispatch-rescue').onclick=()=>{
    const current=row('logistics'),q=current?.rescue_targets?.find(target=>String(target.march_id)===String(active.rescue?.march_id)),amount=bounded(active.rescue?.grain,q?.max_grain??0);
    if(!rescueWritable(q)||amount<1)return false;
    return submit('dispatch_transport',{source:active.city,target:q.city,target_march:q.march_id,officers:[...q.officers],cargo:{gold:0,grain:amount,reserves:0},route_mode:q.route_mode});
   };
  }
  function treasureSelection(state){
   if(active.treasureCampaign===treasureCampaign()&&active.treasureContext!==treasureIdentity()){
    active.treasureContext=treasureIdentity();active.treasure=null;
   }
   const transport=state.treasure_transport||{available:0,targets:[]},targets=transport.targets||[],previous=active.treasure,
    target=targets.find(row=>row.target===previous?.target)||targets.find(row=>row.target===active.draft.policy.target_city&&row.can_dispatch)||targets.find(row=>row.can_dispatch)||targets[0]||null,
    maximum=target?bounded(target.max_treasure,Math.min(100,bounded(transport.available,100))):0;
   active.treasure=target?{target:target.target,amount:bounded(previous?.target===target.target?previous.amount:0,maximum)}:null;
   return {transport,targets,target,maximum};
  }
  function treasureWritable(target){
   const view=getView();return canWrite()&&bookReady('transport_treasure')&&active.treasureContext===treasureIdentity()&&target?.can_dispatch===true&&target.target!==active.city&&
    view?.game?.cities?.[target.target]?.owner===view?.game?.player&&target.officers?.length>0&&
    ['land','fastest','river','sea','special'].includes(target.route_mode);
  }
  function treasureControls(state){
   if(active.treasureCampaign!==treasureCampaign())return `<fieldset data-treasure-transport><legend>${text('運送寶','宝の輸送')}</legend><p class="small" role="status">${text('戰役已變更，請重新開啟前線支援後再選擇運寶。','戦役が変わりました。前線支援を開き直してから宝の輸送を選んでください。')}</p></fieldset>`;
   const {transport,targets,target,maximum}=treasureSelection(state);
   if(!target)return `<fieldset data-treasure-transport><legend>${text('運送寶','宝の輸送')}</legend><p class="small">${text('本城的寶','この都市の宝')} ${transport.available??0}/100 · ${text('有寶且存在其他本方城池時，可派出實際運輸隊。','宝があり、ほかに自軍都市がある場合、実際の輸送隊を派遣できます。')}</p></fieldset>`;
   const can=treasureWritable(target)&&maximum>0,reason=reasons[target.blocked_reason],
    routeName=row=>row.modes?.includes('sea')?text('海路','海路'):row.modes?.includes('river')?text('內河','内河'):text('陸路','陸路'),
    caption=row=>`${label(cityName(row.target))}${Number.isSafeInteger(row.days)?' · '+routeName(row)+' '+row.days+text('日','日'):''}${row.can_dispatch?'':' · '+text('目前不可派遣','現在派遣不可')}`;
   return `<fieldset data-treasure-transport><legend>${text('運送寶','宝の輸送')}</legend><p>${text('本城的寶','この都市の宝')} ${transport.available??0}/100</p>${select('treasure-transport-target',text('本方目的城','自軍の目的都市'),target.target,targets.map(row=>[row.target,caption(row)]))}<p>${text('目的城目前的寶','目的都市の現在の宝')} ${target.target_treasure??0}/100 · ${text('押運武將','護送武将')} ${(target.officers||[]).map(id=>escape(label(name(id)))).join('、')||'—'} · ${text('首段口糧','最初の補給地までの兵糧')} ${target.cost_grain??0}</p><div class="allocation-value"><label class="field" for="treasure-transport-amount">${text('運送數量','輸送する数')}<input id="treasure-transport-amount" type="number" min="0" max="${maximum}" step="1" value="${active.treasure.amount}" ${!can?'disabled':''}></label><button type="button" id="treasure-transport-max" ${!can?'disabled':''}>${text('最大值','最大値')}</button></div><p class="small">${text('寶從本城扣除，抵達後才入庫；每城上限99。目的城收不下時先等待，下一旬仍無法接收則帶回。押運武將沿實際路程往返並耗糧；風暴會按同一比例損失貨物。自動前線支援不會自行搬運寶。','宝は出発都市から差し引き、到着後に入庫します。都市ごとの上限は99です。受け入れられない場合は待機し、次の旬も受け入れ不能なら持ち帰ります。護送武将は実際の経路を往復し、兵糧を消費します。嵐ではほかの貨物と同じ割合で失われます。自動前線支援は宝を自動輸送しません。')}</p>${!target.can_dispatch?`<p class="staff-command-error" role="status">${reason?reason[locale()==='ja'?1:0]:text('目前無法派出運輸隊。','現在は輸送隊を派遣できません。')}</p>`:''}${bookHint('transport_treasure')}<button type="button" id="dispatch-treasure" ${!can||active.treasure.amount<1?'disabled':''}>${text('派出寶運輸隊','宝の輸送隊を派遣')}</button></fieldset>`;
  }
  function bindTreasure(state){
   if(!query('#treasure-transport-target'))return;
   query('#treasure-transport-target').onchange=()=>{active.treasure={target:query('#treasure-transport-target').value,amount:0};render();};
   const update=()=>{const {target,maximum}=treasureSelection(state);if(!target)return;const amount=bounded(query('#treasure-transport-amount').value,maximum);query('#treasure-transport-amount').value=String(amount);active.treasure.amount=amount;query('#dispatch-treasure').disabled=!treasureWritable(target)||amount<1;};
   query('#treasure-transport-amount').oninput=update;query('#treasure-transport-amount').onblur=update;
   query('#treasure-transport-max').onclick=()=>{const {maximum}=treasureSelection(state);query('#treasure-transport-amount').value=String(maximum);update();};
   query('#dispatch-treasure').onclick=()=>{const current=row('logistics'),target=current?.treasure_transport?.targets?.find(row=>row.target===active.treasure?.target),maximum=Math.min(100,bounded(current?.treasure_transport?.available,100),bounded(target?.max_treasure,100)),amount=bounded(active.treasure?.amount,maximum);if(!treasureWritable(target)||amount<1)return false;return submit('dispatch_transport',{source:active.city,target:target.target,officers:[...target.officers],cargo:{gold:0,grain:0,reserves:0,treasure:amount},route_mode:target.route_mode},{treasureContext:active.treasureContext});};
  }
  function renderLogistics(){
   const state=row('logistics');if(!state)return;const p=active.draft.policy,view=getView(),cities=Object.values(view.game.cities).filter(c=>c.owner===view.game.player&&c.id!==active.city),preview=state.preview,reason=reasons[state.blocked_reason];
   const labels={reserve_gold:['本城保留金錢','この都市に残す資金'],reserve_grain:['本城保留兵糧','この都市に残す兵糧'],reserve_reserves:['本城保留預備兵','この都市に残す予備兵'],reserve_officers:['本城保留人數','この都市に残す人数'],target_gold:['目的城金錢目標','目的都市の資金目標'],target_grain:['目的城兵糧目標','目的都市の兵糧目標'],target_reserves:['目的城預備兵目標','目的都市の予備兵目標'],target_officers:['目的城常駐武將目標','目的都市の常駐武将目標'],max_gold:['單隊最多金錢','一隊の資金上限'],max_grain:['單隊最多兵糧','一隊の兵糧上限'],max_reserves:['單隊最多預備兵','一隊の予備兵上限'],max_officers:['單次押運武將上限','一隊の護送武将数上限']};
   const versioned=!!preview&&view.game.extension?.logistics_rules_version===2&&typeof options.routePreview==='function';
   const canCompareModes=!!state.capacity;
   const modes=versioned?[...new Set([preview.route_mode,'fastest','minimum_grain',
    ...(canCompareModes?['land','river',...(state.policy.allow_sea?['sea']:[])]:[])])]:[];
   const modeNames={fastest:text('最快','最速'),minimum_grain:text('最低耗糧','兵糧消費最小'),
    ...(canCompareModes?{land:text('陸路','陸路'),river:text('河運','河川輸送'),sea:text('海運','海上輸送')}:{})};
   const counts=state.capacity;
   const capacitySummary=counts?'<p class="small" data-transport-capacity-summary>'+text(
    '活動運輸隊 '+counts.active+' / '+counts.max_active+' · 本旬發運 '+counts.dispatched+' / '+counts.dispatch_limit+
    ' · 尚可發運 '+counts.remaining_dispatches+' · 可用押運 '+counts.escorts+' 人 · 可調配糧 '+counts.available_grain+
    ' · 方針貨糧上限 '+counts.policy_max_grain,
    '活動中の輸送隊 '+counts.active+' / '+counts.max_active+'・今旬の派遣 '+counts.dispatched+' / '+counts.dispatch_limit+
    '・残り '+counts.remaining_dispatches+'・護送可能 '+counts.escorts+' 人・利用可能な兵糧 '+counts.available_grain+
    '・方針上限 '+counts.policy_max_grain)+'</p>':'';
   const routeControls=capacitySummary+(versioned?select('convoy-route-mode',text('運輸路線比較','輸送経路の比較'),
    preview.route_mode,modes.map(mode=>[mode,modeNames[mode]||text('方針路線','方針の経路')]))+
    '<p class="small" id="convoy-route-quote" role="status"></p>':'');
   const previewBody=preview?`<p>${text('已儲存方針的本次預覽','保存済み方針による今回の予測')}：${escape(label(cityName(preview.target)))}</p><p>${escape(cargoText(preview.cargo))}</p><p>${text('押運武將','護送武将')}：${(preview.officers||[]).map(id=>escape(label(name(id)))).join('、')}</p><p>${preview.quote?.days??'—'}${text('日','日')} · ${view.game.extension?.transport_capacity?.features?.physical_capacity?text('獨立往返口糧','往復用の携行兵糧'):text('首段預裝口糧','最初の補給地までの携行兵糧')} ${preview.cost_grain??0}</p><p class="small">${text('口糧與貨糧分開計帳，途中友城依庫存補給，等待也每日耗糧。押運人員不占目的城名額，卸貨後自動實際返原城；永久增員請使用調動。','携行兵糧と貨物は分け、途中の友軍都市で在庫から補給し、待機中も毎日消費します。護送武将は目的都市の定員に含めず、荷下ろし後に出発都市へ実際に帰還します。恒久的な増員は武将移動を使ってください。')}</p>`:`<p>${reason?reason[locale()==='ja'?1:0]:text('暫無可派出的運輸隊。','現在、派遣できる輸送隊はありません。')}</p>`;
   const body=`<div data-domestic-dialog="logistics" data-l10n-native="${locale()}">${bookHint('dispatch_transport')}<p>${text('物資從出發城扣除後計入在途，抵達才入庫；人員與預備兵不會重複計算。保留手動任命的委任官、守軍和必要支出，已在途的補給會扣除目的城需求。','物資は出発都市から差し引いて輸送中に計上し、到着時に入庫します。武将・予備兵は重複計上しません。手動任命の担当官・守備隊・必要経費を残し、輸送中の補給は目的都市の不足分から控除します。')}</p>${rescueControls(state)}${treasureControls(state)}${check('logistics-enabled',text('啟用自動支援前線','前線への自動支援を有効にする'),p.enabled)}${select('logistics-target',text('前線目的城','前線の目的都市'),p.target_city,[[null,text('暫不指定','指定しない')],...cities.map(c=>[c.id,label(cityName(c.id))])])}<p class="small">${text('常駐武將不足時，自動支援可另派永久調任；貨物由押運隊運送，押運完成後返回原城。','常駐武将が不足する場合、自動支援では別途、恒久的な異動を行います。貨物は護送隊が運び、荷下ろし後に出発都市へ戻ります。')}</p><fieldset><legend>${text('本城保留量','出発都市の保持量')}</legend><div class="domestic-input-grid">${['reserve_gold','reserve_grain','reserve_reserves','reserve_officers'].map(key=>number('logistics-'+key,text(...labels[key]),p[key],personFields.includes(key)?100:100000000)).join('')}</div></fieldset><fieldset><legend>${text('目的城目標量','目的都市の目標量')}</legend><div class="domestic-input-grid">${['target_gold','target_grain','target_reserves','target_officers'].map(key=>number('logistics-'+key,text(...labels[key]),p[key],personFields.includes(key)?100:100000000)).join('')}</div></fieldset><fieldset><legend>${text('每隊運輸上限','一隊の輸送上限')}</legend><div class="domestic-input-grid">${['max_gold','max_grain','max_reserves','max_officers'].map(key=>number('logistics-'+key,text(...labels[key]),p[key],personFields.includes(key)?100:100000000,key==='max_officers'?1:0)).join('')}</div></fieldset>${check('logistics-sea',text('允許已知海路（可能有季風與嚴重減員）','既知の海路を許可（季節風・大規模な損耗の可能性）'),p.allow_sea)}${check('logistics-special',text('允許陰平道／子午谷等險道','陰平道・子午谷などの険路を許可'),p.allow_special)}<p class="small">${text('不自動探索未知航路。目的城易主、道路中斷或滿員時，依實際狀態等待或返程。','未知航路は自動探索しません。目的都市の所属変更・経路遮断・定員超過時は、実際の状況に応じて待機または帰還します。')}</p><div class="domestic-preview">${previewBody}${routeControls}${logisticsSummary(view,active.city)}<p class="small">${text('抵達途中：','到着予定：')}${escape(cargoText(state.inbound))} · ${state.inbound?.officers??0}${text('人','人')}</p></div>${feedback()}${convoyList(active.city)}${reports('logistics')}</div>`;
   if(openDialog(text(`前線支援 · ${label(cityName(active.city))}`,`前線支援・${label(cityName(active.city))}`),body,`<button data-cancel>${text('返回戰役','戦役へ戻る')}</button><button id="open-domestic">${text('勢力內政委任','勢力の内政担当')}</button><button id="dispatch-logistics" ${!canWrite()||!bookReady('dispatch_transport')||!state.can_dispatch||!preview?'disabled':''}>${text('依預覽派出','予測内容で派遣')}</button><button id="save-logistics" class="primary" ${!canWrite()?'disabled':''}>${text('儲存支援方針','支援方針を保存')}</button>`)===undefined)return;
   query('#open-domestic').onclick=()=>open(active.city,'domestic');query('#logistics-target').onchange=()=>{p.target_city=query('#logistics-target').value||null;};
   for(const [id,key]of [['logistics-enabled','enabled'],['logistics-sea','allow_sea'],['logistics-special','allow_special']])query('#'+id).onchange=()=>{p[key]=query('#'+id).checked;};
   for(const key of [...moneyFields,...personFields])bindNumber('logistics-'+key,value=>{p[key]=value;},personFields.includes(key)?100:100000000,key==='max_officers'?1:0);
   query('#save-logistics').onclick=()=>submit('set_logistics',{city:active.city,policy:clone(p)});
   let chosen=preview?.route_mode,previewReady=!versioned,chosenGrain=null;
   const routeSelect=query('#convoy-route-mode');
   if(versioned&&routeSelect){
    const display=query('#convoy-route-quote'),dispatchButton=query('#dispatch-logistics');
    const update=async()=>{
     const revision=getView().revision,token=active,mode=routeSelect.value;
     chosen=mode;chosenGrain=null;previewReady=false;dispatchButton.disabled=true;
     display.textContent=text('正在計算後勤…','兵站を計算中…');
     let result=null;
     try{result=await options.routePreview({purpose:'convoy',source:token.city,target:preview.target,
      officers:preview.officers,route_mode:mode,cargo:preview.cargo.grain,reserves:preview.cargo.reserves,revision});}
     catch{/* Invalidate the stale draft. */}
     if(token!==active||!display.isConnected||routeSelect.value!==mode||getView().revision!==revision)return;
     const quote=result?.primary,details=quote?.logistics;
     previewReady=!!details;
     if(!details){display.textContent=text('目前沒有可補給的運輸路線。','現在、補給可能な輸送経路がありません。');return;}
     const path=quote.path.map(city=>label(cityName(city))).join(' → ');
     const capacity=quote.capacity;
     if(capacity){
      const modes={land:text('陸運','陸上輸送'),river:text('河運','河川輸送'),sea:text('海運','海上輸送'),
       mixed:text('水陸混合','水陸混合'),stationary:text('同城','同じ都市')};
      const stages={plain:text('平原','平地'),mountain:text('山地','山地'),desert:text('沙漠','砂漠'),
       river_downstream:text('順流','下り'),river_still:text('靜水','静水'),
       river_upstream:text('逆流','上り'),sea:text('海路','海路')};
      const bottleneck=capacity.bottleneck;
      const section=bottleneck?' · '+text('瓶頸 ','制約区間 ')+label(cityName(bottleneck.source))+' → '+
       label(cityName(bottleneck.target))+' ('+(stages[bottleneck.mode]||bottleneck.mode)+')':'';
      const ratio=capacity.turnover?.throughput_milli;
      const warning=capacity.blocked_reason,translated=reasons[warning],reason=translated?.[locale()==='ja'?1:0];
      chosenGrain=capacity.load_grain;
      previewReady=!warning&&!!(chosenGrain||preview.cargo.gold||preview.cargo.reserves);
      display.textContent=path+' · '+(modes[capacity.mode]||'—')+' · '+text(
       '總糧容量 '+(capacity.physical_capacity??'—')+' · 方針上限 '+capacity.policy_max_grain+' · 獨立口糧 '+capacity.rations+
       ' · 最大貨糧 '+capacity.max_cargo+' · 此次裝載 '+chosenGrain+' · 淨到糧 '+capacity.net_grain+
       ' · 途耗 '+capacity.estimated_loss+' · 去程 '+capacity.outward_days+' 日 · 人員佔用 '+(capacity.turnover?.occupancy_days??'—')+' 日',
       '総積載量 '+(capacity.physical_capacity??'—')+'・方針上限 '+capacity.policy_max_grain+'・携行兵糧 '+capacity.rations+
       '・貨物上限 '+capacity.max_cargo+'・今回積載 '+chosenGrain+'・実着見込み '+capacity.net_grain+
       '・荷損 '+capacity.estimated_loss+'・往路 '+capacity.outward_days+' 日・人員拘束 '+(capacity.turnover?.occupancy_days??'—')+' 日'
      )+(ratio==null?'':' · '+text('每隊日淨到糧 ','隊日あたり到着量 ')+(ratio/1000).toFixed(1))+section+
       (warning?' · '+(reason||text('本路線不符合本次發運條件。','この経路は今回の派遣条件を満たしていません。')):'');
      dispatchButton.disabled=!previewReady||!canWrite()||!bookReady('dispatch_transport')||!state.can_dispatch;
      return;
     }
     const fastest=result.fastest,minimum=result.minimum;
     const weather=details.weather,days=route=>route.logistics.weather?.days??route.days;
     const comparison=[fastest&&text('最快 ','最速 ')+days(fastest)+' '+text('日／粮','日／兵糧')+fastest.logistics.total_grain,
      minimum&&text('最低耗糧 ','最小消費 ')+days(minimum)+' '+text('日／粮','日／兵糧')+minimum.logistics.total_grain].filter(Boolean).join(' · ');
     const outlook=weather?' · '+text(`平時${weather.normal_days}日／按目前天氣${weather.days}日 · 冬季增糧${weather.extra_grain}`,
      `平時${weather.normal_days}日／現在の天候で${weather.days}日・冬季の追加兵糧${weather.extra_grain}`):'';
     display.textContent=path+' · '+quote.distance_km+'km · '+days(quote)+text('日','日')+' · '+text('基礎 ','基本 ')+details.base_grain+
      ' · '+text('後勤 ','追加補給 ')+details.extra_grain+' · '+text('途耗 ','輸送損失 ')+details.cargo_loss+
      ' · '+(details.monsoon_range?text('季風風險下預計送達 ','季節風を考慮した到着見込み ')+details.monsoon_range.low+'–'+details.monsoon_range.high:
       text('預計送達 ','到着見込み ')+details.delivered_grain)+' · '+text('返程 ','帰路 ')+(details.return_grain??'—')+' · '+comparison+outlook;
     dispatchButton.disabled=!canWrite()||!bookReady('dispatch_transport')||!state.can_dispatch;
    };
    routeSelect.onchange=update;
    void update();
   }
   query('#dispatch-logistics').onclick=()=>{const current=row('logistics');if(!canWrite()||!previewReady||!current?.can_dispatch||!current.preview)return;const q=current.preview;
    const route=chosen||q.route_mode;if(!['land','fastest','sea','special','river','minimum_grain'].includes(route))return;
    const cargo=clone(q.cargo);
    if(chosenGrain!==null)cargo.grain=chosenGrain;
    return submit('dispatch_transport',{source:active.city,target:q.target,officers:q.officers,cargo,route_mode:route});};
   bindRescue(state);
   bindTreasure(state);
   i18n?.apply?.();
  }
  async function submit(kind,payload,{treasureContext=null}={}){
   if(treasureContext!==null&&(treasureContext!==treasureIdentity()||active?.treasureContext!==treasureContext))return false;
   if(!canWrite()||!bookReady(kind)||kind==='set_domestic'&&officeConflict(active.draft))return false;const token=active;pending=true;for(const button of dialog.querySelectorAll?.('.dialog-actions button')||[])button.disabled=true;
   if(treasureContext!==null&&query('#dispatch-treasure'))query('#dispatch-treasure').disabled=true;
   const scroll=dialog.scrollTop;
   let success=false;try{success=await command(kind,payload)!==false;}catch{success=false;}finally{pending=false;}
   if(active!==token||!showing()||treasureContext!==null&&treasureContext!==treasureIdentity())return success;
   token.error=!success;token.saved=success;token.savedKind=kind;if(success){const current=row(token.kind);if(current)token.draft=token.kind==='domestic'?domesticDraft(current):{policy:clone(current.policy)};}
   render();dialog.scrollTop=scroll;return success;
  }
  function render(){if(active?.kind==='logistics')renderLogistics();else renderDomestic();}
  function refresh(){if(disposed||!showing()||pending)return;const scroll=dialog.scrollTop;render();dialog.scrollTop=scroll;}
  function open(city,kind='domestic'){
   if(disposed||isBusy()||isPreview())return false;const faction=getView()?.game?.player,source=kind==='domestic'?getView()?.catalog?.domestic?.factions?.[faction]:getView()?.catalog?.[kind]?.cities?.[city];if(!source)return false;
   const anchor=ownedCities().find(c=>c.id===city)?.id||ownedCities()[0]?.id;if(kind==='domestic'&&!anchor)return false;
   active={kind,city:kind==='domestic'?anchor:city,faction,treasureCampaign:treasureCampaign(),treasureContext:treasureIdentity(),draft:kind==='domestic'?domesticDraft(source):{policy:clone(source.policy)}};render();dialog.scrollTop=0;return true;
  }
  doc?.addEventListener?.('game-language-change',refresh);
  return {open,refresh,convoyList,dispose(){disposed=true;active=null;doc?.removeEventListener?.('game-language-change',refresh);}};
 }
 const api=Object.freeze({create,bounded,ref,summary,logisticsSummary});if(typeof module!=='undefined'&&module.exports)module.exports=api;if(root)root.GameDomestic=api;
})(typeof window!=='undefined'?window:globalThis);
