/* Display the authoritative faction command-book ledger; never spend or refill it. */
'use strict';
(function(root){
 const SCHEMA='tk2-command-books-v1';
 const integer=value=>Number.isSafeInteger(value)&&value>=0;
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const text=(locale,tc,ja)=>locale==='ja'?ja:tc;
 function data(view){const value=view?.catalog?.command_books;return value?.schema===SCHEMA&&integer(value.turn)&&integer(value.maximum)&&value.maximum>0?value:null;}
 function row(view,owner=view?.game?.player){
  const source=data(view),value=source?.factions?.[owner];
  if(!value||source.turn!==view?.game?.turn||![value.city_count,value.total,value.used,value.remaining].every(integer)||value.total>source.maximum||value.used+value.remaining!==value.total)return null;
  return value;
 }
 function activeAllocation(view,city,owner=view?.game?.player){
  const value=row(view,owner),flow=value?.allocation_flow;
  return flow&&typeof flow.id==='string'&&typeof flow.city==='string'&&flow.city===city&&['allocate','recruit'].includes(flow.source)?flow:null;
 }
 function allocationSupported(view){
  // Long-lived local servers may serve new JS while retaining old imported
  // Python rules. Draft navigation requires atomic final batch confirmation.
  const source=view?.catalog?.command_books;
  return source?.schema===SCHEMA&&source.allocation_batch==='confirm-v1'&&source.costs?.allocate===1&&source.costs.allocation_close===0&&(!view?.game||!!row(view));
 }
 function cost(view,kind,options={}){
  if(kind==='disaster_batch'){
   const ids=options.ids,rows=view?.catalog?.disaster_advice?.items;
   if(!Array.isArray(ids)||!ids.length||!Array.isArray(rows))return null;
   const wanted=new Set(ids);
   if(wanted.size!==ids.length)return null;
   let sum=0;
   for(const r of rows)if(wanted.delete(r.id)){
    if(!integer(r.books)||!r.books)return null;
    sum+=r.books;
   }
   return wanted.size||sum>(row(view)?.remaining??0)?null:sum;
  }
  if(kind==='grain_policy')return 0;
  if(kind==='strategy'&&options.action==='edict'&&options.adopt===false)return 0;
  if(kind==='strategy'&&options.action==='industry'&&(
    ['enable','policy','auto','appoint','recall','extend','cancel_supply','pause_site','resume_site','food_method'].includes(options.op)||
    options.op==='ship'&&['return','store','scrap','seal','tactics'].includes(options.task)))return 0;
  if(kind==='strategy'&&['specialists','enable_freight','extend_cattle','return_cattle','authority','delegate','family_enable','bond_enable','district','disband','cancel','postpone','stand_down','close_trade'].includes(options.action))return 0;
  if(kind==='regional_market_order'){
   const amount=view?.catalog?.regional_market?.order_costs?.[options.action];return integer(amount)?amount:null;
  }
  if(kind==='strategic_granary_order'){
   const amount=view?.catalog?.strategic_granary?.order_costs?.[options.action];return integer(amount)?amount:null;
  }
  if(kind==='infrastructure_order'){
   const amount=view?.catalog?.transport_infrastructure?.order_costs?.[options.action];return integer(amount)?amount:null;
  }
  if(kind==='transshipment_order'){
   const amount=view?.catalog?.transshipment?.order_costs?.[options.action];return integer(amount)?amount:null;
  }
  if(kind==='field_response')return options.action==='repair'?cost(view,'rebuild_city'):0;
  const value=data(view)?.costs?.[kind==='dispatch_road_relief'?'dispatch_transport':kind];if(!integer(value))return null;
  if(kind==='allocate'&&!allocationSupported(view))return null;
  const flow=kind==='allocate'?activeAllocation(view,options.city,options.owner):null;
  return flow&&typeof options.flow==='string'&&options.flow===flow.id?0:value;
 }
 function context(view,owner,options){return owner&&typeof owner==='object'?{...owner,owner:owner.owner??view?.game?.player}:{...options,owner};}
 function can(view,kind,owner=view?.game?.player,options={}){const selection=context(view,owner,options),value=row(view,selection.owner),amount=cost(view,kind,selection);return !!value&&amount!==null&&value.remaining>=amount;}
 function reason(view,kind,locale='zh-Hant',owner=view?.game?.player,options={}){
  const selection=context(view,owner,options),value=row(view,selection.owner),amount=cost(view,kind,selection);
  if(!value||amount===null)return text(locale,'命令書資料尚未就緒。','命令書の情報を読み込めません。');
  if(value.remaining<amount)return text(locale,'本勢力命令書不足：需要'+amount+'張，剩餘'+value.remaining+'張。','この勢力の命令書が不足しています。必要'+amount+'枚、残り'+value.remaining+'枚です。');
  return '';
 }
 function summary(view,{kind,locale='zh-Hant',owner=view?.game?.player,...options}={}){
  const value=row(view,owner),amount=kind===undefined?null:cost(view,kind,{...options,owner});
  if(!value)return view?.game?text(locale,'命令書資料尚未就緒。','命令書の情報を読み込めません。'):'';
  const remaining=text(locale,'命令書 剩餘 '+value.remaining+'/'+value.total,'命令書 残り '+value.remaining+'/'+value.total);
  return remaining+(kind===undefined?'':amount===0?text(locale,' · 不消耗命令書',' · 命令書消費なし'):amount===null?text(locale,' · 費用待確認',' · 必要枚数を確認中'):text(locale,' · 本次消耗 '+amount+'張',' · 今回消費 '+amount+'枚'));
 }
 function html(view,options={}){
  const value=row(view,options.owner),content=summary(view,options);if(!content)return '';
  const amount=options.kind===undefined?null:cost(view,options.kind,options),locale=options.locale||'zh-Hant';
  const variant=language=>{
   const note=text(language,'全勢力共用，可集中投入同一城；每旬開始重置，不累積剩餘命令書。','勢力全体で共有し、同じ都市へ集中して使えます。毎旬の開始時に更新し、余りは持ち越しません。');
   const ended=value?.remaining===0&&amount!==0?text(language,' · 本旬已用完；可查看資料或設定免費方針。',' · 今旬は使い切りました。閲覧・無料の方針設定は可能です。'):'';
   return '<span data-locale-only="'+language+'" data-l10n-native="'+language+'" title="'+escape(note)+'"'+(locale===language?'':' hidden')+'>'+escape(summary(view,{...options,locale:language}))+
    (ended?'<span class="command-ended">'+escape(ended)+'</span>':'')+'</span>';
  };
  return '<p class="command-books small" data-command-books data-command-books-remaining="'+(value?.remaining??'')+'" data-command-books-total="'+(value?.total??'')+'"'+(amount===null?'':' data-command-book-cost="'+amount+'"')+' role="status">'+variant('zh-Hant')+variant('ja')+'</p>';
 }
 const api=Object.freeze({SCHEMA,data,row,activeAllocation,allocationSupported,cost,can,reason,summary,html});
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameCommandBooks=api;
})(typeof window==='object'?window:globalThis);
