/* Map 2.3. All inputs belong to one committed campaign view. */
'use strict';
(function(root){
 const formatter=new Intl.NumberFormat('en-US');
 const fmt=n=>Number.isFinite(n)?formatter.format(n):'—';
 const metrics={
  stock:['現糧','備蓄'],production:['月產','月産'],net:['月淨糧','月収支'],days:['可撐日數','備蓄日数']
 };
 function incoming(game,catalog){
  const sums=new Map();
  for(const team of catalog.logistics?.convoys??game.extension?.logistics?.convoys??[]){
   if(game.player!=='observer'&&team.owner!==game.player)continue;
   if(team.delivery_done||team.status==='returning'||team.target_march||!(team.cargo?.grain>0))continue;
   sums.set(team.target,(sums.get(team.target)||0)+team.cargo.grain);
  }
  return sums;
 }
 function prepare({active,game,catalog}){
  const inbound=incoming(game,catalog),dated=new Map(),rows=[],owners=new Set();
  for(const event of catalog.map_chronicle||[]){
   if(event.active&&event.crop)for(const id of Object.keys(event.cities))dated.set(id,event.crop);
  }
  const weather=catalog.map_regional;
  for(const site of active){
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
   rows.push({id,site,owner,stock,production,net,days,fixed,risk,capacity,
    crop,carry:local?.carry||0,inbound:inbound.get(id)||0});
  }
  return {rows,owners};
 }
 function values(report,metric){
  const results=new Map();
  for(const r of report.rows)if(Number.isFinite(r[metric]))results.set(r.id,r[metric]);
  return results;
 }
 function display(value,metric){
  return (metric==='net'&&value>0?'+':'')+fmt(value);
 }
 function paint({stage,position,escape,language},report,metric){
  const layer=stage.querySelector('#grain-marks');
  if(!layer||!position)return;
  const ja=language==='ja';
  stage.dataset.grainMetric=metric;
  const key=stage.querySelector('#grain-key');
  const scaleKey=metric==='net'?
   `<span data-balance="minus">${ja?'← 赤字':'← 虧糧'}</span><span data-balance="plus">${ja?'黒字 →':'盈糧 →'}</span>`:
   '<span data-supply="safe">90日以上</span>';
  key.innerHTML=`<strong>${metrics[metric][ja?1:0]}</strong>${scaleKey}<span data-supply="urgent">${ja?'30日未満':'不足30日'}</span><span data-supply="low">30–89日</span>`;
  const scale=metric==='days'?360:Math.max(1,...report.rows.map(r=>Math.abs(r[metric]||0)));
  const signed=metric==='net';
  // Bar length follows the selected measure. Shapes always flag low coverage.
  layer.innerHTML=report.rows.map(r=>{
   const value=r[metric];
   const bar=Number.isFinite(value)&&(r.owner!=='neutral'||metric==='stock');
   if(!bar&&!r.crop)return '';
   const [x,y]=position(r.site);
   const width=value?Math.max(1,Math.min(1,Math.abs(value)/scale)*(signed?15:30)):0;
   const origin=signed?(value<0?-width:0):-15;
   const warning=r.risk==='urgent'?'M-18 10 -24 20 -12 20Z':r.risk==='low'?'M-22 15 -17 10 -12 15 -17 20Z':'';
   return `<g transform="translate(${x} ${y})" data-grain-city="${escape(r.id)}" data-supply="${r.risk}">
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
   if(r.inbound)notes.push(t('在途','輸送中')+' '+fmt(r.inbound));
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
  return `<div class="grain-body">
   <div class="grain-controls">
    <div class="grain-faction"><label for="grain-owner">${t('勢力篩選','勢力で絞込')}</label><select id="grain-owner">
     ${option('',t('全勢力','全勢力'))}${owners.map(id=>option(id,id==='neutral'?'空城':faction(id))).join('')}
    </select><span>${t('共 ','計 ')}${rows.length}${t(' 城',' 都市')}</span></div>
    <div class="grain-tabs">${Object.entries(filters).map(([k,v])=>choice('filter',k,v+' <strong>'+groups[k].length+'</strong>')).join('')}</div>
    <div class="grain-metrics">${Object.entries(metrics).map(([k,v])=>choice('metric',k,t(...v))).join('')}</div>
   </div>
   <p class="grain-hint">${t('日數按現糧與每月軍民糧耗、俸糧估算，不含新收或在途糧。短條隨指標變化，淨糧左虧右盈，日數條滿格 360 日。↓ 為災害減產。','日数は備蓄と軍民の月消費・俸給から計算。収穫・輸送中の兵糧は含みません。棒は選択値。収支は左が赤字、右が黒字。日数の棒は360日で満杯。↓ は災害による減収。')}</p>
   <div class="topic-rows grain-rows">${rows.map(row).join('')||`<p>${t('沒有符合條件的城池。','条件に合う都市はありません。')}</p>`}</div></div>`;
 }
 const api={prepare,values,select,display,paint,list};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapGrain=api;
})(typeof window==='object'?window:null);
