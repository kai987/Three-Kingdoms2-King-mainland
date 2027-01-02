/* One read-only projection per committed revision. No orders on opening. */
'use strict';
(function(root){
 const panels = {};
 const workBooks = new WeakMap();
 // Family-only residents have no officer entry. Keep confirmation data with this view only.
 const familyChoices=new WeakMap(),familyBooks=new WeakMap();
 function marriageTermsFor(view){return familyBooks.get(view)?.negotiation;}
 function marriageAdvice(rows,t,city){
  if(!rows?.length)return '';
  const waiting=rows.filter(r=>r.reason==='funds').length;
  const reason={partner:t('暫無合法人選','候補なし'),funds:t('預留俸糧後金糧不足，下旬再議','俸給確保後の金・兵糧不足。次旬に再検討'),
   books:t('命令書不足，下旬再議','命令書不足。次旬に再検討'),ready:t('本旬結束時安排','今旬の終了時に実施')};
  return '<details class="marriage-advice"><summary>'+t('婚配提案','縁組の提案')+' · '+rows.length+
   (waiting?'　'+t('金糧不足 ','金・兵糧不足 ')+waiting:'')+'</summary><p>'+
   t('年滿 17 歲的未婚女文吏，旬末自動配婚。每次消耗一張命令書。','17歳以上の未婚の女性文官を旬末に自動で縁組します。1件ごとに命令書1枚を使います。')+'</p>'+
   rows.map(r=>'<p>'+escape(r.woman)+(r.man?' × '+escape(r.man)+' · '+(r.secondary?t('側室','側室'):t('正妻','正室'))+
    '<br>'+t('子女五維預估 ','子の能力合計予測 ')+r.expected+' · '+escape(city(r.city))+' · '+
    (r.reason==='funds'?r.gold+t(' 金或 ',' 金または ')+r.grain+' 糧':r.use_grain?r.grain+' 糧':r.gold+' 金'):'')+
    '<br>'+reason[r.reason]+'</p>').join('')+'</details>';
 }
 function familyCandidate(view,ref){return familyChoices.get(view)?.get(ref);}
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
 // Reuse the granary forecast for this revision. Static stock coverage omits
 // harvests and is never a substitute for the first uncovered payment.
 function grainForecast(row){
  if(!row)return null;
  return row.demand?{gap:row.demand.uncovered,first:row.demand.first_uncovered}:
   {gap:row.shortfall,first:row.first};
 }
 function firstShortage(cities,player,granaries){
  let urgent=null;
  for(const [id,row] of Object.entries(granaries||{})){
   if(cities[id]?.owner!==player)continue;
   const {gap,first}=grainForecast(row);
   if(gap>0&&Number.isInteger(first)&&(!urgent||first<urgent.first||first===urgent.first&&gap>urgent.gap))
    urgent={id,first,gap};
  }
  return urgent;
 }
 function supplySummary(ctx,comparison=false){
  const {id,t,catalog,city,links={},urgent}=ctx;
  const store=catalog.strategic_granary?.cities[id],market=catalog.regional_market?.cities[id];
  const forecast=grainForecast(store);
  const jump=(key,caption)=>links[key]?'<button type="button" data-jump="'+key+'">'+caption+' ↗</button>':caption;
  const gapText=(gap,first)=>gap>0?t('缺糧 ','不足 ')+fmt(gap)+(Number.isInteger(first)?
    ' · '+(first===0?t('當前已缺','現在不足'):t('首次在第 ','最初は ')+first+t(' 旬',' 旬後')):''):t('預計無缺口','不足の見込みなし');
  return '<div class="supply-summary">'+
    (forecast?'<div><b>'+t('九旬糧情','9旬の需給')+'</b>　'+gapText(forecast.gap,forecast.first)+
     (store.demand?.contingent_coverage?' · '+t('仰賴條件到貨 ','条件付き到着分 ')+fmt(store.demand.contingent_coverage):'')+'</div>':'')+
    (!comparison&&urgent&&urgent.id!==id?'<div>'+t('最早缺糧','最も早い不足')+'　<button type="button" data-shortage="'+escape(urgent.id)+'">'+escape(city(urgent.id))+' ↗</button> '+gapText(urgent.gap,urgent.first)+'</div>':'')+
    (market?'<div>'+jump(links.local?'local':'regional',t('本地市場','現地市場'))+'　'+t('市存 ','在庫 ')+fmt(market.stock)+' · '+fmt(market.buy/10)+t(' 金／百糧（折算）',' 金／100糧（換算）')+'</div>':'')+
    (store?'<div>'+jump('granary',t('戰略糧倉','戦略備蓄'))+'　'+t('封存 ','備蓄 ')+fmt(store.strategic)+' · '+t('普通可用 ','通常使用可 ')+fmt(store.available)+'</div>':'')+
    (!comparison&&ctx.hasGrainTrade?button('buy-grain',t('調糧比價 · 最早到貨','兵糧調達・到着順')):'')+'</div>';
 }
 panels.front = {
  title:['戰況','戦況'],
  render(ctx) {
   const {t,front,city,faction,owned,report}=ctx;
   const m = front.military;
   const stat = (caption,value)=>'<div><small>'+caption+'</small><strong>'+escape(value??'—')+'</strong></div>';
   const rows = front.arrivals.map(({team,column,days,halted})=>{
    const path = (team||column).path.map(city).join(' → ');
    const what = team ? t('糧隊','輸送隊')+' #'+team.id+' · '+team.grain : faction(column.owner)+' · '+column.troops+t(' 兵',' 兵');
    const when = halted ? t('受阻或待命','通行止め・待機') : team ? team.eta?.join('/') || t('抵達日未定','到着未定') : t('約 ','約 ')+days+t(' 行軍日',' 行軍日');
    return '<li><b>'+escape(what)+'</b> · '+escape(when)+'<small>'+escape(path)+'</small></li>';
   });
   for(const shipment of front.consignments||[]){
    const state=shipment.waiting?t('待運','待機'):t('在途','輸送中');
    rows.push('<li><b>'+t('商隊','商隊')+' #'+shipment.number+' · '+shipment.amount+
     t(' 糧',' 兵糧')+'</b> · '+state+'<small>'+escape(city(shipment.from))+' → '+escape(city(front.id))+'</small></li>');
   }
   const border = m.rivals.map(id=>city(id)+' '+faction(report.get(id)?.owner)).join('、');
   return '<div class="strategy-stats">'+stat(t('駐軍','駐屯兵'),fmt(m.active))+stat(t('現糧','備蓄'),fmt(front.stock))+
    stat(t('現糧可支','備蓄期間'),coverage(front.days,t))+stat(t('在途糧','輸送中'),fmt(front.inbound))+
    (front.naval?stat(t('其中水軍','うち水軍'),front.naval)+stat(t('待卸','荷下ろし待ち'),front.docked||0):'')+
    (front.commercial?stat(t('其中商隊','うち商隊'),front.commercial)+stat(t('商隊待運','商隊待機'),front.held):'')+'</div>'+
    (border?'<p>'+t('鄰境威脅','隣接脅威')+' · '+escape(border)+'</p>':'')+
    '<div class="front-account">'+t('每月耗糧 ','毎月の消費 ')+fmt(front.fixed)+t('　月淨糧 ','　月収支 ')+(front.net>0?'+':'')+fmt(front.net)+
    '<small>'+t('按現有庫存與消耗估算，不含未來收成和在途糧。','現在の備蓄と消費に基づく目安。今後の収穫と輸送中の糧は含みません。')+'</small></div>'+
    (owned?supplySummary(ctx):'')+
    '<h3>'+t('抵達軍情','到着予定')+'</h3>'+
    (front.crop?'<p>'+t('減產','減収')+' '+escape(front.crop)+'%</p>':'')+
    '<ul>'+ (rows.join('')||'<li>'+t('暫無已知到達隊伍','到着予定なし')+'</li>')+'</ul>';
  }
 };
 const hullNames={scout:['走舸','走舸'],ram:['艨艟','艨艟'],fighter:['斗艦','闘艦'],tower:['樓船','楼船'],barge:['糧船','糧船'],ocean:['海船','海船']};
 const tasks={escort:['護航運糧','護送輸送'],patrol:['巡弋','哨戒'],blockade:['封港截糧','封鎖']};
 const messages={sent:['護糧抵達','輸送完了'],victory:['水戰得勝，截糧','水戦勝利・焼失糧'],defeat:['水戰失利','水戦敗北'],blockade:['遭敵封港，損糧','封鎖・糧損失'],patrol:['巡弋','哨戒'],sunk:['沉船','沈没'],invalid:['失去船隊','船隊喪失'],unpaid:['軍糧不足','糧不足'],returned:['航路或人事變動，撤回','状況変化で帰港']};
 function ledger({game,t,city}) {
  const events=(game.extension.strategy_council?.reports||[]).filter(r=>r.owner===game.player).slice(-8).reverse();
  const market=game.extension.city_revenue;
  const message=k=>market&&k==='industry'?t('民市售貨收入','市の売上'):market&&k==='restore'?t('復興完成，修復城損','復興完了・都市被害の修復'):t(...messages[k]);
  return events.length?'<details open><summary>'+t('軍議紀要','軍議記録')+'</summary><ul>'+events.map(r=>
   '<li>#'+r.turn+' · '+escape(city(r.city))+' · '+escape(message(r.kind))+(r.amount||r.kind==='neglected'?' '+r.amount:'')+'</li>').join('')+'</ul></details>':'';
 }
 const formations={line:['橫陣','横陣'],linked:['連環','連環'],wedge:['鋒矢','鋒矢']};
 const navalOrders={volley:['遠射','斉射'],board:['接舷','接舷'],fire:['火船','火船'],land:['登陸','上陸']};
 function weatherText(t,w){
  return t(...[['逆風','向かい風'],['無風','無風'],['順風','追い風']][w.wind+1])+
   (w.flow>0?t(' · 順流',' · 下り'):w.flow<0?t(' · 逆流',' · 上り'):'')+
   (w.storm?t(' · 風雨',' · 荒天')+w.storm:'');
 }
 function navalReports(game,id){
  return (game.extension.strategy_council?.water_battles||[]).filter(r=>
   r.source===id&&r.owner===game.player||r.target===id&&r.enemy===game.player).reverse();
 }
 panels.navy={
  bind({game,id,t},host){
   if(!host.querySelector('[data-flotilla]'))return;
   const fleet=game.extension.strategy_council?.fleets[id];
   root.GameBattleFlotilla?.mount(host,{report:navalReports(game,id)[0],owner:game.player,
    formation:fleet?.formation||'line',order:fleet?.order||'volley',t});
  },
  title:['水軍','水軍'],
  render(ctx) {
   const {catalog,game,id,city,t,name}=ctx, home=game.cities[id], {hulls,ports}=catalog.council;
   const fleet=game.extension.strategy_council?.fleets[id], routes=ports[id]||[];
   const ready=fleet?.owner===game.player;
   let html='<h3>'+escape(city(id))+' · '+t('水寨','水軍基地')+'</h3>';
   const modern=game.extension.battle_rules_version===536;
   if(modern){
    const logs=navalReports(game,id);
    if(root?.GameBattleFlotilla&&(ready||logs.length)){
     html+='<div class="battle-water"><canvas data-flotilla width="496" height="304" role="img" aria-label="'+t('船陣示意','船陣の見本')+'"></canvas>'+
      '<button type="button" data-fleet-play disabled>'+(logs.length?t('重播最近水戰','直近の水戦を再生'):t('預演船陣','陣形を再生'))+'</button> <span data-fleet-label></span></div>';
    }
    for(const r of logs.slice(0,3)){
     const first=r.source===id,loss=first?r.taken:r.dealt;
     html+='<p>#'+r.turn+' · '+escape(city(r.source))+' → '+escape(city(r.target))+
      ' · '+(first===r.won?t('勝','勝利'):t('敗','敗北'))+' · '+weatherText(t,r.weather)+'<br>'+
      t('攻方 ','攻撃側 ')+t(...formations[r.formation])+' · '+t(...navalOrders[r.order])+
      ' · '+t('遠射／接舷／搶灘 ','射撃／接舷／上陸 ')+r.stages.join(' / ')+
      ' · '+t('我方船損 ','自軍損害 ')+loss+'</p>';
    }
   }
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
    if(modern){
     const select=(key,table)=>'<select name="'+key+'">'+Object.entries(table).map(([id,n])=>
      '<option value="'+id+'" '+(f[key]===id?'selected':'')+'>'+t(...n)+'</option>').join('')+'</select>';
     html+='<fieldset><legend>'+t('水戰部署','水戦配置')+'</legend>'+select('formation',formations)+select('order',navalOrders)+
      '<p>'+t('橫陣利遠射，鋒矢利接舷。連環減損，慎防順風火船。陸軍同攻一城時可掩護登陸。','横陣は射撃、鋒矢は接舷向き。連環は被害を抑えるが火船に弱い。同じ城を攻める陸軍が上陸を支援。')+'</p>'+
      (f.mission?button('maneuver',t('更換部署','配置変更')):'')+'</fieldset>';
    }
    if(f.mission)html+='<p>'+t(...tasks[f.mission])+' → '+escape(city(f.target))+' · '+(f.blocked?t('已封鎖','封鎖中'):f.remaining+t(' 旬',' 旬'))+'</p>';
    else {
     const jobs=[];
     for(const r of routes)if(h[4]==='both'||h[4]===r.mode){
      for(const op of ['patrol',...(r.hostile?['blockade']:game.cities[r.target].owner===game.player?['escort']:[])]){
       jobs.push([op+'|'+r.id,t(...tasks[op])+' · '+city(r.target)+' · '+(r.mode==='sea'?t('海','海'):t('河','川'))+(r.weather?' · '+weatherText(t,r.weather):'')]);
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
   const options=host.querySelector('[name=formation]')?{formation:host.querySelector('[name=formation]').value,
    order:host.querySelector('[name=order]').value}:{};
   if(action==='maneuver')return {action,...options};
   const [mission,route]=host.querySelector('[name=job]').value.split('|');
   return {action,mission,route,...options};
  }
 };

 const policies={guard:['補足守備','守備補充'],supply:['調糧','輸送'],farm:['墾田','開墾'],industry:['興業','産業振興'],attack:['出征','出陣']};
 Object.assign(messages,{loaded:['護糧裝船','積込'],unloaded:['撤回入庫','帰港入庫'],quay:['返港暫存','港で保管'],
  waiting:['待卸貨糧','荷下ろし待ち'],lost_cargo:['船糧損失','積荷損失']});
 Object.assign(messages,policies,{deferred:['條件不足，暫緩','条件不足で延期']});
 const field=(label,input)=>'<label>'+label+' '+input+'</label>';
 const select=(key,items,selected)=>'<select name="'+key+'">'+items.map(([value,label])=>
   '<option value="'+escape(value)+'" '+(value===selected?'selected':'')+'>'+escape(label)+'</option>').join('')+'</select>';
 const number=(key,value,max)=>'<input type="number" name="'+key+'" min="0" max="'+max+'" value="'+value+'">';
 const input=(host,key)=>host.querySelector('[name="'+key+'"]').value;
 const jobs={
  farm:['農政官','農政官','政75　知25'],trade:['商運官','商運官','知60　政25　魅15'],
  people:['人事官','人事官','魅60　知25　政15'],recruit:['募兵官','募兵官','武70　魅30'],train:['練兵官','練兵官','統60　武40']
 };
 panels.specialists={
  title:['五職','五職'],
  render({game,catalog,name,t}){
   const data=catalog.council.specialists;if(!data)return '';
   const post=game.extension.domestic.factions[game.player];
   const person=k=>k==null?t('空缺','空席'):name(k);
   return '<h3>'+t('兩官分職','担当官の分担')+'</h3><p>'+t('民政官','民政官')+'　'+escape(person(post.civil))+
    '　'+t('軍備官','軍備官')+'　'+escape(person(post.military))+'</p><p>'+
    t('未指派或專員離城時由主管兼任。先固定手選者，再由上至下推薦，一人一職。分數只作選人之用。','未指定・不在時は主管が兼任。手動の人選を優先し、上から順に一人一職で推薦します。点数は推薦だけに使います。')+'</p>'+
    '<div data-office-list>'+Object.entries(jobs).map(([job,[zh,ja,weight]],idx)=>{
     const selected=data.appointments[job],chief=idx<3?post.civil:post.military;
     const candidates=data.scores[job].filter(([id])=>id!==post.civil&&id!==post.military);
     const list=[['',t('主管兼任','主管兼任')+' · '+person(chief)],['auto',t('按序推薦','順に推薦')],...candidates.map(([id,score])=>[id,person(id)+' · '+(score/100).toFixed(2)])];
     if(selected!=null&&!candidates.some(([k])=>k===selected))list.push([selected,person(selected)+t(' · 暫離','・不在')]);
     return '<div class="office-row" data-job="'+job+'"><div><b>'+t(zh,ja)+'</b>　'+escape(person(data.current[job]))+'<small>'+weight+'</small></div>'+
       field(t('任命','任命'),select(job,list,selected??''))+'<button type="button" data-up aria-label="'+t(zh,ja)+t('優先','を優先')+'">↑</button></div>';
    }).join('')+'</div><p data-suggestion></p>'+button('recommend',t('推薦五職','五職を推薦'))+
    button('save',t('確認分職','任命する'))+button('clear',t('恢復主管兼任','主管兼任に戻す'));
  },
  bind(ctx,host){
   const data=ctx.catalog.council.specialists;
   if(!data)return;
   const post=ctx.game.extension.domestic.factions[ctx.game.player];
   const rows=()=>Array.from(host.querySelectorAll('[data-job]'));
   function refresh(){
    const taken=new Set([post.civil,post.military].map(String)),suggest=[];
    let duplicate=false;
    for(const row of rows()){
     const key=input(host,row.dataset.job);
     if(key&&key!=='auto'){
      if(taken.has(key))duplicate=true;
      taken.add(key);
     }
    }
    for(const row of rows()){
     const j=row.dataset.job;
     row.querySelector('[data-up]').disabled=!row.previousElementSibling;
     if(input(host,j)!=='auto')continue;
     const best=data.scores[j].find(([id])=>!taken.has(String(id)));
     if(best)taken.add(String(best[0]));
     suggest.push(ctx.t(...jobs[j].slice(0,2))+' · '+(best?ctx.name(best[0]):ctx.t('主管兼任','主管兼任')));
    }
    host.querySelector('[data-suggestion]').textContent=duplicate?ctx.t('同一專員只能接替一職。','同一人物は一職だけ担当できます。'):suggest.join('　');
    host.querySelector('[data-order=save]').disabled=duplicate;
   }
   for(const row of rows()){
    row.querySelector('select').onchange=refresh;
    row.querySelector('[data-up]').onclick=()=>{row.previousElementSibling?.before(row);refresh()};
   }
   host.querySelector('[data-order=recommend]').onclick=()=>{
    for(const r of rows())if(!r.querySelector('select').value)r.querySelector('select').value='auto';
    refresh();
   };
   refresh();
  },
  order({catalog},key,host){
   const priority=Array.from(host.querySelectorAll('[data-job]'),r=>r.dataset.job);
   const chosen={};
   for(const j of priority){
    const value=input(host,j);
    chosen[j]=key==='clear'||!value?null:value==='auto'?value:catalog.council.specialists.scores[j].find(([k])=>String(k)===value)?.[0]??catalog.council.specialists.appointments[j];
   }
   return {action:'specialists',jobs:chosen,priority};
  }
 };
 const delays={
  ownership:['收貨城易主','受取都市の陥落'],relations:['交戰或斷交','戦争・外交'],storm:['颱風','台風'],
  closed:['封路或冰封','通行止め・凍結'],passage:['未獲通行許可','通行不許可'],blockade:['封港','港の封鎖'],battle:['交戰','戦闘']
 };
 panels.freight={
  title:['互市','互市'],
  render({catalog,game,city,id,t}){
   const f=catalog.council.freight;
   if(!f)return '<p>'+t('此存檔未使用官牛供應。','このセーブでは官牛の供給を使用していません。')+'</p>';
   if(!f.enabled)return '<p>'+t('此存檔沿用即時購牛。','このセーブでは即時購入を継続します。')+'</p>';
   const markets=f.markets[id]||[],place=k=>escape(city(k));
   const receipt=r=>'#'+r.id+'　'+place(r.source)+' → '+place(r.target)+'　'+r.amount+t(' 屯',' 屯分');
   return '<h3>'+place(id)+t(' · 邊境互市','・国境の互市')+'</h3><p>'+
    t('雙方每方 60 金、命令書一張。經此陸界出貨省 1 金及 1 日。請在收貨城「城池開發」購牛。','双方が各60金と命令書一枚を負担。出荷時の通関が1金・1日減ります。受取都市の「都市の開発」で購入してください。')+'</p>'+
    (markets.map((m,i)=>'<p>'+place(id)+' ⇄ '+place(m.source)+'　'+(m.open?t('已開市','開設済み'):button('market'+i,t('開設互市','互市を開設')))+'</p>').join('')||t('沒有同時接壤、通路且可通商的鄰城。','接境・通行・外交の条件を満たす都市がありません。'))+
    '<h3>'+t('官牛運單','官牛の輸送')+'</h3>'+(f.contracts.map(r=>{
     const next=r.legs[r.step],status=r.reason?t(...delays[r.reason])+' · '+t('待命','待機')+' '+r.wait+t(' 旬',' 旬'):
      (r.returning?t('返程','帰還中'):t('在途','輸送中'))+' · '+t('尚需約 ','残り約 ')+Math.ceil((r.days-r.elapsed)/10)+t(' 旬',' 旬');
     const atOrigin=r.returning&&r.node===r.source;
     const progress=atOrigin?t('已回到產地，待結算','産地に帰着・決済待ち'):
       status+'　'+place(r.node)+' → '+place(next.city)+' · '+r.elapsed+'/'+r.days+t(' 日',' 日');
     return '<p>'+receipt(r)+'<br>'+progress+'<br>'+
       t('貨款託管 ','代金預託 ')+r.unit*r.amount+t(' 金 · 已付運費 ',' 金・支払済運賃 ')+r.paid+'/'+r.fee+' 金'+
       (r.wait>=2&&!r.returning&&r.buyer===game.player?button('return_cattle',t('折返','引き返す')).replace('data-order','data-ref="'+r.id+'" data-order')+
        button('extend_cattle',t('延約','延長')).replace('data-order','data-ref="'+r.id+'" data-order'):'')+'</p>';
    }).join('')||t('沒有在途運單。','輸送中の注文はありません。'))+
    (f.held?'<p>'+t('保留款，金庫有餘額時入帳 ','預り金・空きができ次第入金 ')+f.held+' 金</p>':'')+
    '<h3>'+t('近期結清','決済履歴')+'</h3>'+f.history.slice().reverse().map(r=>'<p>'+receipt(r)+' · '+(r.status==='received'?t('已交貨','受取済み'):t('退回','返送'))+' · '+t('運費 ','運賃 ')+r.paid+' 金</p>').join('');
  },
  order({catalog,id,t},key,host,el){
   if(key.startsWith('market')){
    const {source,seller,route}=catalog.council.freight.markets[id][Number(key.slice(6))];
    return {action:'open_market',source,seller,route};
   }
   return {action:key,contract:Number(el.dataset.ref)};
  }
 };
 const permissions={
  production:['工坊與採購','工房・調達'],food:['食品加工與買賣','食品加工・売買'],grain:['餘糧與備荒','余剰糧・備蓄'],
  payroll:['欠俸售貨','俸給不足時の売却'],market:['民市售餘貨','余剰品の売却'],development:['開墾與開發','開墾・開発'],
  personnel:['登用','登用'],recruit:['募兵','募兵'],training:['訓練','訓練']
 };
 const scopes={realm:['勢力預設','勢力の既定'],district:['軍團授權','軍団の設定'],city:['本城例外','都市の例外']};
 const authority=ctx=>ctx.catalog?.council?.industry?.cities?.[ctx.id]?.delegation;
 function delegation(ctx,d,role,policy,mode){
  if(!d)return '';
  const {game,id,t,city}=ctx,c=game.cities[id];
  const choices=Object.entries(scopes).filter(([k])=>k!=='district'||d.seat).map(([k,v])=>[k,t(...v)]);
  const owner=k=>['city','district','realm'].find(scope=>Object.hasOwn(d[scope],k))||'realm';
  const status=k=>{
   if(!d.rights[k])return t('禁止','禁止');
   const absent=t('缺任職者','担当不在'),stop=t('未下令','指示なし');
   if(k==='recruit'&&d.policy==='guard')return d.books?t('軍團守備','軍団守備'):t('無命令書','命令書なし');
   if(['personnel','recruit','training'].includes(k)){
    const active=k==='personnel'?policy.auto_recruit||policy.auto_persuade:policy[k+'_enabled'];
    if(!active)return stop;
    if(d.roles[({personnel:'people',recruit:'recruit',training:'train'})[k]]==null)return absent;
   }
   if(k==='market'||k==='development'){
    const market=k==='market';
    const on=d.seat?d.policy===(market?'industry':'farm'):['balanced',market?'industry':'land'].includes(mode);
    if(!on&&!(market&&d.rights.production))return stop;
    if(!d.seat&&!d.rights.production&&d.roles[market?'trade':'farm']==null)return absent;
   }
   if(k==='market'||k==='payroll'){
    const keep=k==='market'?4:1;
    if(!Object.values(d.goods).some(([n,r,p])=>p&&n>Math.max(r,keep)))return t('無餘貨或市額','余剰・需要なし');
    if(k==='payroll')return t('欠俸時','不足時');
   }
   if(k==='production'){
    if(c.gold<d.productionGold)return t('差額 ','不足 ')+(d.productionGold-c.gold)+' 金';
    if(c.grain<d.productionGrain)return t('差糧 ','兵糧不足 ')+(d.productionGrain-c.grain);
    if(game.day!==21)return t('月末擇城','月末に選定');
   }
   if(['development','recruit','training'].includes(k)){
    const short=d.gold-c.gold;
    if(short>0)return t('留金差 ','確保額まで ')+short;
    if(d.grain>c.grain)return t('留糧差 ','確保糧まで ')+(d.grain-c.grain);
   }
   if(!d.books&&!['food','training','grain'].includes(k))return t('無命令書','命令書なし');
   return t('可安排','許可');
  };
  const sales=['market','payroll'].flatMap(k=>Object.entries(d.sold[k]||{}).map(([g,n])=>
   t(...permissions[k])+' · '+label(t,g)+' × '+n+'　+'+n*d.prices[g]+' 金'));
  return '<h3>'+escape(city(id))+' · '+t('生效中的委任','有効な委任')+'</h3><p>'+
   t('留金 ','確保金 ')+d.gold+t(' · 留糧 ',' ・確保糧 ')+d.grain+t(' · 命令書餘 ',' ・残り命令書 ')+d.books+
   (d.seat?t(' · 都督 ',' ・都督 ')+role(d.leader)+'（'+escape(city(d.seat))+'）':'')+'</p><p>'+
   Object.entries(d.roles).map(([k,i])=>'<span class="office-pair">'+t(...jobs[k])+' '+role(i)+'</span>').join(' ')+
   ' <span class="office-pair">'+t('監造 ','監督 ')+role(d.master)+'</span></p>'+
   '<fieldset data-authority><legend>'+t('勢力 → 軍團 → 城池，後者優先','勢力 → 軍団 → 都市、後者を優先')+'</legend>'+
   field(t('調整範圍','設定対象'),select('scope',choices,'city'))+
   button('authority',t('儲存此層權限','この設定を保存'))+
   '<div class="rights-grid">'+Object.entries(permissions).map(([k,v])=>
    '<label><span>'+t(...v)+'</span><select name="permit-'+k+'"></select><small>'+t(...scopes[owner(k)])+' · '+status(k)+'</small></label>').join('')+
   '</div>'+
   '<small>'+t('權限仍受原有方針、人力及預算限制。軍令、宣戰、婚姻及軍械出口另行授權。','方針・人員・予算の制約は残ります。軍令・宣戦・婚姻・兵器輸出は別に許可します。')+'</small></fieldset>'+
   '<p>'+t('本月代售','今月の代理販売')+'　'+(sales.join('　')||t('無','なし'))+'</p>'+
   '<details class="commerce-policy"><summary>'+t('民市每種留四批，欠俸時留一批，指定自留較高者優先','通常4組、俸給不足時1組を確保。個別指定が多ければそちらを優先')+'</summary>'+
   Object.entries(d.goods).map(([g,[n,r,p]])=>'<p>'+label(t,g)+' × '+n+t(' · 可售 ',' ・売却可 ')+(p?Math.max(0,n-Math.max(r,4)):0)+
     t(' · 欠俸可售 ',' ・不足時 ')+(p?Math.max(0,n-Math.max(r,1)):0)+'</p>').join('')+'</details>';
 }
 panels.delegate={
  title:['委任','委任'],
  render(ctx){
   const {game,t,name}=ctx,d=authority(ctx);
   const post=game.extension.domestic.factions[game.player],policy=post.policy;
   const mode=game.extension.strategy_council?.development?.[game.player]?.mode||'off';
   const role=id=>id==null?t('空缺','空席'):escape(name(id));
   const toggle=(key,label,on)=>'<label><input type="checkbox" name="'+key+'" '+(on?'checked':'')+'> '+label+'</label>';
   return delegation(ctx,d,role,policy,mode)+'<h3>'+t('全勢力委任','勢力全体の委任')+'</h3><p>'+t('民政官','民政官')+'　'+role(post.civil)+'　'+t('軍備官','軍備官')+'　'+role(post.military)+'</p>'+
    '<fieldset>'+toggle('automatic',t('自動選任兩官','両担当官を自動選任'),!post.manual_offices?.length)+
    toggle('personnel',t('登用及補充文吏','登用・文吏の補充'),policy.auto_recruit)+
    toggle('military',t('募兵及訓練','募兵・訓練'),policy.training_enabled&&policy.recruit_enabled)+
    field(t('城池開發','都市開発'),select('development',[['off',t('手動','手動')],['balanced',t('農商均衡','農商均衡')],
     ['land',t('開墾','開墾')],['industry',game.extension.city_revenue?t('民市售餘貨','市で余剰品を販売'):t('興業','産業振興')]],mode))+'</fieldset>'+
    '<p>'+t('一鍵委任會自動選任兩官，開啟登用、募兵、訓練及農商均衡。原有軍團另行管理。','一括委任で両担当官を自動選任し、登用・募兵・訓練と農商均衡を有効にします。既存の軍団は別に管理します。')+'</p>'+
    (game.extension.city_revenue?'<p>'+t('農商均衡優先在民市出售餘貨，每種貨至少自留四批，無餘貨時改開墾。','農商均衡は市での販売を優先し、各品を最低4組残します。余剰品がなければ開墾します。')+'</p>':'')+
    '<p>'+t('每旬全勢力至多追加一次城池開發，消耗一本命令書，留金下限','都市開発は毎旬、勢力全体で追加一件まで。命令書一枚を使い、資金の下限は')+' '+policy.gold_floor+
    t('。不會代為出征、聯姻或使用寶物。','。出陣・婚姻・宝物の使用は委任しません。')+'</p>'+
    (d?'<p>'+t('一鍵委任也開啟四項經營。停止只重設勢力預設，保留軍團與城池例外。套用勾選只改主管與方針。','一括委任は経営4項目も有効にします。停止は勢力の既定だけを戻し、軍団・都市の例外は残ります。選択の適用は担当官と方針のみです。')+'</p>':'')+
    button('all',t('一鍵委任','一括委任'))+button('custom',t('套用勾選','選択を適用'))+button('stop',t('停止上述自動工作','上記の自動処理を停止'));
  },
  bind(ctx,host){
   const d=authority(ctx);
   if(!d)return;
   const scope=host.querySelector('[name=scope]'),t=ctx.t;
   const drafts={};
   let previous=null;
   scope.onchange=()=>{
    if(previous)drafts[previous]=Object.fromEntries(Object.keys(permissions).map(k=>[k,input(host,'permit-'+k)]));
    previous=scope.value;
    for(const k of Object.keys(permissions)){
     const el=host.querySelector('[name=permit-'+k+']');
     const fallback=scope.value==='realm'?t('預設','既定')+(d.defaults[k]?t('允許','許可'):t('禁止','禁止')):t('沿用上層','継承');
     el.innerHTML=options([['',fallback],['yes',t('允許','許可')],['no',t('禁止','禁止')]]);
     const value=d[scope.value][k];
     el.value=drafts[scope.value]?.[k]??(value==null?'':value?'yes':'no');
    }
   };
   scope.onchange();
  },
  order(ctx,key,host){
   const {t}=ctx;
   if(key==='authority'){
    const rights={};
    for(const k of Object.keys(permissions)){
     const v=input(host,'permit-'+k);
     if(v)rights[k]=v==='yes';
    }
    return {action:key,scope:input(host,'scope'),rights};
   }
   const all=key==='all', custom=key==='custom';
   const flag=name=>all||custom&&host.querySelector('[name='+name+']').checked;
   if(all&&!root.confirm(t('自動選任兩官並開啟全勢力委任？','両担当官を自動選任し、勢力全体に委任しますか？')))return;
   return {action:'delegate',...(authority(ctx)&&!custom?{economy:all}:{}),automatic:flag('automatic'),personnel:flag('personnel'),military:flag('military'),
     development:all?'balanced':custom?input(host,'development'):'off'};
  }
 };
 const birthAreas={plain:'中原',jiangdong:'江東',shu:'巴蜀',south:'嶺南',steppe:'草原',northeast:'東北',
  wa:'倭',islands:'海島',tarim:'西域',sogd:'粟特',persia:'波斯',central:'中亞',gandhara:'犍陀羅',india:'天竺',funan:'扶南',pyu:'驃'};
 const familyOps={
  separate:['和離','協議離婚'],repudiate:['休妻','離縁'],dismiss:['遣妾','側室を解く'],
  promote:['扶正','正妻に迎える'],break_treaty:['解除外交聯姻','外交婚の解消']
 };
 function familyCost(t,op,offer){
  const loss=offer.loss?' · '+(op==='repudiate'?t('雙方親善','二人の親密度'):t('勢力關係','勢力間の友好度'))+' −'+offer.loss:'';
  return t(...familyOps[op])+' · '+offer.gold+' 金'+loss+(offer.bond?t(' · 親善 ',' · 親密度 ')+(offer.bond>0?'+':'')+offer.bond:'');
 }
 function familyChange(view,pair,op,locale,translate){
  const book=familyBooks.get(view),row=book?.families.find(r=>r.pair===pair);
  const offer=row?.changes?.[op];
  if(!offer)return;
  const t=(zh,ja)=>locale==='ja'?ja:zh;
  const names=row.parents.map(k=>translate?.(book.members[k].name,locale)??book.members[k].name).join(' × ');
  const note=op==='promote'?t('保留婚期與子女紀錄。','婚姻日と子の記録を引き継ぎます。'):
   t('雙方可再婚。未入仕子女隨父家，保留家譜與繼承資格。','再婚できます。未仕官の子は父方に残り、家系と相続資格は変わりません。');
  return names+' · '+familyCost(t,op,offer)+'。'+note;
 }
 function familyOrders(ctx,row){
  const {t}=ctx,orders=Object.entries(row.changes||{});
  if(!orders.length)return '';
  return '<div class="family-changes">'+orders.map(([op,offer])=>{
   const other=offer.other?' · '+escape(ctx.faction(offer.other)):'';
   return '<button type="button" data-order="family_change" data-pair="'+row.pair+'" data-op="'+op+'" data-fee="'+offer.gold+'">'+
    familyCost(t,op,offer)+other+'<span hidden>'+t('（金不足）','（資金不足）')+'</span></button>';
  }).join('')+'</div>';
 }
 const bondOps={visit:['拜訪','訪問'],gift:['贈寶','贈り物'],sworn:['結義','義兄弟の契り'],adopt:['過繼','養子縁組']};
 const bondKinds={grandparent:['祖孫','祖父母と孫'],relative:['親戚','親族'],foster:['撫養','養育'],former:['前配偶','元配偶者'],peer:['交往','交流'],spouse:['夫妻','夫婦'],parent:['親子','親子'],sibling:['兄弟姊妹','きょうだい'],sworn:['結義','義兄弟'],adopt:['過繼','養子縁組'],mentor:['師徒','師弟']};
 const bondReasons={match:['史實婚配','史実の縁組'],rift:['失和','不和'],succession:['爭嗣','後継争い'],oath:['誓為父子','父子の誓い'],former:['婚姻已解除','離縁済み'],kin:['原有關係','元の関係'],wedding:['成婚','婚姻'],birth:['子女出生','子の誕生'],rival:['納妾','側室を迎えた'],
  study:['修學','修学'],care:['照護','看病'],service:['同城','同じ都市'],apart:['久別','長い別居'],contact:['協戰','共闘'],
  enemy:['交鋒','交戦'],recruit:['登用','登用'],betray:['轉投他方','離反'],mentor:bondKinds.mentor,...bondOps,...familyOps};
 function bondLabel(t,n){
  return n>=90?t('情深','深い絆'):n>=75?t('親密','親密'):n>=60?t('和睦','良好'):n>=40?t('平淡','普通'):n>=20?t('疏遠','疎遠'):t('不睦','不仲');
 }
 function bondConfirm(view,payload,locale,translate){
  const s=familyBooks.get(view)?.social;
  if(!s)return;
  const t=(zh,ja)=>locale==='ja'?ja:zh;
  const names=[payload.first,payload.second].map(k=>translate?.(s.people[k].name,locale)??s.people[k].name);
  return t(...bondOps[payload.op])+' · '+names.join(' → ')+' · '+(payload.op==='gift'?t('寶 1','宝 1'):s.costs[payload.op]+' 金');
 }
 function socialPanel(ctx,book){
  const {t}=ctx,s=book.social;
  if(!s)return '';
  const locations=Object.entries(s.cities).filter(([key,place])=>place.ids.length>=2&&ctx.game.cities[key]?.owner===ctx.game.player);
  const name=k=>familyName(s.people[k],k);
  const rows=s.rows.slice().sort((a,b)=>b.month-a.month||b.value-a.value);
  const history=rows.map(r=>{
   const kind=r.kind==='adopt'?(s.people[r.a].female?'養母':'養父')+' → '+(s.people[r.b].female?'養女':'養子'):
    t(...bondKinds[r.married?'spouse':r.kind]);
   const reason=t(...bondReasons[r.why]);
   const who=k=>escape(name(k))+(s.people[k].alive?'':t('（故）','（故人）'));
   const since=Math.floor(r.month/12)+'年'+(r.month%12+1)+'月';
   return '<li data-bond-a="'+escape(r.a)+'" data-bond-b="'+escape(r.b)+'"><span>'+who(r.a)+' · '+who(r.b)+'</span>'+
    '<strong>'+kind+'　'+r.value+' '+bondLabel(t,r.value)+'</strong><small>'+since+' · '+reason+' '+(r.delta>0?'+':'')+r.delta+
    (r.synergy?t(' · 鄰近協同 +',' · 近接共闘 +')+r.synergy+'%':'')+
    (r.married&&r.value<20?t(' · 不睦，請求和離',' · 不仲、協議離婚を希望'):r.married&&r.away>=6?t(' · 久別，盼團聚',' · 別居中、再会を希望'):'')+'</small></li>';
  }).join('');
  const list=Object.keys(s.people).map(k=>[k,name(k)]);
  const select=(key,items)=>'<select name="'+key+'">'+options(items)+'</select>';
  const seats=locations.map(([key,place])=>[key,ctx.city(key)+' · '+place.ids.length+'人 · '+ctx.game.cities[key].gold+' 金']);
  return '<details open data-social><summary>'+t('武將人際關係','武将の人間関係')+' · '+rows.length+'</summary>'+
   '<p>'+t('親善 0～100，初識 50。成婚時雙方親善 +10，上限 100。親善影響婚育、忠誠、登用、勸降、外交及戰場協同。同城每月增進，久別半年後逐月疏遠。','親密度は0～100、初対面は50。縁組で双方の親密度が10上がります（上限100）。婚姻、出産、忠誠、登用、寝返り、外交、共闘に影響します。同じ都市で毎月上がり、半年離れると毎月下がります。')+'</p>'+
   (seats.length?'<fieldset class="bond-arrange"><legend>'+t('同城往來 · 雙方本旬行動 · 命令書 1','同じ都市の交流・双方が行動・命令書1枚')+'</legend>'+
    field(t('所在城池','所在地'),select('bond-city',seats))+
    field(t('發起','発起人'),select('bond-a',[]))+field(t('對象','相手'),select('bond-b',[]))+
    '<div class="family-changes">'+Object.keys(bondOps).map(op=>'<button type="button" data-order="bond_action" data-op="'+op+'">'+t(...bondOps[op])+' · '+(op==='gift'?t('寶 1','宝 1'):s.costs[op]+' 金')+'</button>').join('')+'</div>'+
    '<output data-bond-score></output></fieldset>':'<p>'+t('需要兩名本旬尚未行動且在城的現役武將。','今旬未行動で在城している武将が2人必要です。')+'</p>')+
   '<label>'+t('查閱人物','人物を絞り込む')+select('bond-filter',[['',t('全部關係','すべて')],...list])+'</label>'+
   '<ul class="bond-list">'+history+'</ul><p data-no-bonds '+(rows.length?'hidden':'')+'>'+t('暫無往來紀錄','交流の記録はありません')+'</p></details>';
 }
 function bindSocial(ctx,host){
  const s=ctx.catalog.council.families?.social;
  if(!s)return;
  const {t,game}=ctx,filter=host.querySelector('[name=bond-filter]');
  filter.onchange=()=>{
   let count=0;
   for(const el of host.querySelectorAll('[data-bond-a]')){
    el.hidden=!!filter.value&&![el.dataset.bondA,el.dataset.bondB].includes(filter.value);
    if(!el.hidden)count++;
   }
   host.querySelector('[data-no-bonds]').hidden=!!count;
  };
  const first=host.querySelector('[name=bond-a]'),second=host.querySelector('[name=bond-b]');
  if(!first)return;
  const seat=host.querySelector('[name=bond-city]');
  if(s.cities[ctx.id]?.ids.length>=2)seat.value=ctx.id;
  function refresh(){
   const id=seat.value,place=s.cities[id];
   for(const item of second.options)item.disabled=item.value===first.value;
   if(first.value===second.value)second.selectedIndex=first.selectedIndex===0?1:0;
   const a=first.value,b=second.value;
   const link=s.rows.find(r=>String(r.a)===a&&String(r.b)===b||String(r.a)===b&&String(r.b)===a);
   const value=link?.value??50,free=!link||link.kind==='peer'&&!link.married;
   const available=new Set(s.people[a].adoptable.map(String));
   const adopt=available.has(b);
   for(const option of second.options){
    option.dataset.label??=option.textContent;
    option.textContent=option.dataset.label+(available.has(option.value)?t(' · 可過繼',' · 縁組可'):'');
   }
   const allowed={visit:true,gift:place.gifts>0,sworn:free&&value>=65,adopt};
   for(const el of host.querySelectorAll('[data-order=bond_action]')){
    if(el.dataset.op==='adopt'){
     const role=s.people[b].female?'養女':'養子';
     el.textContent=t('過繼為'+role,role+'に迎える')+' · '+s.costs.adopt+' 金';
    }
    el.disabled=!allowed[el.dataset.op]||game.cities[id].gold<s.costs[el.dataset.op];
   }
   host.querySelector('[data-bond-score]').textContent=t('親善 ','親密度 ')+value+' · '+bondLabel(t,value)+' · '+t('寶 ','宝 ')+place.gifts+'　'+
    t('拜訪 +5，贈寶 +10。普通關係滿 65 可結義。過繼需親善滿 50，不限年齡差，對象尚無養親，且無近親或婚配衝突。','訪問 +5、贈り物 +10。通常の間柄で65以上なら義兄弟になれます。養子縁組には親密度50以上が必要です。年齢差は問いません。すでに養親がいる相手や近親者、婚姻関係に抵触する相手は選べません。');
  }
  seat.onchange=()=>{
   const people=s.cities[seat.value].ids.map(k=>[k,root.GameI18n.t(s.people[k].name)+' · '+(s.people[k].female?'女':'男')+' '+s.people[k].age+t(' 歲',' 歳')+' · '+t('智','知')+s.people[k].intellect]);
   first.innerHTML=second.innerHTML=options(people);
   second.selectedIndex=1;
   refresh();
  };
  first.onchange=second.onchange=refresh;seat.onchange();
 }
 function familyName(p,key=p.key){
  if(p.portrait||String(key).startsWith('clerk-'))return root.GameI18n.generatedName(p.name);
  return root.GameI18n.t(p.name);
 }
 function consortCount(t,p){
  if(p.female||p.limit==null||(!p.limit&&!p.used))return '';
  const emperor=p.limit===120?t('天子 ','皇帝 '):'';
  const inherited=p.inherited_limit?t('（承襲 '+p.inherited_limit+'）','（継承枠 '+p.inherited_limit+'）'):'';
  return ' · '+emperor+'側室 '+(p.used||0)+'/'+p.limit+inherited;
 }
 function familyRows(ctx,book){
  const {t}=ctx;
  const parent=key=>{
   const p=book.members[key];
   return escape(familyName(p,key))+(p.alive?' '+p.age+t('歲','歳')+(p.serving?'':p.discharged?t(' · 離職',' · 退職'):t(' · 未入仕',' · 未仕官')):t(' · 已故',' · 死去'));
  };
  const yearMonth=m=>Math.floor(m/12)+'年'+(m%12+1)+'月';
  return book.families.map(row=>{
   const [a,b]=row.parents;
   if(row.widowed_date){
    const year=date=>Math.floor(date/100)+'年';
    return '<div data-family="'+row.pair+'">'+parent(a)+'　×　'+parent(b)+' · '+
     t('正妻','正妻')+' · '+year(row.opening_date)+t('成婚','婚姻')+' · '+
     year(row.widowed_date)+t('喪偶','死別')+'</div>';
   }
   const generated=row.parents.map(key=>{
    const p=book.members[key];
    if(!p.stats)return '';
    return '<p data-match-stats>'+escape(familyName(p,key))+' · '+
     matchTitles.map((title,i)=>title+' '+p.stats[i]).join('　')+'</p>';
   }).join('');
   const promotion=row.promoted?' · '+yearMonth(row.promoted)+' '+t(...familyOps.promote):'';
   const ended=row.ended?' · '+yearMonth(row.ended.month)+' '+t(...familyOps[row.ended.reason]):'';
   const home=row.custody&&(row.due||row.children.some(k=>k.alive&&!k.serving))?
    '<p>'+t('未入仕子女隨父家 · ','未仕官の子は父方へ・')+escape(ctx.city(row.custody))+'</p>':'';
   const chance=row.current_rate==null?'':t(' · 當前月受孕率 ',' · 現在の月間懐妊率 ')+row.current_rate/10+'%';
   const risk=row.loss_rate==null?'':' · '+t('受孕時全孕期流產率 ','妊娠時の全期間流産率 ')+row.loss_rate/100+'%';
   const when=(month,phase=0)=>yearMonth(month)+['上旬','中旬','下旬'][phase];
   const due=row.due?' · '+t('預計出生 ','出産予定 ')+when(row.due,row.due_phase)+risk:
    row.recovery_until?' · '+t('可再受孕 ','再び妊娠可能 ')+when(...row.recovery_until):'';
   return '<details open data-family="'+row.pair+'"><summary>'+parent(a)+'　×　'+parent(b)+(!row.ended&&!row.widowed?consortCount(t,book.members[a]):'')+(row.agreement?' · '+t(...treatyModes[row.agreement]):'')+(row.affinity==null?'':t(' · 親善 ',' · 親密度 ')+row.affinity)+' · '+
    (row.secondary||row.promoted?t('側室','側室'):t('正妻','正妻'))+' · '+(row.opening?t('開局已有','開始時から'):yearMonth(row.start))+promotion+ended+chance+
    (row.widowed?t(' · 喪偶',' · 死別'):'')+due+' · '+t('子女','子')+' '+row.children.length+'</summary>'+generated+home+familyOrders(ctx,row)+
    row.children.map(k=>{
     const portrait=root.GamePortraits?.civilHtml(k.portrait,k.name)||'';
     const source=Object.entries(k.origin).sort((a,b)=>b[1]-a[1]).map(([key,n])=>birthAreas[key]+' '+(Math.round(n*1000/1024)/10)+'%').join(' · ');
     const status=!k.alive?t('已故','死去'):k.serving?t('已入仕','仕官済み'):k.age<15?t('未入仕 · 成人像','未仕官・成人時の姿'):t('等待空位','空席待ち');
     const multiple=k.multiple>1?' · '+(t(k.multiple+'胞胎 · 第'+k.order+'人',k.multiple+'つ子・'+k.order+'人目')):'';
     return '<div class="family-child">'+portrait+'<div><strong>'+escape(familyName(k))+'</strong>'+multiple+' · '+(k.female?'女':'男')+' · '+k.age+t('歲','歳')+' · '+status+
      '<br>'+yearMonth(k.birth)+t(' 生',' 生まれ')+' · '+escape(source)+'<br>'+
      ['統','武','知','政','魅'].map((label,i)=>label+' '+k.stats[i]).join('　')+'</div></div>';
    }).join('')+'</details>';
  }).join('');
 }
 function ownMatches(ctx){
  // The council context belongs to one revision and one opening city.
  const {game,id}=ctx;
  return ctx.initiators??=ctx.catalog.council.families.candidates.filter(p=>!p.pool_only&&p.owner===game.player&&game.cities[p.city]?.owner===game.player)
   .sort((a,b)=>Number(b.city===id)-Number(a.city===id));
 }
 const treatyModes={
  receive:['接受聯姻 · 對方加入我方','婚姻を受諾・相手を迎える'],
  send:['提議聯姻 · 我方加入對方','婚姻を提案・相手に送り出す'],
  alliance:['通過聯姻結盟','婚姻で同盟を結ぶ'],
  recruit:['通過聯姻收編降將','婚姻で降将を迎える']
 };
 const signed=n=>n>0?'+'+n:String(n);
 function politicalRank(t,a,b){
  const ruler=a.wife?a:b.wife?b:null;
  if(!ruler)return t('正妻','正妻');
  const place=ruler.used+1+'/'+ruler.limit;
  return (a.wife?t('我方君主納妾','自勢力の君主が側室を迎える'):t('成為對方君主側室','相手の君主の側室になる'))+
   ' · '+place+t('，正妻名分不變','、正妻はそのまま');
 }
 function marriageTerms(q,b){
  return b.recruit?{diplomacy:0,owned:b.owned}:q.realms[b.owner];
 }
 function marriageScore(book,a,b,offer,t,faction){
  const q=book.negotiation,realm=marriageTerms(q,b),own=q.cities[a.city];
  const bond=50+(book.social?(a.bonds?.[b.key]??0):0);
  const item=own.items.find(i=>i.token===offer.equipment);
  const politics=b.recruit?null:root.GameExchange.political(realm,a,b,bond,t,faction);
  const transfer=b.recruit?-b.worth:offer.direction==='alliance'?-realm.alliance:offer.direction==='send'?a.transfer:-b.transfer;
  let stock=offer.gold/q.gold+offer.grain/q.grain+offer.treasure*q.treasure_points;
  if(offer.cities.includes(a.city))stock=(offer.pool?stock:0)-q.fee/q.gold;
  const gifts=stock+(item?.points||0)+offer.cities.reduce((sum,k)=>sum+q.land[k].points,0);
  const score=(politics?50+politics.points:bond)-q.resistance+transfer+gifts;
  return {bond,transfer,item,gifts,score,politics,rate:b.recruit?(score>0?100:0):root.GameExchange.chance(gifts,score)};
 }
 function readOffer(host){
  const pick=name=>input(host,'offer-'+name);
  return {direction:pick('direction'),gold:Number(pick('gold')),grain:Number(pick('grain')),
   equipment:pick('equipment'),treasure:Number(pick('treasure')),
   cities:Array.from(host.querySelectorAll('[data-check]:checked'),e=>e.dataset.check),
   overflow:Number(host.querySelector('[data-terms]').dataset.overflow||0),
   pool:!!host.querySelector('[name="offer-pool"]:checked'),
   risk:!!host.querySelector('[name="offer-risk"]:checked')};
 }
 function treatyConfirm(view,payload,locale,cityName,translate){
  const book=familyBooks.get(view),offer=payload.offer;
  if(!offer||!book?.negotiation)return '';
  const t=(zh,ja)=>locale==='ja'?ja:zh;
  const a=familyCandidate(view,payload.first),b=familyCandidate(view,payload.second);
  const {score,item,rate}=marriageScore(book,a,b,offer,t,k=>k);
  const place=k=>cityName?.(k)??k;
  const cost=b.recruit?t('安置耗用','受入費用'):t('另贈','贈与');
  return ' · '+[t(...treatyModes[offer.direction]),politicalRank(t,a,b),t('評分 ','評価 ')+signed(score),
   cost+' '+offer.gold+' 金 / '+offer.grain+t(' 糧',' 兵糧')+' / '+offer.treasure+t(' 寶',' 宝'),t('成功率 ','成功率 ')+rate+'%',
   offer.pool&&root.GameExchange.poolText(t),root.GameExchange.releaseText(offer.overflow,t),offer.risk&&root.GameExchange.riskText(t),item&&(translate?.(item.name,locale)??item.name)+' · '+t(item.label,item.ja),
   offer.cities.length>0&&t('割讓','割譲 ')+offer.cities.map(place).join('、')+t('及存糧、府庫與預備兵','と備蓄・金・予備兵'),
   offer.direction==='alliance'?t('雙方留任，同盟至少 ','双方の所属を維持、同盟 ')+book.negotiation.duration+t(' 旬',' 旬以上'):
    ((offer.direction==='send'?a:b).uncommissioned?t('遷居，滿 15 歲方可入仕 · ','転居、仕官は15歳から・'):t('調入','移籍先 '))+place(offer.direction==='send'?b.city:offer.cities.includes(a.city)?Object.keys(book.negotiation.land).sort().find(k=>!offer.cities.includes(k)):a.city)+t('，解除聯姻不返還。','。離婚しても戻りません。')
  ].filter(Boolean).join(' · ');
 }
 function negotiationPanel(ctx,host,a,b){
  const {t,city,catalog}=ctx,book=catalog.council.families,q=book.negotiation;
  const panel=host.querySelector('[data-negotiation]'),submit=host.querySelector('[data-order=marry]');
  const own=q.cities[a.city],other=b.recruit?own:q.cities[b.city],realm=marriageTerms(q,b);
  const directions=[];
  if(b.recruit){
   if(own.room>0)directions.push('recruit');
  }else{
   if(!b.ruler&&(b.uncommissioned||own.room>0))directions.push('receive');
   if(!a.ruler&&(a.uncommissioned||other.room>0))directions.push('send');
   if(realm.alliance!==null)directions.push('alliance');
  }
  panel.hidden=false;
  if(!own.can_pay){
   panel.textContent=city(a.city)+' · '+t('金糧不足以支付聯姻費。','外交婚の金・兵糧が足りません。');
   submit.disabled=true;
   return;
  }
  if(!directions.length){
   panel.textContent=t('暫無可行方案。請確認同盟限制與城池空位。','現在は成立できません。同盟条件と都市の空き枠を確認してください。');
   submit.disabled=true;
   return;
  }
  const none=['',t('無','なし')];
  panel.innerHTML='<strong>'+politicalRank(t,a,b)+'</strong>'+field(t('聯姻方向','婚姻の方向'),select('offer-direction',directions.map(k=>[k,t(...treatyModes[k])])))+
   '<p data-fronts></p><div data-terms></div><output data-score aria-live="polite"></output>';
  const fields=panel.querySelector('[data-terms]'),status=panel.querySelector('[data-score]');
  function update(event){
   const risk=panel.querySelector('[name=offer-risk]');
   if(event?.target!==risk)risk.checked=false;
   const offer=readOffer(panel);
   const stock=root.GameExchange.available(q.land,a.city,offer,q.fee,q);
   for(const label of fields.querySelectorAll('[data-stock]')){
    const key=label.dataset.stock,step=q[key]||1;
    const max=Math.floor(Math.min(stock[key],other[key])/step)*step;
    label.textContent=String(max);
    fields.querySelector('[name=offer-'+key+']').max=max;
   }
   const room=Object.values(q.land).reduce((n,r)=>n+r.room,0)+(offer.direction==='send'&&!a.uncommissioned?1:offer.direction==='receive'&&!b.uncommissioned?-1:0);
   const excess=Math.max(0,offer.cities.reduce((n,k)=>n+q.land[k].count+q.land[k].room,0)-room);
   fields.dataset.overflow=String(excess);
   const valid=Array.from(fields.querySelectorAll('input[type=number]')).every(x=>x.value!==''&&x.validity.valid);
   const {bond,transfer,gifts,score,rate,politics}=marriageScore(book,a,b,offer,t,ctx.faction);
   risk.parentElement.hidden=!valid||rate===100||!rate;
   submit.disabled=!valid||!rate||(rate!==100&&!risk.checked);
   const lines=politics?[politics.line,t('基礎 ','基本 ')+signed(50-q.resistance)]:[t('親善 ','親密度 ')+bond+' − '+q.resistance];
   lines.push((offer.direction==='alliance'?t('結盟 ','同盟 '):t('轉仕 ','移籍 '))+signed(transfer));
   panel.querySelector('[data-fronts]').textContent=politics?.fronts||'';
   if(excess)lines.push(root.GameExchange.releaseText(excess,t));
   if(valid)lines.push(t('出價 ','提示 ')+signed(gifts));
   const guide=b.recruit?'':root.GameExchange.guide(t,1-score,q,q.land,offer.cities);
   status.textContent=t('成功率 ','成功率 ')+(valid?rate:0)+'% · '+lines.join('　')+'　'+(valid?
    t('總分 ','評価 ')+signed(score)+' · '+guide:
     t('請按標示單位輸入可用數量。','利用可能な数量を指定の単位で入力してください。'));
   status.style.backgroundColor=root.GameExchange.rateColor(valid?rate:0);
  }
  function rebuild(){
   const mode=input(panel,'offer-direction');
   const amount=(key,label)=>{
    const max=Math.floor(Math.min(own[key],other[key])/q[key])*q[key];
    return field(label+' · '+q[key]+t(' 換 1 分，上限 ',' で1点、上限 ')+'<span data-stock="'+key+'">'+max+'</span>',
     '<input type="number" name="offer-'+key+'" value="0" min="0" step="'+q[key]+'" max="'+max+'" required>');
   };
   const items=own.items.filter(i=>!realm.owned.includes(i.slot+':'+i.item));
   const limit=Math.min(own.treasure,other.treasure);
   const treasure=b.recruit?'<input name="offer-treasure" type="hidden" value="0">':
    field(t('寶物 · 每件 ','宝 · 1個 ')+q.treasure_points+t(' 分，上限 ',' 点、上限 ')+'<span data-stock="treasure">'+limit+'</span>',
     '<input name="offer-treasure" type="number" value="0" min="0" max="'+limit+'" required>');
   fields.innerHTML=(b.recruit?'':'<label class="exchange-risk exchange-pool"><input type="checkbox" name="offer-pool">'+root.GameExchange.poolText(t)+'</label>')+
     amount('gold',t('金錢','金'))+amount('grain',t('糧食','兵糧'))+treasure+
     field(b.recruit?t('裝備 · 交降將保管','装備・降将の予備へ'):t('裝備 · 交對方君主入庫','装備・相手君主の予備へ'),select('offer-equipment',[none,...items.map(i=>
      [i.token,t(i.label,i.ja)+' · '+(root.GameI18n?.t?.(i.name)??i.name)+(i.equipped?t('（卸下）','（外す）'):'')+' +'+i.points])]))+
     (b.recruit?'<input type="hidden" name="offer-city"><small>'+t('金糧用於安置，只收編所選一人。解除婚姻後仍留任。','金と兵糧は受け入れに使い、選んだ一人だけが加入します。離婚後も所属は変わりません。')+'</small>':
     '<div data-marriage-chart></div>'+
    '<small>'+(mode==='alliance'?t('雙方各自留任，同盟至少 ','双方の所属を維持。同盟 ')+q.duration+t(' 旬，原期限較長時保留原期限。',' 旬以上。従来の期限のほうが長ければ維持します。'):
      t('轉仕者原兵留城，解除聯姻後仍留任。忠誠低時宜及時賞賜。','移籍時に兵を残し、離婚後も所属は変わりません。忠誠の低い武将には早めに褒美を与えましょう。'))+
     t('武將撤往保留城，府庫、糧、寶與預備兵隨城移交。割讓支出城池時不重複計入該城金糧寶。','武将は残る都市へ退き、金・兵糧・宝・予備兵は都市と共に移ります。割譲都市の物資は二重計上しません。')+'</small>')+
     '<label class="exchange-risk" hidden><input type="checkbox" name="offer-risk">'+root.GameExchange.riskText(t)+'</label>';
   root.GameExchange.maxima(fields,t);
   if(!b.recruit)root.GameExchange.territories(fields.querySelector('[data-marriage-chart]'),{
    view:ctx.view(),target:b.owner,t,city,faction:ctx.faction,map:ctx.exchangeMap,change:update,own:{land:q.land,picks:[]}});
   update();
  }
  panel.querySelector('[name=offer-direction]').onchange=rebuild;
  fields.oninput=fields.onchange=update;
  rebuild();
 }
 function partnerChoices(ctx,person,kind){
  return ctx.catalog.council.families.candidates.filter(p=>(!p.wife||(kind==='treaty'&&p.ruler&&p.used<p.limit))&&p.female!==person.female&&
   (p.owner===ctx.game.player)===(kind==='internal')&&p.surname!==person.surname&&
   (kind==='internal'||(person.dynasty&&(kind==='recruit'?p.recruit:p.dynasty)))&&
   !person.kin.includes(p.identity)&&!p.kin.includes(person.identity)&&!p.parents.some(k=>person.parents.includes(k)));
 }
 function describePerson(ctx,p){
  return familyName(p)+' · '+(p.female?'女':'男')+' '+p.age+ctx.t('歲','歳')+' · '+
   (p.owner!==ctx.game.player?ctx.faction(p.owner)+' · ':'')+ctx.city(p.city)+
   (p.previous==='widowed'?ctx.t(' · 喪偶',' · 死別'):p.previous==='divorced'?ctx.t(' · 已離異',' · 離縁済み'):'')+
   (p.children?ctx.t(' · 子女 ',' · 子 ')+p.children:'')+
   (p.pool_only?ctx.t(' · 文吏候選',' · 文吏候補'):p.discharged?ctx.t(' · 離職',' · 退職'):(p.uncommissioned||p.profile)?ctx.t(' · 未入仕',' · 未仕官'):'')+(p.recruit==='prisoner'?ctx.t(' · 我方俘虜',' · 捕虜'):p.recruit?ctx.t(' · 亡國在野',' · 滅亡勢力の在野武将'):'')+(p.ruler?' · 君主':p.role==='sworn'?ctx.t(' · 君主結義',' · 君主の義兄弟'):'')+consortCount(ctx.t,p);
 }
 function civicFamily(ctx){
  const {game,t}=ctx,trial=game.extension?.civic_affairs;
  if(!trial)return '';
  const warning=trial.warnings[game.player],c=trial.counts;
  let notice='';
  if(warning){
   const who=escape(ctx.name(warning.actor)),where=escape(ctx.city(warning.city));
   notice='<p data-civic-warning role="status">'+t(`${where}的${who}可能起兵。下月前將忠誠提高到 36，或將與君主的親善提高到 75。`,`${where}の${who}に反乱の恐れ。来月までに忠誠を36、または君主との親善を75まで上げてください。`)+'</p>';
  }
  return notice+'<details data-civic-family><summary>'+t('各勢力婚姻與往來 · 本局累計','各勢力の婚姻と交流・累計')+'</summary>'+
   '<p>'+t(`拜訪 ${c.visit}　贈寶 ${c.gift}　結義 ${c.sworn}　過繼 ${c.adopt||0}`,`訪問 ${c.visit}　贈答 ${c.gift}　義兄弟 ${c.sworn}　養子縁組 ${c.adopt||0}`)+'</p>'+
   '<p>'+t(`和離 ${c.separate}　休妻 ${c.repudiate}　遣妾 ${c.dismiss}　扶正 ${c.promote}　解除聯姻 ${c.break_treaty}`,`協議離婚 ${c.separate}　離縁 ${c.repudiate}　側室の離縁 ${c.dismiss}　昇格 ${c.promote}　政略結婚の解消 ${c.break_treaty}`)+'</p>'+
   '<p>'+t('只統計自動決策。孕期不主動解除婚姻。離婚後可立即再婚或復婚。','自動決定のみ集計。懐妊中は離縁を控えます。離縁後すぐに再婚・復縁できます。')+'</p></details>';
 }
 function familyAway(ctx){
  const {catalog,game,t}=ctx;
  const officers=new Set(Object.values(game.cities).filter(c=>c.owner===game.player).flatMap(c=>c.roster.officer_ids));
  const rows=[];
  for(const row of catalog.logistics?.convoys??game.extension?.logistics?.convoys??[]){
   if(row.owner!==game.player)continue;
   const names=row.officers.filter(key=>officers.has(key)).map(ctx.name);
   if(!names.length)continue;
   const journey=row.journeys?.at(-1);
   const duty=row.status==='returning'?t('押運返程','護送から帰還中'):t('押運中','輸送隊を護衛中');
   const from=ctx.city(journey?.source||row.source),to=ctx.city(journey?.target||row.target);
   rows.push(escape(names.join('、'))+' · '+duty+' · '+escape(from)+' → '+escape(to));
  }
  return rows.length?'<p class="small" data-family-away>'+rows.join('<br>')+'<br>'+
   t('押運期間暫不可婚配，返回後再按婚配條件列入人選。','護送中は縁組できません。帰還後に条件を満たすと候補に戻ります。')+'</p>':'';
 }
 function familyRules(t,book){
  const rates=book.rates.map(([from,rate,loss],i)=>{
   const next=book.rates[i+1]?.[0];
   const band=next?from+'–'+(next-1)+t('歲','歳'):from+t('歲以上','歳以上');
   return '<tr><th scope="row">'+band+'</th><td>'+rate/10+'%</td><td>'+loss/100+'%</td></tr>';
  }).join('');
  const weights=book.loss_weights||[],total=weights.reduce((a,b)=>a+b,0);
  const windows=weights.map((weight,i)=>{
   const end=(book.first_loss_turn+i)*10;
   return '<tr><th scope="row">'+(end-10)+'–'+end+t(' 天','日')+'</th><td>'+(weight*100/total).toFixed(2)+'%</td></tr>';
  }).join('');
  return '<details class="family-rules"><summary>'+t('婚配、納妾與生育規則','縁組・側室・出産の条件')+'</summary><p>'+
   (book.marriage_bond?t(`本勢力婚配、再婚與復婚均需親善至少 ${book.marriage_bond}，無須等待。`,`勢力内の結婚・再婚・復縁には親密度 ${book.marriage_bond} 以上が必要です。待機期間はありません。`):'')+
   t('本勢力由你安排。其他勢力每年按財政、空位與命令書安排配婚、招親或納妾，欠俸或缺糧時暫緩。','自勢力の縁組は手動です。他勢力は毎年、財政・空き枠・命令書に応じて縁組、配偶者探し、側室の迎え入れを行います。俸給の滞納中や食糧難の時は見送ります。')+'</p><p>'+
   t('同姓、直系與兄弟姊妹不可婚配。異姓表親等旁系可聯姻。婚後不必同城。','同姓、直系、きょうだいは対象外です。別姓のいとこなど傍系とは縁組でき、同じ都市にいる必要はありません。')+'</p><p>'+
   t('有正妻後方可納妾，正妻不占名額。天子 120 人，諸王、君主、民政官和軍備官 8 人，郡公及封侯者 6 人，太守 4 人，五職專官 3 人。','正室を迎えると側室を持てます。正室は定員外です。皇帝は120人、諸王・君主・民政官・軍備官は8人、郡公・侯は6人、太守は4人、五職専任は3人までです。')+'</p><p>'+
   t('君主同輩宗室及直接結義的兄弟姊妹為 8 人。親生子與過繼子同等，往下三代依次為 6、4、2 人。','君主と同世代の一門・君主と直接義兄弟の契りを結んだ者は8人です。実子と養子を同等に扱い、子、孫、ひ孫は順に6人、4人、2人です。')+'</p><p>'+
   t('父親或養父去世後，兒子承襲其名額，至多 8 人。天子 120 人僅隨帝位。與現職、爵位、輩分及經驗相比取最高值，不累加。降職不解除已有婚姻。','父や養父の死後、息子は最大8人の枠を継承します。120人の枠は皇位に伴います。官職・爵位・世代・経験・継承枠のうち最大値を適用し、降任しても婚姻は維持されます。')+'</p><p>'+
   t('在仕武將依經驗分八級。經驗達 0、1,000、2,000、3,500、5,000、7,500、10,000、15,000 時，名額依次為 1 至 8 人。普通文吏無官職及未入仕者不可納妾。','仕官武将の枠は経験に応じて1人から8人まで増えます。各段階の下限は順に0、1,000、2,000、3,500、5,000、7,500、10,000、15,000です。無役の一般文吏と未仕官者は側室を迎えられません。')+'</p><p>'+
   t('生育機率（遊戲設定）','妊娠・出産の確率（ゲーム設定）')+'</p>'+
   '<table class="fertility-rates"><thead><tr><th>'+t('受孕年齡','妊娠時の年齢')+'</th><th>'+
   t('每月基礎受孕率','月ごとの基本懐妊率')+'</th><th>'+t('整次妊娠流產率','妊娠1回あたりの流産率')+
   '</th></tr></thead><tbody>'+rates+'</tbody></table><p>'+
   (book.marriage_bond?t('親善度會調整每月受孕率。','親密度によって毎月の懐妊率が変わります。'):'')+
   t(`自婚配當月起判定。每胎按受孕年齡只判定一次流產，按下表分配至第 20 至 140 天，在對應區間末旬結算。流產後次月可再受孕。孕期 280 天（${book.interval} 旬），產後滿兩個月（${book.recovery} 旬）才可再受孕。無生育年齡上限。`,
    `婚姻月から判定します。流産は妊娠時の年齢に基づいて妊娠ごとに一度だけ判定します。下表の割合で妊娠20～140日の期間に振り分け、該当期間の末に処理します。流産の翌月から再び妊娠できます。妊娠期間は280日（${book.interval}旬）です。出産から2か月（${book.recovery}旬）後に再び妊娠できます。出産年齢に上限はありません。`)+'</p>'+
   '<table class="fertility-rates" data-loss-windows><thead><tr><th>'+t('孕期天數','妊娠日数')+'</th><th>'+
    t('占全部流產比例','全流産に占める割合')+'</th></tr></thead><tbody>'+windows+'</tbody></table><p>'+
   (book.marriage_bond?t(`每名子女出生，夫妻親善 +${book.birth_affinity}。`,`子が生まれるごとに夫婦の親密度が${book.birth_affinity}上がります。`):'')+
   t(`君主的正妻或側室每生一名子女，生母忠誠 +${book.consort_loyalty}。多胞胎按人數計算，上限 100。未入仕者於入仕時補計。`,
    `君主の正室・側室は子1人につき忠誠が${book.consort_loyalty}上がります。多胎の場合は人数分を加算し、上限は100です。未仕官の母は仕官時に反映されます。`)+'</p><p>'+
   t('每次分娩有 1/','出産ごとに1/')+book.multiple_denominator+t(' 的機會多一名孩子，每多一人再按相同機率判定。','の確率で子が1人増え、同じ確率で次の子を判定します。')+'</p></details>';
 }
 const matchStats=['leadership','martial_strength','intellect','politics','virtue'];
 const matchTitles=['統','武','知','政','魅'];
 function matchValues(game,p){
  const profile=game.officers[p.key]?.profile??p.profile;
  return matchStats.map(k=>profile?.[k]??(k==='leadership'&&profile?50:null));
 }
 // Match households.abilities: 100 aptitude outcomes × 17 independent offsets.
 // Keep the numerator for sorting. Round only the displayed expectation.
 const talentOutcomes=1700;
 function expectedTalent(x,y){
  const hi=Math.max(x??50,y??50),lo=Math.min(x??50,y??50);
  const strong=hi<85?0:lo>=85?95:80;
  const high=Math.floor((4*hi+lo+2)/5),normal=Math.floor((hi+lo+1)/2);
  let sum=0;
  for(let d=-8;d<=8;d++){
   sum+=strong*Math.max(80,Math.min(100,high+d))+
       (100-strong)*Math.max(1,Math.min(100,normal+d));
  }
  return sum;
 }
 function historicalPartners(data){
  const index=new Map();
  if(!data)return index;
  function add(a,b,start){
   if(!index.has(a))index.set(a,new Map());
   index.get(a).set(b,start);
  }
  for(const [kind,i,j,source,,start] of data.edges){
   if(kind!=='w'||source==='L')continue;
   const a=data.people[i][0],b=data.people[j][0];
   add(a,b,start);add(b,a,start);
  }
  return index;
 }
 function comparePartners(a,b){
  if(a.spouse!==b.spouse)return a.spouse?-1:1;
  // Entry into the household, including as a concubine, precedes later promotions.
  if(a.spouse&&a.start!==b.start)return (a.start??Infinity)-(b.start??Infinity);
  return b.total-a.total||b.bond-a.bond||a.ageGap-b.ageGap;
 }
 const estimated=n=>(n/talentOutcomes).toFixed(1);
 function matchPicker(t,name,social){
  const first=name==='first',title=first?t('我方人選','自勢力の候補'):t('婚配對象','相手の候補');
  const search=t('姓名、城池或勢力','名前・都市・勢力');
  const sort=[['',first?t('本城優先','現在の都市順'):t('史實配偶優先','史実の配偶者優先')],['age',t('年齡 ↑','年齢 ↑')],
   ...[t('統率','統率'),t('武力','武力'),t('智力','知力'),t('政治','政治'),t('魅力','魅力')].map((label,i)=>[String(i),label+' ↓'])];
  if(!first&&social)sort.push(['bond',t('親善 ↓','親密度 ↓')]);
  return '<div class="match-picker" data-match-list="'+name+'"'+(first?'':' data-partners')+(!first&&social?' data-affinity':'')+'>'+
   '<div class="match-bar"><strong>'+title+' <span data-count></span></strong>'+
    '<input type="search" aria-label="'+title+' · '+search+'" placeholder="'+search+'">'+
    '<select aria-label="'+title+' · '+t('排序','並び順')+'">'+options(sort)+'</select></div>'+
   '<div class="match-scroll"><div class="match-line match-head"><span>'+t('人物 · 所在','人物・所在')+'</span>'+
   [t('歲','歳'),...matchTitles,...(!first&&social?[t('親善','親密')]:[])].map(k=>'<span>'+k+'</span>').join('')+'</div>'+
   '<div data-matches></div></div><select name="'+name+'" aria-label="'+title+'"></select></div>';
 }
 // Keep the native quick selector and the comparison list on the same keys.
 // Filtering and sorting are local to the current view and never post orders.
 function bindPicker(ctx,host,select){
  const {game,t}=ctx,box=select.closest('.match-picker'),social=ctx.catalog.council.families.social;
  const search=box.querySelector('input'),sort=box.querySelector('select'),body=box.querySelector('[data-matches]');
  const partner=select.name==='second',showBond=partner&&!!social;
  let rows=[],items=[],selected;
  function sync(){
   selected?.setAttribute('aria-pressed','false');
   selected=body.children[select.selectedIndex];
   if(!selected)return;
   selected.setAttribute('aria-pressed','true');
   const scroll=body.parentElement,offset=selected.offsetTop;
   const head=scroll.firstElementChild.offsetHeight;
   if(offset<scroll.scrollTop+head)scroll.scrollTop=offset-head;
   else if(offset+selected.offsetHeight>scroll.scrollTop+scroll.clientHeight)
    scroll.scrollTop=offset+selected.offsetHeight-scroll.clientHeight;
  }
  function render(){
   const previous=select.value,query=search.value.trim().toLowerCase(),key=sort.value;
   items=rows.filter(row=>row.search.includes(query));
   if(key)items.sort((a,b)=>key==='age'?a.p.age-b.p.age:key==='bond'?b.bond-a.bond:(b.values[key]??-1)-(a.values[key]??-1));
   box.querySelector('[data-count]').textContent=query?items.length+'/'+rows.length:items.length;
   select.innerHTML=options(items.map(r=>[r.p.key,r.description]));
   select.hidden=!items.length;
   if(items.some(r=>String(r.p.key)===previous))select.value=previous;
   body.innerHTML=items.map(({p,name,place,values,bond,description,forecast,spouse})=>
    '<button type="button" class="match-line" data-pick="'+escape(p.key)+'" aria-pressed="false" title="'+escape(description)+'">'+
    '<span><b>'+escape(name)+'</b> <small>'+(p.female?'女':'男')+' · '+escape(place)+'</small>'+
    (partner?'<small class="match-forecast"'+(spouse?' data-historical':'')+'>'+escape(forecast)+'</small>':'')+'</span>'+
    [p.age,...values,...(showBond?[bond]:[])].map(v=>'<span>'+escape(v??'—')+'</span>').join('')+'</button>').join('')||
     '<p>'+t('沒有符合條件的人選','該当する候補がいません')+'</p>';
   return previous!==select.value;
  }
  body.onclick=e=>{
   const row=e.target.closest('[data-pick]');
   if(!row||row.dataset.pick===select.value)return;
   select.value=row.dataset.pick;select.onchange();
  };
  search.oninput=sort.onchange=()=>{
   if(render())select.onchange();else sync();
   // Show the highest-ranked matches without changing a still valid selection.
   body.parentElement.scrollTop=0;
  };
  return {sync,current:()=>items[select.selectedIndex],set(list,person,saved){
   search.value='';
   if(partner){
    // A different initiator must not keep a lower-ranked previous partner.
    sort.value='';select.selectedIndex=-1;body.parentElement.scrollTop=0;
   }
   const ownName=ctx.faction(game.player);
   const parents=person&&matchValues(game,person);
   const spouses=person&&(ctx.spouseIndex??=historicalPartners(root.GameLineageData)).get(person.identity);
   rows=list.map(p=>{
    const name=familyName(p),place=(p.owner===game.player?'':ctx.faction(p.owner)+' · ')+ctx.city(p.city);
    const bond=50+(person?.bonds?.[p.key]??0);
    const description=describePerson(ctx,p)+(showBond?t(' · 親善 ',' · 親密度 ')+bond:'');
    const values=matchValues(game,p);
    const row={p,name,place,values,bond,description,search:[name,p.name,place,p.owner===game.player?ownName:''].join(' ').toLowerCase()};
    if(partner){
     row.spouse=!!spouses?.has(p.identity);
     row.start=spouses?.get(p.identity);
     row.ageGap=Math.abs(p.age-person.age);
     row.projected=values.map((v,i)=>expectedTalent(parents[i],v));
     row.total=row.projected.reduce((sum,n)=>sum+n,0);
     const year=Math.floor(row.start/100);
     const date=row.start?t(' 約'+year+'年',' '+year+'年頃'):'';
     row.forecast=(row.spouse?t('史實配偶','史実の配偶者')+date+'\n':'')+t('子女五維約 ','子の予想合計 ')+estimated(row.total);
     row.description+=' · '+row.forecast.replace('\n',' · ');
     row.search+=' '+row.forecast;
    }
    return row;
   });
   if(partner)rows.sort(comparePartners);
   if(saved){
    search.value=saved.search;
    chooseOption(sort,saved.sort);
   }
   render();
   if(saved&&items.length&&!chooseOption(select,saved.value)){
    // Keep the next eligible person at the same sorted position.
    select.selectedIndex=Math.max(0,Math.min(saved.index,items.length-1));
   }
  }};
 }
 panels.family={
  title:['家族','家族'],
  render(ctx){
   const {catalog,t,city,id,game}=ctx,book=catalog.council.families;
   if(!book)return '<p>'+t('此存檔未記錄家族婚育。','このセーブには婚姻・出産記録がありません。')+'</p>';
   const own=ownMatches(ctx);
   const seats=Object.entries(game.cities).filter(([,c])=>c.owner===game.player).map(([k,c])=>[k,city(k)+' · '+c.gold+' 金']);
   return '<h3>'+t('本勢力婚配','自勢力の縁組')+'</h3>'+
    marriageAdvice(book.proposals,t,city)+familyRules(t,book)+
    (own.length?'<fieldset class="family-arrange">'+
     field(t('名分','区分'),select('union',[
      ...(own.some(p=>!p.wife)?[['primary',t('婚配','縁組')]]:[]),
      ...(own.some(p=>p.wife)?[['secondary',t('納妾','側室を迎える')]]:[])]))+
     field(t('方式','方法'),select('method',[['internal',t('本勢力配婚 · 40 金','勢力内の縁組・40 金')],['treaty',t('外交聯姻 · 100 金','外交婚・100 金')],['recruit',t('聯姻收編降將 · 100 金','婚姻で降将を迎える・100 金')],['seek',t('隨機招親 · 120 金','配偶者探し・120 金')]],ctx.diplomatic?'treaty':'internal'))+
     '<div class="match-columns">'+matchPicker(t,'first',book.social)+matchPicker(t,'second',book.social)+'</div>'+
     '<div data-family-seat></div><div data-family-hint></div>'+
     '<div data-family-preview></div><div data-negotiation hidden></div>'+button('marry',t('確認婚配 · 命令書 1','縁組を決定・命令書 1'))+'</fieldset>':
     '<p>'+t('本勢力暫無合適人選。','自勢力に該当する候補がいません。')+'</p>')+familyAway(ctx)+
    '<p>'+t('男滿 15 歲、女滿 13 歲可婚配。女性武將滿 13 歲登場，子女出生即登記。滿 15 歲方可入仕。','男性は15歳、女性は13歳から縁組できます。女性武将は13歳で登場し、子は誕生時に家系図に載ります。仕官は15歳からです。')+'</p>'+
    '<p>'+t('現時新文吏女性機率','新規文吏の女性確率')+' '+book.rate+'% · '+t('子女隨父姓。','子は父の姓を継ぎます。')+'</p>'+
    civicFamily(ctx)+socialPanel(ctx,book)+
    '<h3>'+t('家譜 · 出生五維與家系來源','家系図・生来の能力と出自')+'</h3>'+
    (book.families.length?'<p>'+t('各項異動耗命令書 1。正妻空缺時可扶正。婚姻解除後保留家譜、血緣與繼承資格，未入仕子女隨父家，已入仕者留任。','変更ごとに命令書1枚。正妻がいない場合は側室を正妻にできます。離婚後も家系、血縁、相続資格は変わらず、未仕官の子は父方に残ります。仕官済みの子は留任します。')+'</p>':'')+
    (book.families.some(row=>Object.keys(row.changes||{}).length)?field(t('家族異動支出城池','家族変更の費用負担都市'),select('change-city',seats,id)):'')+
    (familyRows(ctx,book)||'<p>'+t('尚無婚姻紀錄。','婚姻の記録はありません。')+'</p>');
  },
  bind(ctx,host,draft){
   bindSocial(ctx,host);
   for(const [name,value] of draft?.fields||[]){
    const el=host.querySelector('[name='+name+']');
    if(el&&el.value!==value&&chooseOption(el,value))el.onchange?.();
   }
   const payer=host.querySelector('[name=change-city]');
   if(payer){
    payer.onchange=()=>{
     const gold=ctx.game.cities[payer.value].gold;
     for(const el of host.querySelectorAll('[data-order=family_change]')){
      el.disabled=gold<Number(el.dataset.fee);
      el.querySelector('span').hidden=!el.disabled;
     }
    };
    payer.onchange();
   }
   const first=host.querySelector('[name=first]');
   if(!first)return;
   const {t,game,catalog}=ctx,union=host.querySelector('[name=union]');
   const second=host.querySelector('[name=second]'),method=host.querySelector('[name=method]');
   const own=ownMatches(ctx);
   ctx.matches??=new Map(catalog.council.families.candidates.map(p=>[String(p.key),p]));
   const lookup=value=>ctx.matches.get(value);
   const initiators=bindPicker(ctx,host,first),partners=bindPicker(ctx,host,second);
   function preview(){
    partners.sync();
    const a=lookup(first.value),b=lookup(second.value),book=catalog.council.families;
    const pair=[a,b].filter(Boolean);
    const seat=host.querySelector('[data-family-seat]');
    const cost=method.value==='seek'?120:method.value==='internal'?40:book.negotiation.fee;
    const charge=a&&root.GameExchange.weddingCost(book.negotiation.land[a.city],cost,book.negotiation);
    const poor=charge?.poor;
    seat.textContent=a?t('支出城池 ','費用負担都市 ')+ctx.city(a.city)+' · '+game.cities[a.city].gold+' 金 · '+
     book.negotiation.land[a.city].grain+t(' 可用糧　費用 ',' 使用可能兵糧　費用 ')+charge.text+
     (poor?t('（金糧不足）','（金・兵糧不足）'):''):'';
    host.querySelector('[data-family-preview]').innerHTML=pair.map(p=>{
     const o=game.officers[p.key],values=matchValues(game,p);
     const picture=(o?root.GamePortraits?.html(o.person_id,p.name):root.GamePortraits?.civilHtml(p.portrait,p.name))||'';
     return '<div class="family-child">'+picture+'<div>'+escape(familyName(p))+' · '+p.age+t('歲','歳')+' · '+escape(ctx.city(p.city))+consortCount(t,p)+'<br>'+matchTitles.map((k,i)=>'<span class="match-stat">'+k+' '+(values[i]??'—')+'</span>').join('　')+'</div></div>';
    }).join('');
    const choice=partners.current();
    if(b&&choice){
     const report=document.createElement('div');
     report.className='child-forecast';
     report.textContent=t('子女五維預估合計 ','子の能力合計予測 ')+estimated(choice.total)+'　'+
      matchTitles.map((key,i)=>key+'\u00a0'+estimated(choice.projected[i])).join('　')+
      t('　出生時依雙方當時能力另行抽取。','　出生時の両親の能力に基づき抽選します。');
     host.querySelector('[data-family-preview]').append(report);
    }
    const submit=host.querySelector('[data-order=marry]'),hint=host.querySelector('[data-family-hint]');
    submit.textContent=union.value==='secondary'?t('確認納妾 · 命令書 1','側室を迎える・命令書 1'):t('確認婚配 · 命令書 1','縁組を決定・命令書 1');
    host.querySelector('[data-negotiation]').hidden=true;
    submit.disabled=!a||poor||(!b&&method.value!=='seek');
    if(!a||(!b&&method.value==='internal')){
     hint.textContent=t('無合適人選，請調整篩選條件、名分或方式。','対象者がいません。絞り込み、区分または方法を変えてください。');
     return;
    }
    if(['treaty','recruit'].includes(method.value)){
     hint.textContent=method.value==='recruit'?t('本家與我方俘虜或亡國在野的單身降將成婚。降將須滿 15 歲，每次一人。','一族と、捕虜または滅亡勢力の在野武将のうち15歳以上で現在独身の一人が縁組します。'):
      t('限君主及宗室，含與現任君主直接結義的本勢力武將。離異、喪偶或已有子女均可再婚。已有正妻的君主可按名額納妾。未入仕者滿 15 歲方可入仕。交戰中或已有聯姻的勢力不可再談。','君主と一族に加え、現君主と義兄弟の契りを結んだ自勢力の武将も対象です。離縁・死別後は子がいても再婚できます。正妻がいる君主は上限まで側室を迎えられます。仕官は15歳から。交戦中・縁組中の勢力は対象外です。');
     if(b){
      submit.textContent=a.wife||b.wife?t('確認側室聯姻 · 命令書 1','側室の縁組を決定・命令書 1'):t('確認聯姻 · 命令書 1','縁組を決定・命令書 1');
      negotiationPanel(ctx,host,a,b);
     }
     else{
      hint.textContent+=t(' 暫無合適組合。',' 対象の組み合わせがありません。');
     }
    }else if(b&&book.social){
     const n=50+(a.bonds?.[b.key]??0),gap=book.marriage_bond-n;
     submit.disabled=poor||gap>0;
     hint.textContent=t('親善 ','親密度 ')+n+' / '+book.marriage_bond+
      (gap>0?t(' · 還差 ',' · あと ')+gap+t(' 分',' 点'):'');
    }
   }
   function refresh(){
    initiators.sync();
    const seek=method.value==='seek';
    const person=lookup(first.value),list=seek||!person?[]:partnerChoices(ctx,person,method.value);
    host.querySelector('[data-partners]').hidden=seek;
    partners.set(list,person,draft?.lists.second);
    host.querySelector('[data-family-hint]').textContent=seek?t('本地招親，女性 13～15 歲、男性 15 歲，能力按地方文吏生成。滿 15 歲入仕後佔一個名額並領薪。','地元で女性は13～15歳、男性は15歳の相手を探します。能力は地方文吏と同じ基準です。15歳以降、仕官時に定員一名分と俸給が必要です。'):
     '';
    preview();
   }
   function people(){
    const foreign=['treaty','recruit'].includes(method.value);
    const list=own.filter(p=>p.wife===(union.value==='secondary')&&(!foreign||p.dynasty));
    initiators.set(list,null,draft?.lists.first);
    refresh();
   }
   union.onchange=()=>{
    const unavailable=union.value==='secondary'&&!own.some(p=>p.wife&&p.ruler&&p.dynasty);
    for(const k of ['treaty','recruit'])method.querySelector('[value='+k+']').disabled=unavailable;
    if(unavailable&&['treaty','recruit'].includes(method.value))method.value='internal';
    people();
   };
   if(ctx.diplomatic&&!own.some(p=>p.dynasty&&!p.wife)&&own.some(p=>p.dynasty&&p.wife))union.value='secondary';
   first.onchange=refresh;method.onchange=people;second.onchange=preview;
   if(draft){
    chooseOption(union,draft.union);
    chooseOption(method,draft.method);
   }
   union.onchange();
   draft=null; // A manual change of initiator starts a new partner ranking.
  },
  order(ctx,key,host,el){
   if(key==='bond_action'){
    const city=input(host,'bond-city'),ids=ctx.catalog.council.families.social.cities[city].ids;
    const pick=field=>ids.find(k=>String(k)===input(host,field));
    return {action:key,city,op:el.dataset.op,first:pick('bond-a'),second:pick('bond-b')};
   }
   if(key==='family_change')return {action:key,city:input(host,'change-city'),pair:Number(el.dataset.pair),op:el.dataset.op};
   const find=field=>ctx.matches.get(input(host,field));
   const a=find('first'),b=input(host,'method')==='seek'?null:find('second');
   if(!a||b===undefined)return;
   return {action:'marry',city:a.city,first:a.key,second:b?.key??null,...(a.wife||b?.wife?{secondary:true}:{}),
    ...(['treaty','recruit'].includes(input(host,'method'))?{offer:readOffer(host)}:{})};
  }
 };
 panels.district={
  title:['軍團','軍団'],
  render({id,game,t,name,city,catalog,front,report}) {
   const all=game.extension.strategy_council?.districts||{}, d=all[id];
   const occupied=new Map(Object.entries(all).flatMap(([seat,row])=>row.members.map(k=>[k,seat])));
   const cities=Object.values(game.cities).filter(c=>c.owner===game.player);
   const seat=occupied.get(id);
   if(seat&&seat!==id)return '<p>'+t('隸屬軍團，請至治所調整','所属軍団の本拠で変更')+' · '+escape(city(seat))+'</p>';
   const list=catalog?.council?.industry?.cities?.[id]?.commanders;
   const actors=(list??game.cities[id].roster.officer_ids.filter(Number.isInteger)).map(i=>[i,name(i)]);
   const goals=front.military.rivals.map(k=>[k,city(k)]);
   const kinds=Object.entries(policies).filter(([k])=>k!=='attack'||goals.length).map(([k,v])=>[k,k==='industry'&&game.extension.city_revenue?t('民市售餘貨','市で余剰品を販売'):t(...v)]);
   return '<h3>'+escape(city(id))+' · '+t('軍團本營','軍団本拠')+'</h3>'+
    '<p>'+t('每旬最多使用一本命令書。守備優先補最低守軍，調糧由高至低，出征從本營發兵。','毎旬命令書一枚まで。守備兵の少ない都市を補充し、備蓄の多い都市から輸送。本拠から出陣。')+'</p>'+
    (list?commandHint(t):'')+field(t('都督','都督'),select('leader',actors,d?.leader))+field(t('授權','委任'),select('policy',kinds,d?.policy))+
    field(t('留糧','確保糧'),number('grain',d?.grain??5000,999999))+field(t('守備底線','守備兵下限'),number('reserve',d?.reserve??500,99999))+
    (goals.length?field(t('出征目標','攻略目標'),select('objective',goals,d?.objective)):'')+
    '<fieldset><legend>'+t('轄區','管轄')+'</legend>'+cities.map(c=>'<label><input type="checkbox" name="member" value="'+escape(c.id)+'" '+
      (c.id===id||d?.members.includes(c.id)?'checked ':'')+(c.id===id||occupied.has(c.id)&&occupied.get(c.id)!==id?'disabled':'')+'>'+
      escape(city(c.id))+' · '+(c.reserves+report.get(c.id).military.active)+' / '+c.grain+'</label>').join('')+'</fieldset>'+
    '<small>'+t('城名後為守軍與現糧，灰色為本營或其他軍團。','都市名の横は守備兵と備蓄。灰色は本拠または他軍団。')+'</small>'+
    (actors.length?button('district',t('確認委任','委任する')):'')+(d?button('disband',t('解除委任','委任解除')):'');
  },
  order(ctx,action,host){
   if(action==='disband')return {action};
   const policy=input(host,'policy');
   return {action,policy,leader:commandRef(input(host,'leader')),grain:+input(host,'grain'),reserve:+input(host,'reserve'),
     objective:policy==='attack'?input(host,'objective'):'',members:[...host.querySelectorAll('[name=member]:checked')].map(el=>el.value)};
  }
 };

 Object.assign(messages,{ally_sent:['盟軍出發，撥糧','援軍出陣・支給糧'],joint:['兩軍出發，約定旬','両軍出陣・会戦旬'],
  delayed:['路線、守備或軍需不足，約定旬','経路・守備・軍需不足、予定旬'],lapsed:['會師逾期','合流期限切れ']});
 panels.allies={
  title:['會師','共闘'],
  render({game,catalog,t,city,id,name,faction}){
   const p=game.extension.strategy_council?.pacts?.[game.player];
   const notice='<p>'+t('締約用一本命令書，兩軍出發時各用一本。盟軍出發才撥糧。單方已出兵後取消或逾期，感情減五。','締約に命令書一枚。出陣は各軍一枚。援軍出発時のみ糧を支給。一方の出陣後に取消・期限切れで感情−5。')+'</p>';
   if(p)return '<h3>'+escape(city(p.home))+' ＋ '+escape(city(p.base))+' → '+escape(city(p.target))+'</h3><p>'+
    t('約定旬','会戦旬')+' #'+p.due+' · '+escape(name(p.actor))+' · '+p.grant+t(' 糧',' 糧')+'</p>'+
    '<p>'+t('本軍','自軍')+' '+(p.sent?'#'+p.sent:t('集結中','集結中'))+' · '+escape(faction(p.ally))+' '+(p.joined?'#'+p.joined:t('集結中','集結中'))+'</p>'+
    (id===p.home?(!p.joined&&!p.sent&&p.due<p.start+12?button('postpone',t('延後一旬','一旬延期')):'')+button('cancel',t('取消會師','中止')):
     '<p>'+t('請至集結城變更約定。','本拠で約定を変更できます。')+'</p>')+notice;
   const offers=catalog.council.joint;
   if(!offers[id])return '<p>'+t('需有感情至少 50 的盟友，兩軍均與同一敵城相鄰且可開戰。','感情50以上の同盟国と同じ敵都市に隣接し、両軍が交戦可能な場合に選べます。')+'</p>'+
    '<p>'+t('可用集結城','集結可能な都市')+' · '+escape(Object.keys(offers).map(city).join('、')||'—')+'</p>';
   const actors=game.cities[id].roster.officer_ids.filter(i=>Number.isInteger(i)&&game.officers[i].troops>0).map(i=>[i,name(i)+' · '+game.officers[i].troops]);
   return '<h3>'+escape(city(id))+' · 第'+game.turn+'旬</h3>'+
     field(t('盟軍與目標','同盟軍と目標'),select('plan',offers[id].map(([target,base])=>[target+'|'+base,faction(game.cities[base].owner)+' · '+city(base)+' → '+city(target)])))+
     field(t('我方出戰','出陣武将'),select('actor',actors))+field(t('幾旬後會師','合流までの旬数'),number('turns',3,12))+
     field(t('盟軍糧餉','援軍への糧'),number('grant',0,Math.min(5000,Math.floor(game.cities[id].grain/4))))+
     (actors.length?button('agree',t('約定夾攻','挟撃を約す')):'')+notice;
  },
  order(ctx,action,host){
   if(action!=='agree')return {action};
   const [target,base]=input(host,'plan').split('|');
   return {action,target,base,actor:+input(host,'actor'),turns:+input(host,'turns'),grant:+input(host,'grant')};
  }
 };

 Object.assign(messages,{hold:['固守完成，統治度提升','防衛完了・統治上昇'],restore:['復興完成，產業提升','復興完了・産業上昇'],failed:['後續任務中止','任務失敗']});
 const phases={future:['尚未到期','未到来'],past:['已過期','期限切れ'],blocked:['條件未齊','条件不足'],ready:['可抉擇','選択可能'],other:['他勢力決定','他勢力が決定'],
  record:['依循史勢','史実通り'],diverge:['已改寫','分岐済み'],active:['執行中','実行中'],complete:['已完成','達成'],failed:['已中止','中止']};
 const month=n=>Math.floor(n/12)+'/'+(n%12+1);
 Object.assign(messages,{public_complete:['工程竣工','工事完成'],cleared:['新田開墾完成（km²）','新田開墾完了（km²）'],
  upkeep:['水利歲修支出（金）','水利維持費（金）'],neglected:['水利失修，剩餘效能（%）','水利の荒廃・残存効率（%）'],
  maoniu:['旄牛道復通，可經漢嘉通越巂','旄牛道再開、漢嘉経由で越巂へ'],
  post_empty:['關隘斷糧，防禦與關稅暫停','関所の糧食不足。防御と徴税停止'],
  restored_water:['水利修復支出（金）','水利復旧費（金）']});
 const impediments={busy:['本城另有工程','別の工事が進行中'],people:['無可調人力','人手不足'],full:['已達上限','上限到達'],
  gold:['金不足','資金不足'],grain:['糧不足','食糧不足'],book:['缺命令書','命令書不足']};
 const workStatus={future:['未到期','未到来'],ready:['可議修','計画可能'],active:['施工中','工事中'],complete:['已竣工','完成']};
 function waterEffect(w,t){
  const {crop,flood,drought,area}=w||{};
  return [crop&&t('耕地單產','耕地単収')+' +'+crop+'%',area&&t('可墾上限','開墾上限')+' +'+area+'%',
   flood&&t('水災風險','洪水リスク')+' −'+flood+'%',drought&&t('旱災風險','干ばつリスク')+' −'+drought+'%'].filter(Boolean).join(' · ');
 }
 function workEffect(r,t,survey=false){
  const n=r.gain;
  if(r.effect==='land'){
   return [n?t('耕地整備','耕地整備')+' +'+n:t('整備已達上限','整備上限に到達'),waterEffect(r.water,t),
    ['chishan','lianhu'].includes(r.key)&&t('實載時破崗瀆運力 +5 個百分點','実載制では破岡瀆の輸送力 +5ポイント')].filter(Boolean).join(' · ');
  }
  if(r.effect==='river')return t('實載時江州經涪陵至永安兩向河運力','実載制では江州・涪陵・永安間の往復の河川輸送力')+' +'+n+t(' 個百分點','ポイント');
  if(r.effect==='fort')return t('守軍初始士氣','守備側の初期士気')+' +'+n+t('，城門耐久 +2（同城不疊加）','、城門耐久 +2（同一都市で重複なし）');
  if(r.effect==='road'){
   const dest={repair:['扶風','扶風'],jinniu:['葭萌、梓潼','葭萌・梓潼'],chencangroad:['武都','武都'],baoxie:['扶風','扶風'],ziwu:['京兆','京兆'],tangluo:survey?['京兆（儻駱道）','京兆（儻駱道）']:['扶風、京兆','扶風・京兆']}[r.key];
   return t('漢中出擊至','漢中からの出撃先 ')+t(...dest)+t('士氣','・士気')+' +'+Math.floor(n/2)+
    t('，啟用實載時兩向山路運力','、実載制では往復の山道輸送力')+' +'+n+t(' 個百分點','ポイント');
  }
  return t('統治度','統治')+' +'+n+(r.effect==='store'?t('，啟用官倉時倉容','、官倉制では容量')+' +'+r.storage+'%':'');
 }
 panels.posts={
  title:['關隘','関所'],
  render({catalog,id,t}){
   const rows=catalog.council.road_posts[id];
   return '<p>'+t('每令用命令書 1。駐軍從本城預備兵調出，有糧時沿本段守城士氣 +3。斷路影響雙方，搶修只解除本站封鎖。','各命令に命令書1。予備兵を駐屯させ、糧食があれば当区間の守備士気 +3。封鎖は双方に及び、復旧は当所のみ。')+'</p>'+
    rows.map(r=>{
     const send=(op,label)=>button(r.key+':'+op,label);
     const need=Math.max(0,r.load-r.grain);
     return '<fieldset><legend>'+escape(r.name)+' · '+escape(r.title)+'</legend><p>'+
      t('駐軍 ','駐屯 ')+r.guard+t(' 人　存糧 ',' 人　兵糧 ')+r.grain+' / '+r.limit+
      (r.guard?t('　旬耗 ','　旬消費 ')+r.burn:'')+
      (r.closed?t('　封鎖剩 ','　封鎖残り ')+r.closed+t(' 旬',' 旬'):'')+'</p>'+
      (!r.guard?send('guard',t('駐兵 100 · 20 金 · ','駐屯 100・金 20・')+need+t(' 糧',' 糧')):!r.closed?send('withdraw',t('撤回 100 人','撤退 100 人')):'')+
      (r.grain<r.limit?send('store',t('運入 ','搬入 ')+Math.min(r.load,r.limit-r.grain)):'')+
      (r.grain&&!r.closed?send('ship',t('調回本城','都市へ返送')):'')+
      (r.closed?send('repair',t('搶修 · 50 金','復旧・金 50')):r.guard&&r.grain>=r.burn*3?send('cut',t('斷路 3 旬 · 30 金','封鎖 3 旬・金 30')):'')+
      (r.guard&&r.grain?send('toll',r.toll?t('停止收稅','徴税停止'):t('徵商隊運費一成','輸送費の一割を徴収')):'')+'</fieldset>';
    }).join('');
  },
  order(ctx,key){
   const [post,operation]=key.split(':');
   return {action:'road_post',post,operation};
  }
 };
 panels.construction={
  title:['工程','工事'],
  render({catalog,game,id,t,city}){
   const all=catalog.council.construction, home=game.cities[id];
   const num=x=>x.toLocaleString('en-US');
   const local=all.filter(r=>r.city===id);
   const unit=t('旬','旬');
   const affected=all.filter(r=>r.city!==id&&r.phase==='complete'&&r.irrigation?.reaches[id]);
   function maintenance(r,here){
    const i=r.irrigation;
    if(!i)return '';
    const q=i.quote, complete=r.phase==='complete';
    const cost=a=>num(a.hands)+t(' 人 · 木材 ',' 人・木材 ')+a.timber+t(' · 工具 ','・工具 ')+a.tools+
     t(' · 工費 ','・作業費 ')+a.fee+' 金';
    const reaches=Object.entries(i.reaches).filter(([k])=>complete||k!==r.city)
     .map(([k,w])=>'<br>'+escape(city(k))+'　'+(waterEffect(w,t)||t('暫停受益','効果停止'))).join('');
    const upkeep='<p>'+t('每年歲修','毎年の保守')+' · '+cost(i.annual)+'</p>';
    const status=complete?'<strong>'+t('現有效能','現在の効力')+' '+i.condition+'%</strong>':t('鄰城受益','周辺都市への効果');
    const due=i.due&&!i.paid?'<p>'+t('下次歲修','次回の保守')+' #'+i.due+(q?' · '+num(q.gold)+t(' 金（含補購）',' 金（調達費込み）')+
     (i.condition<100?'<br>'+t('修復所需','復旧費用')+' · '+cost(q):''):'')+'</p>':'';
    const note=i.paid?'<p>'+t('修復已付','復旧費支払済み')+' '+num(i.paid)+' 金 · '+t('待人力到位','人手待ち')+'</p>':
     !here||i.can_repair==null?'':i.can_repair?button('repair:'+r.key,t('立即安排修復 · 令 1','復旧手配・命令書 1')):
     '<p>'+t('修復須備足工役、金錢、俸給及命令書。','復旧には労力・資金・俸給の留保・命令書が必要です。')+'</p>';
    return '<div data-water-care>'+(complete||reaches?'<p>'+status+reaches+'</p>':'')+upkeep+due+note+'</div>';
   }
   function entry(r){
    const here=r.city===id, open=here&&r.phase==='ready'&&!r.blocks?.length;
    const live=r.phase==='active', finished=r.phase==='complete';
    const use=r.used||{}, m={...r.materials};
    m.timber-=r.reused||0;
    const path='assets/event-scenes/works-'+r.key+'.webp';
    const salvage=r.key!=='taichu'?'':'<p>'+(r.reused?
     t('武昌舊材抵用 10 批，已扣除。','武昌の旧材10組を差し引き済み。'):
     t('同領武昌、蘄春、廬江、丹陽且沿途通航時，可抵木材 10 批。','着工時、武昌・蘄春・廬江・丹陽を領有し江路が通じていれば旧材10組を使用。'))+'</p>';
    const batches=[['timber','木材','木材'],['iron','鐵','鉄'],['tools','工具','工具']].map(([g,a,b])=>
     t(a,b)+' '+m[g]+(r.used?' ('+(use[g]||0)+' / '+(m[g]-(use[g]||0))+')':'')).join('　');
    const label=(r.optional?t('推演 · ','想定・'):'')+t(...workStatus[r.phase]);
    const time=r.hands?Math.ceil(r.left/r.hands):0;
    const timing=r.hands===undefined||finished?'':'<p>'+t('本旬可用','今旬の動員')+' '+num(r.hands)+' '+t('人','人')+
     (time?t(' · 依現有人力尚需 ','・現状で残り ')+time+unit:t(' · 等候復工','・再開待ち'))+'</p>';
    const progress=live?'<p>'+t('已投入','作業済み')+' '+num((r.crew*r.turns-r.left)*10)+' / '+num(r.crew*r.turns*10)+t(' 人日',' 人日')+'</p>':
     finished?'<p>'+t('第','第')+r.finish+t('旬竣工','旬完成')+'</p>':'';
    return '<details class="work-entry" data-project="'+r.key+'" '+(here&&(live||open||r.phase==='ready'&&local.length===1)?'open':'')+'><summary>'+
     (here?'':escape(city(r.city))+' · ')+escape(t(...r.title))+' · '+label+' · '+r.date.join('/')+'</summary>'+
     '<img width="2172" height="724" loading="lazy" alt="'+escape(t(...r.title))+'" src="'+escape(globalThis.GamePaths?.asset(path)||path)+'">'+
     '<p>'+escape(t(...r.account))+'</p><small>'+escape(r.source)+'</small>'+
     '<p>'+t('滿員','定員')+' '+num(r.crew)+t(' 人',' 人')+' · '+r.turns+unit+' · '+t('工費','工費')+' '+num(r.fee)+' 金</p>'+
     salvage+'<p>'+batches+'</p>'+(r.used?'<small>'+t('每項為所需批數（庫存 / 補購）','必要数（在庫 / 調達）')+'</small>':'')+
     '<p><strong>'+(finished||live?t('已付','支払済'):r.used?t('開工合計','着工費計'):t('全額採辦估算','全量調達の試算'))+
     '　'+num(r.gold)+' 金 · '+num(r.grain)+' '+t('糧','糧')+'</strong></p>'+timing+progress+
     '<p>'+(r.irrigation&&finished?t('竣工時','完成時'):t('竣工','完成'))+' · '+workEffect(r,t,!!catalog.council.road_posts)+'</p>'+maintenance(r,here)+
     (here&&r.blocks?'<small>'+t('另留俸給、備糧與已訂物資','俸給・備蓄・引当分の留保')+' '+num(r.keepGold)+' 金 · '+num(r.keepGrain)+' '+t('糧','糧')+'</small>'+
      (r.blocks.length?'<p>'+r.blocks.map(k=>t(...impediments[k])).join(' · ')+'</p>':button(r.key,t('動工 · 令 1','着工・命令書 1'))):'')+'</details>';
   }
   return '<h3>'+escape(city(id))+' · '+num(home.gold)+' 金 · '+num(home.grain)+' '+t('糧','糧')+'</h3>'+
    '<p>'+t('史事按月開放。人數、工期與費用為推算，舊案可補修。每城同時一案，動工一次付清，缺工則順延，易主後由新城主接續。',
     '史実に沿って月ごとに解禁。動員・工期・費用は推計で、過去の案も補修可能。各都市一件ずつ着工時に全額を支払い、人手不足で延期、占領後も引き継ぎます。')+'</p>'+
    '<p>'+t('擴出的耕地須另行開墾。水旱成災時，同類風險降幅也用於減輕田損、減產與流離。每 36 旬就地歲修，缺料補購。失修一次效能降 25%，補修後恢復。','拡張地は別途開墾。洪水・干ばつ時の農地被害、減収と避難も同率で軽減。36旬ごとに保守し、不足分は調達。未実施ごとに効力が25%低下し、復旧で回復。')+'</p>'+
    affected.map(r=>'<p>'+t('受惠於','受益元')+' '+escape(city(r.city))+' · '+escape(t(...r.title))+'<br>'+(waterEffect(r.irrigation.reaches[id],t)||t('暫停受益','効果停止'))+'</p>').join('')+
    (local.map(entry).join('')||'<p>'+t('本城無工程。','当地に工事はありません。')+'</p>')+
    '<h3>'+t('各地工議','各地の工事案')+'</h3>'+all.filter(r=>r.city!==id).map(entry).join('');
  },
  order(ctx,project){return project.startsWith('repair:')?{action:'repair_water',project:project.slice(7)}:{action:'public_work',project};}
 };
 panels.stories={
  title:['史事','史事'],
  render({catalog,game,id,t,name,city,faction}){
   const rows=catalog.council.chapters;
   if(!rows.length)return '<p>'+t('本劇本未啟用史實章節。','このシナリオは史実章節の対象外です。')+'</p>';
   const lines=rows.map(r=>{
    const task=game.extension.strategy_council?.tasks?.[r.kind];
    const title=t(...r.title), detail=root.GameEvents?.story(r.kind);
    const origin=r.seats[0][0];
    const gate=(ok,value)=>'<li>'+(ok?'✓ ':'× ')+escape(value)+'</li>';
    const pick=catalog.history_choices?.find(x=>x.kind===r.kind);
    return '<details data-chapter="'+escape(r.kind)+'" '+(pick||r.follow?'open':'')+'><summary>'+
     month(r.start)+' · '+escape(title)+' · '+t(...phases[r.phase])+'</summary>'+
     (detail?'<p>'+escape(t(...(detail.intro??detail.text)))+'</p>':'')+
     '<small>'+month(r.start)+' – '+month(r.start+r.span-1)+' · '+escape(r.source)+'</small><ul>'+
     (r.parent||!r.prerequisite?gate(r.prerequisite,t('前置史事','前提')+' · '+(r.parent?t(...r.parent):t('既有史實戰役','先行戦役'))):'')+
     r.seats.map(([k,f,ok])=>gate(ok,city(k)+' · '+faction(f))).join('')+
     r.actors.map(([i,f,ok])=>gate(ok,(i==null?'—':name(i))+' · '+faction(f))).join('')+'</ul>'+
     (pick?button('history',t('前往歷史抉擇','歴史の岐路へ')):'')+
     (task?'<p>'+t(...phases[task.phase])+' · '+t('第','第')+(task.start+2)+t('旬結算','旬決算')+'</p>':'')+
     (r.follow?origin===id?'<p>'+t('推演任務 · 費 50 金及一本命令書，連續三旬守城且糧不低於 500。','仮想任務・金50と命令書一枚。三旬守備し、糧500以上を維持。')+'</p>'+
      button('hold',t('固守 · 統治度 +4','防衛・統治 +4'))+
      (game.extension.city_revenue&&!game.extension.facilities.cities[origin].damage?'':button('restore',game.extension.city_revenue?t('復興 · 修復城損最多 8%','復興・被害を最大8%修復'):t('復興 · 產業 +8','復興・産業 +8'))):
      '<p>'+t('可至此城承接推演任務','任務の受注都市')+' · '+escape(city(origin))+'</p>':'')+'</details>';
   });
   return '<p>'+t('按月份展開，勾叉為目前局勢。人物在途、停戰與壽命規則仍會影響抉擇。','月別の章節。印は現在の状況です。行軍・停戦・寿命も選択に影響します。')+'</p>'+
    lines.join('');
  },
  order(ctx,key,host,el){
   return {action:'follow',goal:key,chapter:el.closest('[data-chapter]').dataset.chapter};
  }
 };
 panels.ties={
  title:['人脈','人脈'],
  render({catalog,game,id,t,name,city,faction}){
   const metadata=catalog.officer_relations?.officers||{};
   const related=game.cities[id].roster.officer_ids.filter(i=>metadata[i]&&!metadata[i].blocked);
   const heirs=catalog.council.heirs;
   const free=catalog.recruitable?.[id]||[];
   const prisoners=catalog.diplomacy.targets.flatMap(row=>row.actions.return_captives?
     row.captives.map(p=>[row.id+'|'+p.id,faction(row.id)+' · '+name(p.id)]):[]);
   return '<h3>'+t('君主親信與姻親','君主の親族と腹心')+'</h3><ul>'+related.map(i=>
    '<li>'+escape(name(i))+' · '+escape(t(metadata[i].reason.zh,metadata[i].reason.ja))+'</li>').join('')+'</ul>'+
    (related.length?field(t('薦主','推薦者'),select('sponsor',related.map(i=>[i,name(i)])))+
      (free.length?field(t('在野','在野'),select('candidate',free.map(i=>[i,name(i)])))+button('recommend',t('舉薦 · 成功率 +7，最高 95%','推挙・成功率 +7、上限95%')):'')+
      (prisoners.length?field(t('被俘','捕虜'),select('prisoner',prisoners))+button('intercede',t('斡旋 · 判定 +5','仲介・判定 +5')):''):
      '<p>'+t('此城暫無可舉薦的親信。','この都市に推薦可能な腹心はいません。')+'</p>')+
    '<p>'+t('斡旋與舉薦均使用現有命令書、費用和在任條件。','仲介と推挙には通常の命令書・費用・任官条件が必要です。')+'</p>'+
    '<h3>'+t('繼承親疏參考','継承の血縁順位')+'</h3><ul>'+heirs.map(([i,rank])=>'<li>'+escape(name(i))+' · '+t('親族順位 ','血縁順位 ')+(rank+1)+'</li>').join('')+'</ul>';
  },
  order(ctx,action,host){
   const actor=+input(host,'sponsor');
   if(action==='recommend')return {action,actor,candidate:+input(host,'candidate')};
   const [captor,person]=input(host,'prisoner').split('|');
   return {action,actor,captor,prisoner:+person};
  }
 };

 const goods={horses:['馬匹','馬'],iron:['鐵器','鉄器'],tools:['農具','農具'],timber:['木材','木材'],silk:['絲帛','絹'],tea:['茶葉','茶'],salt:['鹽','塩'],spice:['香料','香料']};
 Object.assign(messages,{migrate:['遷入人口','移住者'],closed:['商路中斷，停產','通行止め・休業'],sold:['售貨收入','売上'],purchased_land:['農業提升','農業上昇'],purchased_industry:['產業提升','産業上昇']});
 panels.market={
  title:['商路','交易'],
  render({game,id,t,city,catalog}){
   const {product,markets}=catalog.council.economy[id];
   const work=game.extension.strategy_council?.works?.[id],level=work?.level||0;
   const local=markets.filter(([k])=>game.cities[k].owner===game.player);
   const population=game.extension.city_development.cities[id].population;
   const home=game.cities[id];
   const upgrade=level<3?button('workshop',(level?t('擴建','増築'):t('設立','設立'))+' · '+150*(level+1)+t(' 金',' 金')):'';
   const destination=work?.target?'<p>'+t('按月交貨','毎月納品')+' → '+escape(city(work.target))+'</p>'+button('close_trade',t('終止供貨','供給停止')):'';
   return '<h3>'+escape(city(id))+' · '+t(...goods[product])+'</h3><div class="strategy-stats">'+
    [[t('人口','人口'),population],[t('資金','資金'),home.gold],[t('工坊等級','工房等級'),level+'/3'],[t('貨存','在庫'),(work?.stock||0)+'/12']].map(
     ([label,n])=>'<div><small>'+label+'</small><strong>'+n+'</strong></div>').join('')+'</div>'+
    upgrade+'<p>'+t('月末每批用糧 100，收貨城保留 500 金，每批提高農業或產業 1。商路中斷則停產。','月末に一口につき糧100。購入側は金500を確保し、農業か産業が1上昇。通行止め時は休業。')+'</p>'+
    destination+(markets.length?'<fieldset><legend>'+t('直達商路 · 同勢力或通商協定','直通交易・自勢力と通商相手')+'</legend>'+
     select('market',markets.map(([k,price])=>[k,city(k)+' · '+price+t(' 金／批',' 金／口')]),work?.target)+
     (level?button('trade',t('按月供貨','定期供給')):t('需先設立工坊','工房が必要'))+'</fieldset>':'<p>'+t('暫無通商路線','交易経路なし')+'</p>')+
    (local.length?'<fieldset><legend>'+t('遷戶 · 每百人花費 10 金、100 糧','移住・百人につき金10、糧100')+'</legend>'+
     select('move',local.map(([k])=>[k,city(k)]))+select('amount',[100,500,1000].map(n=>[n,n+t(' 人',' 人')]))+button('migrate',t('遷戶','移住'))+'</fieldset>':'');
  },
  order(ctx,action,host){
   if(action==='trade')return {action,target:input(host,'market')};
   if(action==='migrate')return {action,target:input(host,'move'),amount:+input(host,'amount')};
   return {action};
  }
 };

 // Regional production, stores and the exchange share a committed city view.
 const items={...goods,...hullNames,horses:['軍馬 50 匹','軍馬50頭'],pack:['馱馬','駄馬'],iron:['鐵材','鉄材'],
  coal:['石炭','石炭'],gold_ore:['金礦砂','金鉱石'],silver_ore:['銀礦砂','銀鉱石'],iron_ore:['鐵礦石','鉄鉱石'],
  copper_ore:['銅礦石','銅鉱石'],tin_ore:['錫礦石','錫鉱石'],lead_ore:['鉛礦石','鉛鉱石'],
  bullion:['金錠','金塊'],silver:['銀錠','銀塊'],copper:['銅材','銅材'],bronze:['青銅','青銅'],tin:['錫材','錫材'],lead:['鉛材','鉛材'],
  sea_salt:['海鹽','海塩'],well_salt:['井鹽','井塩'],rock_salt:['岩鹽','岩塩'],lake_salt:['池鹽','湖塩'],
  rope:['繩索','綱'],hide:['皮革','皮革'],rattan:['藤材','籐材'],brocade:['蜀錦','蜀錦'],
  tools:['農具','農具'],shield:['甲盾','甲盾'],bow:['連弩','連弩'],catapult:['霹靂車','発石車'],
  woodox:['木牛','木牛'],horsecart:['流馬','流馬'],vine:['藤甲','籐甲'],grain:['糧 100','兵糧100']};
 const modes={gold:['以金計價','金で換算'],grain_silk:['魏 · 罷錢用穀帛','魏・穀帛決済'],wuzhu:['魏 · 復五銖','魏・五銖銭再開'],
  hundred:['蜀 · 直百錢','蜀・直百銭'],five_hundred:['吳 · 大泉五百','呉・大泉五百'],thousand:['吳 · 大泉當千','呉・大泉当千'],repeal:['吳 · 罷大錢','呉・大銭廃止']};
 const news={extract:['採收','採取'],currency:['幣制','貨幣政策'],complete:['完工','完成'],deploy:['出戰領用','戦闘消費'],shipped:['發運','発送'],received:['交割','受渡'],returned:['折返','返送'],rebase:['調防抵港','回航完了']};
 const prod=ctx=>ctx.game?.extension?.strategy_council?.industry;
 const label=(t,g)=>t(...(items[g]||modes[g]||[g,g]));
 const listGoods=(t,table)=>Object.entries(table).filter(([,n])=>n).map(([g,n])=>label(t,g)+' × '+n).join('　')||'—';
 const operate=(op,extras={})=>({action:'industry',op,...extras});
 const officeSummary=(t,r)=>'<p>'+t('現貨','在庫')+'　'+listGoods(t,r.stock)+'<br>'+t('軍中待用','配備済み')+'　'+listGoods(t,r.arms)+'</p>'+
   (r.works.length?'<p>'+t('在製','製造中')+'　'+r.works.map(w=>label(t,w.good)+' · '+w.left+t(' 日',' 日')).join('　')+'</p>':'');
 const jobNames={
  construction:['營建工役','建設工'],miners:['礦工','鉱夫'],salt:['鹽工','製塩工'],builders:['開礦工役','開発工'],
  sailors:['水軍','水軍'],porters:['運輸民夫','輸送夫'],drovers:['趕牛人','牛追い'],carriers:['官運商隊','官営商隊'],merchants:['民間商隊','民間商隊'],
  farmers:['民屯','民屯'],irrigation:['水利','治水'],smelters:['冶工','製錬工'],artisans:['工匠','職人'],shipwrights:['船工','船大工'],
  civic:['城役','普請'],weavers:['織戶','織工'],fishers:['漁戶','漁民'],herders:['牧戶','牧畜'],curers:['加工戶','加工'],standby:['待工','待機']
 };
 const laborNumber=n=>n.toLocaleString('en-US');
 function laborText(r,t){
  const n=laborNumber;
  const lines=[t('一般住民 ','一般住民 ')+n(r.other)];
  for(const [job,name] of Object.entries(jobNames)){
   if(r.jobs[job])lines.push(t(...name)+' '+n(r.jobs[job]));
  }
  lines.push(t('可調 ','余力 ')+n(r.free));
  return lines.join(' · ')+(r.shortage?t('　缺工 ','　不足 ')+n(r.shortage):'');
 }
 function laborPanel(r,t){
  if(!r)return '';
  return '<fieldset class="labor-roll"><legend>'+t('本城人力簿','都市の人員')+
   '　'+t('常住 ','居住者 ')+laborNumber(r.population)+t(' 人',' 人')+'</legend>'+
   '<p>'+laborText(r,t)+'</p><small>'+t('常住人口一成可調用。水手由預備兵轉任，護軍與軍屯另列軍籍。缺工時生產順延。',
    '居住者の一割を動員。水兵は予備兵から配属し、護衛兵と軍屯は軍籍で管理。人手が足りなければ生産を延期。')+'</small></fieldset>';
 }
 const conditions={ruined:['荒廢舊礦','荒廃鉱山'],old:['舊礦待修','休廃鉱山'],prospect:['待勘開礦','新規開発'],
  salt:['待建鹽場','塩場新設'],expand:['礦場擴建','鉱山増築'],salt_expand:['鹽場擴建','塩場増築']};
 function miningPanel(ctx){
  const {t,id,catalog,game}=ctx,sites=catalog.mineral_sites?.filter(m=>m.city===id);
  if(!sites?.length)return '<p>'+t('本地無礦場或鹽場，可在貨市購入原礦冶煉。','鉱山や塩場はありません。市場で鉱石を仕入れて製錬できます。')+'</p>';
  const v=catalog.council.industry.cities[id];
  return '<fieldset class="mine-works"><legend>'+t('礦場與鹽場','鉱山・塩場')+'</legend>'+sites.map(m=>{
   const plan=m.project,building=!!m.left,empty=m.remaining===0;
   const reserve=m.remaining===null?t('海水可續用','海水は再生'):t('剩餘 ','残り ')+m.remaining+' / '+m.capacity;
   const blocked=m.running&&!v.labor.sites[m.id];
   const status=empty?t('枯竭','枯渇'):!m.level&&!building?t(...conditions[plan.kind]):
    !m.running?t('停工','休止'):blocked?t('人手不足','人員不足'):
    building?(game.cities[id].grain<500+plan.grain?t('工糧不足','兵糧不足'):t('施工中','工事中')):t('開工中','操業中');
   const info=building?t('尚需 ','残り ')+m.left*10+t(' 日',' 日')+' · '+plan.workers+t(' 人 · 每旬 ',' 人・毎旬 ')+plan.grain+t(' 糧',' 兵糧'):
    empty?'':t('採收 ','採取 ')+m.staff+t(' 人 · ',' 人・')+
     (m.running?t('預計 ','見込 ')+v.extraction[m.id]+' / '+m.level:t('月產上限 ','月産上限 ')+(m.level||1))+
     t(' 批 · 每批 ',' 組・各 ')+m.cost+' 金 '+m.grain+t(' 糧',' 兵糧');
   const notes=[];
   const keep=catalog.city_development?.cities?.[id]?.assessment?.protected;
   if(keep?.sites?.[m.id])notes.push(t('停工可退雇金 ','中断時の払戻額 ')+keep.sites[m.id]+' 金');
   if(keep&&!empty&&(m.next||building&&!m.running)){
    const periods=m.left||plan.turns;
    const gold=keep.gold+100+(m.next||0)+periods*Math.ceil(plan.workers/50);
    const grain=keep.grain+500+periods*plan.grain;
    if(keep?.rations!==undefined)notes.push(t('預存全期工糧 ','全工期の食糧を確保 ')+laborNumber(periods*plan.grain)+t(' 糧',' 兵糧'));
    if(keep?.sites)notes.push(t('先存雇金 ','雇用費の積立 ')+periods*Math.ceil(plan.workers/50)+' 金');
    notes.push(t('含留俸與全期工料，開工需 ','俸給と全工期の費用を含む着工条件 ')+gold+' 金 · '+grain+t(' 糧',' 兵糧')+
     (game.cities[id].gold<gold||game.cities[id].grain<grain?t('（不足）','（不足）'):''));
   }
   if(!empty&&m.associated)notes.push(t('每三批中一批為','3組ごとに1組は')+label(t,m.associated)+
    t('，共用儲量。下批','。埋蔵量は共通。次は')+label(t,m.next_good));
   if(m.official)notes.push(t('東官司鹽，官營減費。','東官の塩務官により製塩費を軽減。'));
   if(m.id==='huojing')notes.push(t('引井火煮鹽，省薪費。井火限當地使用。','井戸の火で製塩し、薪代を節約。現地専用。'));
   if(m.kind==='coal')notes.push(t('可運往工坊代薪冶鐵。','工房へ運んで製鉄の燃料に使えます。'));
   if(m.placer)notes.push(t('淘洗砂礦，五月至八月水漲時每批加 6 金','砂鉱の水洗い。5～8月は増水で1組あたり金6を加算')+
    (m.high_water?t('（已計入）','（計上済み）'):''));
   if(m.id==='zhuti'||m.id==='hanjia')notes.push(t('開採費超過原礦參考價。','採掘費が鉱石の参考価格を上回ります。'));
   if(m.running&&m.associated&&v.lots?.[m.id])notes.push(t('預計入庫 ','入庫見込 ')+listGoods(t,v.lots[m.id]));
   const upgrade=m.next&&!empty?'<br>'+plan.workers+t(' 人 · ',' 人・')+plan.turns*10+t(' 日 · 每旬 ',' 日・毎旬 ')+
    plan.grain+t(' 糧　',' 兵糧　')+linkedButton('develop_site',
      (m.level?t('擴建','増築'):['old','ruined'].includes(plan.kind)?t('復礦','再開発'):t('開設','開設'))+' · '+m.next+' 金',m.id):'';
   const toggle=(m.level||building)&&!empty?linkedButton(m.running?'pause_site':'resume_site',
    m.running?t('停工','休止'):t('復工','再開'),m.id):'';
   return '<div data-worksite="'+escape(m.id)+'"><strong>'+escape(t(...m.name))+' · '+label(t,m.kind)+'</strong>　'+status+
    '　'+reserve+'<br>'+info+(notes.length?'<br>'+notes.join(' · '):'')+toggle+upgrade+'</div>';
  }).join('')+'<p>'+t('每項工程用一張命令書。施工期間停產，停工保留進度。完工後逢每月廿一日採收，保留 100 金、500 糧。礦況與工期為推定。',
   '工事ごとに命令書1枚。工事中は生産停止。中断しても進捗を保持。完成後は毎月21日に採取し、金100・兵糧500を確保。鉱況と工期は推定。')+'</p></fieldset>';
 }
 function workshop(ctx){
  const {t,id,catalog,name}=ctx,p=prod(ctx),r=p.towns[id],v=catalog.council.industry.cities[id];
  const candidates=v.officers.map(i=>[i,name(i)]);
  return (p.stage>=8?miningPanel(ctx):'')+
    (Object.keys(v.local).length?'<fieldset><legend>'+t('原料採辦 · 產地減 15%','地元調達・15%引き')+'</legend>'+
    select('gather',Object.entries(v.local).map(([g,c])=>[g,label(t,g)+' · '+c+' 金']))+button('gather',t('採辦 1 批','1組調達'))+
    '</fieldset>':'')+'<fieldset><legend>'+(p.stage>=8?t('工坊與冶煉','工房・製錬'):t('工坊','工房'))+' '+r.level+'/3　'+(r.master==null?t('監造空缺','監督なし'):escape(name(r.master)))+'</legend>'+
    (r.level<3?button('upgrade',t('升級','増築')+' · '+(r.level+1)*150+' 金'):'')+
    (candidates.length?select('actor',candidates,r.master)+button('appoint',t('任命監造','監督任命')):'')+
    '<p>'+t('需有在城監造。工期已計熟練地區減免。','在城の監督が必要です。工期は熟練補正込み。')+'</p>'+
    select('plan',Object.entries(v.plans).filter(([g,a])=>g!=='vine'||a.allowed).map(([g,a])=>[g,label(t,g)+' · '+a.level+t(' 級',' 級')]))+
    '<p data-recipe></p>'+button('research',t('研製 · 80 金','研究・80金'))+button('craft',t('開工','製造'))+
    (v.plans.iron?.coal?'<div data-coal hidden><p data-coal-price></p>'+button('coal_iron',t('石炭冶鐵','石炭で製鉄'))+'</div>':'')+'</fieldset>';
 }
 function serviceLedger(t,row,q,labor,stage){
  if(stage<3)return '';
  const s=row.shift,h=row.history,last=h[h.length-1],registered=labor.population-(row.hidden||0);
  const per=(n,r)=>r?Math.floor(n*1000/r):'—';
  const edicts={
   hebei:['河北蠲租 · 今年免田租','河北減免・年内の田租を免除'],
   quota:['河北租調定額 · 免加徵，役限 2%','河北租調・増徴を止め役は2%まで'],
   survey:['臨湘核田簿 · 遇災自動蠲免','臨湘検地・災害時の減免を有効化'],
   salt:['蜀中鹽錦 · 改雇工，鹽錦實售優先抵工資','蜀の塩と錦・雇用に切替、売上を賃金に充当'],
   reform:['罷屯田官 · 免加徵，役限 2%','屯田官廃止・増徴を止め役は2%まで']
  };
  const labels={adopted:['已施行','採用済み'],declined:['不採用','見送り'],expired:['已過期','期間終了']};
  const choices=Object.entries(row.edicts||{}).map(([id,status])=>'<p>'+t(...edicts[id])+' '+
   (status==='open'?button('adopt_'+id,t('施行 · 一令','採用・命令書1枚'))+button('decline_'+id,t('不採用','見送り')):t(...labels[status]))+'</p>').join('');
  const record=h.map(r=>'<tr><th>'+Math.floor((r.month-1)/12)+' · '+(1+(r.month-1)%12)+'</th><td>'+per(r.due,r.listed)+
   '</td><td>'+per(r.days,r.listed)+(r.heavy?' ⚠':'')+'</td><td>'+r.hungry+'</td><td>'+r.lost+' / '+r.penalty+'</td></tr>').join('');
  const roll=stage>=4?'<p>'+t('在籍 ','在籍 ')+registered+t(' · 失籍 ',' · 離脱 ')+row.hidden+
   t(' · 上月復籍 ',' · 前月の復籍 ')+row.restored+
   (row.census?t(' · 清查中',' · 調査中'):row.hidden?button('census',t('清戶 · 20 金一令','戸籍調査・20金と命令書1枚')):'')+'</p>'+
   (row.hidden?'<p class="small">'+t('清戶須人事官或民政官及另一名在城文吏。下月復籍，人口不變。','人事官か民政官と別の在城文吏が必要です。翌月復籍し、人口は変わりません。')+'</p>':''):'';
  const project=row.project,keep=q.protected,bill=row.settlement;
  const statement=bill&&keep?'<p data-settlement>'+
   t('已另存工程雇金 ','工事の積立残高 ')+keep.deposit+t(' 金 · 庫內另留運費 ',' 金・輸送費の確保額 ')+keep.transport+' 金<br>'+
   (keep.rations!==undefined?t('已另存工程口糧 ','確保済みの工事用食糧 ')+laborNumber(keep.rations)+t(' 糧，依開工旬數支用',' 兵糧。作業した旬ごとに消費')+'<br>':'')+
   t('上月代發他城官俸 ','前月の他都市への支払 ')+bill.paid+t(' 金 · 他城代付 ',' 金・他都市の負担 ')+bill.covered+' 金<br>'+
   t('折俸中，餘糧例付 ','現物支給のうち定例分 ')+bill.issued+t(' 金。僅動用超過 ',' 金相当。軍民の食糧 ')+keep.monthsOfGrain+
   t(' 個月的餘糧，最高折抵金俸 ','か月分を超える余剰で、金の俸給の上限 ')+keep.percent+'%。</p>':'';

  const protectedPay=keep?'<p data-fiscal>'+t('三個月官俸與工程預留 ','俸給3か月分と工事の確保額 ')+
   keep.gold+' 金 · '+keep.grain+t(' 糧',' 兵糧')+'<br>'+
   t('上次折俸 ','前回の現物支給 ')+(row.stipend.grain||0)+t(' 糧抵 ',' 兵糧で ')+(row.stipend.gold||0)+t(' 金',' 金相当')+
   '</p><p class="small">'+t('欠俸時，先保三個月軍民口糧與工程用糧，再按本地售價以餘糧折俸。','俸給が不足した時は、軍民の食糧3か月分と工事用の糧を残し、余剰分を地元の売値で支給します。')+'</p>':'';
  return '<fieldset data-service><legend>'+t('戶籍與役簿','戸籍と徭役')+'</legend>'+protectedPay+statement+choices+roll+
   '<p>'+t('民廩可供民食約 ','民間備蓄は約 ')+(q.mouths?Math.floor(row.reserve*3/q.mouths):'—')+t(' 旬 · 本月役日 ',' 旬分・今月の役日 ')+row.days+t(' · 每千人 ',' · 千人当たり ')+per(row.days,registered)+
   t(' · 每千人戶調 ',' · 千人当たりの戸調 ')+per(q.due,registered)+' 金</p>'+
   (s.turn?'<p>'+t('上旬運輸 ','前旬の輸送 ')+s.transport+t(' · 工程 ',' · 工事 ')+s.works+
   t(' · 徵發 ',' · 徴発 ')+s.days/10+' / '+s.limit+t(' · 雇工 ',' · 雇用 ')+s.hired+t(' · 缺額 ',' · 不足 ')+s.short+
   t(' · 實付 ',' · 支払 ')+s.wages+t(' 金 · 欠薪 ',' 金 · 未払 ')+row.unpaid+' 金</p>':'')+
   (row.edicts?.salt==='adopted'?'<p>'+t('鹽錦售金未抵／已抵工資 ','塩と錦の売上残／賃金充当済み ')+row.sales+' / '+row.grant+'</p>':'')+
   (record?'<table class="food-flow"><thead><tr><th>'+t('年月','年月')+'</th><th>'+t('調／千人','調／千人')+
    '</th><th>'+t('役日／千人','役日／千人')+'</th><th>'+t('缺糧旬','欠糧旬')+'</th><th>'+t('失籍／減治','離脱／統治減')+'</th></tr></thead><tbody>'+record+'</tbody></table>':'')+
   (last?.heavy?'<p>'+t('重役警報 · 每千人逾 1,200 役日，宜改雇工。','重役警告・千人当たり1,200役日超。雇用を推奨。')+'</p>':'')+
   (project.left?'<p>'+t('修繕 ','普請 ')+project.workers+t(' 人 · 尚需 ',' 人 · 残り ')+project.left+t(' 旬',' 旬')+button('cancel_repair',t('停工撤役 · 一令','工事中止・命令書1枚'))+'</p>':
    field(t('城邑修繕 · 三旬','都市の普請・3旬'),select('workers',[200,600,1200].map((n,i)=>[n,n+t(' 人 · 統治度 +',' 人・統治度 +')+(i+1)]),200))+
    '<p data-crew class="small"></p>'+button('repair_district',t('開工 · 一令','着工・命令書1枚')))+
   '<p class="small">'+(bill?t('每旬每 50 人雇金 1 金，零頭進一。動工先存全期雇金。實際徵發節省的金額逐旬退庫，撤役退餘款。','毎旬50人につき1金、端数切上げ。着工時に全額を積み立て、徴発で節約した分は毎旬、中止時は残額を返します。'):t('先留官俸。雇工每旬每 50 人 1 金，不足一隊進一。缺人或缺金則延工，已出發的運夫記欠薪。','俸給を先に確保。雇用は毎旬50人ごとに1金、端数切上げ。人手や資金不足で工事は延期、輸送中の未払賃金は繰越。'))+'</p></fieldset>';
 }
 panels.taxation={
  title:['賦役','賦役'],
  render({game,catalog,id,t,city,faction,links}){
   const pool=game.extension.taxation,row=pool.cities[id],p=row.policy,extra=pool.stage>=2;
   const labor=catalog.city_labor[id],farm=catalog.city_agriculture[id];
   const q=catalog.city_development.cities[id].assessment,d=row.debt,last=row.last;
   const district=Object.values(game.extension.strategy_council.districts||{}).find(v=>v.members.includes(id));
   const scopes=[['city',t('本城','この都市')]];
   if(district)scopes.push(['district',t('所屬軍團','所属軍団')+' × '+district.members.length]);
   scopes.push(['realm',t('全勢力領地','全領地')]);
   const rate=(name,title,max)=>{
    const attrs=' min="0" max="'+max+'" step="1" value="'+p[name]+'"';
    return '<div class="levy-rate"><label>'+title+' <input type="number" inputmode="numeric" required name="'+name+'"'+attrs+'> %</label>'+
     '<input type="range" data-rate="'+name+'" aria-label="'+title+'"'+attrs+'></div>';
   };
   const line=(title,read)=>'<tr><th>'+title+'</th><td>'+read(q)+'</td><td>'+(last.month?read(last):'—')+'</td></tr>';
   const money=x=>x.cash+' 金'+(x.silk?' ＋ '+x.silk+t(' 帛',' 絹'):'');
   return '<h3>'+escape(city(id))+' · '+t('賦役簿','賦役台帳')+'　'+(q.front?t('前線','前線'):t('腹地','後方'))+
    ' · '+t('災情 ','災害 ')+q.level+'/3</h3>'+
    '<p>'+t('人口 ','人口 ')+labor.population+' · '+t('可用人力 ','余剰人員 ')+labor.free+' · '+t('實耕 ','実耕 ')+q.area+' km²</p>'+
    '<p>'+t('駐軍月糧 ','守備隊の月糧 ')+(farm.active_grain+farm.reserve_grain)+' · '+t('月俸（金／糧）','月俸（金／兵糧）')+
    farm.wage_gold+' / '+farm.wage_grain+' · '+t('月淨糧 ','月間収支 ')+farm.net_grain+
    (farm.net_grain<0&&links?.supply?'<button type="button" data-jump="supply">'+t('調糧','輸送')+'</button>':'')+'</p>'+
    (extra?'<p>'+t('民廩 ','民間の備蓄 ')+row.reserve+'　'+t('本月濟民 ','今月の救済 ')+row.aid+'　'+t('欠民糧 ','借糧残高 ')+
     (d.principal?d.principal-d.paid:0)+(d.principal?' · '+t('原借方 ','借入元の勢力 ')+escape(faction(d.issuer)):'')+(d.principal?(d.accepted?(pool.month-d.issued>=3?t(' · 逾期',' · 延滞'):
     ' · '+t('已還 ','返済済み ')+d.paid+'/'+d.principal):button('accept_tax_debt',t('承接舊債','旧債を引き受ける'))):'')+'</p>':'')+
    '<table class="food-flow" data-taxation><thead><tr><th>'+t('項目','内訳')+'</th><th>'+t('現況試算','現状試算')+'</th><th>'+t('上次決算','前回決算')+'</th></tr></thead><tbody>'+
    line(t('田租／戶調','田租／戸調'),x=>x.land+'% / '+x.household+'%')+
    line(t('民食／屯田官得','民食／屯田官収'),x=>x.mouths+' / '+x.estate)+
    line(t('入倉基準','入庫基準'),x=>x.base)+line(t('可調田租','調整対象'),x=>x.quota)+line(t('減免留民','減免分'),x=>x.rebate)+
    (pool.stage>=4?line(t('失籍未徵','離脱分の不徴収'),x=>x.outside):'')+
    (extra?line(t('借入／償還','借入／返済'),x=>x.loan+' / '+x.paid):'')+
    line(t('官倉淨入','入庫差引'),x=>x.accepted-x.paid)+line(t('戶調常額','戸調基準'),x=>x.house)+
    line(t('應調／市稅','戸調／市税'),x=>x.due+' / '+x.tax)+line(t('合計實收','受取合計'),money)+'</tbody></table>'+
    '<p class="small">'+t('按已發布政令及當前收成試算。扣除民食與屯田官得後，僅調整實耕定額。','発布済みの令と現状の収穫で試算。民の食糧と屯田の官収分を除き、実耕分だけを調整します。')+'</p>'+
    '<fieldset data-levy><legend>'+t('下月政令','来月の政令')+'</legend>'+field(t('範圍','範囲'),select('scope',scopes,'city'))+
    rate('land',t('田租','田租'),extra?125:100)+rate('household',t('戶調','戸調'),125)+
    (pool.stage>=3?rate('service',t('每旬役額','毎旬の徭役枠'),8):'')+
    (extra?field(t('以帛抵金','絹で代納'),select('cloth',[[0,t('不折納','なし')],[1,t('至多一批','最大1組')],[2,t('至多兩批','最大2組')]],p.cloth))+
     field(t('遇災蠲免','災害減免'),select('relief',[[0,t('關','なし')],[1,t('自動','自動')]],Number(p.relief))):'')+
    '<output class="small" aria-live="polite"></output>'+button('levy',t('發布政令 · 一令','発布・命令書1枚'))+'</fieldset>'+
    serviceLedger(t,row,q,labor,pool.stage)+
    '<p class="small">'+t('田租與戶調每三個月只能上調一次，每次最多升至下一檔（75、100、125%）。戰時限無欠糧的前線，最長三個月。','引き上げは3か月に1度、次の区切り（75・100・125%）まで。戦時の増徴は借糧のない前線で最長3か月。')+
    (row.war?t('　戰時剩餘 ','　戦時残り ')+row.war+t(' 月','か月'):'')+'</p>'+
    (extra?'<p class="small">'+t('戰時田租超額向民廩借，至多借半，次月起分三月還。災情二級輕租，三級免租減調。產帛地每批需織戶 50 人、抵 30 金。','戦時の田租超過分は民間備蓄の半分まで借り、翌月から3か月で返済。災害2で軽減、3で田租免除・戸調軽減。絹産地では織工50人で1組、30金を代納。')+'</p>':'');
  },
  bind(ctx,host){
   const {game,id,catalog,t,city}=ctx,pool=game.extension.taxation,form=host.querySelector('[data-levy]');
   const keys=Object.keys(pool.cities).filter(k=>pool.cities[k].owner===game.player);
   const district=Object.values(game.extension.strategy_council.districts||{}).find(v=>v.members.includes(id));
   const publish=form.querySelector('[data-order=levy]'),notice=form.querySelector('output');
   const numbers=[...form.querySelectorAll('input[type=number]')];
   function update(){
    const invalid=numbers.find(field=>!field.validity.valid);
    if(invalid){
     publish.disabled=true;
     notice.textContent=t('請輸入整數，範圍 ','整数を入力してください　')+'0–'+invalid.max+'%';
     return;
    }
    const {scope,policy:p}=panels.taxation.order(ctx,'levy',form);
    const members=scope==='realm'?keys:scope==='district'?district.members:[id];
    let grain=0,cash=0,silk=0,loan=0,paid=0,rebate=0,changes=0,rent=0,house=0,market=0,workers=0;
    let problem='';
    function block(reason){if(!problem)problem=reason;}
    for(const k of members){
     const row=pool.cities[k],old=row.policy;
     const {assessment:q,levy_choices:choices}=catalog.city_development.cities[k];
     if(Object.keys(p).some(field=>old[field]!==p[field])){
      changes++;
      if(p.service>old.service&&(row.history.at(-1)?.heavy||(p.service>5&&(!q.front||row.debt.principal))))
       block(city(k)+t(' · 重役後不得增役，超過 5% 限無欠糧前線',' · 重役後の増役は禁止、5%超は借糧のない前線限定'));
      if(Math.max(p.land,p.household)>100&&(!q.front||row.debt.principal||row.history?.at(-1)?.heavy))
       block(city(k)+t(' · 僅無欠糧的前線可加徵',' · 借糧のない前線だけが増徴できます'));
      for(const name of ['land','household']){
       const before=old[name],ceiling=before<75?75:before<100?100:125;
       if(p[name]>ceiling||(p[name]>before&&pool.month-row.raised<3))
        block(city(k)+t(' · 每三個月只能上調一檔',' · 引き上げは3か月に1段階までです'));
      }
     }
     // Mirror taxation.terms and repayment using one physical assessment per city.
     const [rentCap,houseCap]=choices.limits[Number(p.relief)], [roll,population]=choices.scale;
     const bill=Math.floor(q.quota*Math.min(rentCap,p.land)/100),kept=Math.max(0,q.quota-bill);
     const borrow=Math.min(Math.max(0,bill-q.quota),Math.floor(q.opening/2),Math.max(0,q.room-q.base));
     const received=q.base-kept+borrow-(q.outside||0);
     const repay=Math.min(choices.repayment,Math.max(0,choices.safe+received));
     const due=Math.floor(q.house*Math.min(houseCap,p.household)*roll/(100*population));
     const batches=Math.min(p.cloth,choices.capacity,Math.floor(due/choices.price));
     if(p.service&&!(p.relief&&row.last.level>=3))
      workers+=Math.floor((catalog.city_labor[k].population-(row.hidden||0))*p.service/100);
     rent+=q.quota-kept+borrow;house+=due;market+=q.tax;
     grain+=received-repay;rebate+=kept;loan+=borrow;paid+=repay;
     cash+=due+q.tax-batches*choices.price;silk+=batches;
    }
    if(!changes)block(t('政令未變。調整選項可免費試算。','変更なし。設定を変えると無料で試算できます。'));
    publish.disabled=!!problem;
    const figures=[[t('田租實徵','田租徴収'),rent],[t('戶調','戸調'),house],[t('市稅','市税'),market],
     [t('實收金','受取金'),cash],[t('官倉淨入','入庫差引'),grain],[t('留民','減免'),rebate],
     [t('借入','借入'),loan],[t('償還','返済'),paid],[t('折帛','代納絹'),silk]];
    if('service' in p)figures.push([t('每旬役額','毎旬の徭役枠'),workers]);
    notice.innerHTML=t('試算 ','試算 ')+members.length+t(' 城',' 都市')+
     '<div class="levy-totals">'+figures.map(([label,value])=>'<span>'+label+' <b>'+value+'</b></span>').join('')+'</div>'+escape(problem);
   }
   for(const slider of form.querySelectorAll('[data-rate]')){
    const number=form.querySelector('[name="'+slider.dataset.rate+'"]');
    slider.oninput=()=>{number.value=slider.value;update();};
    number.oninput=()=>{if(number.validity.valid)slider.value=number.value;update();};
   }
   form.onchange=update;
   update();
   const size=host.querySelector('[name=workers]'),preview=host.querySelector('[data-crew]');
   if(size&&preview){
    size.onchange=()=>{
     const row=pool.cities[id],n=Number(size.value),labor=catalog.city_labor[id];
     const cap=(row.policy.relief&&row.last.level>=3)?0:Math.floor((labor.population-(row.hidden||0))*row.policy.service/100);
     const crew=Math.min(n,Math.max(0,cap-['carriers','drovers','porters'].reduce((v,k)=>v+(labor.jobs[k]||0),0)));
     preview.textContent=t('按現令每旬徵發 ','現行令で毎旬徴発 ')+crew+t(' · 雇工 ',' · 雇用 ')+(n-crew)+
      t(' · 單項工資約 ',' · 賃金の目安 ')+Math.ceil((n-crew)/50)+' 金'+(labor.free<n?t(' · 人力不足',' · 人員不足'):'');
     const keep=catalog.city_development.cities[id].assessment.protected,fee=3*Math.ceil(n/50);
     const short=keep&&(game.cities[id].gold<keep.gold+fee||game.cities[id].grain<keep.grain);
     if(keep)preview.textContent+=t(' · 三旬雇金預留 ',' · 3旬の雇用費を確保 ')+fee+' 金'+(short?t(' · 留俸後不足',' · 俸給確保後に不足'):'');
     host.querySelector('[data-order=repair_district]').disabled=labor.free<n||!!short;
    };
    size.onchange();
   }
  },
  order({game},key,host){
   if(key==='accept_tax_debt'||key==='census'||key==='cancel_repair')return {action:key};
   if(key==='repair_district')return {action:key,workers:+input(host,'workers')};
   if(/^(adopt|decline)_/.test(key))return {action:'edict',event:key.split('_')[1],adopt:key.startsWith('adopt_')};
   const stage=game.extension.taxation.stage,extra=stage>=2;
   return {action:key,scope:input(host,'scope'),policy:{land:+input(host,'land'),household:+input(host,'household'),
    ...(stage>=3?{service:+input(host,'service')}:{}),cloth:extra?+input(host,'cloth'):0,relief:extra&&input(host,'relief')==='1'}};
  }
 };
 panels.revenue={
  title:['民市','市'],
  render({game,catalog,id,city,t}){
   const c=catalog.city_development.cities[id],r=c.revenue;
   const {current:m,previous:last}=game.extension.city_revenue.cities[id];
   const items=Object.entries(r.offers);
   const earned=m.mine+m.salt+m.craft+m.rural+m.transport;
   const line=(key,n)=>'<tr><th>'+key+'</th><td>'+n+' 金</td></tr>';
   return '<h3>'+escape(city(id))+' · '+t('本月常規收入預估','今月の通常収入見込')+'　'+c.income.gold+' 金</h3>'+
    '<p>'+(c.assessment?t('戶調實收 ','戸調金納 ')+(c.assessment.cash-r.tax):t('戶稅 ','世帯税 ')+r.households)+' ＋ '+t('市稅 ','市税 ')+r.tax+' 金　'+t('市稅上限 ','市税上限 ')+r.ceiling+' 金</p>'+
    '<table class="food-flow" data-revenue>'+line(t('礦場','鉱山'),m.mine)+line(t('鹽場','製塩所'),m.salt)+
    line(t('工坊、冶煉與造船','工房・精錬・造船'),m.craft)+line(t('特產採集與馬匹出欄','特産品・馬の出荷'),m.rural)+
    line(t('對外商隊交割','対外交易の受渡し'),m.transport)+'</table>'+
    '<p class="small">'+t('依本月實產與交割計稅。庫存與在途貨物不計，超出上限的稅額不結轉。','今月の生産と受渡しに応じて課税します。在庫と輸送中の品は対象外で、上限超過分は繰り越しません。')+
    (earned>r.tax?t('　超額 ','　超過分 ')+(earned-r.tax)+' 金':'')+'</p>'+
    '<fieldset><legend>'+t('已收貨款','受取済みの代金')+'</legend><p>'+t('本地 ','地元 ')+m.local+' 金 · '+t('外銷 ','輸出 ')+m.exports+' 金 · '+t('對外交割 ','対外取引 ')+m.contracts+t(' 筆','件')+'</p>'+
    '<p class="small">'+t('貨款已入庫，不再併入月金。未扣採購、工程、運費及薪俸。','代金は入金済みで月収には含めません。仕入れ・建設・運賃・俸給の控除前です。')+'</p>'+
    (last.gold!=null?'<p>'+t('上月常規收入 ','前月の通常収入 ')+last.gold+' 金　'+t('售貨 ','売上 ')+(last.local+last.exports)+' 金</p>':'')+'</fieldset>'+
    '<fieldset><legend>'+t('民市售貨','市で販売')+'</legend><p>'+t('本月已售 ','今月の販売 ')+r.used+' / '+r.demand+t(' 批',' 組')+'</p>'+
    (items.length?select('cityGood',items.map(([g,price])=>[g,label(t,g)+' · '+price+' 金']))+
      button('city_market',t('出售一批','1組販売')):'<p>'+t('已達需求上限或無可售餘貨。','需要を満たしたか、販売できる在庫がありません。')+'</p>')+
    '<p class="small">'+t('每萬人每月可買一批，最多六批。按基價的三分之二收購，遵守自留量。可在貨市比較外銷價。','人口1万人ごとに月1組、最大6組。基準価格の3分の2で買い取り、留保分は残します。市場で輸出価格も確認できます。')+'</p></fieldset>';
  },
  order({catalog,id},key,host){
   const good=input(host,'cityGood');
   return operate(key,{good,price:catalog.city_development.cities[id].revenue.offers[good]});
  }
 };
 panels.industry={
  title:['生產','生産'],
  render(ctx){
   const {t,game,id,catalog,city}=ctx,p=prod(ctx);
   if(!p)return '<p>'+t('此存檔未使用實物工坊。','このセーブでは現物生産を使用していません。')+'</p>';
   const r=p.towns[id],v=catalog.council.industry.cities[id];
   const ready=['horses','tools','shield','bow','catapult','vine'].filter(k=>r.stock[k]);
   return '<h3>'+escape(city(id))+' · '+t('城庫','倉庫')+'　'+game.cities[id].gold+' 金</h3>'+
    officeSummary(t,r)+laborPanel(v.labor,t)+
    (ready.length?'<fieldset><legend>'+t('一批軍馬補 50 騎。農具立即開墾，軍械進入待用庫。','軍馬は50騎分。農具は開墾、武具は配備。')+'</legend>'+
     select('issue',ready.map(k=>[k,label(t,k)]))+button('issue',t('領用一批','1組使用'))+'</fieldset>':'')+
    (v.rank?'<fieldset><legend>'+t('牧場','牧場')+' · '+label(t,v.pony?'pack':'horses')+'</legend>'+
     '<p>'+t('本季出欄 ','今季出荷 ')+r.raised+'/'+v.rank+t(' 批　成馬 ',' 組　成馬 ')+r.mature+
     t(' 批　育成 ',' 組　育成 ')+r.brood.reduce((a,b)=>a+b[1],0)+t(' 批 · 四季後成熟',' 組・四季後に成長')+'</p>'+
     select('amount',Array.from({length:v.rank},(_,i)=>[i+1,i+1+t(' 批',' 組')]))+
     button('raise',t('出欄 · 每批 36 金 50 糧','出荷・各36金 50糧'))+button('breed',t('繁養 · 每批 6 金 20 糧','育成・各6金 20糧'))+'</fieldset>':
     '<p>'+t('本地無軍馬牧場，請在貨市調撥或採購。','軍馬の産地ではありません。市場で調達できます。')+'</p>')+
    (p.stage>=4?workshop(ctx):'')+
    (p.stage>=7?button('auto',(v.delegation?.rights.production??r.auto)?t('停止本城經營委任','経営委任を解除'):t('委任本城經營','経営を委任'))+
     (v.delegation?'<p>'+t('同步設定本城工坊、食品、糧運、欠俸四項例外。逐項調整請至委任。','工房・食品・兵糧・俸給の都市例外を一括指定します。個別設定は委任で変更できます。')+'</p>':'')+
     '<p>'+t('每月末按餘金、兵糧和命令書擇城辦一項。','月末に資金・兵糧・命令書の余裕を見て一件実施。')+'</p>':'')+
    '<details><summary>'+t('生產與交易記錄','生産と取引の記録')+'</summary>'+
     p.notes.slice().reverse().map(e=>'<p>#'+e.turn+'　'+escape(city(e.city))+' · '+t(...news[e.code])+'　'+label(t,e.good)+(e.n?' × '+e.n:'')+'</p>').join('')+'</details>';
  },
  bind(ctx,host){
   const menu=host.querySelector('[name=plan]');
   if(!menu)return;
   const {t,catalog,id}=ctx,r=prod(ctx).towns[id];
   const refresh=()=>{
    const a=catalog.council.industry.cities[id].plans[menu.value];
    host.querySelector('[data-recipe]').textContent=listGoods(t,a.items)+' · '+a.cost+' 金 · '+a.days+t(' 日',' 日')+
      (a.workers?' · '+a.workers+t(' 人',' 人'):'')+
      (a.local?t(' · 熟練 −20%','・熟練 −20%'):'')+
      (!a.allowed?' · '+a.year+t(' 年解鎖',' 年以降'):!a.staffed?t(' · 需監造',' · 要監督'):!a.ready?t(' · 等級不足','・等級不足'):!a.known?t(' · 尚未研製','・未研究'):'');
    host.querySelector('[data-order=research]').hidden=a.known;
    host.querySelector('[data-order=research]').disabled=!a.ready;
    const blocked=!a.known||!a.ready||r.works.filter(w=>!(w.good in hullNames)).length>=r.level;
    const missing=items=>Object.entries(items).some(([k,n])=>(r.stock[k]||0)<n);
    host.querySelector('[data-order=craft]').disabled=blocked||missing(a.items);
    const fuel=host.querySelector('[data-coal]');
    if(fuel){
     fuel.hidden=!a.coal;
     if(a.coal){
      const q=a.coal;
      fuel.querySelector('[data-coal-price]').textContent=listGoods(t,q.items)+' · '+q.cost+' 金 · '+q.days+t(' 日',' 日')+
       ' · '+a.workers+t(' 人',' 人');
      fuel.querySelector('button').disabled=blocked||missing(q.items);
     }
    }
   };
   menu.onchange=refresh;refresh();
  },
  order(ctx,key,host,el){
   if(key.endsWith('_site'))return operate(key,{site:el.dataset.ref});
   if(key==='auto')return operate(key,{allow:!(authority(ctx)?.rights.production??prod(ctx).towns[ctx.id].auto)});
   if(key==='appoint')return operate(key,{actor:ctx.catalog.council.industry.cities[ctx.id].officers.find(k=>String(k)===input(host,'actor'))});
   if(key==='issue')return operate(key,{good:input(host,'issue'),amount:1});
   if(key==='raise'||key==='breed')return operate(key,{amount:+input(host,'amount')});
   if(key==='coal_iron')return operate('craft',{good:'iron',fuel:'coal'});
   if(key==='craft'||key==='research')return operate(key,{good:input(host,'plan')});
   if(key==='gather')return operate(key,{good:input(host,'gather')});
   return operate(key);
  }
 };
 const linkedButton=(op,caption,ref)=>button(op,caption).replace('data-order','data-ref="'+escape(ref)+'" data-order');
 const oldNavy=panels.navy;
 const commandRef=s=>/^\d+$/.test(s)?Number(s):s;
 const commandHint=t=>'<p>'+t('可任在城、健康且服役中的武將，含年滿十五歲並已入仕的子女。文吏限文職。','在城し健在で勤務中の武将が対象です。15歳以上で仕官した子を含みます。文吏は文官のみです。')+'</p>';
 function cargoControls(ctx,host){
  const {game,id,catalog,t}=ctx,c=catalog.council;
  if(!game.extension.operational_rules)return;
  const towns=c.industry.cities;
  Object.entries(game.extension.strategy_council.fleets).filter(([,f])=>f.base===id).forEach(([ref,f],idx)=>{
   const menu=host.querySelector('[name=lane'+idx+']');
   if(!menu)return;
   const amount=host.querySelector('[name=cargo'+idx+']'),hint=host.querySelector('[data-load="'+idx+'"]');
   const button=host.querySelector('[data-order=sail][data-ref="'+ref+'"]');
   function quote(reset){
    const [mode,route]=menu.value.split('|'),lane=c.ports[id].find(e=>e.id===route);
    const [, ,capacity,cost]=c.hulls[f.hull],free=towns[id].grainLedger.free;
    amount.parentElement.hidden=mode!=='escort';
    button.disabled=false;
    if(mode!=='escort'){
     hint.textContent=lane.turns+t(' 旬 · 每旬需糧 ',' 旬・毎旬必要な兵糧 ')+cost+
      (free<cost?t(' · 可用糧不足，無法執勤',' ・兵糧不足で任務停止'):'');
     return;
    }
    const upkeep=cost*lane.turns,room=towns[lane.target].grainLedger.room;
    const max=Math.max(0,Math.min(capacity,free-upkeep,room));
    amount.max=max;amount.min=1;
    if(reset)amount.value=max;
    const n=+amount.value;
    button.disabled=!Number.isSafeInteger(n)||n<1||n>max;
    hint.textContent=lane.turns+t(' 旬 · 船糧 ',' 旬・船員糧 ')+upkeep+t(' · 可裝 ',' ・積載可能 ')+max+
     t(' · 對岸空位 ',' ・到着地の空き ')+room+(button.disabled?t(' · 無法裝載',' ・積込不可'):
      t(' · 離港扣糧 ',' ・出航時の消費 ')+(upkeep+n));
   }
   menu.onchange=()=>quote(true);amount.oninput=()=>quote(false);quote(true);
  });
 }
 const newNavy={
  title:oldNavy.title,
  render(ctx){
   const {t,catalog,game,id,name,city}=ctx,c=catalog.council,p=prod(ctx),r=p.towns[id],v=c.industry.cities[id];
   const lanes=c.ports[id]||[],ships=game.extension.strategy_council.fleets;
   const current=Object.entries(ships).filter(([,f])=>f.base===id);
   const busy=new Set(Object.values(ships).map(f=>f.captain));
   const crew=(v.commanders??v.officers.filter(Number.isInteger)).filter(k=>!busy.has(k)).map(k=>[k,name(k)]);
   const ready=Object.keys(v.ships).filter(k=>r.stock[k]);
   return '<h3>'+escape(city(id))+' · '+t('造船場','造船場')+' '+r.yard+'/3 · '+t('船隊','船隊')+' '+current.length+'/'+Math.max(1,r.yard)+'</h3>'+
    (v.labor?'<p>'+t('可調人力 ','余力 ')+v.labor.free+t(' 人 · 水軍 ',' 人・水軍 ')+v.labor.jobs.sailors+
      t(' 人 · 每項造船需 120 人',' 人・建造ごとに120人必要')+'</p>':'')+
    (v.commanders?commandHint(t):'')+
    (game.extension.operational_rules?'<p>'+t('可動糧 ','使用可能 ')+v.grainLedger.free+t(' · 返港待入庫 ',' ・帰港後の入庫待ち ')+(game.extension.operational_rules.quay[id]||0)+'</p>':'')+
    (v.shipwright?'<p>'+t('熟練船工 · 工期減 20%','熟練船大工・工期20%短縮')+'</p>':'')+officeSummary(t,r)+
    (lanes.length?'<fieldset><legend>'+t('含料建造 · 自備材料抵價','資材込み・手持ち分を割引')+'</legend>'+
    (r.yard<3?button('yard',t('擴建船場','造船場増築')+' · '+150*(r.yard+1)+' 金'):'')+
    field(t('船型','船種'),select('hull',Object.entries(v.ships).map(([g,x])=>[g,label(t,g)+' · '+x.tier+t(' 級　',' 級　')+x.price+' 金 · '+x.days+t(' 日',' 日')])))+
    '<p data-hull></p>'+button('build',t('建造','建造'))+'<p>'+t('外購請至貨市，船體抵港並配員後才可出航。','市場で購入できます。入港・配員後に出航。')+'</p></fieldset>':
    '<p>'+t('目前沒有可用航道。','現在は航路がありません。')+'</p>')+
    '<fieldset><legend>'+t('配員 · 需預備兵 20','配員・予備兵20が必要')+'</legend>'+
    (crew.length?field(t('主將','主将'),select('commander',crew))+(ready.length?field(t('待編船','配備待ち'),select('available',ready.map(g=>[g,label(t,g)])))+button('commission',t('增編船隊','船隊編成')):''):
    t('無可用主將','主将なし'))+'</fieldset>'+
    current.map(([ref,f],index)=>{
     const choices=lanes.filter(e=>['both',e.mode].includes(c.hulls[f.hull][4])).flatMap(e=>
      ['patrol',...(game.cities[e.target].owner===game.player?['escort','rebase']:e.hostile?['blockade']:[])].map(m=>[m+'|'+e.id,
       (m==='rebase'?t('調防','回航'):t(...tasks[m]))+' · '+city(e.target)]));
     const btn=(k,l)=>linkedButton(k,l,ref);
     return '<fieldset><legend>'+(index+1)+' · '+label(t,f.hull)+' · '+f.hp+'% · '+(f.captain==null?t('待編','待機'):escape(name(f.captain)))+'</legend>'+
      (f.mission?'<p>'+(f.mission==='rebase'?t('調防','回航'):t(...tasks[f.mission]))+' → '+escape(city(f.target))+' · '+f.remaining+t(' 旬',' 旬')+'</p>'+
        (f.cargo?'<p>'+t('實載 ','積荷 ')+f.cargo+t(' · 餘船糧 ',' ・残りの船員糧 ')+f.provisions+
          (!f.remaining?t(' · 倉滿待卸',' ・満倉のため待機中'):'')+'</p>':'')+
        (f.mission==='patrol'&&f.paid_turn!=null?'<p>'+(!f.paid_turn?t('尚未給糧，無巡邏保護','給糧前・哨戒効果なし'):
          t('最近給糧旬 ','直近の給糧ターン ')+f.paid_turn+(f.remaining?t(' · 航行中',' ・航行中'):t(' · 每旬給糧後生效',' ・毎旬の給糧後に有効')))+'</p>':'')+
        btn('return',t('撤回','帰港'))+(f.order?select('maneuver'+index,Object.entries(navalOrders).map(([k,v])=>[k,t(...v)]),f.order)+
        select('form'+index,Object.entries(formations).map(([k,v])=>[k,t(...v)]),f.formation)+btn('tactics',t('變陣','陣形変更')):''):
       (choices.length&&f.captain!=null&&!f.sealed&&(!v.labor||f.crew)?field(t('航線','航路'),select('lane'+index,choices))+
         (f.cargo!=null?field(t('貨糧','積荷'),number('cargo'+index,0,0))+'<p data-load="'+index+'"></p>':'')+btn('sail',t('出航','出航')):'')+
       (crew.length?btn('captain',t('換將／配員','交代・配員')):'')+(f.hp<100?btn('repair',t('修理','修理')+' · '+Math.ceil((100-f.hp)*c.hulls[f.hull][0]/200)+' 金'):'')+
       btn('seal',f.sealed?t('啟封','復帰'):t('封存 · 每月 1 金','保管・毎月1金'))+
       (f.hp===100?btn('store',t('卸編入庫供出售','編成解除・売却用入庫')):'')+btn('scrap',t('拆解','解体')))+'</fieldset>';
    }).join('');
  },
  bind(ctx,host){
   cargoControls(ctx,host);
   const menu=host.querySelector('[name=hull]');
   if(!menu)return;
   const refresh=()=>{
    const g=menu.value,x=ctx.catalog.council.industry.cities[ctx.id].ships[g],t=ctx.t,h=ctx.catalog.council.hulls[g];
    host.querySelector('[data-hull]').textContent=t('自備 ','自前 ')+listGoods(t,x.inputs)+t(' · 戰力 ',' · 戦力 ')+h[1]+t(' · 載糧 ',' · 積載 ')+h[2]+t(' · 旬耗 ',' · 維持 ')+h[3];
    host.querySelector('[data-order=build]').disabled=!x.eligible;
   };
   menu.onchange=refresh;refresh();
  },
  order(ctx,task,host,el){
   const fleet=el.dataset.ref;
   const idx=Object.keys(ctx.game.extension.strategy_council.fleets).filter(k=>ctx.game.extension.strategy_council.fleets[k].base===ctx.id).indexOf(fleet);
   const data={task,...(fleet?{fleet}:{})};
   if(task==='build')data.hull=input(host,'hull');
   if(task==='commission'||task==='captain')data.actor=commandRef(input(host,'commander'));
   if(task==='commission')data.hull=input(host,'available');
   if(task==='sail')[data.mission,data.route]=input(host,'lane'+idx).split('|');
   if(data.mission==='escort'&&ctx.game.extension.operational_rules){
    const c=ctx.catalog.council,ship=ctx.game.extension.strategy_council.fleets[fleet];
    const lane=c.ports[ctx.id].find(e=>e.id===data.route);
    data.amount=+input(host,'cargo'+idx);
    data.shipment={target:lane.target,provisions:lane.turns*c.hulls[ship.hull][3]};
   }
   if(task==='tactics'){data.order=input(host,'maneuver'+idx);data.formation=input(host,'form'+idx)}
   if(task==='scrap'&&!root.confirm(ctx.t('拆解後船體消失，確定拆解？','解体すると船体を失います。解体しますか？')))return null;
   return operate('ship',data);
  }
 };
 panels.navy={title:oldNavy.title};
 for(const method of ['render','bind','order'])panels.navy[method]=(ctx,...rest)=>
  (prod(ctx)?.stage>=5?newNavy:oldNavy)[method]?.(ctx,...rest);
 const oldMarket=panels.market;
 function grainReliefKind(order,t){
  if(order.private)return t('民運入市','民間市場へ');
  return order.buyer===order.seller?t('境內調糧','領内輸送'):t('跨境購糧','他勢力から買付');
 }
 function grainReliefRows(orders,id,t,line){
  let granary=0,market=0,held=0;
  for(const o of orders){
   if(o.target!==id||o.returning||o.cargo[0].amount<=3)continue;
   const qty=o.cargo[0].amount*100;
   if(o.reason)held+=qty;
   else if(o.private)market+=qty;
   else granary+=qty;
  }
  return line(t('備荒在途 · 官倉／民市','備蓄輸送中 · 官倉／市'),fmt(granary)+'／'+fmt(market))+
   (held?line(t('受阻待運','輸送保留'),fmt(held)):'');
 }
 function ledgerOrders(ctx){
  const {game,t,city}=ctx,p=prod(ctx);
  const mine=o=>[o.buyer,o.seller].includes(game.player);
  const reasons={...delays,warehouse:['倉滿，等待卸糧','満倉のため荷下ろし待ち'],ownership:['發貨或收貨城易主','発送都市・受取都市の陥落'],guard:['待集結護送','護送待ち']};
  const line=o=>escape(city(o.source))+' → '+escape(city(o.target));
  const held=Object.entries(p.unclaimed).filter(([k])=>k.startsWith(game.player+'|')).map(([k,n])=>{
   const [,home,g]=k.split('|');
   return '<p>'+escape(city(home))+' · '+label(t,g)+' × '+n+t(' · 待收復或騰出庫位',' · 奪還・倉庫の空き待ち')+'</p>';
  }).join('');
  const suspended={ownership:['易主終止','陥落により終了'],books:['命令書不足','命令書不足'],
   market:['路況、供需或配額不符','経路・需給・枠の条件外'],price:['超出約價','価格条件外'],funds:['金錢不足','資金不足']};
  const series=(p.contracts||[]).filter(mine).map(c=>{
   const principal=(c.sale?c.seller:c.buyer)===game.player;
   const reason=c.reason?t(...suspended[c.reason]):'';
   const cap=c.sale?t('最低貨款 ','最低売価 ')+c.cash:t('到岸上限 ','総額上限 ')+(c.cash+c.fee+5*c.escort);
   const remaining=c.left?t('距下期 ','次回まで ')+(c.next-game.turn)+t(' 旬',' 旬'):t('已結束','終了');
   return '<fieldset><legend>#'+c.id+'　'+line(c)+'</legend>'+label(t,c.good)+' × '+c.amount+' · '+cap+' 金'+
    '<p>'+remaining+' · '+t('餘 ','残り ')+c.left+' / '+c.months+t(' 期 · 跳過 ',' 回 · 見送り ')+c.missed+(reason?' · '+reason:'')+'</p>'+
    (principal&&c.left?linkedButton('cancel_supply',t('解除後續供貨','以降の契約を解除'),c.id):'')+'</fieldset>';
  }).join('');
  return '<h3 data-contracts>'+t('長期供貨合同','定期取引')+'</h3>'+(series||'<p>'+t('尚無合同。查價後可選擇按月供貨。','契約なし。見積後に定期取引を選択できます。')+'</p>')+'<h3>'+t('商隊運單','商隊輸送')+'</h3>'+held+
   (p.orders.filter(mine).map(o=>'<fieldset><legend>#'+o.id+'　'+line(o)+'</legend>'+
    (o.cargo[0].good==='grain'&&o.cargo[0].amount>3?grainReliefKind(o,t)+' · ':'')+
    (o.private?t('民間商隊 · 不耗命令書','民間商隊・命令書不要')+' · ':'')+
    (o.reason?t(...reasons[o.reason])+' · '+o.wait+t(' 旬',' 旬'):o.returning?t('折返','返送'):t('在途','輸送中'))+
    o.cargo.map(a=>'<p>'+label(t,a.good)+' × '+a.amount+'　'+escape(city(a.node))+
      (a.step===a.legs.length?t(' · 待交割',' · 引渡待ち'):' → '+escape(city(a.legs[a.step].city)))+
      '　'+a.elapsed+'/'+a.days+t(' 日',' 日')+'</p>').join('')+
    (!o.private&&o.buyer===game.player&&o.wait>=2&&!o.returning?linkedButton('recall',t('折返','返送'),o.id)+linkedButton('extend',t('延約','延長'),o.id):'')+'</fieldset>').join('')||t('無在途運單','輸送なし'))+
   '<details><summary>'+t('交割記錄','受渡記録')+'</summary>'+p.archive.filter(mine).slice(-12).reverse().map(o=>'<p>#'+o.id+' '+line(o)+'　'+label(t,o.good)+' × '+o.amount+
    (o.good==='grain'&&o.amount>3?' · '+grainReliefKind(o,t):'')+
    (o.private?t(' · 民間商隊',' · 民間商隊')+(o.returned?'':t(' · 關稅 ',' · 関税 ')+o.private.duty+t(' · 淨利 ',' · 純益 ')+o.private.margin+t(' · 貨款',' · 代金')):'')+
    (o.units&&!o.returned?' · '+label(t,o.payment)+' × '+o.units:'')+' · '+o.cash+' 金 · '+o.turns+t(' 旬',' 旬')+(o.returned?t(' · 已退',' · 返送済'):'')+'</p>').join('')+'</details>';
 }
 const foodGoods=['dried_meat','dried_fish','livestock'];
 const foodLabels={
  dried_meat:['脯臘 50 份','保存肉 50食'],dried_fish:['乾鹽魚 50 份','保存魚 50食'],livestock:['肉畜 5 頭','食肉用家畜 5頭'],
  meat:['肉','肉'],fish:['魚','魚'],fresh:['鮮','生'],dry:['乾製','干物'],brine:['鹽漬','塩蔵'],none:['不加工','加工なし'],
  chicken:['家雞','鶏'],hill_chicken:['山地雞','山地の鶏'],mixed_fowl:['雞鴨兼養','鶏と鴨'],waterfowl:['鴨鵝','鴨とガチョウ'],pastoral:['牧群','放牧'],
  delivered:['已交割','引渡済'],expired:['途中過期','期限切れ'],captured:['易主失貨','陥落で喪失'],blocked:['斷路失貨','途絶で喪失']
 };
 Object.assign(items,foodLabels);
 panels.food={
  title:['糧肉魚','糧・肉・魚'],
  render(ctx){
   const {game,catalog,id,t,city}=ctx,f=game.extension.food,r=f.cities[id],a=catalog.city_food[id];
   const name=k=>t(...foodLabels[k]),m=r.meal,stock=game.cities[id].grain;

   const flows=[[t('田糧','穀物'),0],[t('牧群乳肉','乳・肉'),1],[a.poultry==='pastoral'?t('家養','家畜'):t('豬禽','豚・家禽')+' · '+name(a.poultry),2],
    [t('淡水魚','淡水魚'),3],[t('近海魚','近海魚'),4]];
   const table='<table class="food-flow"><thead><tr>'+[t('月產預估','月産予想'),t('基準','基準'),t('災損','被害'),t('實產','生産')].map(k=>'<th>'+k+'</th>').join('')+
    '</tr></thead><tbody>'+flows.map(([k,i])=>'<tr><th>'+k+'</th><td>'+fmt(a.normal[i])+'</td><td>'+fmt(a.loss[i])+'</td><td>'+fmt(a.output[i])+'</td></tr>').join('')+'</tbody></table>';
   const ledger='<fieldset><legend>'+t('軍民供給','軍民への配給')+'</legend><p>'+t('現存　糧 ','保有　糧 ')+fmt(stock)+'　肉 '+fmt(a.held[0])+'　魚 '+fmt(a.held[1])+
    '</p><p>'+t('月需 ','月の需要 ')+fmt(a.need)+t('　產需差 ','　生産差 ')+(a.net>0?'+':'')+fmt(a.net)+t('　現糧可支 ','　備蓄期間 ')+coverage(ctx.front?.days,t)+'</p><p>'+
    t('月糧俸 ','月の俸糧 ')+fmt(catalog.city_agriculture?.[id]?.wage_grain??catalog.military_logistics?.[id]?.wage_grain??0)+
    t('　月淨糧 ','　月収支 ')+fmt(ctx.front?.net)+'</p><p>'+
    (m.need!=null?t('上旬應付 ','前旬の需要 ')+m.need+'　'+t('已供　糧 ','支給　糧 ')+m.grain+'　肉 '+m.meat+'　魚 '+m.fish+t('　缺 ','　不足 ')+m.missing:
     t('首次收成前沿用官糧。','初収穫までは官の穀物を利用。'))+'</p>'+table+
    '<p>'+t('本月預留繁育 ','今月の飼育分 ')+a.retained+t(' 份','食')+(a.outbreak?' · '+t('牲畜疫','家畜疫')+' Lv.'+a.outbreak:'')+'</p>'+
    '<p>'+t('肉魚分旬供應。實產含留養，開發與人手影響漁獲。累計折耗 ','肉と魚は旬ごとに配給。生産には飼育分を含みます。漁獲は開発と人員に依存。累計損耗 ')+r.waste+'</p></fieldset>';
   let content='<h3>'+escape(city(id))+' · '+t('糧肉魚','糧・肉・魚')+'</h3>'+ledger;
   const flow=game.extension.taxation?.cities?.[id]?.flow;
   if(flow){
    const local=prod(ctx),market=game.extension.grain_market[id];
    const winter=game.extension.operational_rules?.winter_supply;
    const transit=local.orders.filter(o=>o.cargo[0].good==='grain'&&(o.source===id||o.target===id));
    const line=(key,value)=>'<tr><th>'+key+'</th><td>'+value+'</td></tr>';
    content+='<fieldset data-grain-flow><legend>'+t('糧市與冬賑','穀物市と冬の救済')+'</legend>'+
     '<table class="food-flow"><tbody>'+
     line(t('市存／容量','市の在庫／容量'),fmt(market.stock)+'／'+fmt(market.capacity))+
     (local.market?.version===2?grainReliefRows(transit,id,t,line):'')+
     line(t('上旬民購／官購','前旬の民間購入／官買い'),fmt(flow.private)+'／'+fmt(flow.procured))+
     line(t('上旬官付／賒購','前旬の支払い／掛け買い'),flow.cost+'／'+flow.borrowed+' 金')+
     line(t('本月還款／尚欠','今月の返済／残債'),flow.repaid+'／'+flow.due+' 金')+
     (game.extension.civic_affairs?line(t('本城借餉未還','俸給借入残高'),fmt(game.extension.civic_affairs.loans[id]||0)+' 金'):'')+
     (flow.debtAid!==undefined?
      line(t('協還市欠 · 受／助','市場への返済支援 · 受／払'),flow.debtAid+'／'+flow.debtSent+' 金')+
      line(t('售貨籌俸','俸給に充てる売上'),flow.raised+' 金')+
      line(t('俸糧採買／價款','俸給用の購入量／代金'),fmt(flow.payGrain)+t(' 糧',' 兵糧')+'／'+flow.payCost+' 金')+
      line(t('俸糧協款 · 受／助','俸給用食糧の支援 · 受／払'),flow.payAid+'／'+flow.paySent+' 金')+
      line(t('運費協款 · 受／助','運賃の支援 · 受／払'),flow.freightAid+'／'+flow.freightSent+' 金'):'')+
     line(t('本月民間加工','今月の民間加工'),fmt(flow.processed))+
     line(t('本月官倉售糧','今月の官倉売却'),fmt(flow.sold)+' · '+flow.earned+' 金')+
     line(local.market?.version===2?t('例行調糧 · 發運／訂入','月例輸送 · 発送／発注'):t('本月發運／訂入','今月の発送／発注'),fmt(flow.sent)+'／'+fmt(flow.ordered))+
     line(local.market?.version===2?t('例行調糧 · 運費與護送','月例輸送 · 運賃と護衛費'):t('本月訂糧運費與護送','今月の運賃と護衛費'),flow.freight+' 金')+'</tbody></table>'+
     '<p class="small">'+(winter?
      t('口糧與俸糧共用市集額度。委任後，十一月至二月或受敵時的俸糧可賒至三個月供應額，平時俸糧限一個月。先留俸與工程款，再還欠款。','食糧と俸給米は共通の掛け枠を使います。委任時の俸給米は平時は市の月間供給額まで、11月から2月と敵の接近時は3か月分まで。俸給と工事費を残して返済します。'):
      t('冬季缺糧可向市集賒購，最高按一個月供應量折價。先留俸與工程款，再還欠款。','冬の不足時は市の月間供給額を上限に掛け買い。俸給と工事費を残して返済します。'))+'</p>'+
     (game.extension.civic_affairs?'<p class="small" data-civic-loan>'+t(
      '借餉另計。委任籌俸後，只借本月未能支付的金俸，最多借三個月，額度另受稅收與市集規模限制。易主後本城仍須償還。',
      '俸給の借入は別枠です。俸給調達を委任すると今月の不足分だけを借ります。上限は3か月分で、税収と市場規模にも左右されます。支配勢力が変わっても都市に債務が残ります。')+'</p>':'')+
     '<p>'+(authority(ctx)?t('餘糧經營委任','余剰糧の委任'):t('本城經營委任','この都市の経営委任'))+' · '+((authority(ctx)?.rights.grain??local.towns[id].auto)?t('已啟用','有効'):t('關閉','無効'))+'</p>'+
     '<p class="small">'+(winter?
      t('七月至二月預調糧食，春夏不足兩個月用量時也可求援。扣除在途與待入庫糧，每勢力每月最多兩城訂糧，到貨後入倉。','7月から2月に先行輸送し、春夏も備蓄が2か月分を切れば要請できます。輸送中と入庫待ちを引き、毎月各勢力2都市まで発注。到着時に入庫します。'):
      flow.debtAid!==undefined?
      t('委任後可出售超過一年儲備的餘糧，並以民市售貨補俸。七月至二月提前調運，缺運費時可由境內供糧城補足。到貨後入倉。','委任すると一年分を超える余剰米を売り、市での売上を俸給に充てます。7月から2月に早めに手配し、自勢力の発送元が不足運賃を負担できます。到着時に入庫します。'):
      t('委任後可售一年儲備以上的餘糧。九月至二月安排商隊，接收地以到貨為準。','委任すると一年分を超えた余剰米を売却。9月から2月に輸送を手配し、到着時に入庫します。'))+'</p>'+
     (local.market?.version===2?'<p class="small">'+t(
      '另按旬備荒，九至十一月提前備冬糧。官府優先調運境內餘糧，必要時向可通商勢力求購。民間商隊自籌貨款，送抵後補充民市。',
      '別途、旬ごとに備蓄を補い、9〜11月に冬支度をします。官は領内の余剰米を優先し、必要に応じて交易可能な勢力から購入します。民間商隊は自己資金で仕入れ、到着後に市へ納めます。')+'</p>':'')+
     transit.map(o=>'<p>#'+o.id+' '+escape(city(o.source))+' → '+escape(city(o.target))+' · '+fmt(o.cargo[0].amount*100)+' · '+
      (o.cargo[0].amount>3&&!o.returning?grainReliefKind(o,t)+' · ':'')+
      (o.returning?t('退回中','返送中'):o.wait?t('受阻','足止め'):t('在途','輸送中'))+'</p>').join('')+'</fieldset>';
   }
   if(f.stage>=2){
    const stockLines=r.lots.slice().sort((x,y)=>x.expires-y.expires).map(q=>'<p>'+name(q.method)+name(q.kind)+'　'+q.n+t(' 份 · 尚餘 ','食・残り ')+(q.expires-game.turn)+t(' 旬',' 旬')+'</p>').join('');
    content+='<fieldset><legend>'+t('保鮮與食鹽','加工と塩')+' · '+name(r.method)+'</legend><p>'+
     t('每旬處理上限 200 份。乾製留六成，存 3 旬。鹽漬留八成，存 9 旬，每百份耗鹽 1 批。','毎旬200食まで。干物は6割・3旬、塩蔵は8割・9旬、原料100食ごとに塩1組。')+
     '</p><p>'+t('庫鹽 ','塩の在庫 ')+a.salt+t('　累耗 ','　累計消費 ')+r.salt+'</p>'+
     field(t('加工方式','加工法'),select('foodMethod',['none','dry','brine'].map(k=>[k,name(k)]),r.method))+button('food_method',t('設定工藝','加工法を指定'))+
     (authority(ctx)?'<p>'+t('食品加工與買賣','食品加工・売買')+' · '+(authority(ctx).rights.food?t('已委任','委任中'):t('手動','手動'))+'</p>':'')+
     ((authority(ctx)?.rights.food??prod(ctx).towns[id].auto)&&f.stage===3?'<p>'+t('現由經營委任管理，手動前請在生產頁解除。','経営委任中。手動設定の前に生産で解除してください。')+'</p>':'')+
     '<details><summary>'+t('逐批效期','保存期限')+'</summary>'+(stockLines||'—')+'</details></fieldset>'+
     '<fieldset><legend>'+t('肉畜存欄','飼育頭数')+'</legend><p>'+t('存欄 ','総数 ')+r.herd+t('　種畜 ','　種畜 ')+r.protected+
     t('　可出欄 ','　出荷可 ')+(r.herd-r.protected)+t('　累計繁育 ','　累計繁殖 ')+r.births+t('　損失 ','　損失 ')+r.deaths+'</p>'+
     (r.herd>r.protected?button('food_slaughter',t('宰一頭 · 鮮肉 10 份','一頭を解体・生肉10食')):'')+
     '<p>'+t('耕牛、軍馬不出欄。貨市可交易活畜和耐藏品，鮮品只供本地。','農耕牛・軍馬は保護。市場で家畜と保存食を取引、生鮮品は地元のみ。')+'</p></fieldset>';
    const related=o=>o.source===id||o.target===id;
    const route=o=>escape(city(o.source))+' → '+escape(city(o.target))+'　'+name(o.good)+' × '+o.amount;
    content+='<fieldset><legend>'+t('商隊與交割','交易と受渡し')+'</legend>'+
     (f.orders.filter(related).map(o=>'<p>'+route(o)+'　'+o.elapsed+'/'+o.legs.at(-1).until+t(' 日 · 等待 ',' 日・待機 ')+o.wait+' 旬</p>').join('')||'—')+
     f.history.filter(related).slice(-5).reverse().map(o=>'<p>'+route(o)+' · '+name(o.result)+'</p>').join('')+'</fieldset>';
   }
   if(f.stage===3){
    const l=catalog.city_labor[id],water=r.rights[1]+r.rights[2];
    content+='<fieldset><legend>'+t('漁場與軍需','漁場と軍需')+'</legend>'+
     (water?'<p>'+t('漁場等級 ','漁場レベル ')+r.level+'/2　'+t('在業漁戶 ','漁業従事者 ')+(l?.jobs.fishers||0)+
      t('　水軍徵用 ','　水軍徴用 ')+Math.min(40+20*r.level,l?.jobs.sailors||0)+'</p>'+
      (r.level<2?button('food_landing',t('擴建漁場 · 20 人','漁場拡張・20人')+' · '+120*(r.level+1)+' 金'):'')+
      '<p>'+t('在水軍基地編隊會徵調漁戶，解散後復工。','水軍基地での編成時に漁民を徴用し、解散後に復帰します。')+'</p>':'')+
     '<p>'+t('遠征部隊在己方城站按日領耐藏品，累計 ','遠征軍は自領の経由地で当日分の保存食を受領。累計 ')+r.field+'</p></fieldset>'+laborPanel(l,t);
   }
   return content;
  },
  order(ctx,key,host){
   return key==='food_method'?operate(key,{method:input(host,'foodMethod')}):operate(key);
  }
 };
 // Only select a live bid. No purchase, reservation or second request here.
 function compareGrain(ctx,bids,turns){
  const {t,id,catalog,city,game}=ctx;
  const forecast=grainForecast(catalog.strategic_granary?.cities[id]);
  const cutoff=forecast?.gap>0?forecast.first:null;
  const choices=[true,false].map(own=>{
   const match=b=>(game.cities[b.source]?.owner===game.player)===own;
   // Grain consumed in the deadline turn may be due before unloading.
   let i=Number.isInteger(cutoff)?bids.findIndex(b=>match(b)&&turns(b)<cutoff):-1;
   if(i<0)i=bids.findIndex(match);
   const title=own?t('境內調糧','国内輸送'):t('外購','他勢力');
   if(i<0)return '<div>'+title+' · '+t('暫無報價','見積なし')+'</div>';
   const b=bids[i],eta=turns(b);
   return '<div><button type="button" data-pick-bid="'+i+'">'+title+' · '+escape(city(b.source))+'</button> '+
    (b.payment?escape(label(t,b.payment))+' × '+b.units+' ＋ ':'')+fmt(b.cash+b.fee)+' 金 · '+eta+t(' 旬',' 旬')+
    (!b.payment&&b.amount>1?' · '+root.GameOrderConfirmation.landedPrice(b.cash+b.fee,b.amount,root.GameI18n.locale):'')+
    (Number.isInteger(cutoff)&&eta>=cutoff?t(' · 恐趕不上',' ・遅延の恐れ'):'')+'</div>';
  });
  return supplySummary(ctx,true)+'<div class="supply-summary">'+choices.join('')+'</div>';
 }
 const physicalMarket={
  render(ctx){
   const {t,game,catalog,id,city}=ctx,p=prod(ctx),data=catalog.council.industry,r=p.towns[id],v=data.cities[id];
   const opts=data.goods.filter(g=>g!=='vine'||v.plans.vine.allowed).map(g=>[g,
    g==='salt'&&p.stage>=8?t('舊庫鹽','旧在庫の塩'):label(t,g)]);
   const local=catalog.council.economy[id].markets.filter(([k])=>game.cities[k].owner===game.player);
   const regions=[...new Set(Object.values(game.cities).map(c=>c.owner))].filter(x=>x!=='neutral'&&x!==game.player);
   const aid=['pack','woodox','horsecart'].filter(g=>r.stock[g]);
   return '<h3>'+escape(city(id))+' · '+t('實物商路','現物取引')+'　'+label(t,p.policy[game.player]||'gold')+'</h3>'+
    officeSummary(t,r)+'<p>'+(p.market?t('非糧物產可售往有需求且可通商的城池，路程最多九十日。主糧仍限鄰城。','兵糧以外は需要と通商路がある都市に最長90日で売却。兵糧は隣接都市のみ。'):t('出售限有需求的鄰城。','売却先は需要のある隣接都市。'))+(p.stage>=7?t('護送可免聯運集結延誤。','護送で乗継経路の出発待ちを省略。'):'')+'</p><fieldset class="commerce-quote"><legend>'+t('選貨與比價','品目・見積')+'</legend>'+
    field(t('交易方向','取引方向'),select('direction',[['buy',t('採購／調撥','購入・移送')],['sell',t('向外出售','他勢力へ売却')]]))+
    field(t('貨物','品目'),select('good',game.extension.food?.stage>=2?opts.concat(foodGoods.map(k=>[k,label(t,k)])):opts))+field(t('數量','数量'),select('qty',[1,2,3].map(n=>[n,n+t(' 批',' 組')])))+
    field(t('排序','並び順'),select('sort',[['cheap',t('最低到岸價','総額順')],['fast',t('最早到貨','到着順')]]))+
    '<p data-balance></p><button type="button" data-inquire>'+t('查詢商路','見積を取得')+'</button><div data-bids></div>'+
    (p.stage>=7?'<label data-escort><input type="checkbox" name="escort">'+t('護送 · 5 金，聯運免等候一旬','護送・5金、複数区間の待機1旬を省略')+'</label>':'')+
    (aid.length?field(t('器具','輸送用具'),select('aid',[['',t('不用器具','器具なし')],...aid.map(k=>[k,label(t,k)+t(' · 陸運費減三分之一，最多 10 金','・陸路運賃を最大10金軽減')])])):'')+
    button('shipOrder',t('確認訂單','発注確定'))+'</fieldset>'+
    '<details class="commerce-policy"><summary>'+t('自留與出口限制','留保・輸出制限')+'</summary>'+
    '<p>'+t('上限為 0 即禁售。船體須先修復、卸編入庫。','上限0で禁輸。船は修理・編成解除後に売却。')+'</p>'+
    field(t('出口貨物','輸出品'),select('product',opts))+field(t('最低自留','留保数'),number('reserve',0,12))+field(t('每月外售上限','月間上限'),number('limit',0,12))+
    field(t('每批最低估算毛利','最低見込み粗利'),number('profit',0,200))+
    field(t('交易對象','取引先'),select('partner',[['',t('所有可通商勢力','交易可能な全勢力')],...regions.map(k=>[k,ctx.faction(k)])]))+button('policy',t('設定出口','輸出設定'))+'</details>'+
    ledgerOrders(ctx)+(local.length?'<details><summary>'+t('遷戶','移住')+'</summary>'+field(t('遷入城','移住先'),select('move',local.map(([k])=>[k,city(k)])))+
    field(t('遷戶人數','移住人数'),select('amount',[100,500,1000].map(n=>[n,n+t(' 人',' 人')])))+button('migrate',t('遷戶','移住'))+'</details>':'');
  },
  bind(ctx,host){
   const {t,id,game,catalog,city}=ctx,p=prod(ctx),r=p.towns[id],v=catalog.council.industry.cities[id];
   const get=k=>host.querySelector('[name="'+k+'"]'),value=k=>get(k).value;
   const list=host.querySelector('[data-bids]'),submit=host.querySelector('[data-order=shipOrder]');
   const inquiry=host.querySelector('[data-inquire]');
   const pin=ctx.mapMarket?.origin?ctx.mapMarket:null;
   let requested=pin?.months||'1';
   if(pin){
    const origin=escape(city(pin.origin));
    const summary=pin.peer?t('指定交易城 · ','取引先指定・'):t('本方產地 · ','自都市の産地・');
    inquiry.insertAdjacentHTML('beforebegin','<p data-market-site>'+summary+origin+'</p>');
   }
   let requestId=0;
   function balance(){
    if(get('escort'))get('escort').checked=false;
    if(get('aid'))get('aid').value='';
    ++requestId;host.chosen=null;submit.disabled=true;inquiry.disabled=false;list.textContent='';
    const g=value('good'),sell=value('direction')==='sell';
    if(p.market)get('sort').options[0].textContent=sell?t('最高貨款','売価の高い順'):t('最低到岸價','総額順');
    if(foodGoods.includes(g)){
     const f=game.extension.food.cities[id];
     const n=g==='livestock'?Math.floor((f.herd-f.protected)/5):Math.floor(f.lots.filter(q=>q.method!=='fresh'&&q.kind===(g==='dried_meat'?'meat':'fish')).reduce((a,q)=>a+q.n,0)/50);
     host.querySelector('[data-balance]').textContent=t('現有 ','在庫 ')+n+t(' 批 · 僅報到貨時仍有效的貨物。斷路三旬或易主會失貨，退貨款，運費不退。','組・到着時に有効な品のみ。3旬の遮断・陥落で喪失、代金のみ返却。');
     if(get('escort'))get('escort').parentElement.hidden=true;
     if(get('aid'))get('aid').parentElement.hidden=true;
     return;
    }
    if(g==='grain'&&v.grainLedger){
     const l=v.grainLedger,fmt=n=>n.toLocaleString('en-US');
     const quota=Math.max(0,v.policy[g].limit-(r.used[g]||0));
     const rows=[
      [t('實存／倉容','在庫／容量'),fmt(game.cities[id].grain)+'／'+fmt(l.capacity)],
      [t('可動用','使用可'),fmt(l.free)],[t('戰略封存','戦略備蓄'),fmt(l.strategic)],
      [t('已承諾','引当済'),fmt(l.committed)],[t('在途','輸送中'),fmt(l.incoming)],
      [t('其中商隊待運','うち商隊待機'),fmt(l.held)],[t('退回待領','返送受取待ち'),fmt(l.waiting)],
      [t('可再收','受取余力'),fmt(l.room)],[t('可調撥批數','移送可能数'),fmt(l.lots)],
      [t('自留／剩餘出口批額','留保／残り輸出枠'),v.policy[g].reserve+'／'+quota]
     ];
     host.querySelector('[data-balance]').innerHTML=rows.map(([k,n])=>
      '<span class="grain-amount"><span>'+k+'</span><b>'+n+'</b></span>').join('')+
      '<small>'+t('每批含糧 100。待運計入在途，抵達才入倉。','1組は兵糧100。待機中も輸送中に含み、到着時に入庫します。')+'</small>';
    }else{
     const pending=p.orders.filter(o=>!o.returning&&!o.private).flatMap(o=>o.cargo).filter(a=>a.to===id&&a.good===g).reduce((n,a)=>n+a.amount,0);
     host.querySelector('[data-balance]').textContent=t('現有 ','在庫 ')+(g==='grain'?Math.floor(game.cities[id].grain/100):(r.stock[g]||0))+
       t(' · 自留 ',' · 留保 ')+v.policy[g].reserve+t(' · 在途 ',' · 輸送中 ')+pending+t(' · 本月可外售額 ',' · 今月の輸出枠 ')+Math.max(0,v.policy[g].limit-(r.used[g]||0))+
       (v.rates?.[g]?t(' · 本地行情 ',' · 現地相場 ')+v.rates[g]+'%'+t(' · 尚需 ',' · 不足 ')+v.demand[g]+t(' 批',' 組'):'');
    }
    if(get('escort'))get('escort').parentElement.hidden=true;
    if(get('aid'))get('aid').parentElement.hidden=sell;
   }
   function limits(){
    const row=v.policy[value('product')];
    for(const k of ['reserve','limit','profit','partner'])get(k).value=row[k];
   }
   get('product').onchange=limits;limits();
   for(const k of ['good','direction','qty','sort'])get(k).onchange=balance;
   balance();
   inquiry.onclick=async()=>{
    balance();const token=requestId,sell=value('direction')==='sell';
    const key=sell?'sell':'buy';
    inquiry.disabled=true;list.textContent=t('查價中…','照会中…');
    try{
     const url='/api/industry?'+new URLSearchParams({city:id,good:value('good'),count:value('qty'),direction:key,revision:ctx.view().revision});
     const result=await ctx.request(url);
     if(token!==requestId||!list.isConnected||result.revision!==ctx.view().revision)return;
     const bids=pin?.peer?result.offers.filter(b=>(sell?b.target:b.source)===pin.peer):result.offers;
     if(pin?.peer&&!bids.length){
      list.textContent=city(pin.peer)+t(' 暫無相符報價。請核對庫存、需求、預算、出口限制及路權。',' の見積なし。在庫・需要・予算・輸出制限・通行権を確認してください。');
      return;
     }
     if(!bids.length&&foodGoods.includes(value('good'))){
      list.textContent=t('沒有能如期交割的貨物。請核對可出欄數、加工品效期、運力及通商關係。','期限内に届く品がありません。出荷数・期限・輸送力・通商関係を確認してください。');
      return;
     }
     if(!bids.length&&!sell&&value('good')==='grain'){
      list.innerHTML=compareGrain(ctx,[],()=>0)+'<p>'+t('請核對庫存、自留、外交及路況。','在庫、留保、外交関係、通行を確認してください。')+'</p>';
      return;
     }
     if(!bids.length){list.textContent=t('暫無報價。請核對供需、預算、自留與禁售、外交、通行和港口。','見積なし。需給・予算・禁輸・外交・経路・港を確認してください。');return}
     const cost=b=>b.fee+b.unit*b.amount;
     const arrival=b=>b.turns??Math.max(...b.cargo.map(a=>Math.ceil(a.days/10)+
      (!foodGoods.includes(b.good)&&p.stage>=7&&a.legs.length>1?1:0)));
     if(value('sort')==='fast')bids.sort((a,b)=>arrival(a)-arrival(b)||a.days-b.days||cost(a)-cost(b));
     else if(sell&&p.market)bids.sort((a,b)=>b.cash-a.cash||a.days-b.days);
     else bids.sort((a,b)=>cost(a)-cost(b)||a.days-b.days);
     const grainBuy=!sell&&value('good')==='grain';
     list.innerHTML=(grainBuy?compareGrain(ctx,bids,arrival):'')+field(t('報價','見積'),select('bid',bids.map((b,i)=>[i,city(sell?b.target:b.source)+' · '+(b.payment?label(t,b.payment)+' × '+b.units+' ＋ ':'')+
      (sell?b.cash:b.cash+b.fee)+' 金 · '+b.days+t(' 日',' 日')])))+'<p data-terms></p>';
     list.insertAdjacentHTML('beforeend',field(t('供貨期數','契約期間'),select('months',[
      [1,t('單次','今回のみ')],...[3,6,12].map(n=>[n,n+t(' 個月 · 每月一批次','か月・毎月1回')])]))+'<small data-renewal></small>');
     const update=()=>{
      if(token!==requestId)return;
      const b=bids[+value('bid')];
      const perishable=foodGoods.includes(b.good);
      const guard=!perishable&&!sell&&p.stage>=7&&b.cargo.some(a=>a.legs.length>1);
      if(get('escort'))get('escort').parentElement.hidden=!guard;
      const escort=guard&&get('escort').checked,aid=!perishable&&!sell&&get('aid')?.value||'';
      const discount=aid?Math.min(10,Math.floor(b.fee/3)):0;
      const bill=b.cash+b.fee-discount+(escort?5:0);
      const pay=b.payment?label(t,b.payment)+' × '+b.units+' ＋ ':'';
      const lines=b.cargo.map(a=>label(t,a.good)+' × '+a.amount+'　'+city(a.from)+a.legs.map(e=>' → '+city(e.city)+
       ' ('+t(...{land:['陸','陸'],river:['河','河'],sea:['海','海']}[e.mode])+' '+e.until+t('日','日')+')').join('')+(a.market?t(' · 互市',' · 互市'):''));
      if(b.sourceRate)lines.push(t('產地行情 ','産地相場 ')+b.sourceRate+'% · '+t('收貨地行情 ','到着地相場 ')+b.targetRate+'%');
      const turns=escort?Math.max(...b.cargo.map(a=>Math.ceil(a.days/10))):arrival(b);
      if(grainBuy){
       const store=catalog.strategic_granary?.cities[id],books=catalog.command_books?.factions?.[game.player]?.remaining;
       const stock=store?.available??game.cities[id].grain;
       lines.push(t('到貨後可用糧試算 ','到着後の使用可能量 ')+fmt(stock)+' → '+fmt(stock+b.amount*100)+
        t('（不計期間收支）','（期間中の増減を除く）')+(Number.isInteger(books)?t(' · 命令書餘 ',' ・残り命令書 ')+books:''));
      }
      if(b.source==='jinlin'&&b.payment==='silver'){
       lines.push(t('金鄰稱銀 · 銀錠 ','金隣の秤量銀・銀塊 ')+b.units+t(' 批，折合 ',' 組、換算 ')+(b.unit*b.amount-b.cash)+' 金');
      }
      if(b.turns&&b.good==='grain'&&!sell&&!b.payment)
       lines.push(root.GameOrderConfirmation.landedPrice(bill,b.amount,root.GameI18n.locale));
      lines.push(t('預計交割 · 約 ','引渡見込・約 ')+turns+t(' 旬',' 旬'));
      const blocked=aid&&!b.cargo[0].legs.some(e=>e.mode==='land');
      list.querySelector('[data-terms]').textContent=lines.join('\n')+'\n'+(sell?t('售貨收入 ','受取額 ')+b.cash+' 金':
       t('貨款 ','代金 ')+pay+b.cash+t(' 金 · 運費 ',' 金・運賃 ')+(bill-b.cash)+t(' 金 · 實付 ',' 金・支払 ')+pay+bill+' 金')+
       (blocked?t(' · 限陸路器具',' · 陸路専用'):'')+(b.payment?t(' · 雙方到齊才交割',' · 双方到着後に決済'):'');
      submit.disabled=!!blocked||(!sell&&bill>game.cities[id].gold);
      const term=get('months'),eligible=!perishable&&!aid&&!b.payment;
      const incompatible=!eligible&&+requested>1;
      term.disabled=!eligible&&!incompatible;
      term.value=requested;
      if(incompatible){
       submit.disabled=true;host.chosen=null;
       list.querySelector('[data-renewal]').textContent=t('本報價不支援合同。請選其他報價、移除器具或改選單次。','この条件では定期契約できません。別の見積を選び、用具を外すか単発に変更してください。');
       return;
      }
      const months=+term.value,series=months>1;
      const cap=sell?t('每期貨款不低於 ','毎回の売価下限 ')+b.cash:t('每期到岸費用不高於 ','毎回の総額上限 ')+bill;
      list.querySelector('[data-renewal]').textContent=series?
       cap+t(' 金。含本次，每次發運用一命令書。未達條件跳過當期，易主終止。解約不撤回在途貨物。',' 金。初回を含め発送ごとに命令書1枚。条件外の月は見送り、陥落時は終了。解約後も輸送中の荷は届きます。'):
       eligible?'':t('易貨、食品與使用器具的運單限單次。','物々交換・生鮮加工品・輸送用具の使用は単発のみ。');
      if(series&&(p.contracts||[]).filter(c=>c.left).length>=12){
       submit.disabled=true;
       list.querySelector('[data-renewal]').textContent=t('已達十二份合同上限。','契約上限の12件です。');
      }
      host.chosen=perishable?operate('food_trade',{bid:b,direction:key}):operate(key,{bid:b,escort,aid,...(series?{months}:{})});
     };
     if(+requested>1){
      // A map contract must never silently turn into a one-off barter.
      const cash=bids.findIndex(b=>!b.payment&&!foodGoods.includes(b.good));
      if(cash>=0)get('bid').value=String(cash);
     }
     get('months').onchange=()=>{requested=value('months');update()};
     get('bid').onchange=update;
     for(const pick of list.querySelectorAll('[data-pick-bid]'))pick.onclick=()=>{
      get('bid').value=pick.dataset.pickBid;
      update();get('bid').focus();
     };
     if(get('escort'))get('escort').onchange=update;
     if(get('aid'))get('aid').onchange=update;
     update();
    }catch(e){if(token===requestId)list.textContent=e.message}
    finally{if(token===requestId)inquiry.disabled=false}
   };
  },
  order(ctx,key,host,el){
   if(key==='shipOrder')return host.chosen;
   if(key==='policy')return operate(key,{good:input(host,'product'),partner:input(host,'partner'),
    reserve:+input(host,'reserve'),limit:+input(host,'limit'),profit:+input(host,'profit')});
   if(key==='migrate')return oldMarket.order(ctx,key,host);
   return operate(key,{id:Number(el.dataset.ref)});
  }
 };
 // The legacy market still manages migration and its workshops up to stage 3.
 panels.exchange={title:['貨市','市場'],...physicalMarket};

 // All links go through the original panels and the current revision's permissions.
 const groups=[
  ['army',['軍情','軍情'],['front','posts','navy','allies','district']],
  ['city',['城政','都市内政'],['construction','food','taxation','industry']],
  ['trade',['貿易運輸','交易輸送'],['exchange','revenue','freight','market']],
  ['people',['人事委任','人事委任'],['delegate','specialists','family']],
  ['history',['外交史事','外交史実'],['stories','ties']]
 ];
 const captions={
  exchange:['貨市比價','商品見積'],revenue:['民市收支','市場収支'],freight:['邊境互市','辺境互市'],
  market:['商路與遷戶','交易・移住'],allies:['會師','共闘'],district:['軍團','軍団']
 };
 const shortcuts={
  army:[['supply','調糧與救援','輸送・救援'],['aid','向盟軍求糧','援糧要請']],
  city:[['develop','城池開發','都市開発'],['prevention','整備與防災','整備・防災'],['facilities','城內設施','都市施設']],
  trade:[['regional','區域市場與調糧','地域市場・輸送'],['granary','戰略糧倉','戦略備蓄'],['transfer','水陸中轉','水陸中継']],
  people:[['domestic','內政官與委任','内政担当'],['staff','地方文吏','地方文吏'],['officers','太守與武將','太守・武将']],
  history:[['diplomacy','勢力外交','勢力外交'],['marriage','外交聯姻','婚姻外交']]
 };
 const fmt=n=>Number.isFinite(n)?n.toLocaleString('en-US'):'—';
 function coverage(days,t){
  if(!Number.isFinite(days))return '—';
  return Math.floor(days/10)+t(' 旬',' 旬')+(days%10?' '+days%10+t(' 天',' 日'):'');
 }
 // Only preferences survive a different city or turn. Prices, partners,
 // escorts, permissions and confirmation tokens never leave the active page.
 const preferences=new Map();
 const clearPreferences=()=>preferences.clear();
 function navigation(ctx,pages){
  const {t,owned,links={}}=ctx;
  const available=groups.map(([id,label,keys])=>[id,t(...label),keys.filter(k=>pages.includes(k))])
   .filter(([,label,keys])=>keys.length);
  const item=(k,attr,label)=>'<button type="button" data-'+attr+'="'+k+'" aria-pressed="false">'+label+'</button>';
  const primary=available.length<2?'':'<div class="council-groups">'+
    available.map(([id,label])=>item(id,'group',label)).join('')+'</div>';
  return '<nav aria-label="'+t('軍議選單','軍議メニュー')+'">'+primary+
   available.map(([id,label,keys])=>'<div class="council-pages" data-pages="'+id+'" hidden>'+
    keys.map(k=>item(k,'tab',t(...(captions[k]||panels[k].title)))).join('')+
    (owned?shortcuts[id].filter(([k])=>links[k]).map(([k,zh,ja])=>
      '<button type="button" data-jump="'+k+'">'+t(zh,ja)+'</button>').join(''):'')+
   '</div>').join('')+'</nav><section class="council-content" tabindex="0"></section>';
 }
 const military = root?.GameMapMilitary?.create();
 async function readReport(view,request){
  const {game,catalog,revision}=view;
  const report=await military.read({game,catalog,revision,request});
  if(report.council?.construction)workBooks.set(view,report.council.construction);
  return report;
 }
 function chooseOption(el,value){
  if(![...el.options].some(o=>o.value===value&&!o.disabled))return false;
  el.value=value;return true;
 }
 // Retain UI state only within this council visit. Rebuild all candidate
 // rows, pairings, costs and actions from the committed revision.
 const sectionKey=d=>d.hasAttribute('data-family')?'pair:'+d.dataset.family:
  d.hasAttribute('data-social')?'social':d.hasAttribute('data-civic-family')?'civic':d.className;
 function familyDraft(host){
  const value=name=>host.querySelector('[name='+name+']')?.value;
  const fields=['change-city','bond-city','bond-a','bond-b','bond-filter'].map(k=>[k,value(k)]);
  const lists={};
  for(const box of host.querySelectorAll('.match-picker')){
   const select=box.querySelector('select[name]'),pane=box.querySelector('.match-scroll');
   lists[select.name]={value:select.value,index:select.selectedIndex,scroll:pane.scrollTop,left:pane.scrollLeft,
    search:box.querySelector('input').value,sort:box.querySelector('select').value};
  }
  const opened=new Map([...host.querySelectorAll('details')].map(d=>[sectionKey(d),d.open]));
  return {union:value('union'),method:value('method'),fields,lists,opened,bonds:host.querySelector('.bond-list')?.scrollTop};
 }
 function restoreFamilyScroll(host,draft){
  for(const d of host.querySelectorAll('details')){
   const key=sectionKey(d);
   if(draft.opened.has(key))d.open=draft.opened.get(key);
  }
  for(const box of host.querySelectorAll('.match-picker')){
   const pane=box.querySelector('.match-scroll'),saved=draft.lists[box.dataset.matchList];
   if(saved){pane.scrollTop=saved.scroll;pane.scrollLeft=saved.left;}
  }
  const bonds=host.querySelector('.bond-list');
  if(bonds)bonds.scrollTop=draft.bonds||0;
 }
 let serial = 0, stopLanguage;

 async function open(api,id,tab='front',scroll=0,familyState=null) {
  const v=api.view(), {game,catalog}=v, {dialog}=api;
  if (!game || game.phase!=='city' || !game.cities[id]) return;
  stopLanguage?.();
  const token=++serial;
  const t=(zh,ja)=>root.GameI18n.locale==='ja'?ja:zh;
  const title=t('軍議','軍議')+' · '+api.city(id);
  const actions=(api.manage&&game.cities[id].owner===game.player?'<button type="button" data-realm-open>'+t('勢力管理','勢力管理')+'</button>':'')+
   '<button data-cancel>'+t('返回','戻る')+'</button>';
  api.dialogue(title,'<div id="strategy" aria-live="polite">'+t('匯整軍情中…','軍情を集計中…')+'</div>',actions);
  const host=dialog.querySelector('#strategy');
  if (!host) return;
  const fresh=()=>serial===token && api.view()===v && host.isConnected && dialog.open;
  try {
   const army=await readReport(v,api.request);
   if(!fresh())return;
   const active=catalog.cities.filter(c=>game.cities[c.id]);
   const report=fronts(root.GameMapGrain.prepare({game,catalog,active}),army);
   const owned=game.cities[id].owner===game.player;
   const ctx={...api,t,id,game,catalog:{...catalog,council:army.council},owned,report,front:report.get(id),options,button,escape};
   if(owned)ctx.urgent=firstShortage(game.cities,game.player,catalog.strategic_granary?.cities);
   const manage=dialog.querySelector('[data-realm-open]');
   if(manage)manage.onclick=()=>{
    if(fresh())api.manage(({construction:'works',food:'finance',taxation:'finance',industry:'trade',exchange:'trade',
     market:'trade',revenue:'trade',freight:'trade',navy:'military',posts:'military',district:'military',allies:'military'})[tab]||'personnel');
   };
   if(army.council?.families){
    familyBooks.set(v,army.council.families);
    familyChoices.set(v,new Map(army.council.families.candidates.map(p=>[p.key,p])));
   }
   const stage=prod(ctx)?.stage||0;
   const pages=Object.keys(panels).filter(k=>(owned||k==='front')&&
     (k!=='posts'||ctx.catalog.council.road_posts?.[id]?.length)&&
     (k!=='construction'||ctx.catalog.council.construction?.length)&&
     (k!=='taxation'||ctx.catalog.city_development?.cities?.[id]?.assessment)&&
     (k!=='revenue'||ctx.catalog.city_development?.cities?.[id]?.revenue)&&(k!=='food'||ctx.catalog.city_food?.[id])&&(k!=='industry'||ctx.catalog.council.freight?.enabled)&&(k!=='exchange'||stage>=3)&&(k!=='market'||stage<4));
   const lastPage=new Map(),positions=new Map();
   const choices='.commerce-quote select:is([name=direction],[name=good],[name=qty],[name=sort]),select[name=bond-filter]';
   const remember=el=>{
    if(el.matches(choices))preferences.set(el.name,el.value);
   };
   host.addEventListener('change',event=>remember(event.target));
   const heading=dialog.querySelector('.dialog-heading');
   const sub=document.createElement('span');
   sub.className='council-date';
   heading.querySelector('h2').prepend(sub);
   const picture=root.GameLoadingCover?.paintings?.({id:catalog.scenario_id})?.find(row=>!row.key);
   if(picture){
    const art=document.createElement('img');
    art.className='council-art';art.alt='';art.src=picture.url;
    heading.prepend(art);
   }
   function prepareNavigation(){
    sub.textContent=game.year+'年 '+game.month+'月 · 第'+game.turn+'旬';
    host.dataset.l10nNative=root.GameI18n.locale;
    host.innerHTML=navigation(ctx,pages);
    for(const el of host.querySelectorAll('[data-group]'))el.onclick=()=>{
     const group=el.dataset.group;
     const first=host.querySelector('[data-pages="'+group+'"] [data-tab]');
     render(lastPage.get(group)||first.dataset.tab);
    };
    for(const el of host.querySelectorAll('[data-tab]'))el.onclick=()=>render(el.dataset.tab);
   }
   host.addEventListener('click',event=>{
     const el=event.target.closest('[data-jump],[data-shortage]');
     if(!el)return;
     if(!fresh()||!owned)return;
     if(el.dataset.shortage===ctx.urgent?.id&&el.dataset.shortage){
      api.openCity(el.dataset.shortage);return;
     }
     const position=host.querySelector('.council-content').scrollTop;
     if(tab==='family')familyState=familyDraft(host);
     // Child forms can replace their entire footer after a command. Watch
     // this visit only and let the form's own cancel/cleanup run first.
     const back=()=>{
      const current=api.view();
      if(serial===token&&current.game?.phase==='city'&&current.game.turn===game.turn&&
         current.game.player===game.player&&current.game.cities[id]?.owner===game.player&&
         current.catalog.scenario_id===catalog.scenario_id&&
         current.game.extension?.campaign_id===game.extension?.campaign_id)return open(api,id,tab,position,familyState);
     };
     ctx.links[el.dataset.jump]?.(back);
     if(!host.isConnected&&dialog.open&&serial===token){
      function detach(){
       dialog.removeEventListener('click',cancel);
       dialog.removeEventListener('close',detach);
      }
      function cancel(e){
       if(serial!==token){detach();return;}
       if(!dialog.open&&e.target.closest('.dialog-actions [data-cancel]')){
        detach();back();
       }
      }
      dialog.addEventListener('click',cancel);
      dialog.addEventListener('close',detach);
     }
   });
   function render(key) {
    if(!fresh())return;
    const body=host.querySelector('.council-content');
    if(key===tab&&body.hasChildNodes())return;
    if(body.hasChildNodes()){
     positions.set(tab,body.scrollTop);
     if(tab==='family')familyState=familyDraft(host);
    }
    tab=pages.includes(key)?key:'front';
    const group=host.querySelector('[data-tab="'+tab+'"]').parentNode.dataset.pages;
    lastPage.set(group,tab);
    for(const nav of host.querySelectorAll('[data-pages]'))nav.hidden=nav.dataset.pages!==group;
    for(const el of host.querySelectorAll('[data-group]'))el.setAttribute('aria-pressed',String(el.dataset.group===group));
    for(const el of host.querySelectorAll('[data-tab]'))el.setAttribute('aria-pressed',String(el.dataset.tab===tab));
    body.setAttribute('aria-label',t(...panels[tab].title));
    host.chosen=null;
    body.innerHTML=panels[tab].render(ctx)+ledger(ctx);
    for(const el of body.querySelectorAll(choices)){
     const value=ctx.mapMarket?.[el.name]??preferences.get(el.name);
     if([...el.options].some(o=>o.value===value))el.value=value;
    }
    host.querySelectorAll('[data-order]').forEach(el=>el.onclick=async()=>{
     if (!fresh()||!owned) return;
     const key=el.dataset.order;
     if(key==='history'){dialog.close();api.history();return;}
     if(key==='buy-grain'){
      preferences.set('good','grain');preferences.set('direction','buy');preferences.set('sort','fast');
      const forecast=grainForecast(catalog.strategic_granary?.cities[id]);
      if(forecast?.gap>0)preferences.set('qty',String(Math.min(3,Math.ceil(forecast.gap/100))));
      positions.delete('exchange');
      render('exchange');
      host.querySelector('[name=qty]')?.focus({preventScroll:true});
      const inquiry=host.querySelector('[data-inquire]');
      inquiry?.click();inquiry?.scrollIntoView({block:'center'});return;
     }
     const payload=panels[tab].order?.(ctx,key,host,el);
     if(!payload)return;
     const position=body.scrollTop;
     if(tab==='family')familyState=familyDraft(host);
     const ok=await api.command('strategy',{city:id,...payload});
     if(serial!==token||!host.isConnected||!dialog.open)return;
     if(!ok&&api.view()===v){el.focus({preventScroll:true});return;}
     const next=api.view(),current=next.game;
     if(current?.phase==='city'&&current.turn===game.turn&&current.player===game.player&&
        current.cities[id]?.owner===game.player&&next.catalog.scenario_id===catalog.scenario_id&&
        current.extension?.campaign_id===game.extension?.campaign_id)open(api,id,tab,position,familyState);
     else dialog.close();
    });
    panels[tab].bind?.(ctx,host,tab==='family'?familyState:null);
    if(tab==='exchange'&&ctx.mapMarket){
     const {contracts,good}=ctx.mapMarket;
     ctx.mapMarket=api.mapMarket=null;
     if(good&&host.querySelector('[name=good]')?.value!==good){
      host.querySelector('[data-bids]').textContent=t('本局無此貨物，請另選貨物查價。','この品は取引できません。別の品を選んでください。');
     }else if(contracts)queueMicrotask(()=>host.querySelector('[data-contracts]')?.scrollIntoView({block:'center'}));
     else host.querySelector('[data-inquire]')?.click();
    }
    const filter=body.querySelector('[name=bond-filter]');
    if(filter?.value)filter.onchange();
    if(tab==='family'&&familyState)restoreFamilyScroll(host,familyState);
    body.scrollTop=positions.get(tab)??0;
   }
   if(scroll)positions.set(tab,scroll);
   ctx.hasGrainTrade=pages.includes('exchange')&&army.council.industry?.goods?.includes('grain');
   prepareNavigation();
   render(tab);
   const languageChanged=()=>{
    if(!fresh())return;
    if(tab==='family')familyState=familyDraft(host);
    const top=host.querySelector('.council-content').scrollTop;
    heading.querySelector('h2').replaceChildren(sub,'軍議 · '+api.city(id));
    dialog.querySelector('[data-cancel]').textContent=t('返回','戻る');
    prepareNavigation();render(tab);
    host.querySelector('.council-content').scrollTop=top;
   };
   const doc=dialog.ownerDocument;
   const detach=()=>{
    doc.removeEventListener('game-language-change',languageChanged);
    dialog.removeEventListener('close',closed);
    stopLanguage=null;
   };
   const closed=()=>{if(!fresh())detach();};
   stopLanguage=detach;
   doc.addEventListener('game-language-change',languageChanged);
   dialog.addEventListener('close',closed);
  } catch(error) {
   if(fresh())host.textContent=t('軍情讀取失敗，請重試。','軍情の取得に失敗しました。')+' '+error.message;
  }
 }
 async function readFamily(view,request){
  if(!familyChoices.has(view)){
   const {game,catalog,revision}=view;
   const army=await military.read({game,catalog,revision,request});
   const choices=army.council?.families?.candidates||[];
   familyChoices.set(view,new Map(choices.map(p=>[p.key,p])));
  }
  return familyChoices.get(view);
 }
 function workQuote(view,key){return workBooks.get(view)?.find(row=>row.key===key);}
 const api={fronts,firstShortage,expectedTalent,historicalPartners,comparePartners,open,clearPreferences,panels,workQuote,workEffect,goods,items,laborText,familyCandidate,marriageTermsFor,marriageAdvice,treatyConfirm,familyChange,bondConfirm,readFamily,readReport,workStatus,impediments};
 if(root)root.GameStrategy=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(typeof window==='object'?window:null);
