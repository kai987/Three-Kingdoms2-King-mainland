/* One read-only faction index per open snapshot. Orders always use the city's own command path. */
'use strict';
(function(root){
 const ja=()=>root.GameI18n?.locale==='ja';
 const t=(zh,jp=zh)=>ja()?jp:zh;
 const label=(pair,fallback='—')=>Array.isArray(pair)?t(...pair):pair??fallback;
 const esc=value=>String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
 const fmt=value=>value==null?'—':typeof value==='number'?value.toLocaleString('en-US'):value;
 const sections={
  personnel:['人事管理','人事管理',['officers','candidates','staff']],
  finance:['財政糧食','財政・兵糧',['finance','grain']],
  works:['工程建設','公共工事',['works']],
  development:['城池開發','都市開発',['development']],
  military:['軍事管理','軍事管理',['military','units']],
  trade:['生產貿易','生産・交易',['trade','mines','market']]
 };
 const plans={develop_land:['農業開墾','開墾'],develop_population:['人口開發','人口開発'],
  develop_town:['城鎮升級','町の開発'],improve_prevention:['防災整備','防災整備'],rebuild_city:['城防與重建','城壁・復旧'],develop_industry:['產業開發','産業開発']};
 const policies={auto:['自動輪換','自動入替'],reserve:['優先儲備','備蓄優先'],sell:['優先出售','販売優先'],manual:['手動管理','手動管理']};
 const columns={
  name:['姓名','氏名'],place:['城池','都市'],role:['身份','身分'],age:['年齡','年齢'],loyalty:['忠誠','忠誠'],
  leadership:['統率','統率'],power:['武力','武力'],intellect:['知力','知力'],politics:['政治','政治'],charisma:['魅力','魅力'],
  hp:['體力','体力'],troops:['帶兵','兵数'],exp:['經驗','経験'],weapon:['武器','武器'],armor:['防具','防具'],
  governor:['太守','太守'],count:['武將','武将'],clerks:['文吏','文官'],need:['缺員','不足'],limit:['員額','定員'],
  salary:['月俸金','月俸金'],ration:['月俸糧','月俸糧'],gold:['金錢','金'],grain:['糧食','兵糧'],treasure:['寶物','宝物'],
  income:['月收入','月収'],arrears:['欠俸金','未払金'],owed:['欠俸糧','未払糧'],net:['月糧差','月増減'],shortage:['缺糧','不足糧'],
  storage:['倉容','倉容量'],condition:['耐久','耐久'],ageMonths:['平均糧齡（月）','平均月齢'],policy:['輪換','入替'],inbound:['在途','輸送中'],
  production:['月產糧','月産糧'],demand:['月耗糧','月消費'],available:['可用糧','可用糧'],sell:['建議出售','推奨売却'],move:['建議調出','推奨搬出'],
  title:['工程','工事'],status:['狀態','状態'],cost:['需金','費用'],food:['需糧','必要糧'],crew:['工役','人員'],turns:['工期（旬）','工期（旬）'],
  progress:['進度 %','進捗 %'],timber:['木材','木材'],iron:['鐵材','鉄材'],tools:['農具','農具'],labor:['閒置人力','余剰人員'],
  population:['人口','人口'],land:['整備','整備'],farm:['耕地 km²','耕地 km²'],cap:['上限 km²','上限 km²'],governance:['治理','統治'],
  wall:['城牆耐久','城壁耐久'],town:['城級','都市規模'],prep:['防災','防災'],damage:['損毀','被害'],actor:['執行人','担当'],price:['最高費用','最大費用'],gain:['最高增幅','最大効果'],
  active:['現役','現役'],reserves:['預備兵','予備兵'],morale:['士氣','士気'],train:['訓練增益','訓練効果'],rivals:['鄰敵','隣敵'],
  product:['物產','特産'],level:['等級','等級'],master:['監造','監督'],queue:['在製','製造中'],stock:['庫存','在庫'],contracts:['合約','契約'],
  mine:['礦場','鉱山'],remaining:['蘊藏','埋蔵量'],next:['擴建金','増築費'],good:['貨物','商品'],quote:['市價／批','市価／組']
 };
 const stats='age loyalty leadership power intellect politics charisma hp troops exp';
 const tables={
  officers:['武將','武将','name place role '+stats],
  candidates:['登用與勸降','登用・説得','name place role '+stats],
  staff:['文吏','文官','place governor count clerks need limit salary ration gold grain'],
  finance:['收支俸祿','収支・俸給','place gold income salary arrears grain net ration owed shortage treasure'],
  grain:['官倉調撥','備蓄・輸送','place grain shortage net production demand available inbound storage condition ageMonths policy sell move'],
  works:['工程','工事','title place status progress cost food crew labor turns timber iron tools condition gold grain'],
  development:['內政','内政','place actor price food gain gold grain population governance land farm cap level town prep wall damage labor'],
  military:['兵力','戦力','place active reserves morale train count rivals population gold grain net shortage'],
  units:['部隊與裝備','部隊・装備','name place troops leadership power hp loyalty exp weapon armor'],
  trade:['工坊','工房','place product level master queue stock contracts labor gold grain'],
  mines:['礦場','鉱山','mine place product status level remaining next labor gold grain'],
  market:['貨市','市場','good place stock quote gold grain']
 };
 const fields=Object.fromEntries(Object.entries(tables).map(([k,v])=>[k,v[2].split(' ')]));
 function owned(v,id){
  return v?.game?.phase==='city'&&v.game.player!=null&&v.game.player!=='observer'&&v.game.cities[id]?.owner===v.game.player;
 }
 function sortRows(rows,field,descending=false){
  const compare=new Intl.Collator(ja()?'ja':'zh-Hant',{numeric:true}).compare;
  return rows.slice().sort((a,b)=>{
   const x=a[field],y=b[field];
   if(x==null||y==null)return Number(x==null)-Number(y==null);
   return (typeof x==='number'&&typeof y==='number'?x-y:compare(String(x),String(y)))*(descending?-1:1);
  });
 }
 function planFor(v,id,kind){
  if(!owned(v,id))return null;
  const prevention=kind==='improve_prevention';
  const facilities=v.catalog.facilities?.cities[id];
  if(kind==='develop_town'||kind==='rebuild_city'){
   const upgrade=kind==='develop_town',quote=upgrade?facilities?.develop:facilities?.recovery;
   const actor=facilities?.eligible_actors?.[0],food=upgrade?quote?.grain:0;
   if(!facilities?.can_act||actor==null||!(upgrade?quote?.can_develop:quote?.can_rebuild)||
      v.game.cities[id].gold<quote.gold||v.game.cities[id].grain<food)return null;
   return {city:id,kind,actor,price:quote.gold,food,gain:upgrade?quote.to_town-quote.from_town:quote.repair};
  }
  const entry=prevention?facilities:v.catalog.city_development?.cities[id];
  if(!entry||(prevention&&!entry.can_act)||(kind==='develop_industry'&&entry.revenue))return null;
  let best=null;
  for(const actor of entry.eligible_actors||[]){
   const q=prevention?entry.prevention_quotes?.[actor]:entry.actor_quotes?.[actor]?.[kind];
   if(!(prevention?q?.can_prevent:q?.eligible)||q.gold_max>v.game.cities[id].gold)continue;
   if(!best||q.gain_max>best.gain||q.gain_max===best.gain&&(q.skill??0)>best.skill)
    best={city:id,kind,actor,price:q.gold_max,minimum:q.gold_min,gain:q.gain_max,skill:q.skill??0};
  }
  return best;
 }
 function model(v,report,api){
  const {game:g,catalog:c}=v,ext=g.extension||{},council=report.council||{},industry=ext.strategy_council?.industry;
  const out=Object.fromEntries(Object.keys(tables).map(k=>[k,[]]));
  const projects=new Map(),contracts=new Map(),cities=new Map();
  const goods=k=>label(root.GameStrategy?.items?.[k]??root.GameStrategy?.goods?.[k],k);
  const name=id=>id==null?null:api.name(id);
  const away=api.away?.()||new Set();
  for(const r of council.construction||[]){
   if(!projects.has(r.city))projects.set(r.city,[]);
   projects.get(r.city).push(r);
  }
  for(const r of industry?.contracts||[]){
   if(!r.left||![r.seller,r.buyer].includes(g.player))continue;
   for(const id of new Set([r.source,r.target]))contracts.set(id,(contracts.get(id)||0)+1);
  }
  const workers=new Set((c.civil_staff?.people||[]).map(r=>String(r.id)));
  function person(base,key,role){
   const p=g.officers[key],attr=p?.profile||{},gear=c.equipment?.officers?.[key];
   const item=slot=>gear?.[slot]?.[ja()?'name_ja':'name_tc'];
   return {...base,key:JSON.stringify([base.city,key]),person:key,role,name:name(key),age:p?.age,hp:p?.health,
    alias:c.names?.[key],
    leadership:attr.leadership??50,power:attr.martial_strength,intellect:attr.intellect,politics:attr.politics,charisma:attr.charisma??attr.virtue,
    loyalty:api.loyalty?api.loyalty(key):p?.loyalty,troops:p?.troops,exp:p?.experience,weapon:item('weapon'),armor:item('armor')};
  }
  for(const city of Object.values(g.cities)){
   const id=city.id;
   if(!owned(v,id))continue;
   const a=c.city_agriculture?.[id],d=c.city_development?.cities[id],f=c.facilities?.cities[id],staff=c.civil_staff?.cities[id];
   const money=c.treasury?.cities[id],store=c.strategic_granary?.cities[id],rotation=store?.rotation,flow=c.city_grain_balance?.[id];
   const army=report.cities?.[id],domestic=c.domestic?.cities[id],town=industry?.towns?.[id],local=c.local_products?.[id];
   const base={key:id,city:id,place:api.city(id),gold:city.gold,grain:city.grain,labor:c.city_labor?.[id]?.free,
    count:staff?.officer_count??city.roster.officer_ids.length,population:d?.population,level:town?.level,net:flow?.net,shortage:store?.shortfall};
   cities.set(id,base);
   const governors=new Set(money?.governor_candidates),rewards=new Set((money?.reward_targets||[]).map(r=>r.id));
   let arrears=0,owed=0;
   for(const key of city.roster.officer_ids){
    const p=g.officers[key],debt=ext.payroll?.shortfalls?.[key];
    if(!p?.alive)continue;
    if(debt?.owner===g.player){
     arrears+=Math.max(0,(debt.gold||0)-(debt.gold_paid||0));
     owed+=Math.max(0,(debt.grain||0)-(debt.grain_paid||0));
    }
    const role=ext.leaders?.[g.player]===key?t('君主'):money?.governor===key?t('太守'):workers.has(String(key))?t('文吏','文官'):t('武將','武将');
    const row=person(base,key,away.has(key)?t('外出'):role);
    row.appoint=money?.can_manage&&governors.has(key)&&money.governor!==key;
    row.reward=money?.can_reward&&rewards.has(key);
    row.away=away.has(key);
    out.officers.push(row);
    if(!workers.has(String(key)))out.units.push(row);
   }
   for(const [group,role] of [[c.recruitable,t('在野')],[c.persuadable,t('勸降','説得')]]){
    for(const key of group?.[id]||[])out.candidates.push(person(base,key,role));
   }
   out.staff.push({...base,governor:name(money?.governor),clerks:staff?.staff_count,need:staff?.need,limit:staff?.limit,
    salary:staff?.monthly_salary,ration:staff?.monthly_salary_grain});
   out.finance.push({...base,treasure:money?.treasure,income:d?.income?.gold,salary:a?.wage_gold,ration:a?.wage_grain,arrears,owed});
   out.grain.push({...base,production:flow?.production,demand:flow&&flow.upkeep+flow.civilian,available:store?.available,inbound:store?.inbound,
    storage:rotation?.capacity,condition:rotation?.durability,ageMonths:rotation?.age,policy:label(policies[rotation?.policy]),
    sell:rotation?.sell,move:rotation?.transfer,rotation});
   for(const r of projects.get(id)||[null]){
    if(!r){out.works.push({...base,title:t('暫無工程','工事なし')});continue;}
    const mat=r.materials||{},blocked=r.phase==='ready'&&r.blocks?.length;
    out.works.push({...base,key:id+':'+r.key,project:r,title:label(r.title),status:blocked?t('條件不足','条件不足'):label(root.GameStrategy?.workStatus[r.phase],r.phase),
     cost:r.gold,food:r.grain,crew:r.crew,turns:r.turns,timber:mat.timber??0,iron:mat.iron??0,tools:mat.tools??0,condition:r.irrigation?.condition,
     progress:r.phase==='complete'?100:r.phase==='active'?Math.max(0,Math.floor(100*(1-r.left/(r.turns*r.crew)))):0});
   }
   const choices={};
   for(const kind of Object.keys(plans))choices[kind]=planFor(v,id,kind);
   out.development.push({...base,choices,governance:d?.governance,town:a?.town,land:d?.land,farm:a?.fields?.farm,cap:a?.fields?.farm_cap,
    prep:f?.preparedness,wall:f?.recovery?.wall??(f?100:null),damage:f?.damage});
   out.military.push({...base,active:army?.active,reserves:city.reserves,morale:domestic?.morale,train:domestic?.training_preview?.gain,rivals:army?.rivals?.length});
   const stock=town?.stock||{},offers=d?.revenue?.offers||{};
   out.trade.push({...base,product:goods(local?.product),master:name(town?.master),queue:town?.works?.length,stock:Object.values(stock).reduce((n,x)=>n+x,0),
    contracts:contracts.get(id)||0,products:[...new Set([...(local?.raw||[]),...(local?.crafts||[]),...Object.keys(stock)])].map(goods).join('、')});
   const types=new Set([...Object.keys(offers),...Object.keys(stock),...(local?.raw||[]),local?.product].filter(Boolean));
   if(!types.size)types.add(null);
   for(const k of types)out.market.push({...base,key:id+':'+k,kind:k,good:goods(k),stock:stock[k]??0,quote:offers[k]});
  }
  for(const m of c.mineral_sites||[]){
   if(!cities.has(m.city))continue;
   out.mines.push({...cities.get(m.city),key:m.id,site:m,mine:label(m.name),product:goods(m.kind),level:m.level,remaining:m.remaining,next:m.next,
    status:m.remaining===0?t('枯竭','枯渇'):m.left&&m.running?t('施工中','工事中'):m.running?t('開採中','採掘中'):m.level||m.left?t('停產','休止'):t('未開發','未開発')});
  }
  return out;
 }
 const option=(key,value,now)=>'<option value="'+esc(key)+'"'+(key===now?' selected':'')+'>'+esc(value)+'</option>';
 const btn=(data,text,off=false)=>'<button type="button" '+data+(off?' disabled':'')+'>'+esc(text)+'</button>';
 function actions(v,report,table,row,orders,totalCities){
  const {catalog:c,game:g}=v,id=row.city,p=row.person,s=report.council||{},prod=g.extension?.strategy_council?.industry;
  const books=root.GameCommandBooks;
  const parts=[],notes=[];
  const go=(key,title,ok=true)=>{if(ok)parts.push(btn('data-go="'+key+'"',title));};
  const order=(title,kind,payload,ready=true)=>{
   const full={city:id,...payload},cost=books.cost(v,kind,full);
   const index=orders.push({kind,payload:full})-1;
   parts.push(btn('data-issue="'+index+'" data-kind="'+kind+'"',title+(cost?' · '+t('令','命令書')+cost:''),
    !ready||!books.can(v,kind,g.player,full)));
  };
  const strategy=(title,op,payload={},ready)=>order(title,'strategy',{action:'industry',op,...payload},ready);
  const treasury=c.treasury?.cities[id];
  if(table==='officers'){
   if(row.appoint)order(t('任命太守','太守に任命'),'set_governor',{officer:p});
   if(row.reward&&treasury.can_manage){
    const quote=(kind,n)=>root.GameTreasury.rewardPreview(v,id,p,kind,n);
    const gold=quote('gold',50);
    if(gold.max){
     parts.push('<label>'+t('賞金','褒賞金')+' <input data-reward type="number" inputmode="numeric" value="'+gold.amount+'" min="1" max="'+gold.max+'"></label>');
     order(t('賞賜','褒賞'),'reward_officer',{officer:p,kind:'gold',amount:gold.amount},gold.valid);
    }
    if(quote('treasure',1).valid)order(t('賞寶 1','宝物 1'),'reward_officer',{officer:p,kind:'treasure',amount:1});
   }
   go('move',t('調任','異動'),!row.away&&totalCities>1);
   go('family',t('家族婚配','縁組'),!!s.families);
   go('treasury',t('太守與賞賜','太守・褒賞'),treasury?.can_manage===true);
   go('profile',t('人物情報','人物情報'));
  }else if(table==='candidates'){
   go('hire',t('登用與勸降','登用・説得'));
   go('profile',t('人物情報'));
   notes.push(t('由所選城池派人辦理','選択した都市から担当者を派遣'));
  }else if(table==='staff'){
   go('staff',t('文吏任用','文官登用'),!!c.civil_staff);
   go('registry',t('文吏名冊','文官名簿'),!!c.civil_staff);
   go('officers',t('駐城人員','駐在者'));
  }else if(table==='finance'||table==='grain'){
   if(row.rotation){
    parts.push('<select data-policy aria-label="'+t('輪換策略','入替方針')+'">'+Object.entries(policies).map(([k,v])=>option(k,label(v),row.rotation.policy)).join('')+'</select>');
    order(t('調整輪換','方針変更'),'grain_policy',{policy:row.rotation.policy},false);
   }
   if(table==='finance'){
    notes.push(t('欠俸按現駐人員統計','未払いは現在の駐在者分'));
    go('treasury',t('府庫','金庫'),!!treasury?.can_manage);
    go('taxation',t('賦稅','租税'),!!c.city_development?.cities[id]?.assessment);
    go('revenue',t('收支明細','収支明細'),!!c.city_development?.cities[id]?.revenue);
   }
   go('granary',t('官倉','備蓄'),!!c.strategic_granary?.cities[id]);
   go('supply',t('調撥','輸送'),!!c.logistics?.cities[id]);
   go('regional',t('糧市','兵糧市'),!!c.regional_market?.cities[id]);
   go('exchange',t('購糧與運糧','調達・輸送'),prod?.stage>=3);
  }else if(table==='works'){
   const r=row.project;
   if(r){
    if(r.phase==='ready'&&r.blocks?.length===0)order(t('動工','着工'),'strategy',{action:'public_work',project:r.key});
    if(r.irrigation?.can_repair)order(t('修復','復旧'),'strategy',{action:'repair_water',project:r.key});
    if(r.phase==='future')notes.push(r.date.join('/')+t(' 開放',' 解禁'));
    if(r.blocks?.length)notes.push(r.blocks.map(k=>label(root.GameStrategy.impediments[k],k)).join(' · '));
    if(r.phase==='active')notes.push(r.hands?t('預計尚需 ','残り約 ')+Math.ceil(r.left/r.hands)+' 旬':t('等候復工','再開待ち'));
   }
   go('construction',t('工料與效益','資材・効果'),!!s.construction?.length);
   go('facilities',t('城內設施','都市施設'),!!c.facilities);
  }else if(table==='development'){
   go('develop',t('指定人選','担当者指定'),!!c.city_development);
   go('civic',t('城防與修繕','防備・復旧'),!!c.facilities?.cities[id]?.recovery);
   go('town',t('城鎮建設','町の開発'),!!c.facilities);
   go('industry',t('工坊','工房'),!!s.freight?.enabled);
  }else if(table==='military'||table==='units'){
   if(table==='military'){
    const cost=c.rules.recruit_gold_per_100??20,food=c.rules.recruit_grain_per_100??30;
    order(t('徵兵 ','徴兵 ')+(c.rules.recruit_per_action??100)+' · '+cost+' 金 '+food+t(' 糧',' 糧'),'recruit',{allocation_flow:true},row.gold>=cost&&row.grain>=food);
    go('domestic',t('訓練委任','訓練委任'),!!c.domestic);
    go('district',t('軍團','軍団'));
    go('posts',t('關隘','関所'),!!s.road_posts?.[id]?.length);
   }else{
    go('move',t('部隊調動','部隊移動'),!row.away&&totalCities>1);
    go('profile',t('人物情報'));
   }
   go('allocate',t('分配兵力','兵力配分'),!row.away&&row.count>0);
   go('armory',t('兵裝','装備'),!!c.facilities?.cities[id]?.services.includes('armory'));
   go('council',t('軍議'));
  }else{
   const m=row.site;
   if(m&&m.remaining!==0){
    if(m.next&&!m.left)strategy(t('開採擴建','開設・増築')+' · '+m.next+' 金','develop_site',{site:m.id},row.gold>=m.next);
    if(m.level||m.left)strategy(m.running?t('停工','休止'):t('復工','再開'),m.running?'pause_site':'resume_site',{site:m.id});
    if(m.next)notes.push(m.project.workers+t(' 人 · ',' 人・')+m.project.turns+' 旬');
   }
   if(table==='trade'&&row.level!=null&&row.level<3&&s.freight?.enabled){
    const cost=(row.level+1)*150;
    strategy(t('升級','増築')+' · '+cost+' 金','upgrade',{},row.gold>=cost);
   }
   if(row.quote!=null)strategy(t('出售一批','1組販売')+' · +'+row.quote+' 金','city_market',{good:row.kind,price:row.quote});
   if(row.products)notes.push(row.products);
   go('industry',t('工坊生產','工房生産'),!!s.freight?.enabled);
   go('exchange',t('採購、出售與供貨合約','仕入・販売・定期取引'),prod?.stage>=3);
   go('market',t('貨市','市場'),!(prod?.stage>=3));
   go('local',t('本地市場','地元市場'),!!c.facilities?.cities[id]?.services.includes('market'));
  }
  const subject=row[fields[table][0]];
  return '<div class="realm-selection"><strong>'+esc([row.place,subject===row.place?null:subject].filter(Boolean).join(' · '))+'</strong>'+
   '<span>'+fmt(row.gold)+' 金　'+fmt(row.grain)+t(' 糧',' 兵糧')+'</span><small>'+esc(notes.join('　'))+'</small></div>'+
   '<div class="realm-controls">'+parts.join('')+'</div>';
 }
 const normalize=x=>String(x??'').normalize('NFKC').toLowerCase().replace(/[\s,]/g,'');
 function listing(rows,table,state){
  const needles=state.search.trim().split(/\s+/).filter(Boolean).map(word=>{
   const choices=[word,root.GameI18n?.traditional?.(word),root.GameI18n?.t?.(word)];
   return [...new Set(choices.filter(Boolean).map(normalize))];
  });
  const selected=needles.length?rows.filter(row=>{
   const text=normalize([...fields[table].map(k=>row[k]),row.products,row.alias].join('|'));
   return needles.every(variants=>variants.some(word=>text.includes(word)));
  }):rows;
  return state.field?sortRows(selected,state.field,state.desc):selected;
 }
 let mounted;
 function detach(){
  if(!mounted)return;
  document.removeEventListener('game-language-change',mounted.language);
  mounted.dialog.removeEventListener('close',mounted.close);
  mounted=null;
 }
 async function open(api,origin,area='personnel',session={tabs:{},pages:{},kind:'develop_land'},notice=''){
  const v=api.view(),dialog=api.dialog;
  if(api.busy()||!owned(v,origin)||!Object.hasOwn(sections,area))return;
  detach();
  api.dialogue(t('勢力管理'),'<div id="realm-office">'+t('正在彙整各城情報…','各都市の情報を集計中…')+'</div>',
   '<span id="realm-status" role="status"></span><button type="button" data-cancel>'+t('返回','戻る')+'</button>');
  const host=dialog.querySelector('#realm-office');
  if(!host)return;
  const here=()=>host.isConnected&&dialog.open,live=()=>here()&&api.view()===v&&owned(v,origin);
  const q=s=>host.querySelector(s),status=dialog.querySelector('#realm-status');
  let pending=false,report,all,table,state,rows,selected,orders,checked=new Set();
  const ledger=root.GameCommandBooks.row(v);
  const save=()=>{
   const pane=q('.realm-scroll');
   if(selected)session.city=selected.city;
   if(pane&&state){
    state.top=pane.scrollTop;state.left=pane.scrollLeft;
    state.index=rows.indexOf(selected);
   }
  };
  const again=message=>{
   const current=api.view();
   if(api.busy()||!owned(current,origin)||current.game.phase!=='city'||v.game.player!==current.game.player||
      v.game.turn!==current.game.turn||v.catalog.scenario_id!==current.catalog.scenario_id||
      v.game.extension?.campaign_id!==current.game.extension?.campaign_id)return;
   return open(api,origin,area,session,message);
  };
  const back=()=>again('');
  const language=()=>{if(here()&&!pending){save();back();}};
  mounted={dialog,language,close:detach};
  dialog.addEventListener('close',detach);
  document.addEventListener('game-language-change',language);
  const warn=()=>{status.textContent=t('戰局已變更，請重新開啟。','状況が変わりました。開き直してください。');};
  const ready=()=>{
   if(!live()){if(here())warn();return false;}
   return !api.busy()&&!pending;
  };
  function panel(){
   const [, ,pages]=sections[area];
   table=session.tabs[area]||pages[0];
   state=session.pages[table]??={search:'',top:0,left:0};
   checked.clear();
   const nav=Object.keys(sections).map(k=>btn('data-area="'+k+'" aria-pressed="'+(k===area)+'"',label(sections[k]))).join('');
   const tabs=pages.length===1?'':pages.map(k=>btn('data-table="'+k+'" aria-pressed="'+(k===table)+'"',label(tables[k])+' '+all[k].length)).join('');
   const kinds=table==='development'?'<select data-plan aria-label="'+t('內政項目','開発項目')+'">'+
    Object.keys(plans).filter(k=>k!=='develop_industry'||all.development.some(r=>r.choices[k])).map(k=>option(k,label(plans[k]),session.kind)).join('')+'</select>':'';
   const search=t('搜尋城市、人物或列表內容','都市・人物・項目を検索');
   host.dataset.l10nLiteral='';
   host.innerHTML='<nav aria-label="'+t('勢力管理')+'">'+nav+'</nav>'+
    '<div class="realm-bar"><div>'+tabs+kinds+'</div><span class="realm-total">'+
    t('領城 ','領有 ')+all.finance.length+t('　命令書 ','　命令書 ')+fmt(ledger?.remaining)+' / '+fmt(ledger?.total)+'</span></div>'+
    '<div class="realm-tools"><input data-search type="search" autocomplete="off" aria-label="'+search+'" placeholder="'+search+'" value="'+esc(state.search)+'">'+
    '<select data-field aria-label="'+t('排序','並び順')+'">'+option('',t('預設順序','標準順'),state.field)+fields[table].map(k=>option(k,label(columns[k]),state.field)).join('')+'</select>'+
    btn('data-dir aria-label="'+t('切換排序方向','順序を反転')+'"',state.desc?'↓':'↑')+'<output></output></div>'+
    '<div class="realm-scroll" tabindex="0"></div><div class="realm-dock"></div>';
   draw(true);
  }
  function draw(restore=false,keepChecks=false){
   let data=all[table];
   const batch=table==='development';
   if(batch)data=data.map(r=>{
    const choice=r.choices[session.kind];
    return {...r,choice,actor:choice?api.name(choice.actor):null,price:choice?.price,food:choice?.food??(choice?0:null),gain:choice?.gain};
   });
   rows=listing(data,table,state);
   if(!keepChecks)checked.clear();
   selected=rows.find(r=>r.key===state.key)||(!state.key&&rows.find(r=>r.city===(session.city||origin)))||
    rows[restore&&state.index>=0?Math.min(state.index,rows.length-1):0];
   if(selected)state.key=selected.key;
   q('output').textContent=rows.length+' / '+data.length;
   q('[data-field]').value=state.field||'';
   q('[data-dir]').textContent=state.desc?'↓':'↑';
   const pane=q('.realm-scroll'),keys=fields[table],left=restore?state.left:pane.scrollLeft;
   const head=keys.map(k=>{
    const mode=state.field!==k?'none':state.desc?'descending':'ascending';
    return '<th scope="col" aria-sort="'+mode+'">'+btn('data-sort="'+k+'"',label(columns[k])+(mode==='none'?' ↕':state.desc?' ↓':' ↑'))+'</th>';
   }).join('');
   const body=rows.map((r,i)=>{
    const mark=batch?'<input type="checkbox" data-mark="'+i+'" aria-label="'+esc(r.place)+'"'+(r.choice?'':' disabled')+(checked.has(r.key)?' checked':'')+'>':'';
    const cells=keys.map((k,j)=>{
     const value=esc(fmt(r[k]));
     return j===0?'<th scope="row">'+mark+btn('data-select="'+i+'" aria-pressed="'+(r===selected)+'"',fmt(r[k]))+'</th>':
      '<td'+(r[k]<0||(['shortage','arrears','owed','damage'].includes(k)&&r[k]>0)?' class="realm-alert"':'')+'>'+value+'</td>';
    });
    return '<tr data-row="'+i+'" data-city="'+esc(r.city)+'" aria-selected="'+(r===selected)+'">'+cells.join('')+'</tr>';
   }).join('');
   pane.innerHTML=body?'<table aria-label="'+label(tables[table])+'"><thead><tr>'+head+'</tr></thead><tbody>'+body+'</tbody></table>':
    '<p class="realm-empty">'+(data.length?t('找不到相符的項目','該当する項目がありません'):t('目前沒有符合條件的項目','対象はありません'))+'</p>';
   pane.scrollLeft=left;pane.scrollTop=restore?state.top:0;
   if(restore&&selected&&state.index===undefined){
    const element=q('tr[aria-selected=true]');
    if(element.offsetTop+element.offsetHeight>pane.clientHeight)pane.scrollTop=element.offsetTop-pane.clientHeight/2;
   }
   details();
  }
  function details(){
   orders=[];
   const dock=q('.realm-dock');
   if(!selected){dock.replaceChildren();return;}
   let html=actions(v,report,table,selected,orders,all.finance.length);
   if(table==='development'){
    const group=rows.filter(r=>checked.size?checked.has(r.key):r===selected&&r.choice);
    const food=group.reduce((sum,r)=>sum+r.food,0),total=group.reduce((sum,r)=>sum+r.price,0),cost=root.GameCommandBooks.cost(v,session.kind);
    const blocked=!group.length||cost==null||group.length*cost>ledger?.remaining;
    html='<div class="realm-batch">'+btn('data-all',checked.size?t('清除勾選','選択解除'):t('依令數勾選','命令書分を選択'))+
     '<span>'+t('逐城確認 ','都市ごとに確認 ')+group.length+t(' 城，合計至多 ',' 都市、計最大 ')+fmt(total)+' 金'+(food?' · '+fmt(food)+t(' 糧',' 兵糧'):'')+'</span>'+
     btn('data-batch',label(plans[session.kind])+' · '+t('令','命令書')+(group.length*cost),blocked)+'</div>'+html;
   }
   dock.innerHTML=html;
  }
  function select(i){
   selected=rows[i];state.key=selected.key;
   for(const el of host.querySelectorAll('tr[aria-selected=true],tbody [aria-pressed=true]'))el.setAttribute(el.matches('tr')?'aria-selected':'aria-pressed','false');
   q('[data-row="'+i+'"]').setAttribute('aria-selected','true');
   q('[data-select="'+i+'"]').setAttribute('aria-pressed','true');
   details();
  }
  // Never apply a stale selection, even when two orders share a turn number.
  async function issue(queue){
   if(!ready()||!queue.length)return;
   save();pending=true;host.inert=true;
   let done=0;
   try{
    for(const {kind,payload,plan} of queue){
     const current=api.view();
     if(!here()||api.busy()||!current.game||current.game.player!==v.game.player||current.game.turn!==v.game.turn||
        !owned(current,payload.city)||!root.GameCommandBooks.can(current,kind,current.game.player,payload))break;
     if(plan&&JSON.stringify(planFor(current,payload.city,kind))!==JSON.stringify(plan))break;
     status.textContent=api.city(payload.city)+' · '+(done+1)+' / '+queue.length;
     if(!await api.command(kind,payload))break;
     done++;
    }
   }finally{
    pending=false;host.inert=false;
    if(here()){
     const message=t('已辦理 ','実行済み ')+done+' / '+queue.length+(done<queue.length?t('，其餘未執行','、残りは未実行'):'');
     if(api.view()!==v)await again(message);
     else status.textContent=message;
    }
   }
  }
  async function launch(action){
   if(!ready()||!selected||!owned(v,selected.city))return;
   save();
   const good=table==='grain'||table==='finance'?'grain':selected.kind;
   await api.go(action,selected.city,selected.person,back,good);
   if(!dialog.open||host.isConnected)return;
   if(mounted?.language===language)detach();
   const footer=dialog.querySelector('.dialog-actions');
   if(footer&&!footer.querySelector('[data-back-realm]')){
    footer.insertAdjacentHTML('afterbegin',btn('data-back-realm',t('返回勢力管理','勢力管理へ')));
    footer.querySelector('[data-back-realm]').onclick=back;
   }
  }
  function sort(key,reverse){
   state.desc=reverse===undefined?state.field===key&&!state.desc:reverse;
   state.field=key;draw(false,true);
  }
  function custom(input){
   if(!ready()||!selected)return;
   const policy=input.matches('[data-policy]');
   const order=orders.find(o=>policy?o.kind==='grain_policy':o.payload.kind==='gold');
   if(!order)return;
   const p=order.payload;
   let available;
   if(policy){
    p.policy=input.value;
    available=Object.hasOwn(policies,p.policy)&&p.policy!==selected.rotation.policy;
   }else{
    p.amount=input.valueAsNumber;
    const quote=root.GameTreasury.rewardPreview(v,p.city,p.officer,'gold',p.amount);
    available=input.validity.valid&&quote.valid&&quote.amount===p.amount;
   }
   q('[data-issue="'+orders.indexOf(order)+'"]').disabled=!available||!root.GameCommandBooks.can(v,order.kind,v.game.player,p);
  }
  try{
   report=await root.GameStrategy.readReport(v,api.request);
   if(!live()){if(here())warn();return;}
   all=model(v,report,api);panel();status.textContent=notice;
  }catch(error){
   if(here())host.textContent=t('無法讀取各城資料','都市情報の取得失敗')+' · '+error.message;
   return;
  }
  host.oninput=e=>{
   if(e.target.matches('[data-reward]'))custom(e.target);
   if(e.target.matches('[data-search]')&&ready()){state.search=e.target.value;draw();}
  };
  host.onchange=e=>{
   if(!ready())return;
   const el=e.target;
   if(el.matches('[data-policy]'))custom(el);
   if(el.matches('[data-field]'))sort(el.value,false);
   if(el.matches('[data-plan]')){session.kind=el.value;draw();}
   if(el.matches('[data-mark]')){
    const i=Number(el.dataset.mark);
    if(el.checked)checked.add(rows[i].key);else checked.delete(rows[i].key);
    select(i);
   }
  };
  host.onclick=e=>{
   if(!ready()||e.target.closest('input,select'))return;
   const el=e.target.closest('button'),d=el?.dataset||{},row=e.target.closest('tr[data-row]');
   if(el?.disabled)return;
   if(d.area||d.table){
    save();if(d.area)area=d.area;else session.tabs[area]=d.table;
    status.textContent='';panel();
   }else if(d.sort)sort(d.sort);
   else if('dir' in d)sort(state.field||fields[table][0],!state.desc);
   else if(row)select(Number(row.dataset.row));
   else if(d.go)launch(d.go);
   else if('issue' in d)issue([orders[d.issue]]);
   else if('all' in d){
    const limit=checked.size?0:Math.floor((ledger?.remaining||0)/(root.GameCommandBooks.cost(v,session.kind)||1));
    checked.clear();
    for(const mark of host.querySelectorAll('[data-mark]:enabled')){
     mark.checked=checked.size<limit;
     if(mark.checked)checked.add(rows[mark.dataset.mark].key);
    }
    details();
   }else if('batch' in d){
    issue(rows.filter(r=>r.choice&&(checked.size?checked.has(r.key):r===selected)).map(r=>({
     kind:session.kind,payload:{city:r.city,actor:r.choice.actor},plan:r.choice
    })));
   }
  };
 }
 const api={open,model,listing,sortRows,planFor,sections,tables};
 root.GameRealmManagement=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
