/* Original three development commands. Quotes never consume campaign RNG. */
(function(root){
 'use strict';
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const kinds=Object.freeze({develop_land:['開墾土地','土地の開墾'],develop_industry:['開發產業','産業の開発'],develop_population:['町開發（人口）','町の開発（人口）']});
 const choose=(locale,tc,ja)=>locale==='ja'?ja:tc;
 const row=(v,id)=>v?.catalog?.city_development?.cities?.[id];
 const range=(a,b)=>Number.isFinite(a)&&Number.isFinite(b)?a===b?String(a):`${a}–${b}`:'—';
 function summary(view,id,locale=null){
  const c=row(view,id);if(!c)return '';
  if(!locale)return ['zh-Hant','ja'].map(l=>`<div data-locale-only="${l}" data-l10n-native="${l}">${summary(view,id,l)}</div>`).join('');
  return `<dl class="development-stats" data-city-development="${esc(id)}">${[
   [c.grazing===100?choose(locale,'牧地整備','牧草地整備'):c.grazing?choose(locale,'農牧整備','農牧地整備'):c.land_cap?choose(locale,'耕地整備','農地整備'):choose(locale,'土地','土地'),c.land,c.land_cap??999],c.revenue?[choose(locale,'本月市稅','今月の市税'),c.revenue.tax]:[choose(locale,'產業','産業'),c.industry,999],
   [choose(locale,'人口','人口'),c.population],[choose(locale,'統治度','統治度'),c.governance,100]
  ].map(([k,v,cap])=>`<div><dt>${k}</dt><dd>${esc(v)}${cap?`<small> / ${cap}</small>`:''}</dd></div>`).join('')}</dl>`;
 }
 const farmNames={civil:['民屯・官牛','民屯・官牛'],civil_private:['民屯・私牛','民屯・私牛'],military:['軍屯','軍屯'],water:['興修水利','灌漑整備'],front:['前線屯田','前線屯田']};
 const civil=k=>k==='civil'||k==='civil_private';
 const farmJapanese={'軍屯主將':'軍屯主将','勸農官':'勧農官','典農中郎將':'典農中郎将','廣淮陽渠':'広淮陽渠','黃沙勸農':'黄沙の勧農'};
 const cattleRegions={
  wa:['《魏志》記倭地無牛。此檔不設牛耕民屯，仍可開墾。','『魏志』では倭に牛はいないとされます。牛を使う民屯は選べません。通常の開墾は可能です。'],
  mahan:['馬韓有牛，史載用於送葬。此檔不安排役牛，仍可開墾。','馬韓では葬送に牛を用いたと伝わります。役牛を使う民屯は選べません。通常の開墾は可能です。'],
  buyeo:['夫餘善養牲，有牛加之職。供牛規模為推定。','夫余では家畜を飼い、牛加という官職がありました。供給力は推定です。'],
  yilou:['挹婁有牛馬，規模不詳。','挹婁に牛馬の記録があります。規模は不明です。'],
  dongye:['濊以牛馬作賠償，產量不詳。','濊では牛馬を賠償に用いました。生産量は不明です。'],
  okjeo:['東沃沮牛馬少，本地官牛、私牛各可供 4 屯。','東沃沮は牛馬が少なく、地元の官牛・私牛はそれぞれ4屯分です。'],
  han:['辰韓、弁韓有役使牛馬的記載。','辰韓・弁韓には牛馬を使役した記録があります。'],
  xianbei:['軻比能一帶曾驅牛馬互市，供牛規模為推定。','軻比能らは牛馬を連れて交易しました。供給力は推定です。'],
  steppe:['北方及西北草原牧區（推定）','北方・西北の草原牧畜地（推定）'],
  di:['《魏略》記氐人耕種養牛，供牛規模為推定。','『魏略』は氐の農耕と牛の飼育を記します。供給力は推定です。'],
  kunlun:['《魏略》提及南山黃牛羌，當地役牛數未詳。','『魏略』に南山の黄牛羌が見えます。役牛の数は不明です。'],
  highland:['高地畜力未折算為可調出的耕牛。','高地の家畜は他都市向けの耕牛に算入しません。'],
  shule:['疏勒曾貢封牛，當地繁育規模未詳。','疏勒は封牛を献上しました。現地での繁殖規模は不明です。'],
  oasis:['西域綠洲，役牛規模未詳。','西域のオアシス。役牛の数は不明です。'],
  central:['中亞河谷與綠洲牛源（推定）','中央アジアの河谷・オアシスの牛産地（推定）'],
  zebu:['南亞瘤牛分布區（推定）','南アジアのコブウシ分布域（推定）'],
  southwest_border:['永昌徼外役牛供應規模未詳。','永昌の境外における役牛の供給力は不明です。'],
  jincheng:['金城 · 蘇則招撫羌胡，獲牛羊賑濟貧老。','金城 · 蘇則は羌・胡を招き、牛や羊を得て困窮者や老人を救いました。'],
  hedong:['河東 · 杜畿勸民畜養母牛。','河東 · 杜畿は民に雌牛の飼育を勧めました。'],
  nanzhong:['南中 · 李恢在南中徵集耕牛、戰馬以供軍需。','南中 · 李恢は南中で耕牛や軍馬を徴発し、軍需に充てました。'],
  zhouhu:['州胡 · 《三國志》記州胡人喜養牛豬。','州胡 · 『三国志』によると州胡では牛や豚を好んで飼いました。'],
  north:['西北與北邊牧區（推定）','西北・北辺の牧畜地（推定）'],
  southwest:['巴蜀與西南山地（推定）','巴蜀・西南の山地（推定）'],
  south:['江淮、江南與嶺南農區（推定）','江淮・江南・嶺南の農耕地（推定）']
 };
 function oxen(o,locale){
  if(!o)return '';
  const t=(a,b)=>choose(locale,a,b),region=cattleRegions[o.district];
  const neighbors=o.sources.map(([name,n])=>esc(name)+' '+n).join('、');
  return '<p class="small" data-cattle>'+t('官牛可供','官牛の供給力')+' '+o.total+t(' 屯（本地 ',' 屯（地元 ')+o.local+
   (o.purchased?' · '+t('購得 ','購入分 ')+o.purchased:'')+
   (neighbors?' · '+t('鄰城調入 ','隣接都市から ')+neighbors:'')+'）'+
   (o.pending?'<br>'+t('在途 ','輸送中 ')+o.pending+t(' 屯 · 抵達後才計入官牛',' 屯分・到着後に加算'):'')+
   (region?'<br>'+t(...region):'')+'</p>';
 }
 function market(o,view,locale,translate){
  if(!o?.shortage)return '';
  const t=(a,b)=>choose(locale,a,b);
  const need=t('缺官牛 ','官牛の不足 ')+o.shortage+t(' 屯',' 屯分');
  const labels={land:t('陸路','陸路'),river:t('內河','河川'),sea:t('海路','海路'),
   passage:t('未獲通行許可','通行不許可'),storm:t('颱風','台風'),battle:t('交戰','戦闘'),blockade:t('封港','封鎖')};
  const closed=o.excluded?.length?'<details id="cattle-excluded"><summary>'+t('停用的直達商路','通行できない直行路')+
   '</summary>'+o.excluded.map(e=>'<p>'+esc(translate(e.name))+' · '+labels[e.mode]+' · '+
    e.via.map(k=>esc(translate(k))).join('、')+labels[e.reason]+'</p>').join('')+'</details>':'';
  if(!o.offers?.length)return closed+'<p class="small">'+need+t(' · 暫無可通商的產牛地，可選私牛。',' · 取引可能な産地がありません。私牛も選べます。')+'</p>';
  if(o.pending!=null){
   const amounts=[...new Set(o.offers.map(b=>b.amount))].sort((a,b)=>b-a);
   return '<details id="cattle-market"><summary>'+t('商隊購牛','商隊で購入')+' · '+need+'</summary>'+
    '<label class="field">'+t('購買數量','購入量')+'<select id="cattle-amount">'+amounts.map(n=>'<option value="'+n+'">'+n+' 屯</option>').join('')+'</select></label>'+
    '<label class="field">'+t('排序','並べ替え')+'<select id="cattle-sort"><option value="cheap">'+t('最低到岸價','総額が安い順')+'</option><option value="fast">'+t('最早到貨','到着が早い順')+'</option></select></label>'+
    '<label class="field">'+t('產地及運期','産地と日数')+'<select id="cattle-source"></select></label>'+
    '<div id="cattle-route"></div><p id="cattle-cost" role="status"></p>'+
    '<button type="button" id="cattle-buy">'+t('確認發運 · 命令書 1 張','輸送を発注・命令書 1 枚')+'</button></details>'+closed;
  }
  const options=o.offers.map((b,i)=>{
   const realm=view.catalog.factions?.find(f=>f.id===b.seller);
   const name=realm?.display_name||realm?.name||b.seller;
   const terms=b.terms==='commerce'?t('通商約','通商協定'):b.terms==='friendly'?t('友好','友好'):t('一般','通常');
   return '<option value="'+i+'">'+esc(translate(name))+' · '+esc(translate(b.name))+'　'+terms+' · '+b.hops+
     t(' 段路',' 区間')+' · '+b.unit+t(' 金／屯',' 金／屯')+t(' · 餘 ',' · 残り ')+b.stock+'</option>';
  }).join('');
  return '<details id="cattle-market"><summary>'+t('向他勢力購牛','他勢力から耕牛を購入')+' · '+need+
   '</summary><label class="field">'+t('賣方與產地','売り手と産地')+'<select id="cattle-source">'+options+
   '</select></label><label class="field">'+t('購買數量與合計','購入量と合計')+'<select id="cattle-amount"></select></label>'+
   '<button type="button" id="cattle-buy">'+t('購買耕牛 · 命令書 1 張','耕牛を購入 · 命令書 1 枚')+'</button>'+
   '<span id="cattle-cost" class="small" role="status"></span></details>';
 }
 const serviceHistory={
  loulan:['魏晉時，樓蘭的西域長史掌屯田與戍守。屯兵引水灌田，種植粟、糜與大麥。','魏晋の時代、楼蘭の西域長史は屯田と守備を担いました。屯兵は水を引いて畑を灌漑し、粟や黍、大麦を育てました。'],
  huai:['鄧艾建議在淮北、淮南分屯五萬人，常留四萬人耕守，修渠兼顧灌溉和漕運。','鄧艾は淮北と淮南に計五万人を置き、常時四万人で耕作と守備に当たるよう提案しました。水路は灌漑と輸送を兼ねました。'],
  wei_river:['諸葛亮北伐至五丈原，分兵在渭水沿岸與居民雜耕，以便久駐。','諸葛亮は北伐で五丈原に至り、長期の駐屯に備えて兵の一部に渭水沿いで住民とともに耕作させました。'],
  tazhong:['姜維退駐沓中。據《華陽國志》，他曾請往沓中種麥，以避朝中壓力。','姜維は沓中に退きました。『華陽国志』には、宮中の圧力を避けるため沓中で麦作を願い出たとあります。'],
  xiangcheng_office:['許下屯田後，潁川境內設襄城典農中郎將，至咸熙元年改郡。','許での屯田開始後、潁川に襄城典農中郎将を置き、264年に郡に改めました。'],
  piling_office:['毗陵典農校尉治毗陵縣，領毗陵、武進、雲陽，兼理屯田與地方事務。','毘陵典農校尉は毘陵県に置かれ、毘陵・武進・雲陽の屯田と地方行政を担いました。'],
  piling:['赤烏年間，新都都尉陳表與吳郡都尉顧承率部會佃毗陵。','赤烏年間、新都都尉の陳表と呉郡都尉の顧承は部下を率いて毗陵に集まり、共同で耕作しました。']
 };
 function agriculture(detail){
  const number=value=>esc(value),signed=value=>number(value>0?'+'.concat(value):value);
  const rate=value=>number(value)+'%',times=value=>number(value.toFixed(3))+'×';
  const render=locale=>{
   const field=(tc,ja,value,key)=>'<div><dt>'+choose(locale,tc,ja)+'</dt><dd data-agriculture-'+key+'>'+value+'</dd></div>';
   const land=detail.fields;
   const grazing=land?.system==='pasture', mixed=land?.system==='mixed';
   const title=grazing?choose(locale,'牧業與月收支明細','牧畜と月間収支の内訳'):mixed?choose(locale,'農牧與月收支明細','農牧と月間収支の内訳'):choose(locale,'農業與月收支明細','農業と月間収支の内訳');
   const stage=['前期','中期','後期'][detail.land_stage-1];
   const f=detail.farming,local=label=>esc(locale==='ja'?farmJapanese[label]||label:label);
   return '<details data-locale-only="'+locale+'" data-l10n-native="'+locale+'" data-city-agriculture><summary>'+title+'</summary><dl class="development-stats">'+
    field('居民人口','住民人口',number(detail.population),'population')+
    field('町等級','町の段階',number(detail.town),'town')+
    (detail.construction_workers?field('營建工役','建設工事中',number(detail.construction_workers),'construction-workers'):'')+
    (detail.canal_workers?field('修渠徵工','運河工事中',number(detail.canal_workers),'canal-workers'):'')+
    (land?
     field('轄區面積','管轄面積',number(land.district)+' km²','district')+
     (grazing?'':field('已墾 / 可墾','開墾済み / 上限',number(land.farm)+' / '+number(land.farm_cap)+' km²','area')+
      (land.improved?field('水利新增上限','水利による拡張枠','+'+number(land.improved)+' km²','improved'):'')+
      (land.irrigation?field('水利單產加成','水利による単収増','+'+land.irrigation+'%','irrigation'):'')+
      (land.clearing?field('開墾中 / 剩餘人旬','開墾中 / 残り人旬',number(land.clearing)+' km² / '+number(land.remaining),'clearing'):'')+
      (land.dormant?field('失修待復耕','復旧待ち',number(land.dormant)+' km²','dormant'):'')+
      field('實耕面積','耕作面積',number(land.crop_worked)+' km²','worked')+
      field('每 km² 基礎月糧','月間基礎収量 / km²',number(land.yield_per_km2),'yield'))+
     (mixed||grazing?
      field('已闢牧地 / 可牧','牧草地 / 上限',number(land.pasture)+' / '+number(land.pasture_cap)+' km²','pasture')+
      field('放牧面積','放牧面積',number(land.grazed)+' km²','grazed')+
      field('牧草季節倍率','牧草の季節補正',rate(land.pasture_season),'pasture-season')+
      field('乳肉折糧 / km² · 月','乳肉の月間食糧換算 / km²',number(land.pastoral_yield),'pastoral-yield'):'')+
     field('整備 / 本地上限','整備 / 地域上限',number(detail.land)+' / '+number(land.grade_limit),'grade')+
     field('月糧可養人口（未扣軍糧）','扶養人口（軍糧控除前）',number(land.supported),'supported')+
     field('超出自給人口','自給を超える人口',number(land.excess),'excess')+
     field('每月民糧缺口（需庫糧或購糧）','住民の月間不足（備蓄・購入で補給）',number(land.grain_gap),'deficit')+
     field('全區基準月糧 / 可養人口','整備完了時の基準月収 / 扶養人口',number(land.peak)+' / '+number(land.peak_population),'peak'):
     field('計入產糧人口','生産対象人口',number(detail.effective_population)+' / '+number(detail.population_cap),'effective-population')+
    field('人口產糧倍率','人口の収穫倍率',times(detail.population_multiplier),'population-multiplier'))+
    field('町產糧加成','町の収穫補正','+'+rate(detail.town_bonus_percent),'town-bonus')+
    (land?'':field('土地與開墾階段','土地・開墾段階',number(detail.land)+' · '+stage,'land-stage')+
    field('土地開發倍率','土地の収穫倍率',times(detail.land_multiplier),'land-multiplier'))+
    (detail.taxation?field('徵收能力','徴収力',rate(detail.tax_rate),'tax'):field('稅率','税率',rate(detail.tax_rate),'tax'))+
    field('災害損傷','災害損傷',number(detail.damage)+'/50','damage')+
    (detail.farming?field('自然糧產','自然収量',rate(detail.farming.natural/10),'natural')+
     field('含農政倍率','農政込みの倍率',rate(detail.farming.total/10),'farming'):'')+
    (f?.kind?field('屯田','屯田',choose(locale,...farmNames[f.kind])+' '+f.level+'/3'+(f.active?'':choose(locale,'（暫停）','（休止）')),'farm')+
     field(local(f.office),local(f.office),esc(f.officer||choose(locale,'待委任','空席')),'office'):'')+
    (f?.teams?field('屯田客','屯田民',number(f.teams)+'屯 · '+number(f.teams*50)+'人','tenants')+
     field('官民分成','官民の配分',number(f.tenths*10)+'% · '+number(100-f.tenths*10)+'%','share'):'')+
    (f?.split?field('本月屯田增量','今月の屯田増収',number(f.split.harvest),'crop')+
     field('其中入倉','うち官倉へ',number(f.split.public),'public')+
     (civil(f.kind)?field('屯戶留糧','屯田民の取り分',number(f.split.retained),'retained'):''):'')+
    (f?.duty&&['military','front'].includes(f.kind)?
     field('留城現役','在城の現役兵',number(f.duty.garrison),'garrison')+
     field('耕守','耕作と守備',number(f.active?f.duty.workers:0),'workers')+
     field(f.duty.alarm?'應戰':'輪休',f.duty.alarm?'迎撃':'交代休養',number(f.active?f.duty.relief:f.duty.garrison),'relief'):'')+
    (f?.policy?field('史實推廣','史実の奨励策',local(f.policy)+' +2%','policy'):'')+
    field('常規月產糧','月間の通常収穫',number(detail.regular_grain),'production')+
    field('民政官累計加成','民政官の累積補正','+'+number(detail.civil_bonus),'civil-bonus')+
    field('居民月耗糧','住民の月間消費',number(detail.civilian_grain)+' ('+rate(detail.resident_rate_percent)+')','civilian')+
    field('現役兵月耗糧','現役兵の月間消費',number(detail.active_grain),'active')+
    field('預備兵月耗糧','予備兵の月間消費',number(detail.reserve_grain),'reserve')+
    field('應付金糧月俸','月俸の金・兵糧',number(detail.wage_gold)+' / '+number(detail.wage_grain),'payroll')+
    (detail.tax_movement?field('借還民糧','民との貸借',signed(detail.tax_movement),'tax-balance'):'')+
    field('月淨糧（含月俸）','兵糧月間収支（俸給込み）',signed(detail.net_grain),'net')+
    (f?.cattle_stock!=null?field('本年可售牛力','今年の売却枠',number(f.cattle_stock)+' 屯','cattle-stock'):'')+
    '</dl>'+oxen(f?.oxen,locale)+(f?.reformed?`<p class="small">${choose(locale,'已罷屯田官，民屯歸郡縣。軍屯照舊。','屯田官を廃止し、民屯を郡県の管理に戻しました。軍屯は存続します。')}</p>`:'')+
    (serviceHistory[f?.example]?`<p class="small" data-farm-history>${choose(locale,'軍屯史例','軍屯の史例')}　${choose(locale,...serviceHistory[f.example])}</p>`:'')+'</details>';
  };
  return ['zh-Hant','ja'].map(render).join('');
 }
 function quote(view,id,actor,kind){return row(view,id)?.actor_quotes?.[String(actor)]?.[kind]||null;}
 function create({getView,cityName,openDialog,command,dialog,i18n,isBusy=()=>false,isPreview=()=>false}){
  let active=null,pending=false;
  const locale=()=>i18n.locale==='ja'?'ja':'zh-Hant',text=(tc,ja)=>choose(locale(),tc,ja);
  const query=s=>dialog.querySelector(s);
  const identity=v=>JSON.stringify([v?.catalog?.scenario_id,v?.game?.player,v?.game?.seed,v?.game?.turn]);
  const valid=token=>active===token&&dialog.open&&!!query('[data-development-dialog]')&&identity(getView())===token.identity&&getView()?.game?.cities?.[token.city]?.owner===token.owner;
  const actors=()=>root.GameFacilities?.sortActors(row(getView(),active.city)?.eligible_actors,getView())||row(getView(),active.city)?.eligible_actors||[];
  const name=id=>getView()?.catalog?.names?.[String(id)]||String(id);
  function readyNow(token){const v=getView(),q=quote(v,token.city,token.actor,token.kind);return !pending&&!isBusy()&&!isPreview()&&v?.game?.phase==='city'&&q?.eligible===true&&v.game.cities[token.city]?.gold>=q.gold_max&&actors().some(id=>String(id)===String(token.actor))&&root.GameCommandBooks?.can(v,token.kind)===true;}
  function render(){
   if(!active)return;
   const token=active,v=getView(),c=row(v,token.city);if(!c)return;
   const scroll=valid(token)?dialog.scrollTop:0;
   const available=[...actors()].sort((a,b)=>(quote(v,token.city,b,token.kind)?.skill??0)-(quote(v,token.city,a,token.kind)?.skill??0));if(!available.some(id=>String(id)===String(token.actor)))token.actor=available[0]??null;
   const q=quote(v,token.city,token.actor,token.kind),cash=v.game.cities[token.city].gold;
   const governorBonus=Number.isInteger(q?.governor_bonus_percent)?'+'+q.governor_bonus_percent+'%':'—';
   const ready=!pending&&!isBusy()&&!isPreview()&&v.game.phase==='city'&&q?.eligible===true&&cash>=q.gold_max&&root.GameCommandBooks?.can(v,token.kind)===true;
   const f=v.catalog.city_agriculture?.[token.city]?.farming;
   const expansion=c.grazing===100?text('開闢牧地','牧草地の整備'):c.grazing?text('開發農牧地','農牧地の整備'):text('開墾土地','土地の開墾');
   const options=token.kind==='develop_land'&&f?.choices?.length?f.choices:[];
   if(!options.includes(token.farm))token.farm='';
   const tenure=f?.kind?` · ${text(...farmNames[f.kind])} ${f.level}/3 · ${esc(locale()==='ja'?farmJapanese[f.office]||f.office:f.office)} ${esc(f.officer||text('待委任','空席'))}`:'';
   const current=f?`<p class="small" id="development-tenure">${text('自然糧產','自然収量')} ${f.natural/10}% → ${text('含農政','農政込み')} ${f.total/10}%${tenure}</p>`:'';
   const share=f?.split&&civil(f.kind)?`<p class="small" id="development-share">${f.teams}屯 · ${f.teams*50}人　${text('月增產','月間増収')} ${f.split.harvest} · ${text('官倉','官倉')} ${f.split.public} · ${text('屯戶留糧','屯田民の取り分')} ${f.split.retained}</p>`:'';
   const o=f?.oxen;
   const cattle=oxen(o,locale())+(o&&options.includes('civil')?
    '<p class="small" id="development-cattle">'+text('下次開墾可編','次の開墾で編成可能')+'　'+
    text('官牛','官牛')+' '+o.public+' 屯 · '+text('私牛','私牛')+' '+o.private+' 屯</p>':'');
   const d=f?.duty;
   const service=d?`<p class="small" id="development-duty" ${['military','front'].includes(token.farm||f.kind)?'':'hidden'}>
    ${text('留城現役','在城の現役兵')} ${d.garrison} · ${text('耕守','耕作と守備')} ${d.workers} · ${d.alarm?text('應戰','迎撃'):text('輪休','交代休養')} ${d.relief}<br>
    ${text('連續軍屯每滿三個月，守軍士氣減 1，最低至 90。','軍屯が3か月続くごとに守備兵の士気が1低下します。下限は90です。')}</p>`:'';
   const farms=options.length?`<label class="field">${text('屯田委任','屯田の任命')}<select id="development-farm">
    <option value="">${text('只開墾，不變更屯田','開墾のみ・屯田は変更なし')}</option>
    ${options.map(k=>`<option value="${k}" ${token.farm===k?'selected':''}>${text(...farmNames[k])}${civil(k)?text(k==='civil'?'（官六民四）':'（官民各半）',k==='civil'?'（官6・民4）':'（官民折半）'):''} · ${k===f.kind||civil(k)&&civil(f.kind)?Math.min(3,f.level+1):1}/3</option>`).join('')}</select></label>
    ${cattle}${market(o,v,locale(),v=>i18n.t(v))}${service}<p class="small">${text('執行武將兼管農事。同類升級，轉種從一級開始。水利助薄地。軍屯須留城現役 500，前線另須鄰敵。','実行武将が農事を担当します。同種は昇級、変更は一段階から。灌漑は痩せ地に有効です。軍屯は在城の現役兵500以上、前線は敵との隣接も必要です。')}</p>`:'';
   openDialog(text('城池開發','都市の開発')+' · '+i18n.t(cityName(token.city)),`<div data-development-dialog>${summary(v,token.city,locale())}${c.revenue?'<p class="small">'+text('本月市稅已計入月金。開礦、製造及銷貨請至「軍議」。','市税は月収に含まれます。採鉱・製造・販売は「軍議」で行えます。')+'</p>':''}<label class="field">${text('執行武將（按開發能力排序）','実行武将（開発能力順）')}<select id="development-actor">${available.map(id=>`<option value="${esc(id)}" ${String(id)===String(token.actor)?'selected':''}>${esc(i18n.t(name(id)))} · ${esc(root.GameFacilities?.attributes(v,id,locale())||'')}</option>`).join('')||`<option value="">${text('無可用武將','行動できる武将がいません')}</option>`}</select></label><label class="field">${text('開發項目','開発項目')}<select id="development-kind">${Object.entries(kinds).filter(([k])=>!c.revenue||k!=='develop_industry').map(([k,labels])=>`<option value="${k}" ${k===token.kind?'selected':''}>${k==='develop_land'?expansion:choose(locale(),...labels)}</option>`).join('')}</select></label>${current}${share}${farms}<p id="development-quote" role="status">${q?.cost_basis?text('復耕田地','農地の復旧')+' · ':''}${q?.skill!=null?text('開發能力','開発能力')+' '+q.skill+' · ':''}${text('資金','資金')} ${range(q?.gold_min,q?.gold_max)} · <span id="development-governor-bonus">${text('太守加成','太守補正')} ${governorBonus}</span> · <span id="development-gain">${text('加成後增幅','補正後の上昇量')} ${range(q?.gain_min,q?.gain_max)}${q?.development==='population'?'人':''}</span> · ${text('統治度','統治度')} +${range(q?.governance_gain_min,q?.governance_gain_max)}${q?.area_max!=null?' · '+expansion+' +'+range(q.area_min,q.area_max)+' km²':''}${q?.labor_per_km?' · '+q.labor_per_km+text(' 人旬/km²，完工後計入',' 人旬/km²、完成後に算入'):''}</p>${root.GameFacilities?.disasterCost?.(q?.cost_basis,locale())||''}${root.GameCommandBooks?.html(v,{kind:token.kind,locale:locale()})||''}<p class="small" id="development-boundary">${!q?text('目前無可執行的武將。','現在、実行できる武将がいません。'):!q.eligible&&q.reason!=='gold'?text('已達上限或目前無法開發。','上限に達しているか、現在は開発できません。'):cash<q.gold_max?text('請備妥費用範圍的最高資金。','費用範囲の最大額を用意してください。'):''}</p><details><summary>${text('規則與來源','規則と出典')}</summary><p class="small">${text('農業以政治 75%、知力 25% 計算，商業以知力 75%、政治 25% 計算。人口開發與一般開發費用依知力。復耕費用另計城池規模、災情、受災面積與治理能力。太守知力加成計入實際增幅。人口以百人為單位。確認後抽取費用與增幅。各城初值、每月收入與旬制為本作適配。統治低於50有經濟損失風險，與防災分開計算。','農業は政治75%・知力25%、商業は知力75%・政治25%。人口開発と通常の開発費用は知力に基づきます。農地の復旧費は都市規模、被害段階、被災面積、行政能力で決まります。実際の上昇量には太守の知による補正が加わります。人口は100人単位です。確認後に費用と上昇量を抽選します。各都市の初期値・月収・旬制は本作の調整です。統治50未満では防災とは別に経済損失の危険があります。')}</p></details></div>`,`<button data-cancel>${text('返回','戻る')}</button><button id="development-confirm" class="primary" ${ready?'':'disabled'}>${text('確認開發','開発を実行')}</button>`);
   query('#development-actor').onchange=e=>{if(pending)return;token.actor=root.GameFacilities?.ref(e.target.value)??e.target.value;token.picked=true;render();};
   if(options.length)query('#development-farm').onchange=e=>{
    if(pending)return;
    token.farm=e.target.value;
    if(d)query('#development-duty').hidden=!['military','front'].includes(token.farm||f.kind);
   };
   if(options.length&&o?.offers?.length){
    const source=query('#cattle-source'),amount=query('#cattle-amount'),buy=query('#cattle-buy');
    const chosen=()=>o.offers[Number(source.value)],sort=query('#cattle-sort');
    if(sort){
     if(token.cattleSort)sort.value=token.cattleSort;
     const refresh=()=>{
      token.cattleSort=sort.value;
      const rows=o.offers.map((b,i)=>[b,i]).filter(([b])=>b.amount===Number(amount.value));
      if(sort.value==='fast')rows.sort(([a],[b])=>a.days-b.days||a.total-b.total);
      source.innerHTML=rows.map(([b,i])=>'<option value="'+i+'">'+esc(i18n.t(b.name))+' · '+b.total+' 金 · '+b.days+' 日 · '+b.turns+' 旬</option>').join('');
      update();
     };
     sort.onchange=amount.onchange=refresh;source.onchange=update;
     refresh();
    }
    function update(){
     const b=chosen(),cost=b.total??(Number(amount.value)*b.unit);
     if(sort){
      const mode={land:text('陸','陸'),river:text('內河','河川'),sea:text('海','海')};
      const realm=v.catalog.factions?.find(f=>f.id===b.seller);
      const terms=b.terms==='commerce'?text('通商約','通商協定'):b.terms==='friendly'?text('友好','友好'):text('一般','通常');
      query('#cattle-route').textContent=i18n.t(realm?.display_name||realm?.name||b.seller)+' · '+terms+' · '+b.unit+text(' 金／屯 · 可售 ',' 金／屯分・販売可能 ')+b.stock+text(' 屯　',' 屯分　')+i18n.t(b.name)+
       b.legs.map(e=>' → '+i18n.t(cityName(e.city))+'（'+mode[e.mode]+' '+e.until+' 日）').join('')+
       (b.market?text(' · 互市減免',' · 互市割引'):'')+
       text('　貨款 ','　代金 ')+b.unit*b.amount+text(' 金 ＋ 運費 ',' 金 ＋ 運賃 ')+b.fee+' 金 ＝ '+cost+' 金'+
       text('。預計第','。到着予定は第')+b.turns+text('旬末，遇阻順延。運單見軍議 → 互市。','旬末。通行止めで延期。軍議の互市で確認できます。');
     }
     const books=root.GameCommandBooks?.can(v,'strategy');
     query('#cattle-cost').textContent='　'+text('現金 ','所持金 ')+cash+
      (cost>cash?text(' · 資金不足',' · 資金不足'):!books?text(' · 命令書不足',' · 命令書不足'):'');
     buy.disabled=pending||cost>cash||!books;
    }
    if(!sort){
     source.onchange=()=>{
     const b=chosen();
     amount.innerHTML=Array.from({length:b.limit},(_,i)=>'<option value="'+(i+1)+'">'+(i+1)+' 屯 · '+(i+1)*b.unit+' 金</option>').join('');
     amount.value=String(Math.min(b.limit,Math.max(1,Math.floor(cash/b.unit))));
     update();
    };
    source.onchange();amount.onchange=update;
    }
    buy.onclick=async()=>{
     if(!valid(token)||getView().revision!==v.revision||pending||isBusy()||isPreview()||buy.disabled)return;
     const {source,seller,unit}=chosen();
     pending=true;buy.disabled=true;
     try{await command('strategy',{action:'buy_oxen',city:token.city,source,seller,unit,amount:Number(amount.value),
       ...(sort?{fee:chosen().fee,days:chosen().days,path:chosen().legs.map(e=>e.route)}:{})});}
     finally{pending=false;if(valid(token))render();}
    };
   }
   query('#development-kind').onchange=e=>{if(pending)return;token.kind=e.target.value;if(!token.picked)token.actor=null;render();};
   query('#development-confirm').onclick=async()=>{
    if(!valid(token)||!readyNow(token))return;
    pending=true;query('#development-confirm').disabled=true;
    try{await command(token.kind,{city:token.city,actor:token.actor,...(token.farm?{farm:token.farm}:{})});}
    finally{pending=false;if(valid(token))render();}
   };
   i18n.apply();
   dialog.scrollTop=scroll;
  }
  function open(id){const v=getView();if(isBusy()||isPreview()||v?.game?.phase!=='city'||v.game.cities[id]?.owner!==v.game.player||!row(v,id))return;active={city:id,owner:v.game.player,identity:identity(v),kind:'develop_land',actor:null};render();}
  const language=()=>{if(active&&valid(active)&&!pending)render();};
  root.document?.addEventListener('game-language-change',language);
  return {open,dispose(){active=null;root.document?.removeEventListener('game-language-change',language);}};
 }
 const api=Object.freeze({kinds,summary,agriculture,quote,create});
 if(typeof module==='object'&&module.exports)module.exports=api;
 root.GameCityDevelopment=api;
})(typeof window==='object'?window:globalThis);
