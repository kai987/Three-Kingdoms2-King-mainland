/* Player diplomacy controls. Eligibility and all effects are supplied by the campaign. */
'use strict';
(function(root){
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const stages={
  intimate:['親密','親密'],friendly:['友好','友好'],normal:['平常','平常'],
  discord:['不和','不和'],hostile:['險惡','険悪'],hateful:['敵視','敵視']
 };
 const actions={
  goodwill:{name:['親善','親善'],note:['派使節送出資金、兵糧或寶物，改善兩勢力的外交感情。','使者が資金・兵糧・宝を贈り、両勢力の外交感情を改善します。']},
  bargain:{name:['綜合交涉','一括交渉'],note:['割城時，府庫、存糧與預備兵隨城移交，武將及所部撤往保留城。割讓交割城時由其餘城池接替。轉仕武將不帶兵。','割譲時に金・備蓄・予備兵も移り、武将と部隊は残る都市へ退きます。受渡都市を割譲すると他の都市で決済します。移籍武将は兵を残します。']},
  trade:{name:['友好貿易','友好交易'],note:['平常（普通，50）以上且商路暢通時可即時交割。每對勢力每旬首次成交感情 +1。對方會保留口糧與軍需，只列出有供需的報價。','普通（50）以上で交易路があれば即時に決済します。両勢力間で毎旬初回の取引は外交感情 +1。相手の食糧・軍需の備蓄を除き、取引可能な条件だけを表示します。']},
  commerce:{modern:true,name:['通商協定','通商協定'],note:['近三旬曾交易且感情達 50，簽約 12 旬。每批買糧少付 1 金，買寶少付 5 金，每旬首次成交感情改為 +2。','直近3旬に取引があり、外交感情50以上で12旬の協定を結びます。購入時に兵糧は1口につき金1、宝は金5引き。毎旬初回の取引は外交感情 +2。']},
  truce:{modern:true,name:['停戰','停戦'],note:['感情低於 50、無在途進攻或攻勢預警時，派出城付給對方 300 金。停戰 6 旬，每月感情 +5，最多回升至 50。','外交感情50未満で進軍・攻勢予告がない時、派遣元が相手に金300を支払い6旬停戦します。毎月の外交感情 +5、上限50。']},
  passage:{modern:true,name:['借道','通行許可'],note:['感情達 60 可互相借道 12 旬，不提供同盟保護。','外交感情60以上で12旬の相互通行を認めます。同盟による保護はありません。']},
  renounce:{modern:true,name:['解盟','同盟破棄'],note:['只可解除一般同盟。同時終止雙邊協定，對方感情 −40，其他勢力 −5。','通常の同盟と二国間の協定を解除します。相手との外交感情 −40、その他の勢力とは −5。']},
  alliance:{name:['同盟','同盟'],note:['外交感情須達平常。盟友互不攻擊，部隊可通過同盟領地。','外交感情が平常以上で締結できます。同盟中は互いに攻撃せず、同盟領を通過できます。']},
  return_captives:{name:['歸還俘虜','捕虜返還'],note:['請對方交還被俘的本勢力武將。','相手勢力に捕らわれた自勢力の武将の返還を求めます。']},
  request_attack:{name:['請求攻擊','攻撃要請'],note:['可請求友好以上的同盟勢力攻打第三方據點，部隊按行軍規則出陣。','友好以上の同盟勢力に第三勢力の拠点への攻撃を要請します。部隊は行軍ルールに従って出陣します。']},
  request_grain:{name:['請求糧援','食糧援助要請'],note:['本方無法及時補足缺口時，可向盟友請求兩個月的用糧。前三次有餘糧便會答應，第四次起還需要至少友好關係。','自勢力で不足を補えない場合、同盟勢力に2か月分の食糧を要請できます。3回目までは余剰があれば受諾され、4回目以降は友好以上が必要です。']},
  surrender:{name:['勸告投降','降伏勧告'],note:['勸告對方勢力投降。外交感情、雙方國力及戰局會影響結果。','相手勢力に降伏を勧めます。外交感情、両勢力の国力と戦況が結果に影響します。']}
 };
 const resources={gold:['資金','資金'],grain:['兵糧','兵糧'],treasure:['寶物','宝']};
 const actionName=(id,locale)=>Object.hasOwn(actions,id)?actions[id].name[locale==='ja'?1:0]:null;
 const same=(a,b)=>String(a)===String(b);
 const find=(rows,id)=>rows.find(row=>same(row.id,id));
 const bounded=(value,maximum,minimum=0)=>{
  const n=Number(value);
  return Math.max(minimum,Math.min(maximum,Number.isFinite(n)?Math.trunc(n):minimum));
 };

 function create(options={}){
  const doc=options.document||root.document,dialog=options.dialog||doc?.querySelector?.('#dialog');
  const {getView,openDialog,command}=options;
  const cityName=options.cityName||(id=>id),isBusy=options.isBusy||(()=>false),isPreview=options.isPreview||(()=>false);
  const i18n=options.i18n||root.GameI18n,books=options.commandBooks||root.GameCommandBooks;
  const locale=()=>i18n?.locale==='ja'?'ja':'zh-Hant',text=(tc,ja)=>locale()==='ja'?ja:tc;
  const translate=value=>i18n?.t?.(String(value??''),locale())??String(value??'');
  const factionName=options.factionName||(id=>{
   const row=getView()?.catalog?.factions?.find(f=>f.id===id);
   return row?.display_name||row?.name||id;
  });
  const data=()=>getView()?.catalog?.diplomacy;
  const query=id=>dialog?.querySelector?.('#'+id);
  const validCampaign=()=>{
   const player=getView()?.game?.player;
   return !!player&&player!=='observer'&&!isPreview()&&getView()?.game?.phase==='city'&&
    Array.isArray(data()?.cities)&&Array.isArray(data()?.targets);
  };
  const identity=()=>JSON.stringify([getView()?.catalog?.scenario_id,getView()?.game?.seed,getView()?.game?.player]);
  let active=null,pending=false,agreement=null;
  const showing=()=>!!active&&dialog?.open===true&&!!dialog.querySelector('[data-diplomacy-dialog]');
  const canOpen=()=>validCampaign()&&!isBusy();
  const unavailable=()=>text('目前不符合此項外交指令的條件。','現在はこの外交指令の条件を満たしていません。');
  const field=(id,caption,value,choices)=>`<label class="field" for="${id}">${escape(caption)}<select id="${id}" ${choices.length?'':'disabled'}>${choices.length?choices.map(([key,title])=>`<option value="${escape(key)}" ${same(key,value)?'selected':''}>${escape(title)}</option>`).join(''):'<option value="">—</option>'}</select></label>`;
  const number=(id,caption,value,min,max)=>`<label class="field" for="${id}">${escape(caption)}<input id="${id}" type="number" inputmode="numeric" min="${min}" max="${max}" step="1" value="${value}" ${max<min?'disabled':''}></label>`;
  const modern=()=>data()?.version===2;
  const stage=target=>target.stage==='normal'&&modern()?text('普通','普通'):
   Object.hasOwn(stages,target.stage)?text(...stages[target.stage]):'—';
  const alliance=target=>!target.alliance?text('無','なし'):target.alliance.defensive?
   text('共同防禦同盟','共同防衛同盟'):target.alliance.historical?
   text('史實同盟','史実同盟'):text(`剩餘 ${target.alliance.turns} 旬`,`残り ${target.alliance.turns} 旬`);
  const envoyLabel=envoy=>`${translate(envoy.name)} · 知 ${envoy.intellect}${envoy.politics==null?'':' · 政 '+envoy.politics} · ${text('德','徳')} ${envoy.virtue}`;
  const native=value=>`<span data-l10n-native="${locale()}">${escape(value)}</span>`;
  const dealName=q=>text(q.direction==='buy'?'買入':'賣出',q.direction==='buy'?'購入':'売却')+' · '+text(...resources[q.resource]);
  const dealKey=q=>[q.direction,q.resource].join('-');
  function tradeSummary(q,lots){
   const amount=q.size*lots,price=q.rate*lots;
   const freight=q.shipping?root.GameOrderConfirmation.freightText(q,lots,locale()):'';
   return `${translate(cityName(q.partner_city))} · ${dealName(q)} ${amount.toLocaleString(locale())} ／ ${price.toLocaleString(locale())} 金${freight}`;
  }
  const stock=(c,key)=>c.available?.[key]??c.limits?.[key]??0;
  function sourceName(c,draft){
   const name=translate(cityName(c.id)),key=draft.resource;
   if(draft.action!=='goodwill')return name;
   return name+' · '+text(...resources[key])+' '+stock(c,key).toLocaleString(locale());
  }
  function selection(){
   const current=data(),draft=active.draft;
   const trading=draft.action==='trade';
   const partners=draft.action==='bargain'?current.targets.filter(t=>t.actions.bargain):trading?current.targets.filter(t=>t.trade?.length):current.targets;
   const target=find(partners,draft.target)||partners.find(t=>t.trade?.some(q=>q.city===draft.city))||partners[0];
   const cities=trading?current.cities.filter(c=>target?.trade.some(q=>q.city===c.id)):
    draft.action==='goodwill'?[...current.cities].sort((a,b)=>stock(b,draft.resource)-stock(a,draft.resource)):current.cities;
   const city=find(cities,draft.city)||cities[0];
   const offers=trading?(target?.trade||[]).filter(q=>q.city===city?.id):[];
   const deals=new Map(offers.map(q=>[dealKey(q),dealName(q)]));
   if(!deals.has(draft.deal))draft.deal=deals.keys().next().value;
   const markets=offers.filter(q=>dealKey(q)===draft.deal).sort((a,b)=>
    (a.direction==='buy'?a.rate+(a.shipping?.[0].fee||0)-b.rate-(b.shipping?.[0].fee||0):b.rate-a.rate)||b.maximum-a.maximum);
   const quote=markets.find(q=>q.partner_city===draft.market)||markets[0];
   draft.market=quote?.partner_city;
   const envoys=[...(city?.envoys||[])].sort((a,b)=>
    (b.intellect+b.virtue+2*(b.politics??0))-(a.intellect+a.virtue+2*(a.politics??0))||b.virtue-a.virtue);
   const envoy=find(envoys,draft.envoy)||envoys[0];
   const captives=target?.captives||[],prisoner=find(captives,draft.prisoner)||captives[0];
   const attackCities=target?.attack_cities||[];
   const attackCity=attackCities.includes(draft.attack_city)?draft.attack_city:attackCities[0];
   const aidCities=Object.values(current.grain_relief||{}).filter(row=>row.amount>0);
   const aidCity=find(aidCities,draft.aid_city)||aidCities[0];
   Object.assign(draft,{city:city?.id,target:target?.id,envoy:envoy?.id,prisoner:prisoner?.id,attack_city:attackCity,aid_city:aidCity?.id});
   const maximum=city?.limits?.[draft.resource]??0;
   const minimum=target?.gift_minimums?.[draft.resource]??1;
   const route=target?.goodwill_routes?.[city?.id];
   return {current,draft,city,target,partners,cities,deals,markets,quote,envoys,envoy,captives,prisoner,attackCities,attackCity,aidCities,aidCity,maximum,minimum,route};
  }
  function payload(row){
   const {current,draft,city,target,envoy,prisoner,attackCity,aidCity,maximum,minimum,route}=row;
   if(!city||!target||!envoy||!current.can_command||target.actions?.[draft.action]!==true)return null;
   const commandData={action:draft.action,city:city.id,envoy:envoy.id,target:target.id};
   switch(draft.action){
    case 'bargain':{
     const terms=agreement?.();
     return terms?{...commandData,...terms}:null;
    }
    case 'goodwill':{
     const amount=bounded(draft.amount,maximum);
     return amount>=minimum&&(!modern()||route)?{...commandData,resource:draft.resource,amount}:null;
    }
    case 'trade':{
     const q=row.quote,batches=Number(draft.lots);
     if(!q||!Number.isSafeInteger(batches)||batches<1||batches>q.maximum)return null;
     return {...commandData,resource:q.resource,direction:q.direction,partner_city:q.partner_city,rate:q.rate,batches,...(q.shipping?{shipping:q.shipping[batches-1]}:{})};
    }
    case 'truce':return city.can_pay_truce===false||target.rates?.truce===0?null:commandData;
    case 'commerce':case 'passage':case 'renounce':return commandData;
    case 'alliance':return {...commandData,duration:bounded(draft.duration,current.max_turns,1)};
    case 'return_captives':return prisoner?{...commandData,prisoner:prisoner.id}:null;
    case 'request_attack':return attackCity?{...commandData,attack_city:attackCity}:null;
    case 'request_grain':return aidCity?{...commandData,aid_city:aidCity.id}:null;
    case 'surrender':return commandData;
    default:return null;
   }
  }
  function usable(row){
   return canOpen()&&!pending&&active.identity===identity()&&books?.can(getView(),'diplomacy')===true&&!!payload(row);
  }
  const sentiment=t=>stage(t)+(Number.isInteger(t.score)?' '+t.score:'');
  const terms=t=>[...(t.conflict?[text('交戰','交戦')]:[]),
   ...Object.entries(t.agreements||{}).map(([k,n])=>actionName(k,locale())+' '+n+' 旬'),
   ...(t.recent_trade?[text('近期往來','取引あり')]:[])].join(' · ')||'—';
  function diplomacyMap(targets){
   const v=getView(),rows=new Map(targets.map(t=>[t.id,t]));
   const colors=['#e6b849','#6cc3ff','#56cf95','#d5cbbb','#ff9851','#ff575d'];
   const labels=[text('我方','自勢力'),text('同盟','同盟'),text('友好以上','友好以上'),text('普通','普通'),text('不和以下','不和以下'),text('交戰','交戦')];
   const points=[];
   for(const c of v.catalog.cities||[]){
    const owner=v.game.cities[c.id]?.owner,t=rows.get(owner),own=owner===v.game.player;
    if(!own&&!t)continue;
    const pos=options.cityPoint?.(c)||c.position;
    if(!pos?.every(Number.isFinite))continue;
    const group=own?0:t.conflict?5:t.alliance?1:t.score>=70?2:t.score>=50?3:4;
    points.push({pos,group,selected:owner===active.draft.target,label:translate(cityName(c.id))+' · '+translate(factionName(owner))+(t?' · '+sentiment(t):'')});
   }
   if(!points.length)return '';
   const xs=points.map(p=>p.pos[0]),ys=points.map(p=>p.pos[1]);
   const x=Math.min(...xs),y=Math.min(...ys),w=Math.max(1,Math.max(...xs)-x),h=Math.max(1,Math.max(...ys)-y);
   const r=Math.max(w,h)/115,pad=r*3;
   const terrain=doc?.querySelector?.('#world-map > image');
   const backdrop=terrain?`<image opacity=".48" ${['href','x','y','width','height'].map(k=>`${k}="${escape(terrain.getAttribute(k))}"`).join(' ')}/>`:'';
   const focus=points.filter(p=>p.selected).map(({pos})=>`<circle cx="${pos[0]}" cy="${pos[1]}" r="${2*r}" fill="none" stroke="white" stroke-width="${.42*r}"/>`).join('');
   return `<figure class="diplomacy-map"><svg role="img" aria-label="${text('各城外交關係','都市別の外交関係')}" viewBox="${x-pad} ${y-pad} ${w+pad*2} ${h+pad*2}">
    ${backdrop}${focus}${points.sort((a,b)=>b.group-a.group).map(({pos,group,label})=>`<circle cx="${pos[0]}" cy="${pos[1]}" r="${group===0?r*1.45:r}" fill="${colors[group]}" stroke="#172936" stroke-width="${r/4}"><title>${escape(label)}</title></circle>`).join('')}
   </svg><figcaption><span>◎ ${escape(translate(factionName(active.draft.target)))}</span>${labels.map((v,i)=>`<span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="5" fill="${colors[i]}"/></svg>${v}</span>`).join('')}</figcaption></figure>`;
  }
  function relations(targets){
   if(!targets.length)return `<p>${text('目前沒有可交涉的其他勢力。','現在は交渉できる他勢力がありません。')}</p>`;
   return `<details data-diplomacy-relations><summary>${text('查看各勢力的外交感情','各勢力との外交感情を確認')}</summary>
   ${diplomacyMap(targets)}
   <div class="diplomacy-relations-scroll"><table><thead><tr><th scope="col">${text('勢力','勢力')}</th><th scope="col">${text('外交感情','外交感情')}</th><th scope="col">${text('同盟','同盟')}</th><th scope="col">${text('往來與協定','交流と協定')}</th></tr></thead>
   <tbody>${targets.map(target=>`<tr><th scope="row">${escape(translate(factionName(target.id)))}</th><td>${escape(sentiment(target))}</td><td>${escape(alliance(target))}</td><td>${escape(terms(target))}</td></tr>`).join('')}</tbody></table></div></details>`;
  }
  function extra(row){
   const {current,draft,target,captives,prisoner,attackCities,attackCity,aidCities,aidCity,maximum,minimum,route}=row;
   switch(draft.action){
    case 'goodwill':{
     const journey=route
      ? text(`預計 ${route.days} 日抵達 ${translate(cityName(route.city))}。使節完成任務前不可再下令。`,
             `${translate(cityName(route.city))}まで約${route.days}日。任務完了まで使者に命令できません。`)
      : text('目前沒有可用的使節路線。','現在使える使者の経路がありません。');
     const factor=target?.gift_factor??1;
     const terms=factor>1?text(`此關係下禮品標準為 ${factor} 倍，至少需 ${minimum}。`,
                            `この関係では贈り物の基準が${factor}倍となり、最低${minimum}が必要です。`):'';
     return `<div class="diplomacy-fields">${field('diplomacy-resource',text('贈禮種類','贈り物の種類'),draft.resource,Object.entries(resources).map(([id,name])=>[id,text(...name)]))}
      ${number('diplomacy-amount',text(`贈禮數量（最多 ${maximum}）`,`贈る量（最大 ${maximum}）`),bounded(draft.amount,maximum,minimum),minimum,maximum)}</div>`+
      (modern()?`<p class="small" data-goodwill-journey>${escape(journey)} ${escape(terms)}</p>`:'');
    }
    case 'trade':{
     const q=row.quote;
     if(!q)return `<p role="status" class="trade-empty">${text('目前沒有可成交的報價。可先以親善改善關係，並確認使節、資金、庫存與通路。','現在取引できる相手がいません。親善で関係を改善し、使者・資金・在庫・経路を確認してください。')}</p>`;
     const lots=Number(draft.lots);
     return `<div class="diplomacy-fields trade-fields">
      ${field('diplomacy-deal',text('交易項目','取引内容'),draft.deal,[...row.deals])}
      ${field('diplomacy-market',text('對方城池 · 單價','相手の都市・単価'),draft.market,row.markets.map(m=>[m.partner_city,`${translate(cityName(m.partner_city))} · ${m.rate} 金`]))}
      ${number('diplomacy-lots',text(`批數（最多 ${q.maximum}）`,`口数（最大 ${q.maximum}）`),Number.isSafeInteger(lots)?lots:1,1,q.maximum)}
      <p class="trade-unit">${text('每批','1口')}　${text(...resources[q.resource])} ${q.size} ／ ${q.rate} 金</p>
     </div>`;
    }
    case 'alliance':
     return number('diplomacy-duration',text(`同盟期間（最多 ${current.max_turns} 旬／24 個月）`,`同盟期間（最大 ${current.max_turns} 旬／24か月）`),
      bounded(draft.duration,current.max_turns,1),1,current.max_turns);
    case 'return_captives':
     return field('diplomacy-prisoner',text('請求歸還的武將','返還を求める武将'),prisoner?.id,captives.map(row=>[row.id,translate(row.name)]));
    case 'request_attack':
     return field('diplomacy-attack-city',text('請求攻擊的城池','攻撃を要請する都市'),attackCity,attackCities.map(id=>[id,translate(cityName(id))]));
    case 'request_grain':{
     const number=target?.grain_request_number;
     return field('diplomacy-aid-city',text('受援城池','援助先の都市'),aidCity?.id,
       aidCities.map(city=>[city.id,`${translate(cityName(city.id))} · ${text('糧','食糧')} ${city.amount}`]))
       + (number&&target?.actions?.request_grain?`<p class="small">${text(`向此盟友第 ${number} 次求援`,`この同盟勢力への要請は ${number} 回目`)}${number>3&&!target.grain_request_friendly?text(' · 目前關係低於友好',' · 現在の関係は友好未満'):''}</p>`:'');
    }
    default:return '';
   }
  }
  function pendingEnvoys(rows){
   if(!rows?.length)return '';
   return `<section data-diplomacy-envoys><h3>${text('在途使節','派遣中の使者')}</h3><ul>${rows.map(row=>{
    const remaining=row.remaining>0?text(`約 ${row.remaining} 旬`,`あと約${row.remaining}旬`):
     text('等候接見','面会待ち');
    return `<li>${escape(translate(row.name))} · ${escape(translate(cityName(row.source)))} → ${escape(translate(cityName(row.destination)))} · ${escape(remaining)}</li>`;
   }).join('')}</ul></section>`;
  }
  // Deterministic acceptance is distinct from permission to send a proposal.
  // The exchange editor computes its own live rate from both parties' offers.
  function forecast(row){
   const {draft,target,envoy,attackCity,aidCity}=row,action=draft.action;
   const label=text('預計成功率','成功率の見込');
   const order=payload(row);
   let value=envoy?.chances?.[target?.score]?.[action]??target?.rates?.[action];
   let note='';
   if(!order||books?.can(getView(),'diplomacy')!==true){
    value=0;
    note=text('目前無法執行','現在は実行できません');
   }else if(action==='goodwill'){
    if(order.amount>target.gift_room?.[order.resource])value=0;
    if(modern())note=text('抵達時依外交感情、禮品及庫容重新判定','到着時の外交感情・贈り物・倉庫の空きで再判定');
   }else if(action==='request_attack')value=value?.[attackCity];
   else if(action==='request_grain')value=value?.[aidCity.id];
   if(value===0&&!note)note=text('依目前條件將遭拒絕','現在の条件では拒否されます');
   const rate=Number.isFinite(value)?value+'%':'—';
   return {value,html:label+' <strong>'+rate+'</strong>'+(note?' · '+note:'')};
  }
  function tint(out,value){
   const number=out?.querySelector?.('strong');
   if(number)number.style.color=root.GameExchange.rateColor(value);
  }
  function updateForecast(row){
   query('diplomacy-submit').disabled=!usable(row);
   const out=query('diplomacy-chance');
   if(out){
    const estimate=forecast(row);
    out.innerHTML=estimate.html;
    tint(out,estimate.value);
   }
  }
  function render(){
   if(!active||!validCampaign()||active.identity!==identity())return;
   const hadDialog=showing();
   const focused=hadDialog?doc?.activeElement?.id:null,scroll=hadDialog?dialog.scrollTop:0;
   const relationsOpen=hadDialog&&dialog.querySelector('[data-diplomacy-relations]')?.open;
   const row=selection(),{current,draft,city,target,envoys,envoy}=row;
   // On target, resource or city changes, use the same bounded amount
   // for the field, the live forecast and the submitted order.
   if(draft.action==='goodwill')draft.amount=bounded(draft.amount,row.maximum,row.minimum);
   agreement=null;
   const exchange=draft.action==='bargain'&&target&&envoy&&current.exchange;
   const action=actions[draft.action],allowed=target?.actions?.[draft.action]===true;
   const note=modern()&&draft.action==='alliance'
    ?text('外交感情須達普通。盟友互不攻擊，部隊可通過同盟領地。',
          '外交感情が普通以上で締結できます。同盟中は互いに攻撃せず、同盟領を通過できます。')
    :draft.action==='trade'&&getView()?.game?.extension?.grain_delivery===2?
     text('糧食由買方預付貨款與運費，抵達後賣方收款。寶物即時交割。','兵糧は買い手が代金と運賃を前払いし、到着後に売り手が代金を受け取ります。宝は即時決済です。')
    :text(...action.note);
   const feedback=active.receipt?(active.receipt.shipping?text('已發運　','発送済み　'):text('成交　','成立　'))+tradeSummary(active.receipt,active.receipt.batches):active.result==='sent'?text('使節已出發，抵達後結算親善。','使者を派遣しました。到着後に親善を処理します。'):
    active.result==='done'?text('外交指令已執行。詳情請查看戰報。','外交指令を実行しました。詳しい結果は報告を確認してください。'):
    active.result==='blocked'?text('外交指令未執行。','外交指令は実行されませんでした。'):'';
   const estimate=exchange?null:forecast(row);
   const body=`<section data-diplomacy-dialog data-l10n-native="${locale()}">
    ${relations(current.targets)}
    ${pendingEnvoys(current.envoys)}
    ${target?`<p class="small" data-diplomacy-stage="${escape(target.stage)}">${text('外交感情','外交感情')} · <strong>${escape(sentiment(target))}</strong>　${text('同盟','同盟')} · ${escape(alliance(target))}　${escape(terms(target))}</p>`:''}
    <div class="diplomacy-fields">
     ${field('diplomacy-target',text('交涉勢力','交渉相手'),target?.id,row.partners.map(t=>[t.id,translate(factionName(t.id))+' · '+sentiment(t)]))}
     ${field('diplomacy-action',text('外交指令','外交指令'),draft.action,Object.entries(actions).filter(([key,item])=>(key!=='bargain'||(current.exchange&&root.GameExchange))&&(!item.modern||modern())).map(([id,item])=>[id,text(...item.name)]))}
     ${field('diplomacy-city',text('派出城池','派遣元の都市'),city?.id,row.cities.map(c=>[c.id,sourceName(c,draft)]))}
     ${field('diplomacy-envoy',text('使節武將','使者の武将'),envoy?.id,envoys.map(row=>[row.id,envoyLabel(row)]))}
    </div>
    ${exchange?'<div data-exchange></div>':extra(row)}
    ${exchange?'':`<p id="diplomacy-chance" data-negotiation-chance aria-live="polite">${estimate.html}</p>`}
    <p class="small">${escape(note)}</p>
    ${!allowed&&target?`<p class="small" role="status">${unavailable()}</p>`:''}
    ${!envoy&&city?`<p class="small" role="status">${text('這座城池目前沒有可派出的使節。','この都市には派遣できる使者がいません。')}</p>`:''}
    ${books?.html(getView(),{kind:'diplomacy',locale:locale()})||''}
    ${feedback?`<p class="small" role="status">${escape(feedback)}</p>`:''}
   </section>`;
   const total=exchange?'<output id="exchange-rate" aria-live="polite"></output>':row.quote?`<output id="trade-total" data-l10n-native="${locale()}" for="diplomacy-lots" aria-live="polite">${escape(tradeSummary(row.quote,Number(draft.lots)))}</output>`:'';
   const wedding=options.openMarriage&&city&&!isPreview()?'<button type="button" id="diplomacy-marriage">'+native(text('外交聯姻','外交婚'))+'</button>':'';
   openDialog('外交',body,`${total}${wedding}<button type="button" data-cancel>${native(text('關閉','閉じる'))}</button><button type="button" id="diplomacy-submit" class="primary" ${usable(row)?'':'disabled'}>${native(text(...action.name))}</button>`);
   if(!showing())return;
   if(estimate)tint(query('diplomacy-chance'),estimate.value);
   const marriage=query('diplomacy-marriage');
   if(marriage)marriage.onclick=()=>{if(!isBusy()&&!isPreview()){dialog.close();options.openMarriage(city.id);}};
   const relationsElement=dialog.querySelector('[data-diplomacy-relations]');
   if(relationsElement)relationsElement.open=!!relationsOpen;
   for(const [id,key] of [['target','target'],['action','action'],['city','city'],['envoy','envoy'],['resource','resource'],['prisoner','prisoner'],['attack-city','attack_city'],['aid-city','aid_city'],['market','market'],['deal','deal']]){
    const input=query('diplomacy-'+id);
    if(input)input.onchange=()=>{
     draft[key]=input.value;
     if(key==='resource'||(key==='action'&&draft.action==='goodwill'))draft.city=null;
     if(key!=='envoy')draft.lots=1;
     if(key==='deal'||key==='target'||key==='city')draft.market=null;
     active.result=active.receipt=null;
     render();
    };
   }
   for(const [key,min,max] of [['amount',row.minimum,row.maximum],['duration',1,current.max_turns]]){
    const input=query('diplomacy-'+key);
    if(!input)continue;
    input.oninput=()=>{
     if(Number(input.value)>max)input.value=String(max);
     draft[key]=input.value;
     updateForecast(selection());
    };
    input.onblur=()=>{draft[key]=bounded(input.value,max,min);input.value=String(draft[key]);updateForecast(selection());};
   }
   const lots=query('diplomacy-lots');
   if(lots)lots.oninput=()=>{
    draft.lots=lots.value;
    const valid=payload(row);
    query('trade-total').textContent=valid?tradeSummary(row.quote,valid.batches):
     text(`請輸入 1 至 ${row.quote.maximum} 的整數。`,`1～${row.quote.maximum}の整数を入力してください。`);
    updateForecast(row);
   };
   if(exchange){
    const onChange=()=>{query('diplomacy-submit').disabled=!usable(row);};
    agreement=root.GameExchange.mount(dialog.querySelector('[data-exchange]'),row,{
     view:getView(),map:options.exchangeMap,t:text,translate,city:k=>translate(cityName(k)),
     faction:k=>translate(factionName(k)),readFamily:options.readFamily,onChange});
    onChange();
   }
   query('diplomacy-submit').onclick=submit;
   i18n?.apply?.();
   if(focused)query(focused)?.focus?.({preventScroll:true});
   dialog.scrollTop=scroll;
  }
  async function submit(){
   if(!showing()||!canOpen()||active.identity!==identity())return false;
   const row=selection(),draft=payload(row);
   if(!draft||!usable(row))return false;
   const token=active;
   pending=true;
   query('diplomacy-submit').disabled=true;
   let done=false;
   try{done=await command('diplomacy',draft)===true;}catch{}finally{pending=false;}
   if(active===token&&showing()&&active.identity===identity()){
    active.receipt=done&&row.quote?{...row.quote,batches:draft.batches}:null;
    active.draft.lots=1;
    if(done)delete active.draft.agreement;
    active.result=done?(modern()&&draft.action==='goodwill'?'sent':'done'):'blocked';
    render();
   }
   return done;
  }
  function open({aidCity,tradeCity}={}){
   if(!canOpen()||pending)return false;
   const target=aidCity?data().targets.find(row=>row.actions?.request_grain):null;
   active={identity:identity(),draft:{action:tradeCity?'trade':aidCity?'request_grain':'goodwill',target:target?.id,city:tradeCity,lots:1,
    aid_city:aidCity,resource:'gold',amount:1,duration:data().max_turns}};
   render();
   return showing();
  }
  const refresh=()=>{if(showing()&&!pending&&!isBusy())render();};
  doc?.addEventListener?.('game-language-change',refresh);
  return {open,canOpen,dispose(){active=null;doc?.removeEventListener?.('game-language-change',refresh);}};
 }
 const api=Object.freeze({create,actionName});
 if(typeof module!=='undefined'&&module.exports)module.exports=api;
 if(root)root.GameDiplomacy=api;
})(typeof window!=='undefined'?window:globalThis);
