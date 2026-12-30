/* Map 2.3. All inputs belong to one committed campaign view. */
'use strict';
(function(root){
 const formatter=new Intl.NumberFormat('en-US');
 const fmt=n=>Number.isFinite(n)?formatter.format(n):'—';
 const metrics={
  stock:['現糧','備蓄'],production:['月產','月産'],net:['月淨糧','月収支'],days:['可撐日數','備蓄日数']
 };
 function prepare({active,game,catalog}){
  const inbound=new Map(),dated=new Map(),rows=[],owners=new Set(),teams=[],sites=new Map();
  const disruptions=new Map(),destinations=new Map();
  for(const unit of catalog.map_field?.units||[]){
   if(unit.kind==='convoy'&&(game.player==='observer'||unit.owner===game.player))disruptions.set(unit.unit,unit);
  }
  // Use the active journey, including diversions and the escort's return.
  for(const team of catalog.logistics?.convoys??game.extension?.logistics?.convoys??[]){
   if(game.player!=='observer'&&team.owner!==game.player)continue;
   const journey=team.journeys?.at(-1),quote=journey?.quote??team.quote;
   const supply=journey?.supply??team.supply;
   const safety=catalog.weather?.convoys?.[team.id]?.safety;
   const returning=team.status==='returning',delivered=!!team.delivery_done;
   const incident=disruptions.get(team.id);
   const held=!!(incident?.block?.current||team.status==='waiting'||supply?.waiting||supply?.winter?.blocked||safety?.blocked);
   const cargo=team.cargo||{},source=journey?.source??team.source,target=team.target;
   const days=supply?.winter?supply.winter.work/catalog.weather?.work_per_day:supply?.route_days??supply?.elapsed_days;
   const position=quote&&root?.GameMarchSupply?.position(quote,days);
   const path=quote?.path?.length?quote.path:[source,target];
   const eligible=!game.extension?.grain_delivery||game.cities[target]?.owner===team.owner;
   const grain=eligible&&!returning&&!delivered&&!team.target_march&&cargo.grain>0?cargo.grain:0;
   destinations.set(target,(destinations.get(target)||0)+1);
   if(grain)inbound.set(target,(inbound.get(target)||0)+grain);
   teams.push({id:team.id,owner:team.owner,source,target,path,cargo,grain,returning,delivered,held,
    march:team.target_march,position,mode:quote?.routes?.[path.indexOf(position?.from)]?.mode,
    eta:safety?.expected,shortfall:safety?.shortfall||0,
    block:incident?.block,delay:incident?.delay||0});
   if(team.owner)owners.add(team.owner);
  }
  const trade=new Map();
  if(game.extension?.grain_delivery){
   for(const f of Object.values(game.extension.strategy_council?.fleets||{})){
    if(!f.cargo||f.mission!=='escort'||(game.player!=='observer'&&game.player!==f.owner)||
       game.cities[f.base]?.owner!==f.owner||game.cities[f.target]?.owner!==f.owner)continue;
    const row=trade.get(f.target)||{commercial:0,held:0,consignments:[]};
    row.naval=(row.naval||0)+f.cargo;
    if(!f.remaining)row.docked=(row.docked||0)+f.cargo;
    trade.set(f.target,row);
    inbound.set(f.target,(inbound.get(f.target)||0)+f.cargo);
   }
   for(const o of game.extension.strategy_council?.industry?.orders||[]){
    if(o.returning)continue;
    o.cargo.forEach((a,i)=>{
     const owner=i?o.seller:o.buyer;
     if(a.good!=='grain'||(game.player!=='observer'&&game.player!==owner)||game.cities[a.to]?.owner!==owner)return;
     const n=a.amount*100,row=trade.get(a.to)||{commercial:0,held:0,consignments:[]};
     row.consignments.push({number:o.id,from:a.from,amount:n,waiting:!!o.reason});
     row.commercial+=n;
     if(o.reason)row.held+=n;
     trade.set(a.to,row);
     inbound.set(a.to,(inbound.get(a.to)||0)+n);
    });
   }
  }
  for(const event of catalog.map_chronicle||[]){
   if(event.active&&event.crop)for(const id of Object.keys(event.cities))dated.set(id,event.crop);
  }
  const weather=catalog.map_regional;
  for(const site of active){
   sites.set(site.id,site);
   const {id}=site,city=game.cities[id],owner=city?.owner;
   if(owner)owners.add(owner);
   const stock=city?.grain,b=catalog.city_grain_balance?.[id],a=catalog.city_agriculture?.[id];
   const pay=a?.wage_grain??catalog.military_logistics?.[id]?.wage_grain??0;
   const production=b?.production;
   const fixed=b?b.upkeep+b.civilian+pay:null;
   const net=a?.net_grain??(b?b.net-pay:null);
   // A stock coverage indicator, not the date of the next missed payment.
   const days=owner!=='neutral'&&fixed>0&&Number.isFinite(stock)?Math.floor(30*stock/fixed):null;
   const risk=days===null?'none':days<30?'urgent':days<90?'low':'safe';
   const local=weather?.cities?.[id];
   // total_crop already includes carry and the dated event on compound saves.
   const crop=local?.total_crop??Math.max(local?.crop||0,dated.get(id)||0);
   const capacity=catalog.facilities?.cities?.[id]?.granary?.capacity;
   rows.push({id,site,owner,stock,production,net,days,fixed,risk,capacity,...(a?.farming?{farming:a.farming}:{}),
    crop,carry:local?.carry||0,inbound:inbound.get(id)||0,...trade.get(id)});
  }
  return {rows,owners,teams,sites,destinations};
 }
 function values(report,metric){
  const results=new Map();
  for(const r of report.rows)if(Number.isFinite(r[metric]))results.set(r.id,r[metric]);
  return results;
 }
 function display(value,metric){
  return (metric==='net'&&value>0?'+':'')+fmt(value);
 }
 function visibleTeams(report,{scope='',traffic='all'}={}){
  return report.teams.filter(r=>(!scope||r.owner===scope)&&
   (traffic==='all'||(traffic==='grain'?r.grain>0:traffic==='held'?r.held||r.block:r[traffic])));
 }
 function drawRoutes({stage,position,escape,language},report,settings){
  const layer=stage.querySelector('#grain-routes');
  if(!layer)return;
  const teams=visibleTeams(report,settings);
  const point=id=>report.sites.has(id)?position(report.sites.get(id)):null;
  layer.innerHTML=teams.map(r=>{
   const points=r.path.map(point);
   if(!points.every(Boolean))return '';
   const kind=r.held||r.block?'held':r.returning?'back':'out';
   const pos=r.position;
   let dot=point(pos?.city);
   if(!dot&&pos?.leg_days){
    const a=point(pos.from),b=point(pos.to);
    if(a&&b)dot=a.map((v,i)=>v+(b[i]-v)*pos.progress_days/pos.leg_days);
   }
   const legs=points.slice(1).map(([x,y],i)=>{
    const [a,b]=points[i],angle=Math.atan2(y-b,x-a)*180/Math.PI;
    if(a===x&&b===y)return '';
    return `<path class="haul-bed" d="M${a} ${b}L${x} ${y}"/><path class="haul-line" d="M${a} ${b}L${x} ${y}"/>
     <path class="haul-head" transform="translate(${(x+a)/2} ${(y+b)/2}) rotate(${angle})" d="M-6 -6 8 0 -6 6 -3 0Z"/>`;
   }).join('');
   const art=r.mode==='river'?'merchant-river':r.mode==='sea'?'merchant-sea':'wagon';
   return `<g data-haul="${escape(r.id)}" data-leg="${kind}">${legs}${dot?`<circle cx="${dot[0]}" cy="${dot[1]}" r="6"/>
    <use class="oil-icon" href="#oil-${art}" transform="translate(${dot[0]} ${dot[1]-9}) scale(23)"/>`:''}</g>`;
  }).join('');
  if(report.teams.length)stage.querySelector('#grain-key').insertAdjacentHTML('beforeend',
   `<span class="haul-key">${language==='ja'?'輸送':'運輸'} ${teams.length}　<span data-leg="out">→</span> ${language==='ja'?'往路':'去程'}　<span data-leg="back">⇠</span> ${language==='ja'?'帰路':'返程'}　<span data-leg="held">Ⅱ</span> ${language==='ja'?'待機・通行止':'等待／斷路'}</span>`);
 }
 // Tiny field strips on the grain layer. One strip per project level.
 function fields(f,month){
  if(!f?.kind&&!f?.policy)return '';
  const color=f.kind&&!f.active?'#938879':f.kind==='water'?'#80cfcb':
    month>=8&&month<=10?'#efbb54':month>=11||month<=2?'#b69868':'#a3cd68';
  const strips=Array.from({length:f.level||1},(_,i)=>
   `<path transform="translate(${4*i} ${2*i})" d="M-19 -14l8 -4 4 2-8 4Z" fill="${color}" stroke="#443227" stroke-width=".7"/>`).join('');
  return `<g pointer-events="none" data-farm="${f.kind||'policy'}">${strips}${f.policy?'<circle cx="-20" cy="-17" r="2" fill="#ffd775" stroke="#56371b"/>':''}</g>`;
 }
 function paint(context,report,metric,settings){
  const {stage,position,escape,language}=context;
  const layer=stage.querySelector('#grain-marks');
  if(!layer||!position)return;
  const ja=language==='ja';
  stage.dataset.grainMetric=metric;
  const key=stage.querySelector('#grain-key');
  const scaleKey=metric==='net'?
   `<span data-balance="minus">${ja?'← 赤字':'← 虧糧'}</span><span data-balance="plus">${ja?'黒字 →':'盈糧 →'}</span>`:
   '<span data-supply="safe">90日以上</span>';
  key.innerHTML=`<strong>${metrics[metric][ja?1:0]}</strong>${scaleKey}<span data-supply="urgent">${ja?'30日未満':'不足30日'}</span><span data-supply="low">30–89日</span>`;
  if(report.rows.some(r=>r.farming?.cattle_stock!=null))key.innerHTML+='<span>牛 · '+(ja?'耕牛の産地':'產牛地')+'</span>';
  drawRoutes(context,report,settings);
  const scale=metric==='days'?360:Math.max(1,...report.rows.map(r=>Math.abs(r[metric]||0)));
  const signed=metric==='net';
  // Bar length follows the selected measure. Shapes always flag low coverage.
  layer.innerHTML=report.rows.map(r=>{
   const value=r[metric];
   const bar=Number.isFinite(value)&&(r.owner!=='neutral'||metric==='stock');
   const stock=r.farming?.cattle_stock;
   if(!bar&&!r.crop&&stock==null)return '';
   const [x,y]=position(r.site);
   const width=value?Math.max(1,Math.min(1,Math.abs(value)/scale)*(signed?15:30)):0;
   const origin=signed?(value<0?-width:0):-15;
   const warning=r.risk==='urgent'?'M-18 10 -24 20 -12 20Z':r.risk==='low'?'M-22 15 -17 10 -12 15 -17 20Z':'';
   return `<g transform="translate(${x} ${y})" data-grain-city="${escape(r.id)}" data-supply="${r.risk}">
    ${fields(r.farming,context.game?.month)}
    ${stock!=null?`<g pointer-events="none" data-cattle-stock="${stock}" transform="translate(23 -18)">
     <circle r="9" fill="${stock?'#533519':'#514d46'}" stroke="#e7c16c" stroke-width="1"/>
     <text x="0" y="4" fill="#fff1bf" style="font-size:12px;text-anchor:middle;font-weight:bold">牛</text></g>`:''}
    ${bar?`<rect class="grain-track" x="-16" y="12" width="32" height="6" rx="2"/><rect class="grain-fill"${signed?` data-balance="${value<0?'minus':'plus'}"`:''} x="${origin}" y="13" width="${width}" height="4" rx="1"/>`:''}
    ${bar&&signed?'<path stroke="#fff6da" d="M0 11V19"/>':''}
    ${warning?`<path class="grain-warn" d="${warning}"/>`:''}
    ${r.crop?`<path class="grain-scar" d="M11 -9 17 -3 23 -9M17 -12V-3"/>`:''}</g>`;
  }).join('');
 }
 function select(report,scope,filter,metric){
  const scopeRows=scope?report.rows.filter(r=>r.owner===scope):report.rows;
  const groups={all:scopeRows,low:[],loss:[],crop:[]};
  for(const r of scopeRows){
   if(r.risk==='urgent'||r.risk==='low')groups.low.push(r);
   if(r.net<0)groups.loss.push(r);
   if(r.crop)groups.crop.push(r);
  }
  const sign=metric==='stock'||metric==='production'?-1:1;
  const rows=groups[filter].slice().sort((a,b)=>{
   if(!Number.isFinite(a[metric]))return Number.isFinite(b[metric])?1:0;
   if(!Number.isFinite(b[metric]))return -1;
   return sign*(a[metric]-b[metric]);
  });
  return {rows,groups};
 }
 function list(context,report,settings,city,t){
  const {owner,escape,faction,game}=context;
  const {scope,metric,filter}=settings;
  const {rows,groups}=select(report,scope,filter,metric);
  const filters={all:t('全部','全て'),low:t('不足90日','90日未満'),loss:t('月虧糧','赤字'),crop:t('減產','減収')};
  const option=(id,name)=>`<option value="${escape(id)}" ${scope===id?'selected':''}>${escape(name)}</option>`;
  const owners=[...report.owners].sort((a,b)=>Number(b===game.player)-Number(a===game.player));
  const choice=(field,id,label)=>`<button type="button" data-grain-${field}="${id}" aria-pressed="${settings[field]===id}">${label}</button>`;
  const facts=r=>{
   const notes=[];
   if(Number.isFinite(r.capacity)){
    notes.push(t('倉容','容量')+' '+fmt(r.capacity));
    if(r.stock>=r.capacity)notes.push(r.stock>r.capacity?t('超額','超過'):t('滿倉','満庫'));
   }
   if(r.crop)notes.push(t('減產','減収')+' '+r.crop+'%'+(r.carry?t('（含上月 ','（前月分 ')+r.carry+'%）':''));
   const count=report.destinations.get(r.id);
   if(count)notes.push(t('前往此城 ','この都市へ ')+count+t(' 隊（含返程）',' 隊（帰路含む）'));
   if(r.inbound)notes.push(t('在途','輸送中')+' '+fmt(r.inbound));
   if(r.naval)notes.push(t('其中水軍','うち水軍')+' '+fmt(r.naval));
   if(r.docked)notes.push(t('待卸','荷下ろし待ち')+' '+fmt(r.docked));
   if(r.commercial)notes.push(t('其中商隊','うち商隊')+' '+fmt(r.commercial));
   if(r.held)notes.push(t('商隊待運','商隊待機')+' '+fmt(r.held));
   return notes.length?`<small class="grain-notes">${notes.join(' · ')}</small>`:'';
  };
  function row(r){
   const days=r.days===null?'—':fmt(r.days)+' 日';
   const balance=r.owner==='neutral'?t('空城，無月收支','空城・収支なし'):
    `${t('產','産')} ${fmt(r.production)} · ${t('支','支')} ${fmt(r.fixed)} · ${t('淨','収支')} ${display(r.net,'net')}`;
   return `<button type="button" data-locate="${escape(r.id)}" data-supply="${r.risk}">
    <span><strong>${escape(city(r.id))}</strong> <em>${escape(owner(r.id))}</em>
     <small>${balance}</small>${facts(r)}</span>
    <span class="grain-amount"><b${metric==='net'&&r.net?` data-balance="${r.net<0?'minus':'plus'}"`:''}>${display(r[metric],metric)}</b>
     <small>${metric==='days'?t('現糧 ','備蓄 ')+fmt(r.stock):days}</small>
    </span></button>`;
  }
  const traffic=settings.panel==='teams',teams=visibleTeams(report,settings);
  const transport=r=>{
   const goods=[['grain','糧','糧'],['gold','金','金'],['reserves','預備兵','予備兵'],['treasure','寶','宝']]
    .filter(([k])=>r.cargo[k]>0).map(([k,a,b])=>t(a,b)+' '+fmt(r.cargo[k]));
   const pos=r.position,at=pos?.city?city(pos.city):pos?.from&&pos.to?city(pos.from)+' → '+city(pos.to):'';
   const notes=[r.block&&(r.block.current?t('受困','足止め'):t('前路中斷','前方通行止め')),
    r.delay&&t('旬初天候停行 ','旬初の天候で停止 ')+fmt(r.delay)+t(' 日',' 日'),at&&t('目前 ','現在 ')+at,r.march&&t('補給部隊 #','部隊補給 #')+r.march,
    r.delivered&&t('已卸貨','荷下ろし済み'),r.shortfall&&t('缺口糧 ','携行糧不足 ')+fmt(r.shortfall)].filter(Boolean);
   const status=r.returning?t('返程','帰路'):t('去程','往路');
   return `<button type="button" data-locate="${escape(r.target)}" data-haul-row="${escape(r.id)}">
    <span><strong>${escape(r.path.map(city).join(' → '))}</strong><em>#${escape(r.id)} · ${escape(faction(r.owner))}</em>
    <small>${escape(goods.join(' · ')||t('無貨物','積荷なし'))}</small><small class="grain-notes">${escape(notes.join(' · '))}</small></span>
    <span class="grain-amount" data-leg="${r.held?'held':r.returning?'back':'out'}"><b>${status}${r.held?' · '+t('等待','待機'):''}</b>
    <small>${!r.held&&!r.block&&r.eta?t('預抵 ','到着 ')+escape(r.eta.join('/')):''}</small></span></button>`;
  };
  const mode=`<div class="grain-tabs grain-panels">${choice('panel','cities',t('城池糧情','都市の食糧'))}${choice('panel','teams',t('運輸隊','輸送隊')+' '+visibleTeams(report,{scope}).length)}</div>`;
  const trafficTabs=[['all','全部','全て'],['grain','運糧入城','都市へ輸送'],['held','等待斷路','待機・通行止'],['returning','返程','帰路']];
  const controls=`<div class="grain-faction"><label for="grain-owner">${t('勢力篩選','勢力で絞込')}</label><select id="grain-owner">
     ${option('',t('全勢力','全勢力'))}${owners.map(id=>option(id,id==='neutral'?'空城':faction(id))).join('')}
    </select><span>${traffic?teams.length+t(' 隊',' 隊'):rows.length+t(' 城',' 都市')}</span></div>${mode}`;
  if(traffic)return `<div class="grain-body"><div class="grain-controls">${controls}
   <div class="grain-tabs">${trafficTabs.map(([k,a,b])=>choice('traffic',k,t(a,b))).join('')}</div></div>
   <p class="grain-hint">${t('篩選同步顯示圖上路線。點隊伍定位目的地。未卸貨的入城糧','地図の経路も絞り込みます。隊を選ぶと目的地へ移動。都市への未着糧')} <b>${fmt(teams.reduce((n,r)=>n+r.grain,0))}</b></p>
   <div class="topic-rows grain-rows">${teams.map(transport).join('')||`<p>${t('目前沒有運輸隊符合條件。','該当する輸送隊はありません。')}</p>`}</div></div>`;
  return `<div class="grain-body">
   <div class="grain-controls">
    ${controls}
    <div class="grain-tabs">${Object.entries(filters).map(([k,v])=>choice('filter',k,v+' <strong>'+groups[k].length+'</strong>')).join('')}</div>
    <div class="grain-metrics">${Object.entries(metrics).map(([k,v])=>choice('metric',k,t(...v))).join('')}</div>
   </div>
   <p class="grain-hint">${t('日數按現糧與每月軍民糧耗、俸糧估算，不含新收或在途糧。短條隨指標變化，淨糧左虧右盈，日數條滿格 360 日。↓ 為災害減產。','日数は備蓄と軍民の月消費・俸給から計算。収穫・輸送中の兵糧は含みません。棒は選択値。収支は左が赤字、右が黒字。日数の棒は360日で満杯。↓ は災害による減収。')}</p>
   <div class="topic-rows grain-rows">${rows.map(row).join('')||`<p>${t('沒有符合條件的城池。','条件に合う都市はありません。')}</p>`}</div></div>`;
 }
 const api={prepare,visibleTeams,values,select,display,paint,list};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapGrain=api;
})(typeof window==='object'?window:null);
