/* Map 2.4. Only receipts from the current revision. Never infer a journey
 * from cumulative resettlements or count a travelling group as residents. */
'use strict';
(function(root){
 const metrics={population:['常住','居住者'],density:['密度','密度'],waiting:['待安置','未定住'],lost:['疫損','疫病損失']};
 const filters={all:['全部','すべて'],flow:['遷徙','移動'],waiting:['流民','避難民'],epidemic:['疫情','疫病']};
 const phases={latent:['潛伏','潜伏'],spread:['擴散','拡大'],peak:['高峰','最盛'],decline:['衰退','減衰']};
 const causes={season:['時疫','季節性流行'],flood:['水災後','水害後'],quake:['震後','震災後'],camp:['安置區','避難所'],refugees:['流民','避難民'],march:['行軍','行軍'],
  convoy:['運輸','輸送'],chibi:['赤壁','赤壁'],jianan:['建安大疫','建安の大疫'],luoyang:['洛陽大疫','洛陽の大疫']};
 const formatter=new Intl.NumberFormat('en-US');
 const number=n=>Number.isFinite(n)?formatter.format(n):'—';
 const display=(n,metric)=>number(n)+(metric==='density'&&Number.isFinite(n)?' 人/km²':'');
 function prepare(context){
  const {active,game,catalog}=context;
  const mesh=context.realms?.districts?.(context);
  const areas=mesh?.areas??context.realms?.areas?.(context);
  const rows=[],byId=new Map(),owners=new Set(),flows=[];
  for(const site of active){
   const {id}=site,owner=game.cities[id]?.owner;
   const population=catalog.city_development?.cities?.[id]?.population??game.extension?.city_development?.cities?.[id]?.population;
   const area=areas?.get(id);
   const recovery=catalog.facilities?.cities?.[id]?.recovery;
   const disease=catalog.map_epidemics?.cities?.[id];
   const row={id,owner,site,population,area,disease,waiting:recovery?.waiting??0,flows:[],
    density:area>0&&Number.isFinite(population)?population/area:null,lost:disease?.lost??0};
   byId.set(id,row);rows.push(row);
   if(owner)owners.add(owner);
   const party=recovery?.flight?.transit;
   if(party)flows.push({origin:id,target:party.target,people:party.people,status:'transit'});
  }
  for(const move of catalog.map_field?.moves||[])flows.push({...move,status:'arrived'});
  const visible=flows.filter(f=>byId.has(f.origin)&&byId.has(f.target)&&f.people>0);
  for(const move of visible){
   byId.get(move.origin).flows.push(move);
   byId.get(move.target).flows.push(move);
  }
  return {rows,owners,byId,flows:visible,mesh};
 }
 function values(report,metric,settings={}){
  const result=new Map();
  for(const row of report.rows)if(matches(row,settings)&&Number.isFinite(row[metric]))result.set(row.id,row[metric]);
  return result;
 }
 function matches(row,{scope,filter}){
  if(scope&&scope!==row.owner)return false;
  if(filter==='flow')return row.flows.length>0;
  if(filter==='waiting')return row.waiting>0;
  if(filter==='epidemic')return !!row.disease?.phases.length;
  return true;
 }
 function arrow(move,report,position,escape){
  const [x,y]=position(report.byId.get(move.origin).site),[u,v]=position(report.byId.get(move.target).site);
  const dx=u-x,dy=v-y,length=Math.hypot(dx,dy);
  if(!length)return '';
  // A second group can depart on the same leg that just received one.
  const offset=move.status==='transit'?Math.min(26,length/3):Math.min(9,length/10);
  const angle=Math.atan2(dy,dx)*180/Math.PI;
  return `<g data-flow="${move.status}" data-from="${escape(move.origin)}" data-to="${escape(move.target)}"
   transform="translate(${x} ${y}) rotate(${angle})">
   <path d="M0 0 Q${length/2} ${-offset*2} ${length} 0"/>
   <polygon points="-7,-6 8,0 -7,6 -4,0" transform="translate(${length/2} ${-offset})"/></g>`;
 }
 // Fixed scale across filters. Counts and densities have different maxima.
 const ramp=['#163d70','#128ba1','#50c4ad','#ffe080','#fc8f3e','#d03728'];
 function paint({stage,position,escape,language},report,settings){
  if(!position)return;
  const {metric}=settings,ja=language==='ja';
  const visible=report.rows.filter(row=>matches(row,settings));
  const selected=new Set(visible.map(r=>r.id));
  const flows=report.flows.filter(m=>selected.has(m.origin)||selected.has(m.target));
  const scale=Math.max(0,...report.rows.map(row=>row[metric]||0))||1;
  const areas=stage.querySelector('#people-areas');
  if(areas&&report.mesh){
   const {paths,provincePath}=report.mesh;
   areas.innerHTML=report.rows.map((row,i)=>{
    const value=row[metric];
    if(!selected.has(row.id)||!Number.isFinite(value))return '';
    const level=Math.round((ramp.length-1)*Math.sqrt(value/scale));
    const ink=report.mesh.details?.[i];
    return `<path data-people-district="${escape(row.id)}" data-area="${row.area}" fill="${ramp[level]}" d="${paths[i]}"${ink!=null?' style="stroke:none"':''}/>`+
     (ink?`<path class="coast-rim" d="${ink}" pointer-events="none"/>`:'');
   }).join('')+(visible.length===report.rows.length?`<path class="province-borders" d="${provincePath}"/>`:'');
  }
  stage.querySelector('#people-key').innerHTML=`<strong>${metrics[metric][+ja]} · ${visible.length}${ja?'都市':'城'}</strong>
   ${report.mesh?`<span>低 <svg class="people-ramp" aria-hidden="true" viewBox="0 0 60 9">${ramp.map((c,i)=>`<rect x="${10*i}" width="10" height="9" fill="${c}"/>`).join('')}</svg> 高</span>`:''}
   ${metric==='density'?'<span>▂▅█ '+(ja?'推定':'估算')+' · 人/km²</span>':''}
   <span class="people-pending">◆ ${ja?'未定住':'待安置'}</span><span class="people-alert">✚ ${ja?'疫病':'疫情'}</span>
   <span data-flow="transit">⇢ ${ja?'移動中':'在途'}</span><span data-flow="arrived">➜ ${ja?'今旬到着':'本旬抵達'}</span>`;
  stage.querySelector('#people-flows').innerHTML=flows.map(f=>arrow(f,report,position,escape)).join('');
  // Draw every circle before any badge so adjacent cities keep readable ranks.
  const rings=[],badges=[];
  for(const r of visible){
   const [x,y]=position(r.site),radius=14+11*Math.sqrt((r[metric]||0)/scale);
   const level=r.disease?.phases.length?r.disease.level:0;
   if(metric==='density'&&r.density!=null){
    const height=32*r.density/scale;
    rings.push(`<g class="people-column" data-site="${escape(r.id)}" data-density="${r.density}" transform="translate(${x-20} ${y+8})">
     <rect y="${-height}" width="6" height="${height}" rx=".85"/><path d="M-1 0H7"/></g>`);
   }else if(r[metric]>0)rings.push(`<circle class="people-ring" cx="${x}" cy="${y}" r="${radius.toFixed(1)}"/>`);
   badges.push(`<g data-people-city="${escape(r.id)}" transform="translate(${x} ${y})">
   ${r.waiting?'<path class="people-pending" d="M-17 4l6 6-6 6-6-6Z"/>':''}
   ${level?`<g data-epidemic="${level}" transform="translate(17 11)"><rect x="-10" y="-7" width="21" height="14" rx="4"/>
    <path d="M-8 0h8m-4-4v8"/><text x="2" y="4">${level}</text></g>`:''}</g>`);
  }
  stage.querySelector('#people-marks').innerHTML=rings.join('')+badges.join('');
 }
 function order({game,catalog},row,action){
  if(game.player==='observer'||game.player!==row.owner||game.phase!=='city'||!row.disease?.available.includes(action))return null;
  const facility=catalog.facilities?.cities?.[row.id],actor=facility?.eligible_actors?.[0];
  if(!facility?.can_act||actor==null||!catalog.command_books?.factions?.[game.player]?.remaining)return null;
  return {city:row.id,actor,action};
 }
 function list(context,report,settings,city,t){
  const {game,catalog,escape,faction,owner}=context;
  const {scope,metric}=settings;
  const rows=report.rows.filter(r=>matches(r,settings)).sort((a,b)=>(b[metric]??-1)-(a[metric]??-1));
  const tabs=(field,labels)=>Object.entries(labels).map(([id,label])=>
   `<button type="button" data-people-${field}="${id}" aria-pressed="${settings[field]===id}">${t(...label)}</button>`).join('');
  const option=(key,name)=>`<option value="${escape(key)}"${key===scope?' selected':''}>${escape(name)}</option>`;
  const owners=[...report.owners].sort((a,b)=>Number(b===game.player)-Number(a===game.player));
  const peak=Math.max(0,...report.rows.map(r=>r[metric]||0))||1;
  const body=rows.map(r=>{
   const d=r.disease;
   const lines=[`${t('常住','居住者')} ${number(r.population)} · ${t('陸地約','陸地約')} ${number(r.area)} km² · ${t('待安置','未定住')} ${number(r.waiting)}`];
   for(const m of r.flows){
    const label=m.status==='transit'?t('在途','移動中'):t('本旬抵達','今旬到着');
    lines.push(`<span data-flow="${m.status}">${label} · ${escape(city(m.origin))} → ${escape(city(m.target))} · ${number(m.people)}</span>`);
   }
   if(d){
    const phase=d.phases.map(p=>t(...phases[p])).join(' → ')||t('已退疫','終息');
    lines.push(`<span class="people-alert">${t(...causes[d.cause])}${d.origin?' · '+escape(city(d.origin)):''} · Lv.${d.level} ${phase} · ${t('尚餘','残り')} ${d.remaining} / ${d.duration} 旬</span>`);
    if(d.residents!=null){
     if(d.target!=null)lines.push(`${t('本旬居民','今旬の住民')} ${number(d.residents)} 人 · ${t('實際疫損率','実際の損失率')} ${d.rate_percent}%`);
     else lines.push(`${t('本旬計算','今旬の算定')} ${number(d.residents)} 人 × ${d.rate_percent}%`+
      (d.hardship>100?` · ${t('已含民困加成','困窮補正込み')} +${d.hardship-100}%`:''));
    }
    if(d.target!=null){
     if(d.course_percent!=null)lines.push(`${t('此城全程基準','この都市の基準')} ${d.course_percent}%`);
     lines.push(`${t('無干預全程疫損','無対策時の総損失')} ${number(d.target)} · ${t('防疫挽救','対策で救済')} ${number(d.spared)}`);
    }
    if(d.crop!=null&&(d.phases.length||d.crop||d.trade)){
     lines.push(`${t('本月疫損預估','今月の疫病予測')} · ${t('產糧','収穫')} −${d.crop}% · ${t('商收','商収入')} −${d.trade}% · ${t('士氣','士気')} −${d.spirit} · ${t('訓練度','訓練度')} ${d.training}`);
    }
    lines.push(`${t('本旬疫損','今旬の損失')} ${number(d.last)} · ${t('本次累計','累計')} ${number(d.lost)}`+
     (d.care?` · ${t('救治','救護')} ${d.care}旬`:'')+(d.isolate?` · 隔離 ${d.isolate}旬`:''));
   }
   const actions=['care','isolate'].filter(k=>order(context,r,k)).map(k=>
    `<button type="button" data-people-action="${k}" data-city-key="${escape(r.id)}">${k==='care'?t('救治','救護'):'隔離'} · ${catalog.map_epidemics.prices[k]} 金</button>`).join('');
   const actor=actions?catalog.facilities.cities[r.id].eligible_actors[0]:null;
   if(actor!=null&&context.officerName)lines.push(t('執行武將','担当武将')+' · '+escape(context.officerName(actor)));
   return `<div><button type="button" data-locate="${escape(r.id)}">
    <span><strong>${escape(city(r.id))}</strong> <em>${escape(owner(r.id))}</em>
    ${r[metric]==null?'':`<i class="people-meter" aria-hidden="true"><i style="width:${100*r[metric]/peak}%"></i></i>`}
    ${metric==='density'?'':`<small>${t('密度','密度')} ${display(r.density,'density')}</small>`}${lines.map(line=>'<small>'+line+'</small>').join('')}</span>
    <b>${display(r[metric],metric)}</b></button>
    ${actions?`<div class="people-orders">${actions}</div>`:''}</div>`;
  }).join('');
  return `<div class="grain-body people-body"><div class="grain-controls">
   <div class="grain-faction"><label for="people-owner">${t('勢力','勢力')}</label><select id="people-owner">
   ${option('',t('全勢力','全勢力'))}${owners.map(k=>option(k,k==='neutral'?'空城':faction(k))).join('')}</select>
   <span>${rows.length} / ${report.rows.length}</span></div>
   <div class="grain-tabs">${tabs('filter',filters)}</div><div class="grain-metrics">${tabs('metric',metrics)}</div></div>
   <p class="grain-hint">${t('郡色由藍至紅表示數值由低至高，金線為州界。密度＝常住人口 ÷ 估算陸地面積，扣除河湖與海域。柱高以全部城池最高密度為準，箭頭表示遷移方向。','郡の色は青から赤の順に高くなり、金線は州界です。密度＝居住者数 ÷ 河川・湖・海を除く推定陸地面積。棒の高さは全都市の最大密度を基準とし、矢印は移動方向を示します。')}
   ${catalog.map_epidemics?.court_closed?t('洛陽停朝，本月河南持有勢力每旬少一枚命令書。','洛陽の朝会中止により今月は河南の領主の命令書が毎旬一枚減ります。'):''}
   ${catalog.map_epidemics?t('疫損留存至退疫後三旬。每城每旬限一令，耗命令書一枚。救治減損一半，隔離減損兩成並暫停流民往來，均自下旬起三旬。','損失は終息後三旬まで表示。都市ごとに今旬一回、命令書一枚。次の三旬は救護で損失半減、隔離で二割減と避難民の移動停止。'):''}</p>
   <div class="topic-rows grain-rows">${body||`<p>${t('無符合條件的城池。','該当する都市はありません。')}</p>`}</div></div>`;
 }
 const api={prepare,values,display,paint,list,order};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapPeople=api;
})(typeof window==='object'?window:null);
