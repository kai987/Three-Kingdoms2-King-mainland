/* Local civil employees are a separate identity pool, never historical officers. */
'use strict';
(function(root){
 const civilEntry=(typeof module==='object'&&module.exports?require('./portraits.js'):root.GamePortraits)?.civilEntry;
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const choose=(locale,tc,ja)=>locale==='ja'?ja:tc;
 const specialtyLabels={commerce:['商務','商務'],farming:['農務','農務'],recruitment:['征募','募兵']};
 const reasons={no_available_staff:['本城沒有可行動且正常履職的文吏。','この都市に行動可能で勤務中の文吏がいません。'],no_historical_candidate:['本城與可訪問的鄰城目前沒有可登用的歷史武將。','現在、この都市と訪問可能な隣接都市には登用できる歴史武将がいません。'],no_candidate:['目前沒有候選文吏。','現在、候補の文吏はいません。'],not_owned:['僅能雇用本方城池的文吏。','自勢力の都市でのみ雇用できます。'],wrong_phase:['請在戰略階段辦理雇用。','戦略段階で雇用してください。'],command_books:['本勢力命令書不足。','この勢力の命令書が不足しています。'],battle:['交戰中的城池暫停雇用。','交戦中の都市では雇用できません。'],not_needed:['本城編制已足，暫停補充文吏。','この都市の人員は足りているため、補充を休止しています。'],staff_limit:['本城文吏已達上限。','この都市の文吏数は上限に達しています。'],city_full:['武將與文吏合計已達都市定員。','武将と文吏の合計が都市の定員に達しています。'],insufficient_gold:['本城金錢不足。','この都市の資金が不足しています。']};
 function data(view){return view?.catalog?.civil_staff||null;}
 function city(view,id){return data(view)?.cities?.[id]||null;}
 function count(view,id){const row=city(view,id);return row?.staff_count??row?.count??row?.employees?.length??0;}
 function occupancy(view,value){const id=typeof value==='string'?value:value?.id,row=city(view,id);return row?.occupancy??((typeof value==='object'?value:view?.game?.cities?.[id])?.roster?.officer_ids?.length??0)+count(view,id);}
 function month(value,locale='zh-Hant'){
  if(!Number.isInteger(value)||value<0)return '—';
  return choose(locale,`${Math.floor(value/12)}年${value%12+1}月`,`${Math.floor(value/12)}年${value%12+1}月`);
 }
 function portrait(record,locale='zh-Hant',{className='civil-staff-portrait'}={}){
  if(!['civil-staff-portrait','event-staff-face'].includes(className))className='civil-staff-portrait';
  const title=choose(locale,'架空文吏・共用肖像','架空の文吏・共通肖像');
  if(root.GamePortraits?.civilHtml)return root.GamePortraits.civilHtml(record?.portrait,record?.name||'',{className,locale});
  const asset=civilEntry?.(record?.portrait);
  return asset?`<img data-civil-portrait="${record.portrait}" class="${className}" src="${escape(root.GamePaths?.asset(asset.path)||asset.path)}" width="${asset.width}" height="${asset.height}" alt="${title}" loading="lazy" decoding="async">`:`<span class="${className} civil-staff-placeholder" role="img" aria-label="${title}"></span>`;
 }
 function stat(value){return Number.isInteger(value)&&value>=0?value:'—';}
 function attributes(record,locale='zh-Hant',isRuler=record?.is_ruler===true){
  const p=record?.profile||{},experience=Number.isInteger(record?.experience)&&record.experience>=0&&record.experience<=49999?Math.floor(record.experience/50):'—';
  const loyalty=isRuler?'--':record?.loyalty==null?choose(locale,'未入仕','未仕官'):stat(record.loyalty);
  return choose(locale,`統${stat(p.leadership??50)} · 兵${stat(record?.troops??0)} · 武${stat(p.martial_strength)} · 知${stat(p.intellect)} · ${p.politics==null?'':'政'+stat(p.politics)+' · '}德${stat(p.virtue)} · 忠${loyalty} · 體${stat(record?.health??p.health_max)} · 經${experience}`,`統${stat(p.leadership??50)}・兵${stat(record?.troops??0)}・武${stat(p.martial_strength)}・知${stat(p.intellect)}・${p.politics==null?'':'政'+stat(p.politics)+'・'}徳${stat(p.virtue)}・忠${loyalty}・体力${stat(record?.health??p.health_max)}・経${experience}`);
 }
 function summary(view,id,{locale='zh-Hant',cityName=value=>value,bilingual=false}={}){
  if(bilingual)return ['zh-Hant','ja'].map(language=>`<div data-locale-only="${language}" data-l10n-native="${language}">${summary(view,id,{locale:language,cityName})}</div>`).join('');
  const row=city(view,id);if(!row)return '';
  const employees=row.employees||[],salary=row.monthly_salary??employees.length*(data(view)?.rules?.monthly_salary??5);
  const grain=row.monthly_salary_grain??employees.length*(data(view)?.rules?.monthly_salary_grain??10);
  const label=value=>root.GameI18n?.t?root.GameI18n.t(String(value),locale):String(value);
  return `<section class="civil-staff-summary" data-l10n-native="${locale}"><p class="small">${choose(locale,`武將 ${row.officer_count??view?.game?.cities?.[id]?.roster?.officer_ids?.length??0}人 · 文吏 ${count(view,id)}人 · 合計 ${occupancy(view,id)}/${view?.catalog?.rules?.city_officer_capacity??100}人`,`武将 ${row.officer_count??view?.game?.cities?.[id]?.roster?.officer_ids?.length??0}人・文吏 ${count(view,id)}人・合計 ${occupancy(view,id)}/${view?.catalog?.rules?.city_officer_capacity??100}人`)}</p>${employees.length?`<p class="small">${choose(locale,'地方文吏','地方文吏')}：${employees.map(p=>escape(label(p.name))).join('、')} · ${choose(locale,`月俸合計 ${salary}金・${grain}糧`,`月額俸給は金${salary}・兵糧${grain}`)}</p>`:''}${row.candidate?`<p class="small staff-candidate-notice">${choose(locale,`${escape(label(cityName(id)))}有文吏候選，等待雇用。`,`${escape(label(cityName(id)))}に雇用を待つ文吏候補がいます。`)}</p>`:''}</section>`;
 }
 function create(options={}){
  const doc=options.document||root.document,dialog=options.dialog||doc?.querySelector?.('#dialog'),i18n=options.i18n||root.GameI18n;
  const getView=options.getView||(()=>null),cityName=options.cityName||(id=>id),openDialog=options.openDialog,command=options.command,isBusy=options.isBusy||(()=>false),isPreview=options.isPreview||(()=>false);
  let active=null,pending=false,disposed=false;
  const bookReady=kind=>root.GameCommandBooks?.can(getView(),kind)===true,bookHint=kind=>root.GameCommandBooks?.html(getView(),{kind,locale:locale()})||'';
  const locale=()=>i18n?.locale==='ja'?'ja':'zh-Hant',text=(tc,ja)=>choose(locale(),tc,ja),label=value=>i18n?.t?i18n.t(value,locale()):String(value??'');
  const query=selector=>dialog?.querySelector?.(selector);
  const currentRuler=person=>root.GameOfficerChoices?.isRuler?.(person?.id,getView()?.game?.extension?.leaders)===true;
  function showing(){return !!active&&dialog?.open!==false&&!!query('[data-civil-staff-dialog]');}
  // Capture the list before a confirmation replaces it with a shorter body.
  // The active session owns search text and the actor/target IDs, never rows.
  function returnToList(){
   const token=active,scroll=dialog.scrollTop,expanded=query('.civil-staff-rules')?.open;
   return ()=>{
    if(active!==token||!showing())return;
    if(token.kind==='city')renderCity();
    else if(token.kind==='pool')renderPool();
    else renderRegistry();
    const rules=query('.civil-staff-rules');
    if(rules)rules.open=!!expanded;
    dialog.scrollTop=scroll;
   };
  }
  function card(person,{candidate=false}={}){
   const kind=specialtyLabels[person.specialty]||['內政','内政'];
   const row=city(getView(),person.city),rehire=person.discharge==='local',away=person.discharge==='returning';
   const eligible=!candidate&&!away&&person.alive&&person.birth_month==null&&!currentRuler(person)&&
    getView()?.game?.cities?.[person.city]?.owner===getView()?.game?.player;
   const action=rehire?text('復聘','再雇用'):text('辭退','解任');
   const blocked=pending||isPreview()||getView()?.game?.phase!=='city'||
    (rehire&&!row?.can_rehire);
   const control=eligible?`<button data-staff-service="${escape(person.id)}" ${blocked?'disabled':''}>${action}</button>`:'';
   const working=rehire?text('已離職 · 無俸','退職済み・無給'):away?text('已停俸 · 任務結束後離職','無給・任務終了後に退職'):person.working?text('履職中','勤務中'):text('待月結／欠薪暫停','月次精算待ち・未払い時は休務');
   const equipment=!candidate&&root.GameEquipment?.summary?root.GameEquipment.summary(getView(),person.id,{locale:locale(),bilingual:false,compact:true}):'';
   return `<article class="civil-staff-card" data-staff-id="${escape(person.id)}">${portrait(person,locale())}<div><p><strong>${escape(label(person.name))}</strong> <span data-person-age="${person.age??''}">${person.age==null?'—':person.age+text('歲','歳')}</span> <span class="civil-staff-kind">${person.birth_month!=null?text('武將子女','武将の子'):text('架空文吏','架空の文吏')}</span></p><p class="small">${person.gender?(person.gender==='female'?'女':'男')+' · ':''}${text('專長','得意分野')}：${kind[locale()==='ja'?1:0]}</p><p class="small">${attributes(person,locale(),!candidate&&currentRuler(person))}</p>${equipment}<p class="small">${candidate&&person.live===false?text('保留中 · 無俸','候補・無給'):candidate?text(`本城推薦至${month(person.expires_month,locale())}開始前。`,`${month(person.expires_month,locale())}の月初まで都市で推薦中。`):working}${!candidate&&person.unpaid_months?text(` · 連續欠薪${person.unpaid_months}月`,`・俸給未払い${person.unpaid_months}か月`):''}</p>${control}</div></article>`;
  }
  function bindService(){
   const token=active;
   for(const button of dialog?.querySelectorAll?.('[data-staff-service]')||[]){
    button.onclick=async()=>{
     if(active!==token||pending||isBusy()||isPreview())return;
     const view=getView(),id=button.dataset.staffService,people=data(view)?.people;
     const person=Object.values(people||{}).find(p=>p.id===id);
     if(!person||person.discharge==='returning')return;
     const back=returnToList();
     if(person.discharge==='local'){
      pending=true;button.disabled=true;
      try{await command('rehire_staff',{city:person.city,staff:id});}
      catch{token.error=true;}
      finally{pending=false;if(showing())back();}
      return;
     }
     const title=text('確認辭退','解任の確認');
     const message=text('立即停俸，解除職務，所部歸還本城。外勤者待任務結束後騰出名額。保留家族關係，離職後仍可婚育。','直ちに無給となり、退職時に職を解いて兵を都市に戻します。派遣中は任務終了後に空席となります。家族関係は残り、退職後も縁組・出産が可能です。');
     if(openDialog(title,`<div data-civil-staff-dialog="confirm" data-l10n-native="${locale()}"><strong>${escape(label(person.name))}</strong><p>${message}</p></div>`,
        `<button id="staff-service-back">${text('取消','取消')}</button><button id="staff-service-confirm">${title}</button>`)===undefined)return;
     const confirm=query('#staff-service-confirm'),cancel=query('#staff-service-back');
     cancel.onclick=back;
     confirm.onclick=async()=>{
      if(active!==token||pending||isBusy()||isPreview()||getView()!==view||!confirm.isConnected)return;
      pending=true;confirm.disabled=cancel.disabled=true;
      try{token.error=await command('dismiss_staff',{city:person.city,staff:id})===false;}
      catch{token.error=true;}
      finally{pending=false;if(showing())back();}
     };
    };
   }
  }
  function searchBody(row){
   const actors=[...(row.searchable_staff||[])].sort((a,b)=>b.profile.virtue-a.profile.virtue||b.profile.intellect-a.profile.intellect||a.id.localeCompare(b.id)),targets=[...(row.search_targets||[])].sort((a,b)=>b.virtue-a.virtue||b.intellect-a.intellect||String(a.id).localeCompare(String(b.id),undefined,{numeric:true}));
   if(!actors.some(p=>p.id===active.actor))active.actor=actors[0]?.id||'';
   if(!targets.some(p=>String(p.id)===String(active.target)))active.target=targets[0]?.id??'';
   const reason=reasons[row.search_blocked_reason];
   const historical=p=>{const runtime=getView()?.game?.officers?.[p.id];return {...p,profile:runtime?.profile||p,health:runtime?.health};};
   return `<section class="civil-staff-search"><h3>${text('文吏尋訪歷史武將','文吏による歴史武将の登用')}</h3><p class="small">${text('文吏可代辦在野登用，費用60金，使用原登用成功判定並使用全勢力共用命令書。','文吏が在野武将の登用を代行します。費用60で、既存の成功判定を使い、勢力共通の命令書を使います。')}</p><label class="field">${text('執行文吏','実行する文吏')}<select id="staff-search-actor">${actors.map(p=>`<option value="${escape(p.id)}" ${p.id===active.actor?'selected':''}>${escape(label(p.name))} · ${attributes(p,locale(),currentRuler(p))}</option>`).join('')||`<option value="">${text('沒有可行動的文吏','行動できる文吏がいません')}</option>`}</select></label><label class="field">${text('歷史武將候選','歴史武将の候補')}<select id="staff-search-target">${targets.map(p=>`<option value="${p.id}" ${String(p.id)===String(active.target)?'selected':''}>${escape(label(p.name))} · ${attributes(historical(p),locale(),currentRuler(p))}</option>`).join('')||`<option value="">${text('附近沒有可登用的歷史武將','近隣に登用できる歴史武将がいません')}</option>`}</select></label><p class="small" role="status">${reason?reason[locale()==='ja'?1:0]:''}</p>${bookHint('staff_recruit')}<button id="staff-search-confirm" ${pending||isPreview()||!bookReady('staff_recruit')||!row.can_search?'disabled':''}>${text('確認文吏尋訪','文吏の訪問を確定')}</button></section>`;
  }
  function rulesBody(rules={}){
   const fee=rules.hire_gold??60,salary=rules.monthly_salary??5,grain=rules.monthly_salary_grain??10;
   return `<details class="civil-staff-rules"><summary>${text('文吏招募與任職規則','文吏の募集と勤務規則')}</summary><p>${text('新文吏登場時為 15～20 歲。統率 40–60，初始智力與政治各自隨機為 60–85。修學只提升智力。','新しい文吏は15～20歳で登場します。統率は40～60、初期の知力と政治はそれぞれ60～85の範囲で決まります。学問所では知力だけが上がります。')}</p><p>${text(`雇用${fee}金，使用全勢力共用命令書；每人月俸${salary}金與${grain}糧。不需要先指定武將，無駐將城也能辦理。`,`雇用費${fee}、一人の月額俸給は金${salary}と兵糧${grain}。雇用は勢力共通の命令書を使います。実行武将の指定は不要で、武将がいない都市でも雇用できます。`)}</p><p>${text('普通城目標2人、大城與巨城3人；名冊中的行軍武將與30日內確定到達的增援也計入缺編判定。文吏與歷史武將合計最多100人。','通常都市の目標は2人、大都市・巨大都市は3人です。名簿に残る行軍中の武将と30日以内に到着予定の援軍も人員判定に含め、武将と文吏の合計定員は100人です。')}</p><p>${text('每月上旬檢查；持續缺編2個月後，一人城60%、大城二人時30%，連續3次未出現候選後下次保底。開局無人城直接推薦；戰後無人城須穩定30日。','月の上旬に判定します。2か月続けて人員不足なら、1人の都市は60%、大都市で2人の場合は30%。候補が3回続けて現れなければ次回は必ず推薦されます。開始時の無人都市には直ちに推薦し、戦後の無人都市では30日の安定を待ちます。')}</p><p>${text('本城推薦3個月，期滿自動留在勢力候選池。雇用、清退或轉入保留後本城冷卻3個月。候選池含本期推薦，最多10人。讀檔不重抽。','都市での推薦は3か月。終了後も勢力候補に残ります。雇用・除外・保留後の推薦休止は3か月。勢力候補は推薦中も含め10人までです。ロードでは変わりません。')}</p><p>${text('地方文吏可像普通武將一樣編兵、出戰、單挑、轉屬與繼承君主，仍使用獨立身分。商農與募兵訓練改由兩名委任官管理，不重複疊加舊有個人收入加成；欠薪時暫停委任工作。','地方文吏も通常の武将と同じく編成・出陣・一騎討ち・移籍・君主継承が可能で、独立した人物IDを使います。商農と募兵・訓練は二人の担当官が管理し、従来の個人収入加算は重複しません。俸給未払い時は担当業務を休止します。')}</p></details>`;
  }
  function poolLink(view,record){
   const pool=data(view)?.candidates;
   if(!pool||record.owner!==view.game.player)return '';
   const count=pool.main.length+'/'+pool.limit;
   return `<div class="staff-pool-actions"><button id="staff-pool">${text('文吏候選池','文吏候補一覧')} · ${count}${pool.waiting.length?text('　待補 ','　補欠 ')+pool.waiting.length:''}</button></div>`;
  }
  function poolButton(person,action,title,disabled=false){
   return `<button data-pool-action="${action}" data-key="${escape(person.id)}" ${disabled||pending||isPreview()||getView()?.game?.phase!=='city'?'disabled':''}>${title}</button>`;
  }
  function renderPool(){
   const view=getView(),id=active.city,record=view?.game?.cities?.[id],pool=data(view)?.candidates;
   if(!pool||record?.owner!==view.game.player)return;
   const rules=data(view).rules,fee=rules.hire_gold,full=occupancy(view,id)>=view.catalog.rules.city_officer_capacity;
   const book=pool.family_enabled;
   function row(p,index,waiting){
    const hire=poolButton(p,'hire',text('雇用','雇用')+' · '+fee+text(' 金',' 金'),full||record.gold<fee||!bookReady('hire_staff'));
    const admit=poolButton(p,'admit',text('補入候選池','候補に追加'),pool.main.length>=pool.limit);
    const refresh=poolButton(p,'refresh',text('刷新','入替')+' · '+pool.refresh_gold+' 金',record.gold<pool.refresh_gold||!bookReady('refresh_staff'));
    const marry=book?poolButton(p,'marry',text('賜婚','縁組'),!bookReady('strategy')):'';
    const drop=poolButton(p,'drop',text('清退','除外'));
    const first=index===0&&!waiting?text(' · 最早入池',' · 最古の候補'):'';
    return `<section class="staff-pool-row"><strong>${index+1}. ${escape(label(cityName(p.site)))}${first}</strong>
     ${card(p,{candidate:true})}<div class="staff-pool-actions">${waiting?admit:hire}${refresh}${marry}${drop}</div></section>`;
   }
   const title=text('文吏候選池','文吏候補一覧')+' · '+pool.main.length+'/'+pool.limit;
   const body=`<div data-civil-staff-dialog="pool" data-l10n-native="${locale()}">
    <p><strong>${escape(label(cityName(id)))}</strong> · ${record.gold} 金 · ${text('在籍','在籍')} ${occupancy(view,id)}/${view.catalog.rules.city_officer_capacity}</p>
    ${bookHint('refresh_staff')}
    <p class="small">${text('由早到晚排列。滿額時新推薦替換最早入池者。雇用或刷新各用一張命令書，刷新後原人選離開。','古い順に表示。満員時は最古の候補から入れ替わります。雇用・入替は各命令書1枚。入替前の候補は戻りません。')}</p>
    ${book?'<p class="small">'+text('候選人只能受配。婚後在配偶城池居住，復聘前不領俸。','候補は縁組の相手にのみ指定できます。婚後は配偶者の都市に住み、再雇用まで無給です。')+'</p>':''}
    ${active.error?`<p role="alert">${text('請核對最新名冊與資源。','最新の名簿と資金をご確認ください。')}</p>`:''}
    ${pool.main.map((p,i)=>row(p,i,false)).join('')||text('暫無候選','候補なし')}
    ${pool.waiting.length?`<h3>${text('待補人選','補欠候補')} · ${pool.waiting.length}</h3><p>${text('來自已滅亡勢力。空出名額後可指定補入，也可直接賜婚或清退。','滅亡した勢力からの候補です。空席ができたら追加できます。縁組・除外はすぐにできます。')}</p>${pool.waiting.map((p,i)=>row(p,i,true)).join('')}`:''}
   </div>`;
   if(openDialog(title,body,`<button id="staff-pool-back">${text('返回本城','都市へ戻る')}</button><button data-cancel>${text('關閉','閉じる')}</button>`)===undefined)return;
   query('#staff-pool-back').onclick=()=>open(id);
   bindPool(view);
   i18n?.apply?.();
  }
  function bindPool(view){
   const token=active,city=token.city;
   const ready=()=>active===token&&!pending&&!isBusy()&&!isPreview()&&getView()===view;
   for(const button of dialog?.querySelectorAll?.('[data-pool-action]')||[]){
    button.onclick=async()=>{
     if(!ready())return;
     const {key:candidate,poolAction:action}=button.dataset,pool=data(view).candidates;
     const person=[...pool.main,...pool.waiting].find(p=>p.id===candidate);
     if(!person)return;
     const back=returnToList();
     const run=async(kind,payload)=>{
      if(!ready())return;
      pending=true;button.disabled=true;token.error=false;
      try{token.error=await command(kind,payload)===false;}
      catch{token.error=true;}
      finally{pending=false;back();}
     };
     if(action==='hire')return run('hire_staff',{city,candidate,from_pool:true});
     if(action==='refresh')return run('refresh_staff',{city,candidate});
     if(action!=='marry'&&action!=='drop')return run('manage_staff',{city,candidate,action});
     const marry=action==='marry';
     let choices;
     if(marry){
      pending=true;button.disabled=true;
      try{choices=await options.readFamily(view);}
      catch{token.error=true;}
      finally{pending=false;button.disabled=false;}
      if(!ready()||!button.isConnected)return;
      if(!choices?.get(candidate)?.pool_only){token.error=true;back();return;}
     }
     const match=choices?.get(candidate);
     const mates=marry?[...choices.values()].filter(p=>!p.pool_only&&p.owner===view.game.player&&
       p.female!==match.female&&p.surname!==match.surname&&(!p.wife||p.used<p.limit))
       .sort((a,b)=>Math.abs(a.age-match.age)-Math.abs(b.age-match.age)):[];
     const name=escape(label(person.name)),title=text(marry?'賜婚':'清退',marry?'縁組':'除外');
     const picker=mates.length?`<label class="field">${text('指定本方配偶 · 由對方所在城支付 40 金','自勢力の相手を指定 · 相手の都市が金40を負担')}
       <select id="staff-pair">${mates.map((p,i)=>`<option value="${i}">${escape(label(p.name))} · ${p.age}${text('歲','歳')} · ${escape(label(cityName(p.city)))}${p.wife?text(' · 納妾',' · 側室'):''}</option>`).join('')}</select></label>`:text('目前沒有符合條件的配偶。','条件を満たす相手がいません。');
     const hint=marry?picker:text('清退後無法找回這位候選人。','除外した候補は戻りません。');
     if(openDialog(title,`<div data-civil-staff-dialog="confirm" data-l10n-native="${locale()}"><strong>${name}</strong><p>${hint}</p></div>`,
       `<button id="staff-pool-cancel">${text('取消','取消')}</button><button id="staff-pool-confirm" ${marry&&!mates.length?'disabled':''}>${title}</button>`)===undefined)return;
     query('#staff-pool-cancel').onclick=back;
     const confirm=query('#staff-pool-confirm');
     confirm.onclick=()=>{
      if(!confirm.isConnected||!ready())return;
      if(!marry)return run('manage_staff',{city,candidate,action});
      const a=mates[Number(query('#staff-pair').value)];
      return run('strategy',{city:a.city,action:'marry',first:a.key,second:candidate,secondary:a.wife});
     };
    };
   }
  }
  function renderCity(){
   const view=getView(),row=city(view,active.city),record=view?.game?.cities?.[active.city];
   if(!view?.game||!record||!row)return;
   const rules=data(view).rules||{},candidate=row.candidate,reason=reasons[row.blocked_reason];
   const body=`<div data-civil-staff-dialog="city" data-civil-staff-city="${escape(active.city)}" data-l10n-native="${locale()}">${summary(view,active.city,{locale:locale(),cityName:id=>label(cityName(id))})}${poolLink(view,record)}${bookHint('hire_staff')}<p>${text(`內政編制 ${row.effective_count??row.occupancy}/${row.minimum??row.target}人；本城推薦上限 ${row.limit}人。`,`内政の人員 ${row.effective_count??row.occupancy}/${row.minimum??row.target}人。都市の推薦枠は${row.limit}人です。`)}</p><h3>${text('本城文吏','この都市の文吏')}</h3>${row.employees?.length?row.employees.map(p=>card(p)).join(''):`<p>${text('本城尚未雇用文吏。','この都市には雇用済みの文吏がいません。')}</p>`}${row.former?.length?`<h3>${text('本城離職文吏','退職した文吏')}</h3><p>${text(`復聘需空位、一張命令書及 ${rules.hire_gold} 金。`,`再雇用には空席、命令書1枚と金${rules.hire_gold}が必要です。`)}</p>${row.former.map(p=>card(p)).join('')}`:''}<h3>${text('本期候選','現在の候補')}</h3>${candidate?card(candidate,{candidate:true})+(data(view).candidates&&row.can_reject?poolButton(candidate,'keep',text('暫緩雇用，保留人選','雇用を保留して候補に残す')):''):`<p>${text('目前沒有候選；每月上旬依實際缺編與冷卻條件推薦。','現在の候補はいません。月の上旬に人員不足と休止期間の条件に従って推薦されます。')}</p>`}${row.cooldown_until_month>(data(view).current_month??0)?`<p class="small">${text(`推薦冷卻至${month(row.cooldown_until_month,locale())}。`,`${month(row.cooldown_until_month,locale())}まで推薦を休止します。`)}</p>`:''}<p class="small" id="civil-staff-boundary" role="status">${candidate&&reason?reason[locale()==='ja'?1:0]:''}</p><p>${text(`雇用費資金${rules.hire_gold??60}；每人每月薪俸資金${rules.monthly_salary??5}。`,`雇用費は資金${rules.hire_gold??60}、一人の月額俸給は資金${rules.monthly_salary??5}。`)}</p>${active.error?`<p class="staff-command-error" role="alert">${text('操作未完成，請核對最新資源與候選後重試。','操作を完了できませんでした。最新の資源と候補を確認して、再度お試しください。')}</p>`:''}${row.employees?.length?searchBody(row):''}${rulesBody(rules)}</div>`;
   const buttons=`<button data-cancel>${text('返回戰役','戦役へ戻る')}</button><button id="staff-registry">${text('我方文吏名冊','自勢力の文吏名簿')}</button>${candidate?`<button id="reject-civil-staff" ${pending||isPreview()||!row.can_reject?'disabled':''}>${text('拒絕本期候選','今回の候補を断る')}</button><button id="hire-civil-staff" class="primary" ${pending||isPreview()||!bookReady('hire_staff')||!row.can_hire?'disabled':''}>${text('確認雇用','雇用を確定')}</button>`:''}`;
   if(openDialog(text(`地方文吏 · ${label(cityName(active.city))}`,`地方文吏・${label(cityName(active.city))}`),body,buttons)===undefined)return;
   bindService();
   const poolButtonLink=query('#staff-pool');
   if(poolButtonLink)poolButtonLink.onclick=()=>{if(!pending){active={kind:'pool',city:active.city};renderPool();}};
   bindPool(view);
   query('#staff-registry').onclick=()=>openRegistry();
   for(const [selector,kind] of [['#hire-civil-staff','hire_staff'],['#reject-civil-staff','reject_staff']]){
    const button=query(selector);if(!button)continue;
    button.onclick=async()=>{
     const current=city(getView(),active.city);
     if(pending||isBusy()||isPreview()||!bookReady(kind)||!candidate||current?.candidate?.id!==candidate.id||!(kind==='hire_staff'?current.can_hire:current.can_reject))return;
     const token=active,back=returnToList();pending=true;button.disabled=true;
     const other=query(selector==='#hire-civil-staff'?'#reject-civil-staff':'#hire-civil-staff');if(other)other.disabled=true;
     try{token.error=await command(kind,{city:token.city,candidate:candidate.id})===false;}catch{token.error=true;}
     finally{pending=false;back();}
    };
   }
   const searchActor=query('#staff-search-actor'),searchTarget=query('#staff-search-target'),search=query('#staff-search-confirm');
   if(searchActor)searchActor.onchange=()=>{active.actor=searchActor.value;};
   if(searchTarget)searchTarget.onchange=()=>{active.target=searchTarget.value;};
   if(search)search.onclick=async()=>{
    if(pending||isBusy()||isPreview()||!bookReady('staff_recruit')||!row.can_search||!active.actor||active.target==='')return;
    const token=active,back=returnToList();pending=true;search.disabled=true;
    try{token.error=await command('staff_recruit',{city:token.city,actor:token.actor,officer:root.GameOfficerChoices?.ref?root.GameOfficerChoices.ref(token.target):(/^clerk-[0-9]{6,12}$/.test(String(token.target))?token.target:Number(token.target))})===false;}catch{token.error=true;}
    finally{pending=false;back();}
   };
   i18n?.apply?.();
  }
  function renderRegistry(){
   const view=getView();if(!view?.game)return;
   const source=data(view)?.people||[],people=(Array.isArray(source)?source:Object.values(source)).filter(p=>p.owner===view.game.player).sort((a,b)=>a.city.localeCompare(b.city)||a.id.localeCompare(b.id));
   const q=active.search||'',matches=people.filter(p=>[p.name,cityName(p.city),label(p.name),label(cityName(p.city))].some(v=>String(v).includes(q)));
   const body=`<div data-civil-staff-dialog="registry" data-l10n-native="${locale()}"><p>${text(`我方文吏${people.length}人。這些是架空的地方行政人員，與${view.catalog.library?.length??0}名歷史人物分開登記。`,`自勢力の文吏は${people.length}人です。架空の地方行政人員で、歴史人物${view.catalog.library?.length??0}人とは別に登録されています。`)}</p><label class="field">${text('搜尋姓名或城池','名前・都市を検索')}<input id="staff-search" type="search" value="${escape(q)}"></label><div class="civil-staff-registry-results">${active.error?`<p role="alert">${text('操作未完成，請核對最新名冊。','操作できませんでした。最新の名簿をご確認ください。')}</p>`: ''}${matches.map(p=>`<section><h3>${escape(label(cityName(p.city)))}</h3>${card(p)}</section>`).join('')||`<p>${text('沒有符合條件的文吏。','条件に合う文吏はいません。')}</p>`}</div></div>`;
   if(openDialog(text('地方文吏名冊','地方文吏の名簿'),body,`<button data-cancel>${text('返回戰役','戦役へ戻る')}</button>`)===undefined)return;
   bindService();
   const input=query('#staff-search');input.oninput=()=>{active.search=input.value;const start=input.selectionStart;renderRegistry();const next=query('#staff-search');next.focus?.();next.setSelectionRange?.(start,start);};
   i18n?.apply?.();
  }
  function refresh(){
   if(disposed||!showing())return;
   const restore=returnToList();
   restore();
  }
  function open(id){if(disposed||isBusy()||!city(getView(),id))return false;active={kind:'city',city:id};renderCity();return true;}
  function openRegistry(){if(disposed||isBusy()||!getView()?.game)return false;active={kind:'registry',search:''};renderRegistry();return true;}
  doc?.addEventListener?.('game-language-change',refresh);
  return {open,openRegistry,refresh,dispose(){disposed=true;active=null;doc?.removeEventListener?.('game-language-change',refresh);}};
 }
 const api=Object.freeze({data,city,count,occupancy,month,portrait,attributes,summary,create});
 if(typeof module!=='undefined'&&module.exports)module.exports=api;
 if(root)root.GameCivilStaff=api;
})(typeof window!=='undefined'?window:globalThis);
