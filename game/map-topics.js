/* Map 2.0. Topic projections share one snapshot. Orders go through the campaign UI. */
'use strict';
(function(root){
 const grain=root?.GameMapGrain??(typeof require==='function'?require('./map-grain.js'):null);
 const people=root?.GameMapPeople??(typeof require==='function'?require('./map-people.js'):null);
 const commerce=root?.GameMapCommerce??(typeof require==='function'?require('./map-commerce.js'):null);
 const topics={
  realm:['疆域','領域','勢力一覽','勢力一覧','M4 21V3m0 2c5-5 10 5 16 0v10c-6 5-11-5-16 0'],
  army:['軍事','軍事','軍情','軍事情勢','M12 2 4 5v6c0 5 4 9 8 11 4-2 8-6 8-11V5L12 2Zm0 5v10m-4-6h8'],
  grain:['糧運','糧運','糧食與運輸','食糧と輸送','M12 22V7m0 0Q8 4 12 1q4 3 0 6Zm0 6Q5 13 5 7q7 1 7 6Zm0 0q7 0 7-6-7 1-7 6Zm0 6q-7 0-7-5 7 0 7 5Zm0 0q7 0 7-5-7 0-7 5Z'],
  people:['人口','人口','城池人口','都市人口','M10 12a4 4 0 1 0 0-8 4 4 0 1 0 0 8ZM2 21a8 7 0 0 1 16 0M17 5a3.5 3.5 0 0 1 0 7m1 3c2 0 4 2 4 5'],
  trade:['商路','交易','貿易一覽','交易一覧','M3 7h17l-4-4m5 14H4l4 4M3 7l4 4m14 6-4-4'],
  resources:['物產','物産','物產與礦產','物産・鉱産','M2 19 8 7l3 5 4-9 7 16ZM6 11l2 2 2-2m3-3 2 2 2-2'],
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
   <div id="grain-key"></div><div id="people-key"></div><div id="commerce-key"></div>
  </div><dialog id="map-topic-list" data-l10n-native="${language}" aria-labelledby="topic-title"></dialog>`;
 }

 // Build only the selected column. The ledger and the catalog may expose
 // the same convoys; never add the two lists. Returning teams use their live target.
 function project(topic,{game,catalog,active},grainReport,grainMetric='stock',population,peopleSettings={metric:'population'}){
  const values=new Map(),routes=[];
  if(topic==='grain'){
   const summary=grainReport??grain.prepare({game,catalog,active});
   return {routes:summary.teams,values:grain.values(summary,grainMetric)};
  }else if(topic==='people'){
   const summary=population??people.prepare({game,catalog,active});
   return {routes:summary.flows,values:people.values(summary,peopleSettings.metric,peopleSettings)};
  }
  return {values,routes};
 }

 function create(military=root?.GameMapMilitary){
  const reports=military?.create();
  const grainDefaults=()=>({scope:'',filter:'all',metric:'stock',panel:'cities',traffic:'all'});
  const peopleDefaults=()=>({scope:'',filter:'all',metric:'population'});
  let population=null,peopleSettings=peopleDefaults();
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
  let economy=null,filters={trade:'buy',resources:'all'};
  function applyCommerce(){
   economy??=commerce.prepare(context);
   if(topic==='resources'&&economy.stage>=8&&['iron','salt'].includes(filters.resources)){
    filters.resources=filters.resources==='iron'?'iron_ore':'salts';
   }
   projection=commerce.project(economy,topic,filters[topic],context.language==='ja');
   commerce.paint(context,economy,projection,topic,filters[topic]);
   const layer=context.stage.querySelector('#trade-caravans');
   if(layer)layer.onclick=e=>{
    const mark=e.target.closest('[data-shipment]');
    if(!mark||context.busy()||context.suppress?.(e)||!['trade','resources'].includes(topic))return;
    const index=+mark.dataset.shipment;
    if(topic==='resources'){
     filters.trade='transit';
     topic='trade';refresh(context);
    }else if(filters.trade!=='transit'){
     filters.trade='transit';
     applyCommerce();
     context.redraw?.();
    }
    showList();
    const row=context.stage.querySelectorAll('#map-topic-list .commerce-body [data-locate]')[index];
    row?.focus();
   };
  }
  let topic='realm',context=null,installed=null,projection=null;
  function reset(){
   requestId++;reports?.reset();report=null;metric='active';filter='all';
   population=null;peopleSettings=peopleDefaults();
   grainReport=null;grainSettings=grainDefaults();
   economy=null;filters={trade:'buy',resources:'all'};
   topic='realm';projection=null;context=null;installed=null;
  }
  function label(id,name){
   const value=projection?.values.get(id);
   if(typeof value==='string')return `${name} ${value}`;
   if(topic==='people'&&value!==undefined)return `${name} ${people.display(value,peopleSettings.metric)}`;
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
    economy=null;grainReport=null;population=null;requestId++;installed=null;projection=null;context=null;report=null;reports?.reset();
    return;
   }
   const mounted=installed!==bar;
   const newSnapshot=!context||context.game!==game||context.catalog!==catalog||context.revision!==revision;
   if(newSnapshot){population=null;grainReport=null;report=null;reports?.reset();}
   // Reproject outlines on view changes without changing the area ledger.
   const previous=context?.active;
   const newMap=!newSnapshot&&(context.world?.projection!==next.world?.projection||
    (previous!==active&&(!Array.isArray(active)||previous?.length!==active.length||
     active.some((site,i)=>site.id!==previous[i].id))));
   if(newMap)population=null;
   if(newSnapshot||newMap||context?.topic!==topic||context?.language!==language){
    stage.querySelector('dialog.site-market')?.remove?.();
   }
   if(newSnapshot||newMap) economy=null;
   const changed=mounted||newSnapshot||newMap||context.language!==language||context.topic!==topic;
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
    bar.onchange=e=>{
     if(!['resources','trade'].includes(topic)||e.target.id!=='resource-filter')return;
     filters[topic]=e.target.value;
     applyCommerce();
     context.redraw?.();
     bar.querySelector('#resource-filter')?.focus({preventScroll:true});
    };
    bar.onclick=e=>{
     const target=e.target.closest('button');
     if(!target||!context||context.busy())return;
     if(target.dataset.deal&&context.market){
      const home=bar.querySelector('[name=trade-city]').value;
      const good=topic==='resources'?filters.resources:'grain';
      context.market(home,target.dataset.deal,good);
      return;
     }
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
    grain.paint(context,grainReport,grainSettings.metric,grainSettings);
   }else delete stage.dataset.grainMetric;
   if(topic==='people'){
    population??=people.prepare(context);
    if(!population.owners.has(peopleSettings.scope))peopleSettings.scope='';
    people.paint(context,population,peopleSettings);
   }
   if(topic==='trade'||topic==='resources')applyCommerce();
   else projection=project(topic,context,grainReport,grainSettings.metric,population,peopleSettings);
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
   const {stage,language,active,realms,translate,locate}=context;
   if(topic==='disaster'){
    stage.querySelector('#map-layers').click();
    return;
   }
   const modal=stage.querySelector('#map-topic-list'),ja=language==='ja';
   const t=(tc,jp)=>ja?jp:tc;
   modal.dataset.l10nNative=language;
   const names=topic==='people'?null:new Map(active.map(c=>[c.id,translate(c.name||c.id)]));
   const city=id=>names?(names.get(id)||id):translate(population.byId.get(id)?.site.name||id);
   const peopleList=()=>people.list(context,population,peopleSettings,city,t);
   function updatePeople(field,value,selector){
    peopleSettings[field]=value;
    projection.values=people.values(population,peopleSettings.metric,peopleSettings);
    context.redraw?.();
    people.paint(context,population,peopleSettings);
    modal.querySelector('.people-body').outerHTML=peopleList();
    modal.querySelector(selector).focus({preventScroll:true});
    modal.scrollTop=0;
   }
   const close=t('關閉','閉じる');
   const grainList=()=>grain.list(context,grainReport,grainSettings,city,t);
   function updateGrain(field,value,selector){
    grainSettings[field]=value;
    if(field==='metric'){
     projection.values=grain.values(grainReport,value);

     context.redraw?.();
    }
    if(field!=='panel'&&field!=='filter')grain.paint(context,grainReport,grainSettings.metric,grainSettings);
    modal.querySelector('.grain-body').outerHTML=grainList();
    modal.querySelector(selector).focus({preventScroll:true});
    modal.scrollTop=0;
   }
   const commerceList=()=>commerce.list(context,economy,projection,topic,filters[topic],city,t);
   modal.onchange=topic==='trade'||topic==='resources'?e=>{
    if(e.target.id!=='commerce-filter')return;
    filters[topic]=e.target.value;
    applyCommerce();
    context.redraw?.();
    modal.querySelector('.commerce-body').outerHTML=commerceList();
    modal.querySelector('#commerce-filter').focus({preventScroll:true});
    modal.scrollTop=0;
   }:topic==='people'?e=>{
    if(e.target.id==='people-owner')updatePeople('scope',e.target.value,'#people-owner');
   }:topic==='grain'?e=>{
    if(e.target.id==='grain-owner')updateGrain('scope',e.target.value,'#grain-owner');
   }:null;
   const contents=topic==='trade'||topic==='resources'?commerceList():topic==='grain'?grainList():topic==='realm'?realms.list(context,city,t):
    topic==='army'?military.list(context,report,metric,filter,city,t):peopleList();
   modal.innerHTML=`<header><h2 id="topic-title">${text(topic,ja,true)}</h2><button type="button" autofocus data-dismiss>${close}</button></header>${contents}`;
   modal.onclick=e=>{
    const button=e.target.closest('button');
    if(!button)return;
    if(topic==='people'){
     for(const key of ['filter','metric']){
      const value=button.getAttribute('data-people-'+key);
      if(value){
       updatePeople(key,value,'[data-people-'+key+'="'+value+'"]');
       return;
      }
     }
     if(button.dataset.peopleAction){
      const row=population.byId.get(button.dataset.cityKey);
      const payload=row&&people.order(context,row,button.dataset.peopleAction);
      if(payload&&!context.busy()){modal.close();context.respond(payload);}
      return;
     }
    }
    const field=['filter','metric','traffic','panel'].find(k=>button.hasAttribute('data-grain-'+k));
    if(topic==='grain'&&field){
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
    if(button.dataset.locate)locate(button.dataset.locate,button.dataset.deposit);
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
