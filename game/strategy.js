/* One read-only projection per committed revision. No orders on opening. */
'use strict';
(function(root){
 const panels = {};
 function fronts(grain, army) {
  const byCity = new Map(grain.rows.map(row => [row.id, {...row, military:army.cities[row.id], arrivals:[]}]));
  for (const c of army.columns) {
   const target = byCity.get(c.path.at(-1));
   if (!target) continue;
   const halted = c.waiting || c.kind === 'halt';
   const days = halted ? null : Math.max(0, Math.ceil(c.legs.reduce((n,leg)=>n+leg.days,0)-c.elapsed));
   target.arrivals.push({column:c, days, halted});
  }
  for (const team of grain.teams) {
   if (!team.grain || team.delivered || team.returning || team.march) continue;
   const target = byCity.get(team.target);
   if (target) target.arrivals.push({team, halted:!!(team.held || team.block)});
  }
  return byCity;
 }
 const escape = value => String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const options = entries => entries.map(([value,label])=>'<option value="'+escape(value)+'">'+escape(label)+'</option>').join('');
 const button = (key,label) => '<button type="button" data-order="'+escape(key)+'">'+escape(label)+'</button>';
 panels.front = {
  title:['戰況','戦況'],
  render({t,front,city,faction,owned,report}) {
   const m = front.military;
   const stat = (caption,value)=>'<div><small>'+caption+'</small><strong>'+escape(value??'—')+'</strong></div>';
   const rows = front.arrivals.map(({team,column,days,halted})=>{
    const path = (team||column).path.map(city).join(' → ');
    const what = team ? t('糧隊','輸送隊')+' #'+team.id+' · '+team.grain : faction(column.owner)+' · '+column.troops+t(' 兵',' 兵');
    const when = halted ? t('受阻或待命','通行止め・待機') : team ? team.eta?.join('/') || t('抵達日未定','到着未定') : t('約 ','約 ')+days+t(' 行軍日',' 行軍日');
    return '<li><b>'+escape(what)+'</b> · '+escape(when)+'<small>'+escape(path)+'</small></li>';
   });
   const border = m.rivals.map(id=>city(id)+' '+faction(report.get(id)?.owner)).join('、');
   return '<div class="strategy-stats">'+stat(t('駐軍','駐屯兵'),m.active)+stat(t('現糧','備蓄'),front.stock)+
    stat(t('可撐日數','備蓄日数'),front.days)+stat(t('在途糧','輸送中'),front.inbound)+'</div>'+
    (border?'<p>'+t('鄰境威脅','隣接脅威')+' · '+escape(border)+'</p>':'')+
    '<p>'+t('現糧不含在途糧。僅列已知軍情，行軍日不含等候。','備蓄は輸送中の糧を除く。既知の軍情のみ。行軍日は待機を除く。')+'</p>'+
    (front.crop?'<p>'+t('減產','減収')+' '+escape(front.crop)+'%</p>':'')+
    '<ul>'+ (rows.join('')||'<li>'+t('暫無已知到達隊伍','到着予定なし')+'</li>')+'</ul>'+
    (owned?button('supply',t('調糧與救援','輸送・救援'))+button('aid',t('向盟軍求糧','援糧要請')):'');
  }
 };
 const hullNames={scout:['走舸','走舸'],ram:['艨艟','艨艟'],fighter:['斗艦','闘艦'],tower:['樓船','楼船'],barge:['糧船','糧船'],ocean:['海船','海船']};
 const tasks={escort:['護航運糧','護送輸送'],patrol:['巡弋','哨戒'],blockade:['封港截糧','封鎖']};
 const messages={sent:['護糧抵達','輸送完了'],victory:['水戰得勝，截糧','水戦勝利・焼失糧'],defeat:['水戰失利','水戦敗北'],blockade:['遭敵封港，損糧','封鎖・糧損失'],patrol:['巡弋','哨戒'],sunk:['沉船','沈没'],invalid:['失去船隊','船隊喪失'],unpaid:['軍糧不足','糧不足'],returned:['航路或人事變動，撤回','状況変化で帰港']};
 function ledger({game,t,city}) {
  const events=(game.extension.strategy_council?.reports||[]).filter(r=>r.owner===game.player).slice(-8).reverse();
  return events.length?'<details open><summary>'+t('軍議紀要','軍議記録')+'</summary><ul>'+events.map(r=>
   '<li>#'+r.turn+' · '+escape(city(r.city))+' · '+escape(t(...messages[r.kind]))+(r.amount?' '+r.amount:'')+'</li>').join('')+'</ul></details>':'';
 }
 panels.navy={
  title:['水軍','水軍'],
  render(ctx) {
   const {catalog,game,id,city,t,name}=ctx, home=game.cities[id], {hulls,ports}=catalog.council;
   const fleet=game.extension.strategy_council?.fleets[id], routes=ports[id]||[];
   const ready=fleet?.owner===game.player;
   let html='<h3>'+escape(city(id))+' · '+t('水寨','水軍基地')+'</h3>';
   if(!ready) {
    if(!routes.length)return html+'<p>'+t('目前沒有可通航的水道。','現在、航行可能な水路はありません。')+'</p>';
    const choices=Object.entries(hulls).filter(([,h])=>routes.some(r=>h[4]==='both'||r.mode===h[4]));
    html+='<fieldset><legend>'+t('造船 · 命令書 1','建造・命令書 1')+'</legend><select aria-label="船" name="hull">'+
     options(choices.map(([key,h])=>[key,t(...hullNames[key])+' · '+h[0]+t(' 金',' 金')]))+'</select>'+
     '<label>'+t('主將','主将')+' <select name="captain">'+options(home.roster.officer_ids.filter(Number.isInteger).map(i=>[i,name(i)]))+'</select></label>'+
     (home.roster.officer_ids.length?button('build',t('建造','建造')):'')+'</fieldset>'+
     '<ul>'+choices.map(([key,h])=>'<li>'+t(...hullNames[key])+' · '+t('戰力 ','戦力 ')+h[1]+' · '+t('運糧上限 ','積載 ')+h[2]+' · '+t('每旬耗糧 ','毎旬消費 ')+h[3]+'</li>').join('')+'</ul>';
   } else {
    const f=fleet,h=hulls[f.hull];
    html+='<p>'+t(...hullNames[f.hull])+' · '+escape(name(f.captain))+' · '+t('耐久 ','耐久 ')+f.hp+'/100 · '+t('每旬耗糧 ','毎旬消費 ')+h[3]+'</p>';
    if(f.mission)html+='<p>'+t(...tasks[f.mission])+' → '+escape(city(f.target))+' · '+(f.blocked?t('已封鎖','封鎖中'):f.remaining+t(' 旬',' 旬'))+'</p>';
    else {
     const jobs=[];
     for(const r of routes)if(h[4]==='both'||h[4]===r.mode){
      for(const op of ['patrol',...(r.hostile?['blockade']:game.cities[r.target].owner===game.player?['escort']:[])]){
       jobs.push([op+'|'+r.id,t(...tasks[op])+' · '+city(r.target)+' · '+(r.mode==='sea'?t('海','海'):t('河','川'))]);
      }
     }
     if(jobs.length)html+='<select name="job" aria-label="航路">'+options(jobs)+'</select>'+button('sail',t('出航 · 命令書 1','出航・命令書 1'));
    }
    html+=button('stand_down',f.mission?t('撤回','帰港'):t('解散船隊','船隊解散'));
   }
   return html+'<p>'+t('巡弋可迎戰封港船隊。護航運送至多四分之一現糧。主將離城將中止任務。','哨戒で封鎖を迎撃。護送は備蓄の最大四分の一。主将が離れると任務中止。')+'</p>';
  },
  order(ctx,action,host){
   if(action==='build')return {action,captain:Number(host.querySelector('[name=captain]').value),hull:host.querySelector('[name=hull]').value};
   if(action==='stand_down')return root.confirm(ctx.t('確定撤回或解散船隊？','帰港または解散しますか？'))?{action}:null;
   const [mission,route]=host.querySelector('[name=job]').value.split('|');
   return {action,mission,route};
  }
 };

 const military = root?.GameMapMilitary?.create();
 let serial = 0;
 async function open(api,id,tab='front') {
  const v=api.view(), {game,catalog}=v, {dialog}=api;
  if (!game || game.phase!=='city' || !game.cities[id]) return;
  const token=++serial;
  const t=(zh,ja)=>root.GameI18n.locale==='ja'?ja:zh;
  const title=t('軍議','軍議')+' · '+api.city(id);
  const actions='<button data-cancel>'+t('返回','戻る')+'</button>';
  api.dialogue(title,'<div id="strategy" aria-live="polite">'+t('匯整軍情中…','軍情を集計中…')+'</div>',actions);
  const host=dialog.querySelector('#strategy');
  if (!host) return;
  const fresh=()=>serial===token && api.view()===v && host.isConnected && dialog.open;
  try {
   const army=await military.read({game,catalog,revision:v.revision,request:api.request});
   if(!fresh())return;
   const active=catalog.cities.filter(c=>game.cities[c.id]);
   const report=fronts(root.GameMapGrain.prepare({game,catalog,active}),army);
   const owned=game.cities[id].owner===game.player;
   const ctx={...api,t,id,game,catalog,owned,report,front:report.get(id),options,button,escape};
   function render(key) {
    if(!fresh())return;
    const pages=Object.keys(panels).filter(k=>owned||k==='front');
    tab=pages.includes(key)?key:'front';
    host.dataset.l10nNative=root.GameI18n.locale;
    host.innerHTML='<nav>'+pages.map(k=>'<button data-tab="'+k+'" aria-pressed="'+(tab===k)+'">'+t(...panels[k].title)+'</button>').join('')+
     '</nav><section>'+panels[tab].render(ctx)+ledger(ctx)+'</section>';
    host.querySelectorAll('[data-tab]').forEach(el=>el.onclick=()=>render(el.dataset.tab));
    host.querySelectorAll('[data-order]').forEach(el=>el.onclick=async()=>{
     if (!fresh()||!owned) return;
     const key=el.dataset.order;
     if(key==='supply'||key==='aid'){dialog.close();api[key](id);return;}
     const payload=panels[tab].order?.(ctx,key,host);
     if(!payload)return;
     dialog.close();
     const ok=await api.command('strategy',{city:id,...payload});
     if(ok && serial===token && !dialog.open && api.view().game?.player===game.player)open(api,id,tab);
    });
    panels[tab].bind?.(ctx,host);
   }
   render(tab);
   dialog.querySelector('#dialog-language').addEventListener('change',()=>queueMicrotask(()=>render(tab)));
  } catch(error) {
   if(fresh())host.textContent=t('軍情讀取失敗，請重試。','軍情の取得に失敗しました。')+' '+error.message;
  }
 }
 const api={fronts,open,panels};
 if(root)root.GameStrategy=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(typeof window==='object'?window:null);
