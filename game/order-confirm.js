/* Confirm the actual faction-book price before sending a player command.
 * This overlay never sends a request, changes the campaign or spends a book. */
'use strict';
(function(root){
 const ACTIONS=Object.freeze({
  strategy:['軍議','軍議'],
  recruit:['徵募預備兵','予備兵の徴募'],allocate:['編兵','兵の編制'],
  recruit_officer:['登用武將','武将の登用'],persuade_officer:['勸誘武將','武将の勧誘'],
  staff_recruit:['招募地方文吏','地方文吏の採用'],hire_staff:['錄用地方文吏','地方文吏の採用'],refresh_staff:['刷新文吏候選','文吏候補の入替'],rehire_staff:['復聘文吏','文吏の再雇用'],
  depart:['出陣','出陣'],transfer:['調動武將','武将の移動'],dispatch_transport:['派遣運輸隊','輸送隊の派遣'],
  disaster_batch:['採納救災提案','救災案の採用'],
  field_response:['派員搶修道路','道路の応急復旧'],
  dispatch_road_relief:['派出援糧隊','救援隊の派遣'],
  resupply_march:['補給在途部隊','行軍中の部隊への補給'],transport_treasure:['運送寶物','宝の輸送'],
  search_treasure:['探索寶物','宝の探索'],reward_officer:['賞賜武將','武将への褒美'],sell_treasure:['出售寶物','宝の売却'],
  develop_land:['開墾土地','土地の開墾'],develop_industry:['開發產業','産業の開発'],develop_population:['町開發（人口）','町の開発（人口）'],
  epidemic_response:['防疫','防疫'],relieve_city:['開倉賑濟','避難民の救済'],rebuild_city:['災後重建','震災復興'],expand_granary:['擴建糧倉','穀倉の増築'],develop_town:['整備設施','施設の整備'],treat_officer:['治療武將','武将の治療'],study_officer:['武將進修','武将の学習'],
  trade_grain:['交易兵糧','兵糧の取引'],regional_market_order:['區域市場訂單','地域市場の注文'],strategic_granary_order:['戰略調糧','戦略備蓄の操作'],grain_policy:['官倉輪換','穀物の循環保管'],buy_equipment:['購買裝備','装備の購入'],equip_owned:['更換裝備','装備の変更'],
  transshipment_order:['派出中轉運隊','中継輸送隊の派遣'],infrastructure_order:['派出接駁運隊','積み替え輸送隊の派遣'],
  improve_prevention:['加強防災','防災の強化'],diplomacy:['外交','外交']
 });
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const choose=(locale,tc,ja)=>locale==='ja'?ja:tc;
 function landedPrice(gold,lots,locale){
  const value=(gold/lots).toLocaleString('en-US',{maximumFractionDigits:2});
  return choose(locale,'每百糧到岸價 ','兵糧100あたりの着値 ')+value+' 金';
 }
 function freightText(q,lots,locale){
  const leg=q.shipping?.[lots-1],price=q.rate*lots;
  if(!leg)return '';
  const text=(zh,ja)=>choose(locale,zh,ja);
  return ' · '+text('買方運費 ','買い手の運賃 ')+leg.fee+' 金'+
   (q.direction==='buy'?' · 合計 '+(price+leg.fee)+' 金'+
    (lots>1?' · '+landedPrice(price+leg.fee,lots,locale):''):'')+
   ' · '+leg.days+text(' 日，預計 ',' 日、約 ')+leg.turns+text(' 旬到貨交割',' 旬で引渡し');
 }
 function quote(view,kind,payload={},options={}){
  const amount=options.books?.cost(view,kind,payload);
  if(amount===null||amount===undefined){
   if(ACTIONS[kind])throw Error(choose(options.locale,'命令書費用尚未就緒，請重新載入後再試。','命令書の必要枚数を読み込めません。再読込してください。'));
   return null;
  }
  if(!Number.isSafeInteger(amount)||amount<0||amount>(kind==='disaster_batch'?view.catalog.command_books.maximum:13))throw Error('Invalid command-book confirmation price');
  const locale=options.locale||'zh-Hant',labels=ACTIONS[kind];
  if(amount>0&&!labels)throw Error('Unknown command-book confirmation action');
  const destination=kind==='field_response'?view?.catalog?.map_field?.units?.find(u=>u.kind===payload.kind&&u.unit===payload.unit)?.depot:
   kind==='regional_market_order'?view?.catalog?.regional_market?.orders?.find(row=>row.id===payload.order)?.target:
   kind==='strategic_granary_order'?view?.catalog?.strategic_granary?.orders?.find(row=>row.id===payload.order)?.source:null;
  const cities=view?.game?.cities||{},id=[payload.city,payload.source,destination].find(value=>typeof value==='string'&&Object.hasOwn(cities,value))||null;
  const raw=id?(options.cityName?.(id)||id):choose(locale,'本勢力','自勢力');
  const city=options.translate?.(raw,locale)||raw;
  let action=labels?.[locale==='ja'?1:0]||kind,allocation_count=null,allocation_delta=null;
  if(kind==='disaster_batch'){
   const n=payload.ids.length;
   action=choose(locale,`採納 ${n} 項救災提案`,`救災案を ${n} 件採用`);
  }
  if(kind==='expand_granary'&&payload.work){
   const plan=view.catalog?.facilities?.cities?.[id]?.granary?.safety;
   action=payload.work==='repair'?choose(locale,'修繕官倉','官倉の修繕'):choose(locale,'加固官倉','官倉の補強');
   if(plan)action+=' · '+plan.gold+' 金 · '+(plan.material==='tools'?choose(locale,'工具','工具'):choose(locale,'木材','木材'))+' 1 · '+choose(locale,'人力','人手')+' '+plan.workers;
  }
  if(kind==='refresh_staff'||(kind==='hire_staff'&&payload.from_pool)){
   const staff=view.catalog?.civil_staff,pool=staff?.candidates;
   const p=pool&&[...pool.main,...pool.waiting].find(p=>p.id===payload.candidate);
   if(p)action+=' · '+p.name+' · '+(kind==='refresh_staff'?pool.refresh_gold+choose(locale,' 金，原人選將離開',' 金、元の候補は戻りません'):staff.rules.hire_gold+' 金');
  }
  if(kind==='rehire_staff'){
   const former=view.catalog?.civil_staff?.cities?.[id]?.former?.find(p=>p.id===payload.staff);
   if(former)action+=' · '+former.name+' · '+view.catalog.civil_staff.rules.hire_gold+choose(locale,' 金，下月起領俸',' 金、翌月から俸給支給');
  }
  if(kind==='develop_land'){
   const grazing=view.catalog?.city_development?.cities?.[id]?.grazing;
   if(grazing)action=grazing===100?choose(locale,'開闢牧地','牧草地の整備'):choose(locale,'開發農牧地','農牧地の整備');
  }
  if(kind==='strategy'&&payload.action==='repair_water'){
   const offer=root?.GameStrategy?.workQuote?.(view,payload.project),q=offer?.irrigation?.quote;
   if(q)action=choose(locale,'水利修復 · ','水利復旧・')+choose(locale,...offer.title)+' · '+q.gold+' 金 · '+q.hands+' 人';
  }
  if(kind==='strategy'&&payload.action==='public_work'){
   const offer=root?.GameStrategy?.workQuote?.(view,payload.project);
   if(offer)action=choose(locale,...offer.title)+' · '+offer.gold+' 金 · '+offer.grain+choose(locale,' 糧',' 糧');
  }
  if(kind==='strategy'&&payload.action==='levy'){
   const p=payload.policy,area={city:['本城','この都市'],district:['所屬軍團','所属軍団'],realm:['全勢力領地','全領地']}[payload.scope];
   action=choose(locale,...area)+' · '+choose(locale,'田租 ','田租 ')+p.land+'% · '+choose(locale,'戶調 ','戸調 ')+p.household+'%'+
    (p.service!=null?choose(locale,' · 役額 ',' · 徭役枠 ')+p.service+'%':'')+
    (p.cloth?choose(locale,' · 納帛上限 ',' · 絹納上限 ')+p.cloth:'')+(p.relief?choose(locale,' · 遇災蠲免',' · 災害減免'):'');
  }
  if(kind==='strategy'&&payload.action==='repair_district')action=choose(locale,'城邑修繕 · 三旬 ','普請・3旬 ')+payload.workers+choose(locale,' 人',' 人');
  if(kind==='strategy'&&payload.action==='cancel_repair')action=choose(locale,'撤銷修繕，已付工資不退','普請中止・支払済みの賃金は返金なし');
  if(kind==='strategy'&&payload.action==='census')action=choose(locale,'清查戶籍 · 20 金','戸籍調査・20金');
  if(kind==='strategy'&&payload.action==='edict')action=payload.adopt?choose(locale,'施行賦役政令','賦役令の採用'):choose(locale,'不採用','見送り');
  if(kind==='strategy'&&payload.action==='accept_tax_debt')action=choose(locale,'承接欠民糧','借糧を引き受ける');
  if(kind==='strategy'&&payload.action==='industry'){
   const q=payload.bid;
   const site=payload.op==='develop_site'&&view.catalog?.mineral_sites?.find(m=>m.id===payload.site&&m.city===id);
   if(payload.task==='sail'&&payload.mission==='escort'&&payload.amount!=null&&payload.shipment){
    // The council is read on demand and is absent from the general map view.
    const {target,provisions:use}=payload.shipment;
    const port=options.cityName?.(target)||target;
    action=choose(locale,'裝運 ','積荷 ')+payload.amount+choose(locale,' 糧至 ',' → ')+
      (options.translate?.(port,locale)||port)+choose(locale,' · 船糧 ',' ・船員糧 ')+use+
      choose(locale,' · 共扣 ',' ・合計 ')+(use+payload.amount);
   }else if(site){
    const plan=site.project;
    action=(site.level?choose(locale,'擴建','増築'):['ruined','old'].includes(plan?.kind)?
     choose(locale,'復礦','再開発'):choose(locale,'開設','開設'))+' · '+
      site.name[locale==='ja'?1:0]+' · '+site.next+' 金'+(plan?' · '+plan.workers+' 人 · '+plan.turns*10+' 日 · '+
       choose(locale,'每旬 ','毎旬 ')+plan.grain+choose(locale,' 糧',' 兵糧'):'');
   }else if(payload.op==='city_market'){
    action=choose(locale,'民市出售一批 · 收取 ','市で1組販売・受取 ')+payload.price+' 金';
   }else if(payload.op==='food_landing'){
    const level=view.game.extension.food.cities[id].level;
    action=choose(locale,'擴建漁場','漁場拡張')+' · '+(level+1)*120+' 金 · 20 人';
   }else if(payload.op==='food_slaughter'){
    action=choose(locale,'肉畜出欄 1 頭 · 鮮肉 10 份','家畜1頭を解体・生肉10食');
   }else if(q){
    const cost=q.cash+q.fee+(payload.escort?5:0)-(payload.aid?Math.min(10,Math.floor(q.fee/3)):0);
    action=choose(locale,'商隊 · ','商隊・')+q.amount+choose(locale,' 批 · ',' 組・')+
      ((payload.op==='sell'||payload.direction==='sell')?choose(locale,'收取 ','受取 ')+q.cash:choose(locale,'實付 ','支払 ')+cost)+' 金'+
      (q.units?' ＋ '+q.units+choose(locale,' 批實物',' 組の現物'):'')+' · '+q.days+' 日';
    if(payload.months)action+=' · '+payload.months+choose(locale,
     ' 個月供貨，含本次。每月成功發貨扣一命令書，條件不符跳過當期。','か月、今回から毎月発送。発送ごとに命令書1枚、条件外の月は見送り。');
    if(q.good==='grain'&&payload.op==='buy'){
     const next=view.game.extension?.strategy_council?.industry?.next;
     const stock=view.catalog.strategic_granary?.cities?.[id]?.available??view.game.cities[id]?.grain;
     const left=view.catalog.command_books?.factions?.[view.game.player]?.remaining;
     if(Number.isSafeInteger(next))action+=' · '+choose(locale,'運單','運送票')+' #'+next;
     if(Number.isFinite(stock))action+=choose(locale,' · 到貨可用糧試算 ',' · 到着後の使用可能量 ')+
      stock.toLocaleString('en-US')+' → '+(stock+q.amount*100).toLocaleString('en-US')+choose(locale,'（不計期間收支）','（期間中の増減を除く）');
     if(Number.isInteger(left))action+=choose(locale,' · 命令書 ',' · 命令書 ')+left+' → '+(left-amount);
    }
    if(q.turns)action+=' · '+(payload.escort?Math.ceil(q.days/10):q.turns)+choose(locale,' 旬到貨交割',' 旬で引渡し');
   }else action=choose(locale,'生產與軍需','生産と軍需');
  }
  if(kind==='strategy'&&payload.action==='bond_action'){
   action=root.GameStrategy.bondConfirm(view,payload,locale,options.translate);
  }
  if(kind==='strategy'&&payload.action==='family_change'){
   action=root?.GameStrategy?.familyChange?.(view,payload.pair,payload.op,locale,options.translate)||choose(locale,'家族異動','家族の変更');
  }
  if(kind==='strategy'&&payload.action==='marry'){
   const match=ref=>root?.GameStrategy?.familyCandidate?.(view,ref);
   const person=ref=>{
    const label=match(ref)?.name??options.personName?.(ref)??String(ref);
    return options.translate?.(label,locale)??label;
   };
   const seek=payload.second===null;
   const other=seek?choose(locale,'隨機招親','配偶者探し'):person(payload.second);
   const price=seek?120:(match(payload.second)?.owner??view.game.officers[payload.second]?.faction_id)===view.game.player?40:100;
   const terms=root?.GameStrategy?.marriageTermsFor?.(view);
   const payment=terms?.land?.[payload.city]&&root.GameExchange?.weddingCost(terms.land[payload.city],price,terms);
   action=(payload.secondary?choose(locale,'納妾','側室を迎える'):choose(locale,'婚配','縁組'))+' · '+person(payload.first)+' × '+other+' · '+(payment?.text||price+' 金');
   if(payload.offer)action+=root.GameStrategy.treatyConfirm(view,payload,locale,options.cityName,options.translate);
  }
  if(kind==='strategy'&&payload.action==='buy_oxen'){
   const place=options.cityName?.(payload.source)||payload.source;
   action=choose(locale,'購買耕牛','耕牛の購入')+' · '+(options.translate?.(place,locale)||place)+
    ' · '+payload.amount+' 屯 · '+(payload.unit*payload.amount+(payload.fee||0))+' 金';
   if(payload.days)action+=' · '+choose(locale,'含運費 ','運賃込み ')+payload.fee+' 金 · '+payload.days+' 日';
  }
  if(kind==='strategy'&&payload.action==='open_market'){
   action=choose(locale,'開市 · 雙方各 60 金、命令書一張','互市の開設・双方各60金と命令書一枚')+
    ' · '+(options.cityName?.(payload.source)||payload.source);
  }
  if(kind==='epidemic_response'){
   action=payload.action==='care'?choose(locale,'設醫救治','医療救護'):choose(locale,'封城防疫','都市隔離');
   action+=' · '+view.catalog.map_epidemics.prices[payload.action]+' 金';
  }
  if(kind==='field_response'&&payload.action==='repair')action+=' · '+view.catalog.map_field.price+' 金';
  if(kind==='diplomacy')action=root.GameDiplomacy?.actionName(payload.action,locale)||action;
  if(kind==='diplomacy'&&payload.action==='bargain')action+=' · '+root.GameExchange.confirm(view,payload,locale,options);
  if(kind==='diplomacy'&&payload.action==='truce')action+=' · 300 金';
  if(kind==='diplomacy'&&payload.action==='trade'){
   const partner=view.catalog.diplomacy.targets.find(t=>t.id===payload.target);
   const quote=partner?.trade?.find(q=>q.city===id&&q.partner_city===payload.partner_city&&
    q.resource===payload.resource&&q.direction===payload.direction&&q.rate===payload.rate);
   if(!quote||!Number.isSafeInteger(payload.batches)||payload.batches<1||payload.batches>quote.maximum)throw Error(choose(locale,'報價已變更，請重新確認。','提示価格が変わりました。再度確認してください。'));
   const leg=quote.shipping?.[payload.batches-1];
   if(leg&&(!payload.shipping||['fee','turns','days'].some(k=>leg[k]!==payload.shipping[k])||
      JSON.stringify(leg.route)!==JSON.stringify(payload.shipping.route)))
    throw Error(choose(locale,'運費或路線已變更，請重新查價。','運賃か経路が変わりました。再度見積もってください。'));
   const market=options.cityName?.(quote.partner_city)||quote.partner_city;
   const side=quote.direction==='buy'?choose(locale,'買入','購入'):choose(locale,'賣出','売却');
   const item=quote.resource==='grain'?'兵糧':choose(locale,'寶物','宝');
   action=`${options.translate?.(market,locale)||market} · ${side}${item} ${quote.size*payload.batches} ／ ${quote.rate*payload.batches} 金`+freightText(quote,payload.batches,locale);
  }
  if(kind==='allocate'&&Array.isArray(payload.allocations)){
   allocation_count=payload.allocations.length;
   allocation_delta=payload.allocations.reduce((sum,row)=>sum+row.troops-(view.game.officers?.[row.officer]?.troops??0),0);
   action=choose(locale,`整批編兵${allocation_count}名（兵力淨增減${allocation_delta}）`,`武将${allocation_count}人を一括編制（兵力の増減${allocation_delta}）`);
  }
  return{kind,amount,city_id:id,city,action,allocation_count,allocation_delta,message:choose(locale,
   `將消耗${amount}張命令書，在「${city}」執行「${action}」。是否確定？`,
   `命令書${amount}枚を使い、「${city}」で「${action}」を実行します。よろしいですか？`)};
 }
 function create({document:doc,books,getView,cityName,personName,i18n,onSound=()=>{}}){
  const dialog=doc?.getElementById('order-confirm-dialog');
  let pending=null,disposed=false;
  const priced=(view,kind,payload,locale)=>quote(view,kind,payload,{books,cityName,personName,locale,translate:(value,language)=>i18n?.t?.(value,language)||value});
  const identity=view=>JSON.stringify([view?.revision,view?.catalog?.scenario_id,view?.game?.turn,view?.game?.player]);
  function finish(accepted){
   const current=pending;if(!current)return;
   pending=null;
   let valid=false;
   try{const view=getView(),fresh=priced(view,current.kind,current.payload,i18n?.locale);valid=accepted&&identity(view)===current.identity&&fresh?.amount===current.amount&&fresh?.city_id===current.city;}catch{}
   if(dialog?.open)dialog.close();
   try{if(current.focus?.isConnected!==false)current.focus?.focus?.({preventScroll:true});}catch{}
   try{onSound(valid?'confirm':'cancel');}catch{}
   current.resolve(!!valid);
  }
  function cancel(event){event?.preventDefault?.();finish(false);}
  function closed(){if(!dialog.open)finish(false);}
  function hidden(){if(doc.visibilityState==='hidden')finish(false);}
  dialog?.addEventListener('cancel',cancel);
  dialog?.addEventListener('close',closed);
  doc?.addEventListener('visibilitychange',hidden);
  function ask(kind,payload={}){
   if(disposed||pending)return Promise.resolve(false);
   const view=getView(),price=priced(view,kind,payload,i18n?.locale);
   if(!price||price.amount===0)return Promise.resolve(true);
   if(!dialog?.showModal)throw Error(choose(i18n?.locale,'無法開啟命令書確認，請重新載入遊戲。','命令書の確認を開けません。ゲームを再読込してください。'));
   const copied=JSON.parse(JSON.stringify(payload)),locale=i18n?.locale||'zh-Hant';
   const both=(tc,ja)=>['zh-Hant','ja'].map(language=>`<span data-locale-only="${language}" data-l10n-native="${language}"${locale===language?'':' hidden'}>${escape(choose(language,tc,ja))}</span>`).join('');
   const tc=priced(view,kind,copied,'zh-Hant'),ja=priced(view,kind,copied,'ja');
   dialog.innerHTML=`<div class="dialog-heading"><h2 id="order-confirm-title">${both('確認命令','命令の確認')}</h2><label class="language-picker">${both('語言','言語')}<select id="order-confirm-language" data-language-picker aria-label="語言 / 言語"><option value="zh-Hant">繁體中文</option><option value="ja">日本語</option></select></label></div><p id="order-confirm-message">${both(tc.message,ja.message)}</p><p class="small">${both('取消不會消耗命令書或資源。','取消しても命令書や資源は消費しません。')}</p><div class="dialog-actions"><button type="button" id="order-confirm-cancel">${both('取消','取消')}</button><button type="button" id="order-confirm-accept" class="primary">${both('確定執行','実行する')}</button></div>`;
   dialog.dataset.commandBookKind=kind;dialog.dataset.commandBookCost=String(price.amount);
   return new Promise(resolve=>{
    pending={resolve,kind,payload:copied,amount:price.amount,city:price.city_id,identity:identity(view),focus:doc.activeElement};
    dialog.querySelector('#order-confirm-cancel').onclick=()=>finish(false);
    dialog.querySelector('#order-confirm-accept').onclick=()=>finish(true);
    try{dialog.showModal();i18n?.apply?.();dialog.querySelector('#order-confirm-accept').focus();}
    catch(error){finish(false);throw error;}
   });
  }
  return{ask,cancel:()=>finish(false),get pending(){return!!pending;},dispose(){finish(false);disposed=true;dialog?.removeEventListener('cancel',cancel);dialog?.removeEventListener('close',closed);doc?.removeEventListener('visibilitychange',hidden);}};
 }
 const api=Object.freeze({ACTIONS,quote,create,freightText,landedPrice});
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameOrderConfirmation=api;
})(typeof window==='object'?window:globalThis);
