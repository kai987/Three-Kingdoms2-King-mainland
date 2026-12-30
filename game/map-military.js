/* The campaign owns availability, diplomacy and troop totals. This layer only
 * presents one military report and ignores responses for a superseded view. */
'use strict';
(function(root){
 const format=new Intl.NumberFormat('en-US');
 const count=n=>format.format(n);
 const destination=column=>column.path.at(-1);
 function prepare(report){
  const {cities,columns}=report;
  const targets=new Set();
  for(const column of columns)if(column.kind==='attack')targets.add(destination(column));
  const rows=Object.entries(cities).map(([id,c])=>{
   const peak=c.rivals[0],attacked=targets.has(id);
   const risk=attacked?'attack':peak&&cities[peak].active>c.active?'pressure':peak?'front':'rear';
   return {id,...c,risk};
  });
  return {...report,rows};
 }

 function create(){
  let cached;
  function read({game,catalog,revision,request}){
   if(cached&&cached.game===game&&cached.catalog===catalog&&cached.revision===revision)return cached.promise;
   const entry={game,catalog,revision};
   cached=entry;
   entry.promise=request('/api/map-military?revision='+revision).then(report=>{
    if(report.revision!==revision)throw Error('Military map revision mismatch');
    return prepare(report);
   }).catch(error=>{
    if(entry===cached)cached=null;
    throw error;
   });
   return entry.promise;
  }
  return {read,reset(){cached=null;}};
 }

 function values(report,metric){
  return new Map(report.rows.map(row=>[row.id,row[metric]]));
 }

 function itinerary(column){
  // Route days (or winter work) exclude idle days. Retain completed legs
  // for orientation, but give only the remaining legs direction arrows.
  let days=column.elapsed;
  return column.legs.map((leg,i)=>{
   const done=days>=leg.days;
   const fraction=Math.max(0,Math.min(1,days/leg.days));
   days-=leg.days;
   return {id:leg.id,from:column.path[i],to:column.path[i+1],done,fraction};
  });
 }

 function routes(host,report,escape){
  const strokes=new Map();
  for(const column of report.columns){
   if(column.kind==='halt')continue;
   for(const leg of itinerary(column)){
    const curve=report.curves[leg.id];
    if(!curve?.d)continue; // A missing surveyed curve must not imply a straight shortcut.
    const kind=leg.done?'past':column.kind;
    const key=[leg.id,leg.from,kind].join('|');
    if(strokes.has(key))continue;
    const chart=globalThis.GameMapRegistration;
    const end=curve.start===leg.from?leg.to:leg.from;
    const parts=chart?.gis?.journey(leg.id,curve.start,end);
    strokes.set(key,{...leg,kind,curve:{...curve,d:parts?.map(p=>p.d).join('')??chart?.path(curve.d)??curve.d}});
   }
  }
  const legs=[...strokes.values()].sort((a,b)=>Number(b.done)-Number(a.done));
  host.innerHTML=legs.map(leg=>`<g data-column-kind="${leg.kind}" data-from="${escape(leg.from)}" data-to="${escape(leg.to)}">
    <path class="column-bed" d="${escape(leg.curve.d)}"/><path class="column-line" d="${escape(leg.curve.d)}"/></g>`).join('');
  // Draw chevrons on the actual curved roads. Opposite directions use
  // different positions even if they share the same underlying SVG path.
  legs.forEach((leg,i)=>{
   if(leg.done)return;
   const group=host.children[i],path=group.querySelector('.column-line');
   const length=path.getTotalLength(),reverse=leg.curve.start!==leg.from;
   if(length<8)return;
   const at=n=>path.getPointAtLength(reverse?length-n:n);
   const center=length*.61,a=at(center-2),b=at(center+2),p=at(center);
   const angle=Math.atan2(b.y-a.y,b.x-a.x)*180/Math.PI;
   group.insertAdjacentHTML('beforeend',`<path class="column-arrow" transform="translate(${p.x} ${p.y}) rotate(${angle})" d="M-6 -6L7 0L-6 6L-3 0Z"/>`);
  });
 }

 const painted=new WeakMap();
 function paint(context,report,metric){
  const {stage,position,active,escape}=context;
  const pins=stage.querySelector('#army-marks'),lines=stage.querySelector('#army-routes');
  if(!pins||!lines)return;
  const coords=new Map(active.map(c=>[c.id,position(c)]));
  const max=Math.max(1,...report.rows.map(row=>row[metric]));
  pins.innerHTML=report.rows.map(row=>{
   const [x,y]=coords.get(row.id),width=30*row[metric]/max;
   const badge=row.risk==='attack'?'<path class="army-target" d="M10 -11H23V-2L16.5 3L10 -2Z"/><path stroke="white" stroke-width="2.2" d="M16.5 -9v5m0 1.5v1.8"/>':
    row.risk==='pressure'?'<path class="army-pressure" d="M9 1L16 -12L23 1Z"/><path stroke="#3b2004" stroke-width="2" d="M16 -7v3m0 1v1.5"/>':'';
   return `<g data-army-city="${escape(row.id)}" data-risk="${row.risk}" transform="translate(${x} ${y})">
    ${row.active>0?'<use class="oil-icon" href="#oil-infantry" transform="translate(-14 1) scale(22)"/>':''}
    <rect class="army-track" x="-16" y="12" width="32" height="6" rx="1.5"/>
    <rect class="army-fill" x="-15" y="13" width="${width}" height="4"/>${badge}</g>`;
  }).join('');
  if(painted.get(lines)!==report){
   routes(lines,report,escape);
   painted.set(lines,report);
  }
 }

 function list(context,report,metric,filter,city,t){
  const {escape,owner,faction}=context;
  const {cities,rows,columns}=report;
  const front=row=>row.rivals.length>0;
  const danger=row=>row.risk==='attack'||row.risk==='pressure';
  const options=[
   ['all',t('全城','全都市'),rows],['front',t('前線','前線'),rows.filter(front)],
   ['danger',t('受威脅','警戒'),rows.filter(danger)],['march',t('行軍','行軍'),columns]
  ];
  const picked=options.find(([id])=>id===filter)[2];
  const reserves=metric==='reserves',march=filter==='march';
  const order={attack:0,pressure:1,front:2,rear:3};
  const types={attack:t('進攻','攻撃'),transfer:t('調動','移動'),return:t('返程','帰還'),
   halt:t('請求撤退','撤退要請'),reinforcement:t('援軍返程','援軍帰還')};
  const line=(id,title,detail,n,kind)=>`<button type="button" data-locate="${escape(id)}" data-army-row="${kind}">
   <span>${escape(title)}<small>${escape(detail)}</small></span><b>${count(n)}</b></button>`;
  const marchRow=c=>{
   const next=itinerary(c).find(leg=>!leg.done);
   const progress=next?city(next.from)+' → '+city(next.to):city(destination(c));
   const state=types[c.kind]+(c.waiting?t('（待命）','（待機）'):'');
   const detail=faction(c.owner)+' · '+state+(c.path.length>2?' · '+progress:'');
   return line(destination(c),c.path.map(city).join(' → '),detail,c.troops,c.kind);
  };
  const cityRow=r=>{
   const peak=r.rivals[0];
   const warning=r.risk==='attack'?t('受攻','攻撃下'):r.risk==='pressure'?t('受壓','劣勢'):t('前線','前線');
   const detail=[reserves?t('駐軍 ','駐屯兵 ')+count(r.active):t('預備兵 ','予備兵 ')+count(r.reserves)];
   if(peak)detail.push(warning+' · '+city(peak)+' '+count(cities[peak].active));
   else if(r.risk==='attack')detail.push(warning);
   return line(r.id,city(r.id)+' · '+owner(r.id),detail.join('　'),r[metric],r.risk);
  };
  const metricButton=(key,label)=>`<button type="button" data-army-metric="${key}" aria-pressed="${key===metric}">${label}</button>`;
  const sorted=march?picked:[...picked].sort((a,b)=>(filter==='all'?0:order[a.risk]-order[b.risk])||
   b[metric]-a[metric]||a.id.localeCompare(b.id));
  const hint=march?t('紅線進攻，青線調動，白色虛線返程。點選部隊定位目的地。','赤は攻撃、青は移動、白い破線は帰路。部隊を選ぶと目的地を表示します。'):
   t('金色三角表示可來攻的最強鄰城駐軍較多，紅盾表示有可見進攻。兵力條以全圖最高值為準。','金の三角は攻め込める隣の都市の駐屯兵が多い場合、赤の盾は確認済みの攻撃。棒の上限は全都市の最大値です。');
  const scope=context.game.player==='observer'?t('各勢力','全勢力'):t('僅本方','自勢力のみ');
  return `<div class="army-controls">
    <div class="army-tabs">${options.map(([id,name,set])=>`<button type="button" aria-pressed="${filter===id}" data-army-filter="${id}">${name} <strong>${set.length}</strong></button>`).join('')}</div>
    <p>${hint}</p>
    <div class="army-heading">${march?`<span>${scope}</span><span>${t('在途兵力','行軍兵力')}</span>`:
     `<span>${t('圖面兵力','地図表示')}</span>${metricButton('active',t('駐軍','駐屯兵'))}${metricButton('reserves',t('預備兵','予備兵'))}`}</div>
   </div><div class="topic-rows army-rows">${sorted.map(march?marchRow:cityRow).join('')||
    `<p>${march?t('目前沒有可見的在途部隊。','現在、確認できる行軍部隊はありません。'):t('目前沒有符合的城池。','該当する都市はありません。')}</p>`}</div>`;
 }
 const api={create,prepare,values,itinerary,paint,list};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapMilitary=api;
})(typeof window==='object'?window:null);
