/* Map 2.0. One read-only lens over the live map. No commands or save data. */
'use strict';
(function(root){
 const grain=root?.GameMapGrain??(typeof require==='function'?require('./map-grain.js'):null);
 const topics={
  realm:['疆域','領域','勢力一覽','勢力一覧','M4 21V3m0 2c5-5 10 5 16 0v10c-6 5-11-5-16 0'],
  army:['軍事','軍事','軍情','軍事情勢','M12 2 4 5v6c0 5 4 9 8 11 4-2 8-6 8-11V5L12 2Zm0 5v10m-4-6h8'],
  grain:['糧食','兵糧','糧情一覽','食糧一覧','M12 22V7m0 0Q8 4 12 1q4 3 0 6Zm0 6Q5 13 5 7q7 1 7 6Zm0 0q7 0 7-6-7 1-7 6Zm0 6q-7 0-7-5 7 0 7 5Zm0 0q7 0 7-5-7 0-7 5Z'],
  transport:['運輸','輸送','運輸隊','輸送隊','M2 4h3l2 11h12l2-8H6M8 20a1.5 1.5 0 1 0 0-3 1.5 1.5 0 1 0 0 3Zm10 0a1.5 1.5 0 1 0 0-3 1.5 1.5 0 1 0 0 3Z'],
  people:['人口','人口','城池人口','都市人口','M10 12a4 4 0 1 0 0-8 4 4 0 1 0 0 8ZM2 21a8 7 0 0 1 16 0M17 5a3.5 3.5 0 0 1 0 7m1 3c2 0 4 2 4 5'],
  disaster:['災情','災害','災情圖層','災害情報','M12 3 1.5 21h21L12 3Zm0 6v5m0 3v.5']
 };
 const keys=Object.keys(topics);
 const text=(key,ja,detail=false)=>topics[key][(detail?2:0)+(ja?1:0)];
 const formatter=new Intl.NumberFormat('en-US');
 const number=n=>Number.isFinite(n)?formatter.format(n):'—';
 const icon=path=>`<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
 function toolbar(language){
  const ja=language==='ja';
  return `<div id="map-topics" role="group" data-l10n-native="${language}" aria-label="${ja?'主題図':'專題地圖'}">
   ${keys.map(key=>`<button type="button" data-topic="${key}">${icon(topics[key][4])}<span>${text(key,ja)}</span></button>`).join('')}
   <button type="button" id="topic-index" aria-haspopup="dialog">${icon('M4 5h1m4 0h11M4 12h1m4 0h11M4 19h1m4 0h11')}<span></span></button>
   <div id="grain-key"></div>
  </div><dialog id="map-topic-list" data-l10n-native="${language}" aria-labelledby="topic-title"></dialog>`;
 }

 // Build only the selected column. The ledger and the catalog may expose
 // the same convoys; never add the two lists. Returning teams use their live target.
 function project(topic,{game,catalog,active},grainReport,grainMetric='stock'){
  const values=new Map(),routes=[];
  if(topic==='transport'){
   for(const row of catalog.logistics?.convoys??game.extension?.logistics?.convoys??[]){
    if(game.player!=='observer'&&row.owner!==game.player)continue;
    // source stays at the dispatch city even on an escort's return trip.
    const source=row.journeys?.at(-1)?.source??row.source;
    routes.push({source,target:row.target,returning:row.status==='returning',delivered:!!row.delivery_done});
    values.set(row.target,(values.get(row.target)||0)+1);
   }
  }else if(topic==='grain'){
   return {routes,values:grain.values(grainReport??grain.prepare({game,catalog,active}),grainMetric)};
  }else if(topic==='people'){
   for(const {id} of active){
    const value=catalog.city_development?.cities?.[id]?.population??game.extension?.city_development?.cities?.[id]?.population;
    if(Number.isFinite(value))values.set(id,value);
   }
  }
  return {values,routes};
 }

 function create(military=root?.GameMapMilitary){
  const reports=military?.create();
  const grainDefaults=()=>({scope:'',filter:'all',metric:'stock'});
  let grainReport=null,grainSettings=grainDefaults();
  let report=null,metric='active',requestId=0,filter='all';
  function updateLabels(prev,mounted=false){
   const values=projection.values;
   if((prev?.size||values.size)&&(mounted||!prev||prev.size!==values.size||
      [...prev].some(([id,n])=>values.get(id)!==n)))context.redraw?.();
  }
  function applyArmy(){
   const prev=projection.values;
   projection.values=military.values(report,metric);
   context.stage.dataset.armyMetric=metric;
   military.paint(context,report,metric);
   updateLabels(prev);
  }
  async function loadArmy(trigger){
   const id=++requestId;
   const {stage}=context;
   report=null;
   const title=text('army',context.language==='ja',true);
   trigger.querySelector('span').textContent=title;
   trigger.setAttribute('aria-label',title);
   stage.dataset.army='loading';
   trigger.disabled=true;
   try{
    const data=await reports.read(context);
    if(id!==requestId)return;
    report=data;
    applyArmy();
    stage.dataset.army='ready';
   }catch(error){
    if(id!==requestId)return;
    report=null;
    stage.dataset.army='error';
    trigger.querySelector('span').textContent=context.language==='ja'?'再試行':'重試';
    trigger.setAttribute('aria-label',trigger.querySelector('span').textContent);
    console.warn('Military map unavailable',error);
   }finally{
    if(id===requestId)trigger.disabled=false;
   }
  }
  let topic='realm',context=null,installed=null,projection=null;
  function reset(){
   requestId++;reports?.reset();report=null;metric='active';filter='all';
   grainReport=null;grainSettings=grainDefaults();
   topic='realm';projection=null;context=null;installed=null;
  }
  function label(id,name){
   const value=projection?.values.get(id);
   if(topic==='grain')return `${name} ${grain.display(value,grainSettings.metric)}`;
   return value===undefined?name:`${name} ${number(value)}`;
  }
  function language(language){
   if(context&&context.language!==language)refresh({...context,language});
  }
  function refresh(next){
   const {stage,game,catalog,revision,language,active}=next;
   const bar=stage.querySelector('#map-topics');
   if(!bar){
    grainReport=null;requestId++;installed=null;projection=null;context=null;report=null;reports?.reset();
    return;
   }
   const mounted=installed!==bar;
   const newSnapshot=!context||context.game!==game||context.catalog!==catalog||context.revision!==revision;
   if(newSnapshot){grainReport=null;report=null;reports?.reset();}
   const changed=mounted||newSnapshot||context.language!==language||context.topic!==topic;
   const redraw=next.redraw||context?.redraw;
   context={...next,redraw,topic};
   if(!changed)return;
   const ja=language==='ja',trigger=bar.querySelector('#topic-index');
   if(bar.dataset.l10nNative!==language){
    bar.dataset.l10nNative=language;
    bar.setAttribute('aria-label',ja?'主題図':'專題地圖');
    for(const b of bar.querySelectorAll('[data-topic]'))b.querySelector('span').textContent=text(b.dataset.topic,ja);
   }
   if(mounted){
    installed=bar;
    bar.onclick=e=>{
     const target=e.target.closest('button');
     if(!target||!context||context.busy())return;
     if(target===trigger){
      if(topic==='army'&&!report)loadArmy(trigger);
      else showList();
      return;
     }
     const key=target.dataset.topic;
     if(!keys.includes(key)||topic===key)return;
     topic=key;refresh(context);
    };
   }
   requestId++;
   trigger.disabled=false;
   delete stage.dataset.army;
   const prev=projection?.values;
   if(topic==='grain'){
    grainReport??=grain.prepare(context);
    if(!grainReport.owners.has(grainSettings.scope))grainSettings.scope='';
    grain.paint(context,grainReport,grainSettings.metric);
   }else delete stage.dataset.grainMetric;
   projection=project(topic,context,grainReport,grainSettings.metric);
   stage.dataset.topic=topic;
   if(topic==='realm')next.realms?.paint(next);
   for(const b of bar.querySelectorAll('[data-topic]')){
    b.setAttribute('aria-pressed',String(b.dataset.topic===topic));
    b.title=text(b.dataset.topic,ja,true);
   }
   const title=text(topic,ja,true);
   trigger.setAttribute('aria-label',title);trigger.title=title;
   trigger.querySelector('span').textContent=title;
   trigger.setAttribute('aria-controls',topic==='disaster'?'map-disasters':'map-topic-list');
   if(topic==='army')loadArmy(trigger);
   next.network();
   // A new command can keep the terrain and camera while changing stores.
   // Reflow only the name group, and only if a displayed value changed.
   updateLabels(prev,mounted);
  }
  function showList(){
   const {stage,language,active,realms,translate,owner,locate,escape}=context;
   if(topic==='disaster'){
    stage.querySelector('#map-layers').click();
    return;
   }
   const modal=stage.querySelector('#map-topic-list'),ja=language==='ja';
   const t=(tc,jp)=>ja?jp:tc;
   modal.dataset.l10nNative=language;
   const names=new Map(active.map(c=>[c.id,translate(c.name||c.id)]));
   const city=id=>names.get(id)||id;
   const {values,routes}=projection;
   const rows=[];
   const row=(id,description,value)=>rows.push({id,description,value});
   let note='';
   if(topic==='transport'){
    note=t('城旁數字為前往該城的隊數，包含返程。','都市の数字は帰路を含む到着予定の隊数です。');
    for(const r of routes){
     const destination=city(r.target);
     const path=r.source===r.target?destination:city(r.source)+' → '+destination;
     row(r.target,path,r.returning?t('返程','帰路'):r.delivered?t('已卸貨','荷下ろし済み'):t('未卸貨','未荷下ろし'));
    }
   }else if(topic==='people'){
    note=t('按城內現有人口排列。','現在の都市人口順です。');
    for(const {id} of [...active].sort((a,b)=>(values.get(b.id)??-1)-(values.get(a.id)??-1))){
     row(id,city(id)+' · '+owner(id),number(values.get(id)));
    }
   }
   const close=t('關閉','閉じる');
   const grainList=()=>grain.list(context,grainReport,grainSettings,city,t);
   function updateGrain(field,value,selector){
    grainSettings[field]=value;
    if(field==='metric'){
     projection.values=grain.values(grainReport,value);
     grain.paint(context,grainReport,value);
     context.redraw?.();
    }
    modal.querySelector('.grain-body').outerHTML=grainList();
    modal.querySelector(selector).focus({preventScroll:true});
    modal.scrollTop=0;
   }
   modal.onchange=topic==='grain'?e=>{
    if(e.target.id==='grain-owner')updateGrain('scope',e.target.value,'#grain-owner');
   }:null;
   const contents=topic==='grain'?grainList():topic==='realm'?realms.list(context,city,t):
    topic==='army'?military.list(context,report,metric,filter,city,t):
    `<p>${note}</p><div class="topic-rows">${rows.map(r=>
     `<button type="button" data-locate="${escape(r.id)}"><span>${escape(r.description)}</span><b>${escape(r.value)}</b></button>`).join('')||
     `<p>${t('目前沒有運輸隊。','現在、輸送隊はありません。')}</p>`}</div>`;
   modal.innerHTML=`<header><h2 id="topic-title">${text(topic,ja,true)}</h2><button type="button" autofocus data-dismiss>${close}</button></header>${contents}`;
   modal.onclick=e=>{
    const button=e.target.closest('button');
    if(!button)return;
    if(topic==='grain'&&(button.dataset.grainFilter||button.dataset.grainMetric)){
     const field=button.dataset.grainFilter?'filter':'metric';
     const value=button.getAttribute('data-grain-'+field);
     updateGrain(field,value,'[data-grain-'+field+'="'+value+'"]');
     return;
    }
    if(topic==='realm'&&realms.control(button,modal,context))return;
    if(topic==='army'&&(button.dataset.armyMetric||button.dataset.armyFilter)){
     if(button.dataset.armyMetric){metric=button.dataset.armyMetric;applyArmy();}
     else filter=button.dataset.armyFilter;
     const selector=button.dataset.armyMetric?'[data-army-metric="'+metric+'"]':'[data-army-filter="'+filter+'"]';
     modal.querySelector('.army-controls').remove();
     modal.querySelector('.army-rows').remove();
     modal.insertAdjacentHTML('beforeend',military.list(context,report,metric,filter,city,t));
     modal.querySelector(selector).focus({preventScroll:true});
     modal.scrollTop=0;
     return;
    }
    modal.close();
    if(button.dataset.locate)locate(button.dataset.locate);
   };
   modal.showModal();
   modal.scrollTop=0;
  }
  return {reset,refresh,label,language,
   get hasValues(){return !!projection?.values.size;},
   // Zoom callbacks outlive the command that attached the camera.
   get bindTarget(){return context?.bindTarget;}
  };
 }
 const api={toolbar,create,project};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapTopics=api;
})(typeof window==='object'?window:null);
