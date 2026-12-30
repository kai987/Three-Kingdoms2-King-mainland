/* Map 1.2–1.8. Project settled receipts and current recovery quotes only. */
'use strict';
(function(root){
 const layers={
  land:['陸路','陸路'],river:['河運','河川'],sea:['海路','海路'],closed:['交通中斷','通行止め'],
  quake:['地震','地震'],flood:['水災','洪水'],drought:['旱災','干ばつ'],fire:['火災','火災'],
  illness:['疫病','疫病'],tsunami:['海嘯','津波'],lake:['堰塞湖','土砂ダム'],slide:['山崩','山崩れ'],
  wall:['城損','城の被害'],people:['流民','避難民'],history:['歷史災情','過去の災害']
 };
 const regionalLayers={
  dust:['沙塵暴','砂塵嵐'],typhoon:['颱風','台風'],locust:['蝗災','蝗害'],
  cold:['寒潮','寒波'],hail:['雹災','雹害'],snow:['雪災','雪害'],frost:['霜災','霜害']
 };
 const weatherKeys=[...Object.keys(regionalLayers),'flood','drought'];
 const links={
  typhoon:['前一旬颱風帶來的降雨引發洪水','前の旬の台風による雨で洪水が発生'],
  saturation:['前期土壤濕潤，降雨引發洪水','前の旬の雨で地盤が湿り、降雨で洪水が発生'],
  thaw:['積雪消融，河水暴漲','雪解けで増水し、洪水が発生'],
  deficit:['連續三旬少雨，形成旱災','三旬続く少雨で干ばつが発生'],
  coldFrost:['前一旬寒潮提高霜害風險','前の旬の寒波で霜害の危険が上昇'],
  dryDust:['旱後地表乾燥，風沙加劇','干ばつ後の乾いた土壌で砂塵が悪化'],
  dryLocust:['旱後灘地利於蝗群聚集','干ばつ後の干潟でイナゴが密集'],
  receding:['洪水退去後，灘地利於蝗群聚集','洪水が引いた後の干潟でイナゴが密集']
 };
 const orderedWeather=hits=>weatherKeys.filter(key=>hits[key]).map(key=>[key,hits[key]]);
 const risks={
  embers:['fire','餘火可能延燒','残り火に注意'],water:['illness','水源受損，留意防疫','水源被害・防疫に注意'],
  slope:['slide','遇雨恐有泥石流','降雨時に土石流の恐れ'],lake:['lake','堰塞湖阻水','河道閉塞'],
  downstream:['lake','堰塞湖潰決風險','土砂ダム決壊の恐れ'],port:['tsunami','港口封閉','港閉鎖']
 };
 const causeLayer={
  drought:'drought',flood:'flood',aftershock:'quake',shaking:'quake',liquefaction:'quake',slide:'slide',debris:'slide',fire:'fire',spread:'fire',
  breach:'flood',backwater:'lake',outburst:'lake',lake:'lake',drained:'lake',tsunami:'tsunami',illness:'illness'
 };
 const secondary={landslide:'slide',debris_flow:'debris',fire:'fire',flood:'breach'};
 const intensity=['Ⅵ','Ⅶ','Ⅷ','Ⅸ+'];
 const dayKey=({year,month,day})=>year*10000+month*100+day;
 const plus=(into,delta)=>{
  for(const [k,v] of Object.entries(delta))if(v>0)into[k]=(into[k]||0)+v;
 };

 // Each source is read once per snapshot, never inside a city, pan or zoom loop.
 function project(game,catalog,active){
  const rows=new Map(),today=dayKey(game);
  function city(id){
   if(!active.has(id))return;
   if(!rows.has(id))rows.set(id,{id,reports:[],warnings:[],roads:[],state:{}});
   return rows.get(id);
  }
  function record(id,event,causes,loss,degree=0){
   const row=city(id);if(!row)return;
   const date=dayKey(event);
   let report=row.reports.at(-1);
   if(report?.date!==date){
    report={date,causes:[],loss:{},degree:0,current:date===today};
    row.reports.push(report);
   }
   for(const cause of causes)if(!report.causes.includes(cause))report.causes.push(cause);
   report.degree=Math.max(report.degree,degree);
   plus(report.loss,loss);
  }
  // Monthly losses can carry the previous turn number on the first day.
  // The dated receipts, not a rolling turn window, define this period.
  for(const event of game.extension?.events?.items||[]){
   const d=event.details;
   if(event.kind==='earthquake'){
    for(const [i,[id,degree]] of (d.towns||[]).entries()){
     const loss=d.losses?.[i],causes=[d.aftershock?'aftershock':'quake'];
     if(secondary[loss?.secondary])causes.push(secondary[loss.secondary]);
     record(id,event,causes,{grain:loss?.grain_loss,facilities:loss?.damage_added,damage:d.recovery?.[i]?.[1],
      [d.recovery?'displaced':'population']:loss?.population_loss},degree);
    }
   }else if(event.kind==='quake_damage'){
    // offset and before are audit inputs. Only loss and staff are deltas.
    record(event.city_ids[0],event,d.causes,{...d.loss,facilities:d.loss.damage,...d.staff},d.degree);
   }else if(event.kind==='city_disaster'){
    record(event.city_ids[0],event,[d.disaster],{gold:d.gold,grain:d.grain,reserves:d.reserves});
   }
  }
  for(const {cities,...event} of catalog.map_chronicle||[]){
   for(const [id,losses] of Object.entries(cities)){
    const row=city(id);if(!row)continue;
    const report={...event,...losses};
    if(report.active)row.chronicle=report;
    else (row.chroniclePast??=[]).unshift(report);
   }
  }
  for(const [id,impact] of Object.entries(catalog.map_regional?.cities||{})){
   const row=city(id);if(!row)continue;
   // The dated swarm is already happening, even if the local model only warns.
   row.regional=row.chronicle?.episode==='swarm'&&impact.watch?{...impact,watch:false}:impact;
  }
  for(const {date,hits} of catalog.map_regional?.past||[]){
   for(const [id,kinds] of Object.entries(hits)){
    const row=city(id);if(row)(row.weatherPast??=[]).unshift({date,kinds});
   }
  }
  for(const [id,site] of Object.entries(catalog.facilities?.cities||{})){
   const r=site.recovery;
   if(!active.has(id)||(!r&&!site.damage))continue;
   const row=city(id);
   row.state={facilities:site.damage,damage:r?.damage,wall:r?.wall,waiting:r?.waiting,
    dead:r?.dead,moved:r?.moved,received:r?.received};
   if(r?.flight)Object.assign(row.state,{flight:r.flight,displaced:r.displaced,assisted:r.assisted,returned:r.returned});
   for(const [key,turns] of Object.entries(r?.timers||{})){
    if(!risks[key]||!turns)continue;
    if(key==='embers'&&!r.damage)continue;
    const target=key==='lake'?catalog.map_lakes?.[id]:undefined;
    row.warnings.push({key,turns,target});
    if(target)city(target)?.warnings.push({key:'downstream',turns,target:id});
   }
  }
  for(const [i,route] of (catalog.map_road_status||[]).entries()){
   if(route.kind!=='closed')continue;
   city(route.source)?.roads.push(i);
   city(route.target)?.roads.push(i);
  }
  for(const row of rows.values()){
   row.reports.reverse();
   row.now=row.reports.find(r=>r.current);
   row.past=row.reports.filter(r=>!r.current);
   delete row.reports;
  }
  return [...rows.values()];
 }

 function visible(rows,hidden){
  const result=[];
  for(const row of rows){
   const {state:s,now}=row;
   const types=[];
   const add=(key,phase,warning)=>{
    if(!hidden.has(key)&&!types.some(t=>t.key===key))types.push({key,phase,warning});
   };
   if(row.regional?.total_crop===100)add('cropFailure','now');
   if(row.chronicle)add('chronicle','now',row.chronicle.episode);
   if(row.regional)for(const key of weatherKeys)if(row.regional.hits[key])add(key,'now');
   for(const cause of now?.causes||[]){
    if(cause==='drained')continue;
    if(['backwater','outburst'].includes(cause))add('flood','now');
    add(causeLayer[cause]||'quake','now');
   }
   if(row.regional?.watch)add('locust','risk','crowding');
   if(row.regional?.carry)add('carry','now');
   for(const warning of row.warnings)add(risks[warning.key][0],'risk',warning.key);
   if(s.damage||s.facilities||s.wall<100)add('wall','damage');
   if(s.flight?.transit)add('people','now');
   if(s.waiting)add('people','damage');
   if(row.roads.length)add('closed','road');
   if(row.chroniclePast||row.weatherPast||row.past.length||s.displaced||s.received||Object.keys(s.moved||{}).length)add('history','past');
   if(!types.length)continue;
   // Local impact first, then warnings, unrepaired damage, and past records.
   if(types[0].key==='quake'&&types[1]?.phase==='now')types.unshift(types.splice(1,1)[0]);
   result.push({row,types});
  }
  const rank={now:0,risk:1,damage:2,road:3,past:4};
  return result.sort((a,b)=>rank[a.types[0].phase]-rank[b.types[0].phase]||
   Number(b.types[0].key==='cropFailure')-Number(a.types[0].key==='cropFailure')||
   (b.row.now?.degree||0)-(a.row.now?.degree||0));
 }

 // Original 16-unit glyphs. The outline and caption also distinguish warnings
 // and ended incidents when the player cannot distinguish the palette.
 const symbols={
  carry:['#d7b774','M8 15V4M8 12Q2 12 2 7Q7 7 8 12M8 9Q14 9 14 4Q9 4 8 9M8 5L6 3L8 1L10 3Z'],
  cropFailure:['#ff9d80','M8 15V9M8 12L3 9V6L6 8M8 8L13 5V8L10 10M8 6L6 3L8 1L10 3ZM1 1L15 15'],
  chronicle:['#ffc566','M1 3H13V12H3V3M13 4H15V14H3V12M5 6H11M5 9H10'],
  dust:['#ffcc79','M1 5H9Q14 5 13 2Q11 0 10 2M3 9H13M6 12H10Q15 12 12 15M1 13H3M4 2H6'],
  typhoon:['#86e6ff','M15 2Q4 1 3 8Q3 13 9 12Q13 11 13 8Q13 3 7 4Q2 5 2 11Q3 15 1 15M7 8H9'],
  locust:['#d6f868','M1 3L5 6L12 8L14 6L12 4L3 5M6 8L1 13M5 14L8 9L12 14M10 9L14 12M12 4L14 1'],
  cold:['#94cbff','M2 3H14M3 7H13M8 1V15M3 10L8 15L13 10'],
  hail:['#ede0ff','M1 5L4 2H10L14 5H1M3 8L5 10L3 12L1 10ZM12 8L14 10L12 12L10 10ZM7 12L9 14L7 16L5 14Z'],
  snow:['#ecfaff','M8 0V16M1 4L15 12M1 12L15 4M5 2L8 4L11 2M5 14L8 12L11 14'],
  frost:['#a6efdd','M1 14H15M8 13V2M2 6L8 11L14 6M4 2L8 6L12 2M1 10L4 13M12 13L15 10'],
  water:['#79d5dc','M8 2L13 9V12L11 14H5L3 12V9ZM8 7V10M8 11V13'],
  quake:['#f3a64d','M0 9H4L6 3L9 13L11 7L12 9H16'],
  flood:['#6aceef','M1 6L5 4L10 6L15 4M1 12L5 10L10 12L15 10'],
  drought:['#ffce53','M8 0V3M8 13V16M0 8H3M13 8H16M2 2L4 4M12 12L14 14M14 2L12 4M2 14L4 12M5 5H11V11H5Z'],
  fire:['#ff8552','M8 1L12 7L14 6V11L11 14H5L2 11V7L5 9V5ZM7 14V11L9 9L10 14'],
  illness:['#dcabff','M6 2H10V6H14V10H10V14H6V10H2V6H6Z'],
  tsunami:['#5bcfff','M1 13Q3 2 10 3Q14 3 14 7Q11 5 9 8T14 13ZM1 10H4'],
  lake:['#7ae4d1','M1 9L4 3L7 9M9 9L12 3L15 9M1 12H15M4 15H12'],
  slide:['#dfa275','M1 14L6 3L10 11L7 14ZM10 2H12V4H10ZM12 9H15V12H12Z'],
  wall:['#f6cc9e','M6 3V6H2V13H6M10 3V6H14V13H10M9 1L7 7L10 8L7 15'],
  people:['#afe392','M4 3H7V6H4ZM1 14V10L4 9H7L9 10V14M11 5H13V7H11M11 10H13L15 11V14'],
  field:['#ffca72','M3 15V1L14 3L11 6L14 9L3 8'],
  rescue:['#62e2e6','M2 14L7 9L3 5L14 2M8 1L14 2L12 8'],
  closed:['#ff8277','M3 3L13 13M13 3L3 13'],
  history:['#cec4b8','M3 6V3H13V13H3V9M8 5V9H11'],
  land:['#edbf82','M2 5H14M2 11H14'],river:['#8fcce6','M1 11Q7 3 10 8T15 5'],
  sea:['#8ecbef','M1 6H5M8 6H12M3 11H7M10 11H14']
 };
 function glyph(key,x=0,y=0){
  const [color,path]=symbols[key];
  return `<path transform="translate(${x} ${y})" d="${path}" stroke="${color}" stroke-width="1.8" stroke-linejoin="round" fill="none"/>`;
 }
 const symbol=t=>t.warning==='water'?'water':t.key;
 const icon=key=>`<svg width="20" height="20" viewBox="-2 -2 20 20" aria-hidden="true">${glyph(key)}</svg>`;
 const phases={now:['本旬','今旬'],risk:['警戒','警戒'],damage:['待復原','復旧待ち'],past:['史錄','記録'],road:['中斷','閉鎖']};
 const extra={
  aftershock:['餘震','余震'],facilities:['設施災損','施設被害'],population:['人口流失','人口流出']
 };
 function mount({chronicles,regional,field,onOrder,rows,hidden,points,owners,world,signs,locale,name,roadLabel,focus,suppress,escape:esc}){
  const frame=document.querySelector('#stage .map-frame'),svg=frame.querySelector('#world-map');
  const overlay=svg.querySelector('#disaster-marks'),flows=svg.querySelector('#disaster-flows');
  const trigger=frame.querySelector('#map-layers'),modal=frame.querySelector('#map-disasters');
  const tc=(a,b)=>locale()==='ja'?b:a;
  const available=field?{...layers,field:['在途災情','行軍被害'],rescue:['救援路線','救援経路']}:{...layers};
  if(regional)Object.assign(available,regionalLayers);
  if(regional?.linked)available.carry=['上月災損','前月の被害'];
  if(regional?.compound)available.cropFailure=['本月絕收','今月の収穫なし'];
  if(chronicles)available.chronicle=['史載災情','史書の災害'];
  const episodeTitle=id=>tc(...root.GameEvents.chronicles[id].title);
  const shortEpisode=id=>episodeTitle(id).split('・').at(-1);
  const title=k=>tc(...available[k]),phase=p=>tc(...phases[p]);
  const entry=id=>esc(name(id))+(owners[id]==='neutral'?tc(' · 空城',' · 空白地'):'');
  const controls=()=>Object.keys(available).map(k=>
   `<button type="button" data-layer="${k}" aria-pressed="${!hidden.has(k)}">${icon(k)}${title(k)}</button>`).join('');
  const warning={crowding:['蝗群聚集警戒','蝗害の警戒'],water:['水源受損','水源被害'],port:['封港','港閉鎖'],slope:['邊坡警戒','斜面警戒'],
    embers:['餘火警戒','残り火注意'],downstream:['潰決警戒','決壊警戒'],lake:['河道阻塞','河道閉塞']};
  const summary=(types,degree)=>types.map(t=>{
   if(t.key==='chronicle')return shortEpisode(t.warning);
   if(t.phase==='risk')return tc(...warning[t.warning]);
   if(t.key==='quake'&&degree)return title('quake')+' '+intensity[degree-6];
   return title(t.key);
  }).join('、');
  const byId=new Map(rows.map(r=>[r.id,r]));
  let list=[],selected,scale=0,zoom=1;
  function heading(text){
   return `<header><h2 id="disaster-heading">${text}</h2><button type="button" data-dismiss aria-label="${tc('關閉','閉じる')}">×</button></header>`;
  }
  const orderLabels={repair:['搶修','復旧'],wait:['待援','待機'],detour:['繞行','迂回'],retreat:['撤回','撤退']};
  const kind=u=>(u.kind==='march'?tc('行軍','部隊'):tc('運輸隊','輸送隊'))+' '+u.unit;
  const status=u=>!u.block?(u.delay?tc('天候停行','天候で待機'):tc('本旬受災','今旬の被害')):u.block.current?tc('受困','足止め'):tc('前路中斷','前方通行止め');
  const leg=u=>esc(name(u.origin))+' → '+esc(name(u.target));
  const located=u=>points.has(u.origin)&&points.has(u.target);
  function location(u){
   const [x,y]=points.get(u.origin),[tx,ty]=points.get(u.target);
   return [x+(tx-x)*u.progress/10000,y+(ty-y)*u.progress/10000];
  }
  function fieldDirectory(){
   if(!field)return '';
   const moves=hidden.has('people')?'':field.moves.map(m=>`<p data-migration>${leg(m)} · ${m.people} ${tc('人遷入','人移住')}</p>`).join('');
   const battles=field.battles.map(b=>`<p>${entry(b.city)} · ${tc('戰場','戦場')} ${b.day} ${tc('日','日')} · ${tc('攻方損','攻撃側損失')} ${b.attackers} / ${tc('守方損','防御側損失')} ${b.defenders}</p>`).join('');
   const losses=field.impacts.map(r=>`<p data-impact>${kind(r)} · ${r.aftershock?tc('餘震','余震'):tc('烈度','震度')} ${intensity[r.degree-6]}${r.slide?tc(' 山崩',' 山崩れ'):''} · ${tc('減員','損失')} ${r.lost}${r.kind==='convoy'?` · 金 −${r.cargo.gold} / 糧 −${r.cargo.grain} / ${tc('預備兵','予備兵')} −${r.cargo.reserves}`:''}</p>`).join('');
   const receipts=field.orders.map(r=>`<p data-response>${kind(r)} · ${entry(r.city)} · ${tc(...orderLabels[r.action])}${r.action==='repair'?` −${field.price} 金`:''}</p>`).join('');
   const teams=field.units.map((u,i)=>{
    const b=u.block;
    const buttons=u.can_order?['wait',...(u.depot?['repair']:[]),...Object.keys(u.plans)].map(a=>
     `<button type="button" data-response-action="${a}" data-index="${i}">${tc(...orderLabels[a])}${a==='repair'?` · ${esc(name(u.depot))} ${field.price} 金 / ${tc('命令書','命令書')} 1`:''}</button>`).join(''):'';
    return `<article data-team="${i}"><strong>${status(u)} · ${kind(u)}</strong>
     ${located(u)?`<button type="button" data-find-team="${i}">${tc('定位','位置')}</button>`:''}
     <p>${leg(u)} · ${Math.floor(u.progress/100)}%</p>
     ${u.delay?`<p>${tc('天候停行 · 旬初','天候による停止 · 旬初')} ${u.delay} 日</p>`:''}
     ${b?`<p>${b.current?'':leg(b)+' · '}${tc('中斷尚餘','通行止め残り')} ${b.turns} 旬</p>`:''}
     ${Object.entries(u.plans).map(([a,path])=>`<p>${tc(...orderLabels[a])} · ${path.map(k=>esc(name(k))).join(' → ')}</p>`).join('')}
     ${buttons?`<nav>${buttons}</nav>`:''}</article>`;
   }).join('');
   const info=hidden.has('field')?'':teams+losses+receipts+battles;
   if(!info&&!moves)return '';
   return `<section class="disaster-field"><h3>${tc('本旬動向','今旬の動き')}</h3>${info}${moves}
    ${teams&&!hidden.has('field')?`<p class="disaster-key">${tc('橙旗標示隊伍概略位置，青線為可搶修方向。每隊每旬一道命令，未下令則遇阻待援，照常耗糧。','橙旗は部隊の概略位置、水色は復旧方向。各隊は毎旬一命令、未指示の場合は障害地点で待機し兵糧を消費します。')}</p>`:''}</section>`;
  }
  function directory(){
   const items=list.map(({row,types})=>`<button type="button" data-report="${esc(row.id)}">
    ${icon(symbol(types[0]))}<strong>${entry(row.id)}</strong><span data-phase="${types[0].phase}">${phase(types[0].phase)}</span>
    <small>${summary(types,row.now?.degree)}</small></button>`).join('');
   return heading(tc('路網與災情','経路と災害'))+`<section class="disaster-filters">${controls()}</section>
    <p class="disaster-key">${tc('實框為本旬或待復原，虛框為警戒。烈度圈為示意，以各城回報為準。','実線は今旬・復旧待ち、破線は警戒。震度の範囲は目安です。')}</p>
    <div class="disaster-scale">${intensity.map((label,i)=>`<span data-band="${i+6}">${label}</span>`).join('')}</div>
    ${regional?`<p class="disaster-key">${tc('天災按所在地域發生。點城旁圖標，查看減產、停行和戰場影響。','災害は地域別に発生。都市の印で減収・通行・戦場への影響を確認。')}</p>`:''}
    ${fieldDirectory()}
    <h3>${tc('受影響城池','影響を受けた都市')} · ${list.length}</h3>
    <div class="disaster-list">${items||tc('所選圖層暫無災情','選択中の被害情報はありません')}</div>
    <p class="disaster-key">${tc('史錄僅含留存的事件與累計遷徙。','記録は保存中の報告と移住累計に限ります。')}</p>`;
  }
  const metrics=items=>`<dl>${items.map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
  function receipt(report){
   const {date,degree,causes,loss}=report;
   const words=causes.map(k=>tc(...(GameEvents.shockCauses[k]||extra[k]||layers[k])));
   const stats=Object.entries(loss).map(([k,v])=>[tc(...(GameEvents.damageLabels[k]||extra[k])),v]);
   const when=report.current?tc('本旬損失','今旬の被害'):`${Math.floor(date/10000)}年${Math.floor(date/100)%100}月${date%100}日`;
   return `<section data-receipt="${date}"><h3>${when} · ${words.join('、')} ${degree?intensity[degree-6]:''}</h3>${metrics(stats)}</section>`;
  }
  const grades=[null,['輕','軽'],['中','中'],['重','重']];
  const titles=kinds=>orderedWeather(kinds).map(([k,n])=>title(k)+' · '+tc(...grades[n])).join('　');
  function panorama(id,label){
   const path=`/assets/event-scenes/${id}.webp`;
   return `<img class="disaster-panorama" loading="lazy" width="2172" height="724" alt="${esc(label)}" src="${esc(root.GamePaths?.asset(path)||path)}">`;
  }
  function cropReport(data,dated){
   if(!data?.total_crop)return '';
   const total=data.total_crop,failed=total===100;
   const parts=[];
   if(dated?.crop)parts.push(tc('史載災情','史実の災害')+' '+dated.crop+'%');
   if(data.epidemic_crop)parts.push(tc('疫病','疫病')+' '+data.epidemic_crop+'%');
   if(data.carry)parts.push(tc('上月災損','前月の被害')+' '+data.carry+'%');
   const fresh=data.crop-(data.carry||0);
   if(fresh)parts.push(tc('地域天災','地域の災害')+' '+fresh+'%');
   return `<section data-crop-total="${total}">
    <strong>${failed?tc('本月絕收','今月の収穫なし'):tc('本月累計','今月の合計')} · ${tc('減產','減収')} ${total}%</strong>
    ${parts.length>1||data.carry||data.epidemic_crop?`<div>${parts.join(' ＋ ')}</div>`:''}
    <div>${failed?tc('減產上限 100%，本月新糧為 0。官倉存糧仍可用，駐軍照常耗糧。','減収の上限は 100% で、今月の収穫は 0。備蓄は使えますが、守備兵は引き続き兵糧を消費します。'):tc('同城當月多災相加，最多減產 100%。','同じ都市の月内の減収を合計し、上限を 100% とします。')}</div>
   </section>`;
  }
  function chronicleReport(d){
   if(!d)return '';
   const stats=[];
   if(d.crop)stats.push([tc('本事件減產','この災害による減収'),d.crop+'%'],[tc('每批買糧','購入単価'),'+'+d.premium+tc(' 金',' 金')]);
   if(d.people)stats.push([tc('人口減少','人口減少'),d.people]);
   if(d.recruits)stats.push([tc('遣散預備兵','予備兵解散'),d.recruits]);
   if(d.wave)stats.push([d.episode==='luoyang'?tc('洛陽大疫・波次','洛陽の大疫・流行順'):tc('建安大疫・波次','建安の大疫・流行順'),d.wave+' / 3']);
   if(d.schedule)stats.push([tc('分期疫災 · 詳見人口圖','疫病の推移は人口図へ'),d.schedule+' 旬']);
   if(d.mortality)stats.push([tc('人口減少率（遊戲設定）','人口減少率（ゲーム設定）'),d.mortality+'%']);
   if(d.attrition)stats.push([tc('每將減員率（遊戲設定）','各部隊の減員率（ゲーム設定）'),d.attrition+'%']);
   if(d.episode==='chibi')stats.push([tc('曹軍減員','曹操軍の減員'),d.troops],[tc('曹軍前三日機動力','曹操軍の初日から三日間'),'−3 / −3 / −3']);
   return `<section data-chronicle="${d.episode}"><h3>${locale()==='ja'?episodeTitle(d.episode):esc(d.title)}</h3>
    ${panorama(root.GameEvents.chronicles[d.episode].scene,episodeTitle(d.episode))}
    <p>${d.year}年${d.month}月 · ${d.schedule?tc('疫程見人口圖','経過は人口図へ'):d.active?tc('影響中','継続中'):tc('已結束','終了')}</p>
    ${metrics(stats)}
    ${d.active&&d.crop&&!regional?.compound?`<p>${tc('與本月其他減產取最重值，官倉現糧不扣。','ほかの減収とは大きい方を適用。備蓄は維持します。')}</p>`:''}
    ${d.active&&d.episode==='chibi'?`<p>${tc('僅曹軍受影響，同日天候取重。','曹操軍のみ。悪天候との重複時は大きい方を適用。')}</p>`:''}
   </section>`;
  }
  function weatherReport(data,dated){
   if(!data)return '';
   const {hits,watch,density,crop,delay,sea,battle}=data;
   const stats=[];
   if(data.rain_relief)stats.push([tc('颱雨緩解旱損','台風の雨による干害軽減'),tc('減產率降低 ','減収率 −')+data.rain_relief+tc(' 個百分點',' ポイント')]);
   if(crop&&!regional.compound)stats.push([tc('本月累計減產','今月の減収'),Math.max(crop,dated?.crop||0)+'%']);
   if(delay)stats.push([tc('陸河路停行','陸路・河川の停止'),tc('旬初','旬初')+delay+tc('日','日')]);
   if(sea)stats.push([tc('海路停航','海路運休'),tc('旬初','旬初')+sea+tc('日','日')]);
   if(battle.length)stats.push([tc('雙方每日機動力','両軍の機動力'),battle.map(n=>'−'+n).join(' / ')]);
   if(watch||hits.locust)stats.push([tc('蝗群密度指數','群生密度指数'),density+' / 12']);
   return `<section data-weather-report><h3>${tc('本旬天災','今旬の災害')}</h3>
    ${(data.links||[]).filter(k=>Object.hasOwn(links,k)).map(k=>`<p class="disaster-key" data-weather-cause="${k}">${tc(...links[k])}</p>`).join('')}
    ${orderedWeather(hits).map(([k,n])=>{
     const rate=data.losses?.[k];
     return `<figure class="disaster-illustration">${panorama(regionalLayers[k]?'weather-'+k:k,title(k))}
      <figcaption data-weather="${k}">${icon(k)}${title(k)} · ${tc(...grades[n])}${rate?' · '+tc('減產 ','減収 ')+rate+'%':''}</figcaption></figure>`;
    }).join('')}
    ${!regional.compound&&data.losses&&Object.keys(hits).length>1?`<p class="disaster-key">${tc('同旬多災只計最高減產率。','同じ旬は最も大きい減収率だけを適用します。')}</p>`:''}
    ${watch?`<p data-crowding>${tc('蝗群聚集警戒 · 密度達 8 時成災，目前尚未造成蝗損。','蝗害に警戒 · 密度 8 で発生。現在は集団化の予兆です。')}</p>`:''}
    ${metrics(stats)}
    ${crop&&data.total_crop!==100?`<p class="disaster-key">${tc('下次月結算減少產糧，官倉現糧不扣。與冬季減產取較重者。','次の月替わりに生産量を削減。備蓄は維持し、冬季の減収とは大きい方を適用。')}</p>`:''}
    ${regional.winter&&(hits.snow||hits.cold)?`<p class="disaster-key">${tc('雪與寒潮沿用冬季行軍規則，不另加停行日。','積雪と寒波は冬季行軍の規則に従い、追加の停止日はありません。')}</p>`:''}
    ${battle.length?`<p class="disaster-key">${tc('依開戰首日起逐日列出，同日取最重影響。','開戦初日から順に表示。同日は最も強い影響を適用。')}</p>`:''}</section>`;
  }
  function detail(row){
   const {id,state:s,roads,warnings,now,past}=row;
   const stats=[];
   if(s.wall!=null)stats.push([tc('城牆耐久','城壁耐久'),s.wall+'/100']);
   if(s.damage!=null)stats.push([tc('民居震損','家屋被害'),s.damage]);
   if(s.facilities)stats.push([tc(...extra.facilities),s.facilities]);
   if(s.waiting!=null)stats.push([tc('待安置','未救済'),s.waiting]);
   const flight=s.flight,party=flight?.transit;
   if(flight){
    const quake=s.displaced-flight.war-flight.hunger-flight.weather-(flight.epidemic||0);
    for(const [value,a,b] of [[quake,'震災失所','震災避難'],[flight.weather,'天災撤離','気象災害避難'],
        [flight.epidemic,'避疫流離','疫病避難'],[flight.hunger,'饑荒逃難','飢饉避難'],[flight.war,'戰亂逃難','戦乱避難'],[s.assisted,'已賑濟','救済済'],
        [s.returned,'已返鄉','帰郷済'],[flight.lost,'途中死亡','移動中死亡']]){
     if(value)stats.push([tc(a,b),value]);
    }
   }
   if(s.dead)stats.push([tc('累計死亡','死亡累計'),s.dead]);
   const history=(row.chroniclePast||[]).map(chronicleReport).join('')+(row.weatherPast||[]).map(({date,kinds})=>`<p data-weather-past>${date[0]}年${date[1]}月${date[2]}日 · ${titles(kinds)}</p>`).join('')+
    Object.entries(s.moved||{}).map(([to,n])=>`<p>${tc('累計遷往','移住累計')} ${esc(name(to))} · ${n}</p>`).join('')+
    (s.received?`<p>${tc('累計接收','受入累計')} ${s.received}</p>`:'')+past.map(receipt).join('');
   return heading(entry(id))+`<nav><button type="button" data-back>‹ ${tc('圖層與城池','レイヤーと都市')}</button>
    <button type="button" data-locate>◎ ${tc('定位城池','地図で見る')}</button></nav>
    ${cropReport(row.regional,row.chronicle)}
    ${chronicleReport(row.chronicle)}
    ${weatherReport(row.regional,row.chronicle)}
    ${party?`<p data-refugee-target="${esc(party.target)}">${tc('遷徙途中','移住中')} · ${party.people} ${tc('人前往','人 → ')}${esc(name(party.target))} · ${tc('下旬查驗道路與接收容量','次の旬に道路と受入枠を確認')}</p>`:''}
    ${stats.length?`<h3>${tc('現況','現況')}</h3>${metrics(stats)}`:''}
    ${warnings.length?`<h3>${tc('警戒與限制','警戒と制限')}</h3>`:''}
    ${warnings.map(({key,turns,target})=>{
     const [symbol,a,b]=risks[key];
     const peer=target?` · ${tc(key==='lake'?'下游':'上游',key==='lake'?'下流':'上流')} ${esc(name(target))}`:'';
     return `<p data-warning="${key}">${icon(key==='water'?'water':symbol)}${tc(a,b)}${peer} · ${tc('尚餘','残り')} ${turns} 旬</p>`;
    }).join('')}
    ${now?receipt(now):''}
    ${roads.length?`<h3>${tc('交通中斷','通行止め')}</h3>`:''}
    ${roads.map(i=>`<button type="button" data-route="${i}">${esc(roadLabel(i))}</button>`).join('')}
    ${history?`<details><summary>${tc('歷史災情與遷徙','災害・移住の記録')}</summary>${history}</details>`:''}`;
  }
  function show(id,keep){
   selected=id;
   const top=keep?modal.scrollTop:0;
   modal.dataset.l10nNative=locale();
   modal.innerHTML=id?detail(byId.get(id)):directory();
   if(!modal.open)modal.showModal();
   modal.querySelector(keep?`[data-layer="${keep}"]`:'[data-dismiss]').focus({preventScroll:true});
   modal.scrollTop=top;
  }
  trigger.onclick=()=>show();
  modal.onclick=e=>{
   const b=e.target.closest('button');if(!b)return;
   const d=b.dataset;
   if(d.responseAction){
    const {kind,unit}=field.units[Number(d.index)];
    modal.close();onOrder({kind,unit,action:d.responseAction});
   }else if('findTeam' in d){
    modal.close();focus(...location(field.units[Number(d.findTeam)]));
   }else if(d.layer){
    if(hidden.has(d.layer))hidden.delete(d.layer);else hidden.add(d.layer);
    refresh(d.layer);
   }else if(d.report)show(d.report);
   else if('back' in d)show();
   else{
    modal.close();
    if('locate' in d){focus(...points.get(selected));paint();}
    if('route' in d){
     if(hidden.delete('closed'))refresh();
     frame.querySelector('#condition-note-'+d.route).click();
    }
   }
  };
  function inspectTeam(i){
   show();
   modal.querySelector(`[data-team="${i}"] button`)?.focus();
  }
  overlay.onclick=e=>{
   const team=e.target.closest('[data-field-unit]');
   if(team&&!suppress(e))return inspectTeam(team.dataset.fieldUnit);
   const node=e.target.closest('[data-disaster-city]');
   if(node&&!suppress(e))show(node.dataset.disasterCity);
  };
  overlay.onkeydown=e=>{
   if(e.key==='Enter'||e.key===' '){
    e.preventDefault();e.stopPropagation();
    if('fieldUnit' in e.target.dataset)inspectTeam(e.target.dataset.fieldUnit);
    else show(e.target.dataset.disasterCity);
   }
  };


  // Work in screen pixels, once per scale change. The camera pans the same
  // SVG. Reserve the cities and route signs before placing any callouts.
  function paint(){
   if(!scale||frame.parentElement.dataset.network!=='true')return;
   const close=zoom>=3,overview=zoom<1.9;
   const left=world.x*scale,top=(world.y||0)*scale;
   const right=left+world.width*scale,bottom=top+world.height*scale;
   const grid=new Map(),tile=64;
   function boxes(x,y,w,h,visit){
    for(let i=Math.floor((x-w)/tile);i<=Math.floor((x+w)/tile);i++)
     for(let j=Math.floor((y-h)/tile);j<=Math.floor((y+h)/tile);j++){
      const key=i+','+j;
      if(visit(key))return true;
     }
   }
   function reserve(x,y,w,h){
    boxes(x,y,w,h,key=>{
     if(!grid.has(key))grid.set(key,[]);
     grid.get(key).push({x,y,w,h});
    });
   }
   function clear(x,y,w,h){
    return x-w>left&&x+w<right&&y-h>top&&y+h<bottom&&
     !boxes(x,y,w,h,key=>grid.get(key)?.some(b=>Math.abs(x-b.x)<w+b.w&&Math.abs(y-b.y)<h+b.h));
   }
   const radius=Math.min(36,Math.max(6,14*scale));
   for(const [x,y] of points.values())reserve(x*scale,y*scale,radius,radius);
   for(const {point,offset} of signs)reserve(point.x*scale+offset,point.y*scale,9,9);
   for(const [x,y] of rescuePoints)reserve(x*scale,y*scale,8,8);
   const markup=[];
   if(field&&!hidden.has('field'))field.units.forEach((u,i)=>{
    if(!located(u))return;
    const [x,y]=location(u),label=status(u)+' · '+kind(u)+' · '+leg(u);
    const spots=[];
    for(const r of [28,46,64,82])for(const a of [0,1,-1,2,-2,3,-3,4])
     spots.push([r*Math.sin(a*Math.PI/4),-r*Math.cos(a*Math.PI/4)]);
    const spot=spots.find(([a,b])=>clear(x*scale+a,y*scale+b,15,15));
    if(!spot)return;
    const [a,b]=spot;
    reserve(x*scale+a,y*scale+b,15,15);
    markup.push(`<g transform="translate(${x} ${y}) scale(${1/scale})">
     <path d="M0 0L${a} ${b}" stroke="#362711" stroke-width="4" pointer-events="none"/>
     <path d="M0 0L${a} ${b}" stroke="#ffca72" stroke-width="2" pointer-events="none"/>
     <g data-field-unit="${i}" tabindex="0" role="button" aria-label="${label}" transform="translate(${a} ${b})">
      <title>${label}</title><rect x="-13" y="-13" width="26" height="26" rx="5" stroke="#ffca72"/>
      <g class="court-icon">${glyph('field',-8,-8)}</g>
      <use class="oil-icon" href="#oil-${u.kind==='march'?'cavalry':'wagon'}" transform="scale(24)"/></g></g>`);
   });
   // Reserve the selected report first, even when nearby cities are crowded.
   const focusRow=selected&&list.find(item=>item.row.id===selected);
   const ordered=focusRow?[focusRow,...list.filter(item=>item!==focusRow)]:list;
   for(const {row,types} of ordered){
    const {id,now,state:s}=row,first=types[0];
    // The road already has a dedicated midpoint sign.
    if(first.phase==='road')continue;
    if(overview&&first.phase==='damage'&&(s.wall??100)>=90&&!(s.waiting>=500))continue;
    const [x,y]=points.get(id);
    const label=entry(id)+' · '+phase(first.phase)+' · '+summary(types,now?.degree);
    let icons=types.filter(t=>t.phase===first.phase).slice(0,overview?1:close?3:2);
    const detail=[];
    if(close){
     const downstream=row.warnings.find(w=>w.key==='downstream');
     if(downstream&&!hidden.has('lake'))detail.push(tc('潰決警戒','決壊警戒')+downstream.turns+'旬');
     if(now?.degree&&!hidden.has('quake'))detail.push(intensity[now.degree-6]);
     if(s.wall<100&&!hidden.has('wall'))detail.push(tc('牆','壁')+s.wall);
     if(first.key==='cropFailure')detail.push(title('cropFailure'));
     if(first.key==='chronicle')detail.push(shortEpisode(first.warning));
     if(regionalLayers[first.key]&&row.regional?.hits[first.key])detail.push(title(first.key)+tc(...grades[row.regional.hits[first.key]]));
     if(s.waiting&&!hidden.has('people'))detail.push(tc('民','避')+s.waiting);
    }
    let caption=detail.join(' '),w,h,spot;
    const short=name(id),nameWidth=short.length<=3?short.length*13+5:0;
    // Shrink to one glyph before dropping a label on a crowded phone map.
    for(let pass=0;pass<2&&!spot;pass++){
     if(pass){caption='';icons=[first];}
     // Unifont renders CJK characters at twice the width of digits.
     const textHalf=[...caption].reduce((width,ch)=>width+(ch.codePointAt(0)<128?3:6),0);
     w=Math.max(13,icons.length*10+3+(caption?nameWidth/2:0),textHalf+6);h=caption?22:13;
     const dx=radius+w+3,dy=radius+h+4;
     const candidates=[[0,-dy],[dx,-dy],[-dx,-dy],[dx,0],[-dx,0],[0,dy],[dx,dy],[-dx,dy]];
     if(!overview||id===selected){
      for(const gap of id===selected?[16,32,48,64,80,96]:[16,32,48])for(const direction of [-1,1]){
       candidates.push([0,(dy+gap)*direction],[direction*(dx+gap),0]);
       for(const step of [-1,1])candidates.push([direction*dx,(dy+gap)*step],[direction*(dx+gap),dy*step]);
      }
     }
     spot=candidates.find(([a,b])=>clear(x*scale+a,y*scale+b,w+1,h+1));
     // Only the requested city needs the denser search. On a narrow map
     // the remaining clear space can lie diagonally between the usual lanes.
     if(!spot&&pass&&id===selected){
      for(let r=32;r<=144&&!spot;r+=8){
       for(let i=0;i<32;i++){
        const angle=i*Math.PI/16,a=Math.round(r*Math.sin(angle)),b=-Math.round(r*Math.cos(angle));
        if(clear(x*scale+a,y*scale+b,w+1,h+1)){spot=[a,b];break;}
       }
      }
     }
    }
    if(!spot)continue; // The complete list remains accessible at every scale.
    const [a,b]=spot;
    reserve(x*scale+a,y*scale+b,w+1,h+1);
    const tint=symbols[symbol(first)][0],tone=first.phase;
    markup.push(`<g transform="translate(${x} ${y}) scale(${1/scale})" data-phase="${tone}">
     <path d="M0 0L${a} ${b}" stroke="#172725" stroke-width="3.5" pointer-events="none"/>
     <path d="M0 0L${a} ${b}" stroke="${tint}" stroke-width="1.6" pointer-events="none"/>
     <g transform="translate(${a} ${b})" role="button" tabindex="0" data-disaster-city="${esc(id)}" data-symbol="${symbol(first)}" aria-label="${label}" data-l10n-native="${locale()}">
      <title>${label}</title><rect x="${-w}" y="${-h}" width="${w*2}" height="${h*2}" rx="4" stroke="${tint}"/>
      ${caption&&nameWidth?`<text x="${-10*icons.length}" y="-4" text-anchor="middle">${esc(short)}</text>`:''}
      ${icons.map((item,i)=>glyph(symbol(item),2-icons.length*10+i*20+(caption?nameWidth/2:0),5-h)).join('')}
      ${caption?`<text y="15" text-anchor="middle">${esc(caption)}</text>`:''}
     </g></g>`);
   }
   overlay.innerHTML=markup.join('');
  }
  const rescuePoints=[];
  function connections(){
   const paths=[];
   rescuePoints.length=0;
   if(field&&!hidden.has('rescue')){
    const blocked=new Map(signs.map(s=>[s.sign.dataset.roadSign,s.point]));
    const drawn=new Set();
    for(const u of field.units){
     if(!u.depot||!points.has(u.depot)||drawn.has(u.block.piece))continue;
     const p=blocked.get('quake-'+u.block.piece);
     if(!p)continue;
     drawn.add(u.block.piece);
     const [x,y]=points.get(u.depot),d=`M${x} ${y}Q${(x+p.x)/2+18} ${(y+p.y)/2-18} ${p.x} ${p.y}`;
     rescuePoints.push([(x+p.x)/2+9,(y+p.y)/2-9]);
     paths.push(`<g data-flow="rescue" fill="none"><title>${entry(u.depot)} · ${title('rescue')}</title>
      <path d="${d}" stroke="#123a39" stroke-width="6" vector-effect="non-scaling-stroke"/>
      <path d="${d}" stroke="#62e2e6" stroke-width="3" stroke-dasharray="8 3" vector-effect="non-scaling-stroke"/></g>`);
    }
   }
   const moves=new Map();
   for(const m of field?.moves||[]){
    if(!moves.has(m.origin))moves.set(m.origin,[]);
    moves.get(m.origin).push(m);
   }
   for(const {id,state,warnings} of rows){
    const [x,y]=points.get(id);
    function arrow(to,key,value){
     if(!points.has(to))return;
     const [tx,ty]=points.get(to),angle=Math.atan2(ty-y,tx-x)*180/Math.PI;
     // Bend away from a closed route and its midpoint control. This is a
     // direction of risk / cumulative resettlement, not a navigable route.
     const bend=Math.min(42,Math.hypot(tx-x,ty-y)*.38),radians=angle*Math.PI/180;
     const mx=(x+tx)/2,my=(y+ty)/2,dx=-Math.sin(radians)*bend,dy=Math.cos(radians)*bend;
     const curve=`M${x} ${y}Q${mx+2*dx} ${my+2*dy} ${tx} ${ty}`;
     paths.push(`<g data-flow="${key}" stroke="${symbols[key][0]}" fill="none">
      <title>${esc(name(id))} → ${esc(name(to))} · ${value}</title>
      <path d="${curve}" stroke="#143430" stroke-width="5" vector-effect="non-scaling-stroke"/>
      <path d="${curve}" vector-effect="non-scaling-stroke" stroke-width="2.5" stroke-dasharray="5 4"/>
      <path d="M-7 -6L6 0L-7 6Z" stroke="#143430" stroke-width="1.5" fill="${symbols[key][0]}"
       transform="translate(${mx+dx} ${my+dy}) rotate(${angle})"/></g>`);
    }
    if(!hidden.has('lake'))for(const w of warnings)if(w.key==='lake')arrow(w.target,'lake',phase('risk'));
    const party=state.flight?.transit;
    if(party&&!hidden.has('people'))arrow(party.target,'people',tc('在途','移動中')+' '+party.people);
    if(hidden.has('history')&&!hidden.has('people'))
     for(const m of moves.get(id)||[])arrow(m.target,'people',phase('now')+' '+m.people);
    if(!hidden.has('history')&&!hidden.has('people'))
     for(const [to,n] of Object.entries(state.moved||{}))if(n)arrow(to,'people',phase('past')+' '+n);
   }
   flows.innerHTML=paths.join('');
  }
  function refresh(keep){
   frame.dataset.layersOff=[...hidden].join(' ');
   for(const mark of frame.querySelectorAll('.land-impacts [data-impact]')){
    mark.style.display=hidden.has(mark.dataset.impact)?'none':'';
   }
   list=visible(rows,hidden);
   trigger.dataset.l10nNative=locale();
   trigger.textContent=tc('圖層・災情','レイヤー・災害')+' '+list.length;
   connections();paint();
   if(modal.open)show(selected,keep);
  }
  refresh();
  return {refresh,paint,resize(nextScale,nextZoom){
   if(scale===nextScale&&zoom===nextZoom)return;
   scale=nextScale;zoom=nextZoom;paint();
  }};
 }
 const api={project,visible,mount,regionalLayers,layerKeys:Object.keys(layers)};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapDisasters=api;
})(typeof window==='object'?window:null);
