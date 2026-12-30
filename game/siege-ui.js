/* Original four-formation / four-group orders UI. Drafts never mutate a battle. */
'use strict';
(function(root){
 const battleView=()=>root.GameBattleView||(typeof require==='function'?require('./battle-view.js'):null);
 const KINDS=Object.freeze(['infantry','archer','cavalry','general']);
 const ORDERS=Object.freeze(['advance','retreat','wait','surround']);
 const special={infantry:'brace',archer:'volley',cavalry:'pursue'};
 const FORMATIONS=Object.freeze([['長蛇','長蛇'],['雁行','雁行'],['錐行','錐行'],['魚鱗','魚鱗']]);
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 function current(view){const row=view?.game?.battle?.extended?.siege;return row?.schema==='tk2-siege-v1'?row:null;}
 function ownSide(view){return battleView()?.playerSide(view)??(view?.game?.battle?.attacker===view?.game?.player?'attackers':'defenders');}
 function create(options={}){
  let draftAssault=null;
  let key='',draftFormation=0,draftOrders=null,draftPieces=null,selectedPiece=null,automatic=false,timer=null,requesting=false;
  const locale=()=>options.i18n?.locale==='ja'?'ja':'zh-Hant';
  const text=(tc,ja)=>locale()==='ja'?ja:tc;
  const kindName=kind=>({infantry:text('步','歩'),archer:text('弓','弓'),cavalry:text('騎','騎'),general:text('將','将')}[kind]);
  const orderName=order=>({advance:text('前進','前進'),retreat:text('後退','後退'),wait:text('待機','待機'),surround:text('包圍','包囲'),brace:text('列槍','槍衾'),volley:text('駐射','定点射撃'),pursue:text('追弓','弓兵追撃'),engineer:current(view())?.works?.fort===ownSide(view())?text('加固','補強'):text('助攻','破城支援')}[order]);
  const view=()=>options.getView();
  function synchronize(){
   const value=view(),row=current(value),next=row?[value.catalog?.scenario_id,value.game.seed,value.game.battle.id,row.actor,row.target].join(':'):'';
   if(next!==key){stop();key=next;draftAssault=null;draftFormation=0;draftOrders=null;draftPieces=null;selectedPiece=null;}
   if(row&&!draftOrders)draftOrders={...row.orders?.[ownSide(value)]};
   if(row&&row.piece_orders&&!draftPieces)draftPieces={...row.piece_orders[ownSide(value)]};
   if(row?.works&&draftPieces){
    for(const p of row.units)if(draftPieces[p.id]==='engineer'&&(row.works.opened||!pieceLive(p)))draftPieces[p.id]='advance';
   }
   if(row&&selectedPiece&&!row.units.some(u=>u.id===selectedPiece&&pieceLive(u)))selectedPiece=null;
   return row;
  }
  function stop(){automatic=false;if(timer!==null){clearTimeout(timer);timer=null;}options.onAutoChange?.(false);}
  function payload(value={}){return {battle_id:view().game.battle.id,...value};}
  async function send(kind,value={}){
   if(requesting||options.isBusy?.())return false;
   requesting=true;let okay=false;
   try{okay=await options.command(kind,payload(value));return okay;}
   finally{requesting=false;if(!okay)stop();}
  }
  async function tick(){
   timer=null;const row=synchronize();if(!automatic||!row)return stop();
   if(root.document?.hidden||root.document?.querySelector('dialog[open]')){stop();options.refresh();return;}
   if(options.isBusy?.()||requesting){timer=setTimeout(tick,100);return;}
   if(row.stage==='formation'){stop();return;}
   if(!['orders','combat'].includes(row.stage))return stop();
   if(!await advance(true))return;
   if(automatic&&current(view()))timer=setTimeout(tick,450/(options.speed?.()||1));else stop();
  }
  async function advance(fromAutomatic=false){
   // A paused combat stage may have unsent edits. Apply the current four
   // group orders before every tick, including after a mid-combat pause.
   if(!await send('siege_orders',draftPieces?{piece_orders:{...draftPieces}}:{orders:{...draftOrders}}))return false;
   if(fromAutomatic&&!automatic)return true;
   return send('siege_step');
  }
  function reset(){stop();key='';draftAssault=null;draftFormation=0;draftOrders=null;draftPieces=null;selectedPiece=null;}
  function state(){const row=synchronize();return {formation:draftFormation,assault:draftAssault,orders:{...draftOrders},pieceOrders:draftPieces?{...draftPieces}:null,selectedPiece,automatic,stage:row?.stage??null};}
  const pieceName=unit=>kindName(unit.kind)+(unit.kind==='general'?'':Number(unit.id.slice(1)));
  const pieceLive=unit=>!unit.withdrawn&&(unit.kind==='general'?unit.health>1:unit.troops>0);
  function sideSummary(side){
   const value=view(),row=current(value);
   const pieces=(row.units||[]).filter(unit=>unit.side===side);
   // Participating identities come from the two authoritative army lists.
   const id=value.game.battle[side].some(u=>u.id===row.actor)?row.actor:row.target;
   const panel=value.catalog?.battle_tactical?.command_panels?.[id];
   const percent=n=>Number.isInteger(n)?(n/10)+'%':'—';
   const post=panel?.governor!=null
    ?`<br>太守 ${escape(options.name(panel.governor))} · ${text('反擊','反撃')} ${percent(panel.counter)}${row.works?'<br>城門耐久 '+percent(panel.resistance):''}`:'';
   const command=panel
    ?`<small class="siege-command">統率 ${escape(panel.leadership)} · ${row.fort!=null&&row.fort!==id?'攻城':text('攻軍','対部隊')} / ${text('防禦','防御')} ${percent(panel.power)}${post}</small>`:'';
   return `<section class="siege-army-summary"><h3>${escape(options.name(id))}${command}</h3>${options.portrait?.(id)||''}<dl>${KINDS.map(kind=>`<div><dt>${kindName(kind)}</dt><dd>${kind==='general'?(pieces.find(p=>p.kind===kind)?.health??value.game.battle.extended.support[id]?.health??0):(pieces.filter(p=>p.kind===kind).reduce((sum,p)=>sum+p.troops,0))}</dd></div>`).join('')}</dl><ul class="siege-piece-counts">${pieces.map(unit=>`<li data-siege-piece-count="${escape(unit.id)}" class="${pieceLive(unit)?'':'routed'}"><span>${escape(pieceName(unit))}</span><span>${unit.kind==='general'?text('體','体')+unit.health:unit.troops+text('人','人')}${unit.withdrawn?' · '+text('已撤出','離脱'):''}</span></li>`).join('')}</ul></section>`;
  }
  function armies(){synchronize();return ['attackers','defenders'].map(side=>sideSummary(side)).join('');}
  function formationOrder(){
   const choice=root.document?.querySelector?.('#assault-order');
   return {formation:draftFormation,...(choice?{assault:choice.value}:{})};
  }
  function pick(id){
   const row=synchronize();
   if(!draftPieces||!row?.ground||row.stage==='formation'||automatic||requesting||options.isBusy?.())return;
   if(!row.units.some(p=>p.id===id&&pieceLive(p)&&p.side===ownSide(view())))return;
   selectedPiece=selectedPiece===id?null:id;
   options.refresh();
  }
  function choices(row,kind,id){
   const list=[...ORDERS];
   if(row.ground&&special[kind])list.push(special[kind]);
   if(id&&kind!=='general'&&row.works&&!row.works.opened&&row.works.engine!=='parley')list.push('engineer');
   return list;
  }
  function menu(row,kind,id){
   const currentOrder=draftPieces?.[id]||draftOrders[kind];
   const full=Object.values(draftPieces||{}).filter(v=>v==='engineer').length>=2;
   return choices(row,kind,id).map(k=>`<option value="${k}" ${currentOrder===k?'selected':k==='engineer'&&full?'disabled':''}>${orderName(k)}</option>`).join('');
  }
  function quick(){
   const row=synchronize();
   const unit=row?.units.find(p=>p.id===selectedPiece);
   if(!unit||automatic||!draftPieces||row.stage==='formation'||!row.ground)return '';
   return `<div class="company-command"><label>${escape(pieceName(unit))} <select data-company-command aria-label="${text('本隊命令','部隊命令')}">${menu(row,unit.kind,unit.id)}</select></label><button type="button" data-company-step>${text('推進一巡','1巡進める')}</button><button type="button" data-company-close aria-label="${text('收起指令','閉じる')}">×</button></div>`;
  }
  function bindQuick(host){
   const input=host?.querySelector?.('[data-company-command]');
   if(!input)return;
   input.onchange=()=>edit(selectedPiece,input.value);
   host.querySelector('[data-company-step]').onclick=()=>advance();
   host.querySelector('[data-company-close]').onclick=()=>pick(selectedPiece);
  }
  function edit(id,value){
   if(!draftPieces||automatic||!Object.hasOwn(draftPieces,id))return;
   draftPieces[id]=value;selectedPiece=id;
   if(current(view()).ground)options.refresh();
  }
  function plan(row,value){
   if(!draftPieces||automatic||!row.ground)return;
   const own=ownSide(view()),team=row.units.filter(p=>p.side===own&&pieceLive(p));
   const gateX=row.works?.fort==='attackers'?9:6;
   const orders=value==='line'?{infantry:'brace',archer:'volley',cavalry:'pursue',general:'wait'}:
    value==='gate'?{infantry:'brace',archer:'volley',cavalry:'wait',general:'wait'}:
    {infantry:'advance',archer:'advance',cavalry:'advance',general:'advance'};
   draftOrders=orders;
   for(const p of team)draftPieces[p.id]=orders[p.kind];
   if(value==='gate'){
    // Keep bowmen on the wall if possible. Dead or withdrawn crews cost no slot.
    const priority=p=>Number(p.kind==='archer')*20+Math.abs(p.x-gateX);
    const helpers=team.filter(p=>p.kind!=='general').sort((a,b)=>priority(a)-priority(b)).slice(0,2);
    for(const p of helpers)draftPieces[p.id]='engineer';
    selectedPiece=helpers[0]?.id;
   }
   options.refresh();
  }
  function tactics(row,side){
   if(!row.ground||!draftPieces||row.stage==='formation')return '';
   const w=row.works,gate=w&&!w.opened&&w.engine!=='parley',defence=w?.fort===side;
   const teams=gate?row.units.filter(p=>pieceLive(p)&&p.side===side&&draftPieces[p.id]==='engineer').length:0;
   const plans=[['line',text('列槍掩射','槍と弓')],['push',text('全軍前進','一斉前進')]];
   if(gate)plans.push(['gate',defence?text('加固城門','城門補強'):text('協力破門','破城支援')]);
   return `<section class="company-plans"><div>${plans.map(([k,label])=>`<button type="button" data-company-plan="${k}" ${automatic?'disabled':''}>${label}</button>`).join('')}</div>
   ${gate?`<p>${orderName('engineer')} ${teams}/2 · ${defence?text('每隊減少 1 點破門傷害，最低 1 點。','各隊で破城力 −1、最低 1。'):text('每隊增加 1 點破門傷害。','各隊で破城力 ＋1。')}${text('當巡停戰，破門後轉前進。','その巡は戦わず、開門後に前進。')}</p>`:''}
   <p>${text('點選己方小隊可改令，推進時生效。','味方を選んで命令を変更。次の巡で反映。')}</p>
   <details><summary>${text('兵種與克制','兵種と相性')}</summary>${text('步兵列槍不移動，受騎兵傷害 −40%，受遠射 ＋20%。弓兵駐射不移動，射程 ＋1，遠射傷害 −15%，前方有人會擋箭。騎兵優先追擊敵弓兵，接敵時先打身旁的敵軍。','歩兵の槍衾は移動せず、騎兵の被害 −40%、射撃の被害 ＋20%。弓兵の定点射撃は移動せず射程 ＋1、射撃威力 −15%。間の部隊が射線を遮ります。騎兵は弓兵を追いますが、隣接する敵を優先します。')}</details></section>`;
  }
  function controls(){
   const row=synchronize();if(!row)return '';
   const side=ownSide(view()),locked=view().game.battle[side].some(unit=>unit.id===row.fort);
   const field=row.mode==='field';
   const squadSize=row.squad_sizes?.[side]??100;
   const introduction=`<p class="small">${text(`本方每隊最多${squadSize}人，可逐隊下令或按兵種下令。每巡依序移動或接敵攻擊，可暫停改令。`,`自軍の1隊は最大${squadSize}人です。各隊や兵種ごとに命令できます。各巡で移動・接敵攻撃を行い、途中で停止できます。`)}</p>`;
   const heading=`<h2>${field?text('野戰 · 排兵布陣','野戦・陣形と命令'):text('攻城 · 排兵布陣','城内戦・陣形と命令')}</h2><p>${text('第','第')}${row.round||1}${text('巡','巡')}</p>`;
   const formation=`<div class="siege-formation-options">${FORMATIONS.map(([tc,ja],i)=>`<button type="button" data-siege-formation="${i}" aria-pressed="${draftFormation===i}"><img width="33" height="33" alt="" src="${root.GamePaths?.asset('/assets/siege-original/formation-'+i+'.png')||'/assets/siege-original/formation-'+i+'.png'}"><span>${locale()==='ja'?ja:tc}</span></button>`).join('')}</div>`;
   const orders=`<div class="siege-orders">${KINDS.map(kind=>`<label class="field" for="siege-order-${kind}"><span>${kindName(kind)}</span><select id="siege-order-${kind}" data-siege-order="${kind}" ${automatic?'disabled':''}>${menu(row,kind)}</select></label>`).join('')}</div>`;
   const pieces=draftPieces?`<div class="siege-piece-orders" role="group" aria-label="${text('逐隊命令','各隊への命令')}">${row.units.filter(unit=>unit.side===side).map(unit=>`<label class="siege-piece-order ${pieceLive(unit)?'':'routed'}" data-siege-piece-row="${escape(unit.id)}" data-picked="${selectedPiece===unit.id}"><span>${escape(pieceName(unit))}<small>${unit.kind==='general'?text('體','体')+unit.health:unit.troops+text('人','人')}</small></span><select id="siege-piece-${escape(unit.id)}" data-siege-piece-order="${escape(unit.id)}" aria-label="${escape(pieceName(unit))} ${text('命令','命令')}" ${automatic||!pieceLive(unit)?'disabled':''}>${menu(row,unit.kind,unit.id)}</select></label>`).join('')}</div>`:'';
   const ground=row.ground?.[side];
   const terrain=ground?'<p class="small">'+text(
    ['林地 · 步兵有利，騎兵受限','沙地 · 缺少掩護','平原 · 騎兵前三巡衝鋒','水面 · '+(ground[1]?'水軍佔優':'涉水不利'),'高地 · 弓射五格，步兵有利','城砦 · 步兵守城有利'][ground[0]],
    ['森林 · 歩兵有利、騎兵不利','砂地 · 遮蔽物が少ない','平原 · 騎兵は最初の三巡に突撃','水域 · '+(ground[1]?'水軍有利':'渡河不利'),'高地 · 射程五、歩兵有利','城砦 · 歩兵有利'][ground[0]])+
    text('。長蛇利山林，雁行利弓，錐行利騎，魚鱗利步。夾擊可增傷。','。長蛇は山林、雁行は弓、錐行は騎、魚鱗は歩兵向き。挟撃で威力上昇。')+'</p>':'';
   const w=row.works;
   const works=w?`<p class="small">${text('城門','城門')} ${w.gate}/${w.capacity} · ${text('角樓','櫓')} ${w.grade} ${w.moat?text(' · 護城河',' · 堀'):''}</p>`+
    (row.stage==='formation'?`<label class="field">${text('城戰方略','攻城方針')}<select id="assault-order">${(w.fort===side?
      [['hold','固守 · 箭樓掩護','守備 · 櫓から射撃'],['sally','出擊 · 開門較快，近戰增強','出撃 · 開門を早め白兵強化']]:
      [['ram','衝車 · 平地破門快','破城槌 · 平地向き'],['stone','投石器 · 跨越護城河','投石機 · 堀を越える'],['ladder','雲梯 · 開啟兩翼','雲梯 · 両翼を開く'],['parley','勸降 · 敵糧不足且我兵兩倍','降伏勧告 · 敵糧不足かつ兵力二倍']])
      .map(([id,a,b])=>`<option value="${id}" ${(draftAssault?draftAssault===id:[w.engine,w.defence].includes(id))?'selected':''}>${text(a,b)}</option>`).join('')}</select></label>`:''):'';
   return heading+works+tactics(row,side)+terrain+(row.ground&&draftPieces&&row.stage!=='formation'?'':introduction)+(row.stage==='formation'?`${locked?'<p>'+text('城內守方使用原版固定城防陣位。','城内側は原作の固定防衛配置を使います。')+'</p>':formation}<button type="button" class="primary" id="siege-form">${locked?text('確認守城陣','防衛配置を確認'):text('確定陣形','陣形を決定')}</button>`:`${draftPieces?`<details class="siege-group-orders"><summary>${text('按兵種統一下令','兵種ごとの一括命令')}</summary>${orders}</details>${pieces}`:orders}<div class="actions"><button type="button" id="siege-run" class="primary">${automatic?text('暫停改令','停止して命令を変更'):text('開始交戰','交戦を進める')}</button><button type="button" id="siege-step" ${automatic?'disabled':''}>${text('推進一巡','1巡進める')}</button></div>`)+`<p class="small">${text('本次接敵已使用2機動；布陣與逐隊命令不另耗命令書或機動力。','接敵時に機動力2を消費済みです。陣形と各隊への命令に追加の命令書・機動力は使いません。')}</p><button type="button" id="siege-withdraw">${text('退出本次交鋒','この交戦から退く')}</button><ul class="battle-log">${view().game.battle.log.slice(-6).map(line=>`<li>${escape(options.i18n?.t?.(line)||line)}</li>`).join('')}</ul>`;
  }
  function bind(host){
   synchronize();
   const assault=host.querySelector('#assault-order');
   if(assault)assault.onchange=()=>{draftAssault=assault.value;options.refresh();};
   for(const button of host.querySelectorAll('[data-company-plan]'))button.onclick=()=>plan(synchronize(),button.dataset.companyPlan);
   for(const button of host.querySelectorAll('[data-siege-formation]'))button.onclick=()=>{draftFormation=Number(button.dataset.siegeFormation);options.refresh();};
   for(const input of host.querySelectorAll('[data-siege-order]'))input.onchange=()=>{const kind=input.dataset.siegeOrder;draftOrders[kind]=input.value;if(draftPieces){for(const unit of current(view()).units.filter(unit=>unit.side===ownSide(view())&&unit.kind===kind))draftPieces[unit.id]=input.value;for(const control of host.querySelectorAll('[data-siege-piece-order]'))if(Object.hasOwn(draftPieces,control.dataset.siegePieceOrder))control.value=draftPieces[control.dataset.siegePieceOrder];if(current(view()).ground)options.refresh();}};
   for(const input of host.querySelectorAll('[data-siege-piece-order]'))if(draftPieces&&Object.hasOwn(draftPieces,input.dataset.siegePieceOrder))input.onchange=()=>edit(input.dataset.siegePieceOrder,input.value);
   const form=host.querySelector('#siege-form');if(form)form.onclick=()=>send('siege_form',formationOrder());
   const run=host.querySelector('#siege-run');if(run)run.onclick=()=>{if(automatic){stop();options.refresh();}else{automatic=true;void tick();}};
   const step=host.querySelector('#siege-step');if(step)step.onclick=()=>advance();
   const withdraw=host.querySelector('#siege-withdraw');if(withdraw)withdraw.onclick=()=>{stop();void send('siege_withdraw');};
  }
  function keyboard(event){
   const row=current(view());if(!row||options.isBusy?.()||requesting||event.defaultPrevented||event.isComposing||event.altKey||event.ctrlKey||event.metaKey||root.document?.querySelector('dialog[open]')||event.target?.closest?.('input,select,textarea,[contenteditable],#utility-menu,nav'))return false;
   if(event.target?.closest?.('button,a,summary,[role="button"]')&&!event.target.closest('[data-siege-formation]'))return false;
   if(row.stage==='formation'&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key)){event.preventDefault();draftFormation=(draftFormation+(event.key==='ArrowLeft'||event.key==='ArrowUp'?3:1))%4;options.refresh();return true;}
   if(event.key==='Enter'&&row.stage==='formation'){event.preventDefault();void send('siege_form',formationOrder());return true;}
   if(event.key==='Escape'&&automatic){event.preventDefault();stop();options.refresh();return true;}
   return false;
  }
  return {armies,controls,bind,state,stop,reset,keyboard,pick,quick,bindQuick};
 }
 const api={create,current,ownSide,KINDS,ORDERS,FORMATIONS};
 if(typeof module==='object'&&module.exports)module.exports=api;else root.GameSiegeUI=Object.freeze(api);
})(typeof window==='object'?window:globalThis);
