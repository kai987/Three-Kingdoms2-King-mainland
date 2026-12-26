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
   if(!f)return '<p>'+t('開局「農政試行」選擇官牛供應或商隊運輸。','開始時の農政設定で官牛の供給か商隊輸送を選んでください。')+'</p>';
   if(!f.enabled)return '<p>'+t('本局仍為即時購牛。切換後新訂單按實際路線計費，到貨才可用。','現在は即時購入です。変更後の注文は経路に応じた運賃が必要で、到着後に使えます。')+'</p>'+button('enable_freight',t('本局啟用商隊運輸','商隊輸送を有効にする'));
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
   if(key==='enable_freight')return root.confirm(t('確定在本局持續啟用商隊運輸？','この戦役で商隊輸送を有効にしますか？'))?{action:key}:null;
   if(key.startsWith('market')){
    const {source,seller,route}=catalog.council.freight.markets[id][Number(key.slice(6))];
    return {action:'open_market',source,seller,route};
   }
   return {action:key,contract:Number(el.dataset.ref)};
  }
 };
 panels.delegate={
  title:['委任','委任'],
  render({game,t,name}){
   const post=game.extension.domestic.factions[game.player],policy=post.policy;
   const mode=game.extension.strategy_council?.development?.[game.player]?.mode||'off';
   const role=id=>id==null?t('空缺','空席'):escape(name(id));
   const toggle=(key,label,on)=>'<label><input type="checkbox" name="'+key+'" '+(on?'checked':'')+'> '+label+'</label>';
   return '<h3>'+t('全勢力委任','勢力全体の委任')+'</h3><p>'+t('民政官','民政官')+'　'+role(post.civil)+'　'+t('軍備官','軍備官')+'　'+role(post.military)+'</p>'+
    '<fieldset>'+toggle('automatic',t('自動選任兩官','両担当官を自動選任'),!post.manual_offices?.length)+
    toggle('personnel',t('登用及補充文吏','登用・文吏の補充'),policy.auto_recruit)+
    toggle('military',t('募兵及訓練','募兵・訓練'),policy.training_enabled&&policy.recruit_enabled)+
    field(t('城池開發','都市開発'),select('development',[['off',t('手動','手動')],['balanced',t('農商均衡','農商均衡')],
     ['land',t('開墾','開墾')],['industry',t('興業','産業振興')]],mode))+'</fieldset>'+
    '<p>'+t('一鍵委任會自動選任兩官，開啟登用、募兵、訓練及農商均衡。原有軍團另行管理。','一括委任で両担当官を自動選任し、登用・募兵・訓練と農商均衡を有効にします。既存の軍団は別に管理します。')+'</p>'+
    '<p>'+t('每旬全勢力至多追加一次城池開發，消耗一本命令書，留金下限','都市開発は毎旬、勢力全体で追加一件まで。命令書一枚を使い、資金の下限は')+' '+policy.gold_floor+
    t('。不會代為出征、聯姻或使用寶物。','。出陣・婚姻・宝物の使用は委任しません。')+'</p>'+
    button('all',t('一鍵委任','一括委任'))+button('custom',t('套用勾選','選択を適用'))+button('stop',t('停止上述自動工作','上記の自動処理を停止'));
  },
  order({t},key,host){
   const all=key==='all', custom=key==='custom';
   const flag=name=>all||custom&&host.querySelector('[name='+name+']').checked;
   if(all&&!root.confirm(t('自動選任兩官並開啟全勢力委任？','両担当官を自動選任し、勢力全体に委任しますか？')))return;
   return {action:'delegate',automatic:flag('automatic'),personnel:flag('personnel'),military:flag('military'),
     development:all?'balanced':custom?input(host,'development'):'off'};
  }
 };
 const birthAreas={plain:'中原',jiangdong:'江東',shu:'巴蜀',south:'嶺南',steppe:'草原',northeast:'東北',
  wa:'倭',islands:'海島',tarim:'西域',sogd:'粟特',persia:'波斯',central:'中亞',gandhara:'犍陀羅',india:'天竺',funan:'扶南',pyu:'驃'};
 function familyRows(ctx,book){
  const {t,name,game}=ctx;
  const yearMonth=m=>Math.floor(m/12)+'年'+(m%12+1)+'月';
  return book.families.map(row=>{
   const [a,b]=row.parents;
   return '<details open><summary>'+escape(name(a))+'　×　'+escape(name(b))+' · '+yearMonth(row.start)+
    (row.widowed?t(' · 喪偶',' · 死別'):'')+' · '+t('子女','子')+' '+row.children.length+'/4</summary>'+
    row.children.map(k=>{
     const portrait=root.GamePortraits?.civilHtml(k.portrait,k.name)||'';
     const source=Object.entries(k.origin).sort((a,b)=>b[1]-a[1]).map(([key,n])=>birthAreas[key]+' '+(Math.round(n*1000/1024)/10)+'%').join(' · ');
     const status=!k.alive?t('已故','死去'):k.serving?t('已登場','登場済み'):k.age<18?t('未成年 · 成人像','未成年・成人時の姿'):t('等待空位','空席待ち');
     return '<div class="family-child">'+portrait+'<div><strong>'+escape(k.name)+'</strong> · '+(k.female?'女':'男')+' · '+k.age+t('歲','歳')+' · '+status+
      '<br>'+yearMonth(k.birth)+t(' 生',' 生まれ')+' · '+escape(source)+'<br>'+
      ['統','武','知','政','魅'].map((label,i)=>label+' '+k.stats[i]).join('　')+'</div></div>';
    }).join('')+'</details>';
  }).join('');
 }
 function ownMatches(ctx){
  return ctx.catalog.council.families.candidates.filter(p=>p.owner===ctx.game.player&&p.city===ctx.id);
 }
 function partnerChoices(ctx,person,kind){
  return ctx.catalog.council.families.candidates.filter(p=>p.female!==person.female&&
   (p.owner===ctx.game.player)===(kind==='internal')&&!p.kin.some(x=>person.kin.includes(x)));
 }
 function describePerson(ctx,p){
  return ctx.name(p.key)+' · '+(p.female?'女':'男')+' '+p.age+ctx.t('歲','歳')+' · '+
   (p.owner!==ctx.game.player?ctx.faction(p.owner)+' · ':'')+ctx.city(p.city);
 }
 panels.family={
  title:['家族','家族'],
  render(ctx){
   const {catalog,t,city,id}=ctx,book=catalog.council.families;
   if(!book)return '<h3>'+t('家族試行','家族の試行')+'</h3><p>'+t('本局開啟後可配婚、聯姻及招親。新推薦的文吏按現役人數調整男女比例，原有人物不變。','この戦役で縁組・外交婚・配偶者探しを有効にします。新しい文吏の男女比は現役人数に応じて変動します。')+'</p>'+button('family_enable',t('本局啟用','この戦役で有効にする'));
   const own=ownMatches(ctx);
   return '<h3>'+escape(city(id))+t(' · 安排婚姻','・縁組')+'</h3>'+
    '<p>'+t('年滿18歲，在城且無配偶。排除已知近親。婚後不必同城或共同出征。','18歳以上、在城の独身者が対象です。判明している近親は除きます。結婚後は同じ都市への滞在や共闘は不要です。')+'</p>'+
    (own.length?'<fieldset class="family-arrange">'+field(t('本城武將','この都市の武将'),select('first',own.map(p=>[p.key,describePerson(ctx,p)])))+
     field(t('方式','方法'),select('method',[['internal',t('本勢力配婚 · 40 金','勢力内の縁組・40 金')],['treaty',t('外交聯姻 · 100 金','外交婚・100 金')],['seek',t('隨機招親 · 120 金','配偶者探し・120 金')]],ctx.diplomatic?'treaty':'internal'))+
     '<label data-partners>'+t('對象','相手')+' <select name="second"></select></label><div data-family-hint></div>'+
     '<div data-family-preview></div>'+button('marry',t('確認婚配 · 命令書 1','縁組を決定・命令書 1'))+'</fieldset>':
     '<p>'+t('本城沒有合適的未婚武將，請改選其他都市。','この都市に対象者がいません。他の都市を選んでください。')+'</p>')+
    '<p>'+t('現時新文吏女性機率','新規文吏の女性確率')+' '+book.rate+'% · '+t('子女隨父姓，18歲登場。','子は父の姓を継ぎ、18歳で登場。')+'</p>'+
    '<h3>'+t('家譜 · 出生五維與家系來源','家系図・生来の能力と出自')+'</h3>'+
    (familyRows(ctx,book)||'<p>'+t('尚無婚姻紀錄。','婚姻の記録はありません。')+'</p>');
  },
  bind(ctx,host){
   const first=host.querySelector('[name=first]');
   if(!first)return;
   const {t,game,catalog,name}=ctx;
   const second=host.querySelector('[name=second]'),method=host.querySelector('[name=method]');
   const lookup=value=>catalog.council.families.candidates.find(p=>String(p.key)===value);
   function preview(){
    const pair=[lookup(first.value),lookup(second.value)].filter(Boolean);
    host.querySelector('[data-family-preview]').innerHTML=pair.map(p=>{
     const o=game.officers[p.key],s=o.profile;
     const picture=root.GamePortraits?.html(o.person_id,name(p.key))||'';
     return '<div class="family-child">'+picture+'<div>'+escape(name(p.key))+'<br>統 '+(s.leadership??50)+'　武 '+s.martial_strength+'　知 '+s.intellect+'　政 '+s.politics+'　魅 '+s.virtue+'</div></div>';
    }).join('');
   }
   function refresh(){
    const seek=method.value==='seek',external=method.value==='treaty';
    const list=seek?[]:partnerChoices(ctx,lookup(first.value),method.value);
    second.innerHTML=options(list.map(p=>[p.key,describePerson(ctx,p)]));
    host.querySelector('[data-partners]').hidden=seek||!list.length;
    host.querySelector('[data-order=marry]').disabled=!seek&&!list.length;
    host.querySelector('[data-family-hint]').textContent=seek?t('招募本地配偶入仕，佔一個名額並領薪。','地元の配偶者が仕官し、定員一名分と俸給が必要です。'):
     !list.length?t('無合適人選，可更換方式或本城武將。','相手がいません。方法か武将を変えてください。'):
     external?t('友好或同盟，關係提升 5。雙方各留原勢力，子女成年後加入我方。','友好・同盟勢力が対象。関係が5上がり、双方は現所属のまま、子は成人後に自勢力に仕えます。'):'';
    preview();
   }
   first.onchange=method.onchange=refresh;second.onchange=preview;refresh();
  },
  order(ctx,key,host){
   if(key==='family_enable')return root.confirm(ctx.t('確定在本局開啟家族試行？本局持續生效。','この戦役で家族の試行を有効にしますか？戦役終了まで有効です。'))?{action:key}:null;
   const find=field=>ctx.catalog.council.families.candidates.find(p=>String(p.key)===input(host,field));
   const a=find('first'),b=input(host,'method')==='seek'?null:find('second');
   if(!a||b===undefined)return;
   return {action:'marry',first:a.key,second:b?.key??null};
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
   const actors=game.cities[id].roster.officer_ids.filter(Number.isInteger).map(i=>[i,name(i)]);
   const goals=front.military.rivals.map(k=>[k,city(k)]);
   const kinds=Object.entries(policies).filter(([k])=>k!=='attack'||goals.length).map(([k,v])=>[k,t(...v)]);
   return '<h3>'+escape(city(id))+' · '+t('軍團本營','軍団本拠')+'</h3>'+
    '<p>'+t('每旬最多使用一本命令書。守備優先補最低守軍，調糧由高至低，出征從本營發兵。','毎旬命令書一枚まで。守備兵の少ない都市を補充し、備蓄の多い都市から輸送。本拠から出陣。')+'</p>'+
    field(t('都督','都督'),select('leader',actors,d?.leader))+field(t('授權','委任'),select('policy',kinds,d?.policy))+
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
   return {action,policy,leader:+input(host,'leader'),grain:+input(host,'grain'),reserve:+input(host,'reserve'),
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
   return '<h3>'+escape(city(id))+' · '+t('第','第')+game.turn+t('旬','旬')+'</h3>'+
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
      button('hold',t('固守 · 統治度 +4','防衛・統治 +4'))+button('restore',t('復興 · 產業 +8','復興・産業 +8')):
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
   const ctx={...api,t,id,game,catalog:{...catalog,council:army.council},owned,report,front:report.get(id),options,button,escape};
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
     if(key==='history'){dialog.close();api.history();return;}
     if(key==='supply'||key==='aid'){dialog.close();api[key](id);return;}
     const payload=panels[tab].order?.(ctx,key,host,el);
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
