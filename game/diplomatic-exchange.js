/* Shared territory picker and live quotations for both diplomatic desks. */
'use strict';
(function(root){
 const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const sum=values=>values.reduce((a,b)=>a+b,0);
 const chance=(paid,score)=>score>0?100:Math.max(0,Math.floor(200*paid/(paid-score+1))-100);
 // Both white-on-colour and colour-on-parchment remain legible near 50%.
 function rateColor(rate){
  if(!Number.isFinite(rate)||rate===50)return 'rgb(112, 78, 37)';
  const d=Math.min(50,Math.abs(Math.round(rate)-50));
  return rate>50?`rgb(${52-d}, ${112-d}, ${77-Math.round(d/2)})`:
   `rgb(${171-d}, ${74-d}, ${56-Math.round(d/2)})`;
 }
 const labels={
  none:['互換條件','交換のみ'],alliance:['締結同盟','同盟締結'],marriage:['宗室聯姻','外交婚'],
  marriage_alliance:['聯姻結盟','婚姻同盟'],expedition:['請盟軍立即出兵','援軍の即時出撃'],
  gold:['金','金'],grain:['糧','兵糧'],treasure:['寶','宝']
 };
 const signed=x=>x>0?'+'+x:String(x);
 const roles={ruler:['君主','君主'],heir:['儲君','後継者'],close:['近親','近親'],kin:['宗室','一門'],adopted:['養子女','養子'],sworn:['君主結義','君主の義兄弟']};
 function political(realm,a,b,bond,t,faction){
  const tie=Math.max(-15,Math.min(15,bond-50));
  const rank=a.standing-b.standing,merit=a.merit-b.merit;
  const who=x=>t(...roles[x.role]);
  const front=x=>x.power.toLocaleString()+' · '+(x.enemies.length?
   t('交戰 ','交戦 ')+x.enemies.map(faction).join('、')+' ('+x.enemy_power.toLocaleString()+')':t('無交戰','交戦なし'));
  const terms=[t('外交 ','外交 ')+signed(realm.diplomacy),t('實力差 ','戦力差 ')+signed(-realm.gap),
    t('戰況 ','戦況 ')+signed(realm.war),who(a)+' / '+who(b)+' '+signed(rank),
    t('能力差 ','能力差 ')+signed(merit),t('親善 ','親密度 ')+bond+' ('+signed(tie)+')'];
  return {points:tie+realm.diplomacy-realm.gap+realm.war+rank+merit,
    line:terms.join(' · '),fronts:t('我方 ','自勢力 ')+front(realm.own_front)+' ／ '+t('對方 ','相手 ')+front(realm.other_front)};
 }
 const releaseText=(n,t)=>n?t('撤防超額 '+n+' 人，低忠誠武將轉在野，所部轉預備兵。','退避枠超過 '+n+'名。低忠誠の武将は在野となり兵は予備兵へ。'):'';
 const riskText=t=>t('未達必成價，願冒險交涉。遭拒仍消耗命令書。','確約額未満で交渉する。断られても命令書を消費します。');
 const poolText=t=>t('全勢力調集金、糧、寶（先用本城，割讓城除外）','全都市の金・兵糧・宝を使用（本城優先、割譲都市を除く）');
 function weddingCost(stock,fee,units){
  const grain=stock.gold<fee;
  const kind=grain?'grain':'gold',amount=grain?fee*units.grain/units.gold:fee;
  return {kind,amount,poor:stock[kind]<amount,text:amount+(grain?' 糧':' 金')};
 }
 function available(cities,home,offer,fee,units){
  const amounts={gold:0,grain:0,treasure:0};
  const keys=offer.pool?Object.keys(cities).filter(k=>!offer.cities.includes(k)):[home];
  for(const k of keys)for(const kind of resources)amounts[kind]+=cities[k][kind];
  if(keys.includes(home)&&fee){
   const {kind,amount}=weddingCost(cities[home],fee,units);
   amounts[kind]-=amount;
  }
  return amounts;
 }
 function guide(t,points,units,land,selected){
  if(points<=0)return t('已達必成價','確約額に到達');
  const available=Object.entries(land).filter(([k])=>!selected.includes(k)).map(([,v])=>v.points).sort((a,b)=>b-a);
  let value=0,count=0;
  while(value<points&&count<available.length-1)value+=available[count++];
  const city=value>=points?t('，或至少 '+count+' 城（由高價起）','、または最低'+count+'都市（高額順）'):'';
  return t('必成尚差 ','確約まであと ')+points+t(' 分。等值 ',' 点。相当額 ')+
   [points*units.gold+' 金',points*units.grain+t(' 糧',' 兵糧'),Math.ceil(points/units.treasure_points)+t(' 寶',' 宝')].join(' / ')+city;
 }

 function maxima(host,t){
  for(const field of host.querySelectorAll('input[type=number]')){
   const wrapper=host.ownerDocument.createElement('span');
   wrapper.className='deal-amount';
   field.replaceWith(wrapper);
   const button=host.ownerDocument.createElement('button');
   button.type='button';
   button.dataset.maximize=field.name||field.id;
   button.textContent=t('拉滿','最大');
   button.onclick=event=>{
    event.preventDefault();
    field.value=field.max;
    field.dispatchEvent(new Event('input',{bubbles:true}));
   };
   wrapper.append(field,button);
  }
 }
 function territories(host,{view,target,own,other,t,city,faction,map,change}){
  const player=view.game.player, sides=[own,other],ids=[player,target];
  const groups=ids.map((key,i)=>({owner:key,party:sides[i],keys:Object.keys(sides[i]?.land||{}),side:i?'take':'give'}));
  const owner=k=>view.game.cities[k]?.owner;
  const group=k=>groups.find(g=>g.owner===owner(k));
  const canPick=k=>{
   const g=group(k),p=g?.party;
   return !!p&&Object.hasOwn(p.land,k)&&(p.picks.includes(k)||p.picks.length<g.keys.length-1);
  };
  const info=k=>city(k)+' · '+(owner(k)==='neutral'?t('中立','中立'):faction(owner(k)))+
   (group(k)?.party?.land[k]?.points!=null?' · '+group(k).party.land[k].points+t(' 分',' 点'):'');
  const context=map?.(),mesh=context?.mesh;
  const spots=(context?.active||[]).map((c,i)=>({k:c.id,i,pos:context.position(c)})).filter(x=>x.pos?.every(Number.isFinite));
  const summary=t('雙方領地','両勢力'),all=t('全圖','全域');
  host.classList.add('exchange-land');
  host.innerHTML=`<div class="exchange-key">${groups.map(({owner,side})=>`<b class="${side}">${esc(faction(owner))}</b>`).join('')}
   <span>${t('灰色僅供查閱','灰色は閲覧のみ')}</span></div>
   ${spots.length?`<div class="exchange-chart"><svg role="group" aria-label="${summary}"></svg>
    <div>${[summary,...ids.map(faction),all].map((s,i)=>`<button type="button" data-scope="${i}">${esc(s)}</button>`).join('')}<button type="button" data-zoom="1.6">＋ ${t('放大','拡大')}</button><button type="button" data-zoom="0.625">− ${t('縮小','縮小')}</button></div>
    <output aria-live="polite">${t('點城域選取，再點取消。可拖動、滾輪或雙指縮放。','領域を押して選択・解除。ドラッグで移動、ホイール・ピンチで拡大縮小。')}</output></div>`:''}
   <div class="exchange-duo">${groups.filter(g=>g.party).map(({owner,keys,side,party})=>`<section>
    <strong>${esc(faction(owner))} · ${t('割讓','割譲')} <span data-count="${side}"></span></strong>
    <div data-picks="${side}"></div>
    <details><summary>${t('按城價選取','都市価値順')} · ${keys.length}</summary>
     <div class="exchange-list">${keys.sort((a,b)=>party.land[b].points-party.land[a].points).map(k=>
      `<label><input type="checkbox" data-check="${esc(k)}"> ${esc(city(k))} · ${party.land[k].points??'—'}</label>`).join('')}</div>
    </details></section>`).join('')}</div>`;
  const chart=host.querySelector('.exchange-chart'),svg=chart?.querySelector('svg'),hint=chart?.querySelector('output');
  let anchor;
  function inspect(k){
   anchor=k;
   if(hint)hint.textContent=info(k)+(canPick(k)?'':group(k)?.party?t(' · 至少保留一城',' · 1都市は残してください'):t(' · 僅供查閱',' · 閲覧のみ'));
  }
  function pick(k){
   inspect(k);
   if(!canPick(k))return;
   const a=group(k).party.picks,i=a.indexOf(k);
   if(i<0)a.push(k);else a.splice(i,1);
   update();change();
  }
  function update(){
   for(const {side,party,keys} of groups)if(party){
    host.querySelector('[data-count='+side+']').textContent=party.picks.length+' / '+Math.max(0,keys.length-1);
    host.querySelector('[data-picks='+side+']').innerHTML=party.picks.map(k=>
     `<button type="button" class="${side}" data-remove="${esc(k)}">${esc(city(k))} · ${party.land[k].points} ×</button>`).join('');
   }
   for(const e of host.querySelectorAll('[data-check],[data-land]')){
    const k=e.dataset.check??e.dataset.land,selected=!!group(k)?.party?.picks.includes(k);
    if(e.dataset.check){e.checked=selected;e.disabled=!canPick(k);continue;}
    e.classList.toggle('picked',selected);
    e.setAttribute('aria-disabled',String(!canPick(k)));
    if(e.hasAttribute('tabindex'))e.setAttribute('aria-pressed',String(selected));
   }
  }
  const pixel=(x,y)=>new DOMPoint(x,y).matrixTransform(svg.getScreenCTM().inverse());
  function resize(){
   const unit=1/svg.getScreenCTM().a;
   for(const e of svg.querySelectorAll('circle'))e.setAttribute('r',(e.classList.contains('muted')?2.5:4)*unit);
   // Reserve screen cells for names. Scale text independently from the terrain.
   const blocked=new Set(),text=[];
   function occupy(x,y,w,h,check){
    const keys=[];
    for(let i=Math.floor(x/6);i<=Math.floor((x+w)/6);i++){
     for(let j=Math.floor(y/6);j<=Math.floor((y+h)/6);j++){
      const cell=i+'/'+j;
      if(check&&blocked.has(cell))return false;
      keys.push(cell);
     }
    }
    for(const key of keys)blocked.add(key);
    return true;
   }
   for(const {pos:[x,y]} of spots)occupy(x/unit-3,y/unit-3,6,6,false);
   for(const {k,pos:[x,y]} of spots){
    const name=city(k),width=name.length*12+2;
    const offset=[10,-10-width].find(dx=>occupy(x/unit+dx,y/unit-7,width,14,true));
    if(offset==null)continue;
    text.push(`<text x="${x+unit*offset}" y="${y+unit*4}">${esc(name)}</text>`);
   }
   const names=svg.querySelector('[data-names]');
   names.setAttribute('font-size',unit*12);
   names.innerHTML=text.join('');
  }
  const coords=spots.map(s=>s.pos);
  const xs=coords.map(p=>p[0]),ys=coords.map(p=>p[1]);
  const bounds=[Math.min(...xs),Math.max(...xs),Math.min(...ys),Math.max(...ys)];
  function camera(x,y,w,h){
   const cx=Math.max(bounds[0],Math.min(bounds[1],x+w/2)),cy=Math.max(bounds[2],Math.min(bounds[3],y+h/2));
   svg.setAttribute('viewBox',[cx-w/2,cy-h/2,w,h].join(' '));
  }
  function zoom(factor,p){
   const {x,y,width:w,height:h}=svg.viewBox.baseVal;
   const [cx,cy]=p?[p.x,p.y]:spots.find(s=>s.k===anchor)?.pos||[x+w/2,y+h/2];
   const extent=Math.max(w,h*2),ratio=Math.max(context.world.width/65,Math.min(context.world.width*1.55,extent/factor))/extent;
   camera(cx+(x-cx)*ratio,cy+(y-cy)*ratio,w*ratio,h*ratio);
   resize();
  }
  function focus(scope){
   const filter=spots.filter(({k})=>scope===3||(scope===0?group(k):owner(k)===ids[scope-1]));
   if(!filter.length)return;
   const xs=filter.map(p=>p.pos[0]),ys=filter.map(p=>p.pos[1]);
   const x=Math.min(...xs),y=Math.min(...ys),w=Math.max(...xs)-x,h=Math.max(...ys)-y;
   const scale=Math.max(w,h*2,context.world.width/15),pad=scale*.085;
   camera(x-pad,y-pad,w+pad*2,h+pad*2);
   resize();
   for(const e of chart.querySelectorAll('[data-scope]'))e.setAttribute('aria-pressed',String(+e.dataset.scope===scope));
  }
  function gestures(){
   let start,last,moved=false;
   function read(p,q){
    return q?{x:(p.clientX+q.clientX)/2,y:(p.clientY+q.clientY)/2,d:Math.hypot(p.clientX-q.clientX,p.clientY-q.clientY)}:
     {x:p.clientX,y:p.clientY,d:0};
   }
   function begin(p,q){
    if(!last)moved=false;
    start=last=read(p,q);
    if(q)moved=true;
   }
   function move(p,q){
    if(!last)return;
    const next=read(p,q);
    if(!moved&&Math.hypot(next.x-start.x,next.y-start.y)<5)return;
    moved=true;
    const {x,y,width,height}=svg.viewBox.baseVal,unit=1/svg.getScreenCTM().a;
    camera(x+(last.x-next.x)*unit,y+(last.y-next.y)*unit,width,height);
    if(last.d&&next.d)zoom(next.d/last.d,pixel(next.x,next.y));
    last=next;
   }
   svg.onpointerdown=e=>{
    if(e.pointerType==='touch'||e.button!==0)return;
    begin(e);
    svg.setPointerCapture(e.pointerId);
   };
   svg.onpointermove=e=>{if(e.pointerType!=='touch'&&last)move(e);};
   svg.onpointercancel=()=>{last=null;};
   // Resolve the original point, including on phones whose synthetic clicks
   // would otherwise be adjusted to a neighbouring, focusable city marker.
   function finish(p){
    if(last&&!moved){
     const node=host.ownerDocument.elementFromPoint(p.clientX,p.clientY);
     const k=node?.dataset.land||node?.dataset.hit;
     if(k&&svg.contains(node))pick(k);
    }
    last=null;
   }
   svg.onpointerup=e=>{if(e.pointerType!=='touch'&&e.button===0)finish(e);};
   svg.ontouchstart=e=>begin(...e.touches);
   svg.ontouchmove=e=>move(...e.touches);
   svg.ontouchcancel=()=>{last=null;};
   svg.ontouchend=e=>{
    if(e.cancelable)e.preventDefault();
    if(e.touches.length)begin(...e.touches);
    else finish(e.changedTouches[0]);
   };
   svg.addEventListener('wheel',e=>{
    e.preventDefault();
    zoom(e.deltaY<0?1.3:1/1.3,pixel(e.clientX,e.clientY));
   },{passive:false});
  }
  if(svg){
   const terrain=host.ownerDocument.querySelector('#world-map > image');
   const image=terrain?`<image opacity=".6" ${['href','x','y','width','height'].map(a=>a+'="'+esc(terrain.getAttribute(a))+'"').join(' ')}/>`:'';
   const tag=k=>`data-land="${esc(k)}" class="${group(k)?.side||'muted'}"`;
   // Treat each district as its own unit so that the same bank/river
   // classification used on the strategic map also draws internal borders.
   const ink=mesh&&root.GameMapRealms.realmStrokes(mesh,context.active.map(c=>c.id));
   const edges=ink?`<g pointer-events="none" class="exchange-edges"><path d="${ink.solid}"/><path class="water" d="${ink.river}"/></g>`:'';
   const paths=mesh?spots.map(({k,i})=>`<path ${tag(k)} pointer-events="none" d="${mesh.paths[i]}"/>`).join('')+
    spots.map(({k,i})=>`<path data-hit="${esc(k)}" fill="transparent" d="${(mesh.hitPaths||mesh.paths)[i]}"/>`).join(''):'';
   spots.sort((a,b)=>Number(!!group(b.k))-Number(!!group(a.k)));
   svg.innerHTML=image+paths+edges+spots.slice().reverse().map(({k,pos})=>
    `<circle ${tag(k)} cx="${pos[0]}" cy="${pos[1]}" ${group(k)?.party?'tabindex="0" role="button"':''} aria-label="${esc(info(k))}"><title>${esc(info(k))}</title></circle>`).join('')+'<g data-names pointer-events="none"></g>';
   focus(0);
   gestures();
   svg.onpointerover=svg.onfocusin=e=>{const k=e.target.dataset.land||e.target.dataset.hit;if(k)inspect(k);};
   svg.onkeydown=e=>{if(e.target.dataset.land&&['Enter',' '].includes(e.key)){e.preventDefault();pick(e.target.dataset.land);}};
  }
  host.onclick=e=>{
   const d=e.target.dataset,k=d.land||d.hit||d.remove||d.check;
   if(k&&(!svg?.contains(e.target)||!e.detail))pick(k);
   if(d.scope!==undefined)focus(+d.scope);
   if(d.zoom!==undefined)zoom(+d.zoom);
  };
  update();
 }
 const fresh=()=>({cities:[],officer:null,prisoner:null,gold:0,grain:0,treasure:0,equipment:''});
 const retained=(cities,picks,preferred)=>picks.includes(preferred)?Object.keys(cities).sort().find(k=>!picks.includes(k)):preferred;
 const wedding=p=>p.startsWith('marriage');
 const person=(rows,k)=>rows.find(x=>String(x.id)===String(k));
 const resources=['gold','grain','treasure'];
 function mount(host,row,{view,map,t,city,faction,translate,readFamily,onChange}){
  const {draft,current,target,envoy}=row,q=current.exchange,player=view.game.player;
  const own=q.owners[player],other=q.owners[target.id],sides=['give','take'],parties=[own,other];
  const key=[player,target.id,row.city.id,envoy.id,view.revision].join('|');
  if(draft.agreement?.key!==key)draft.agreement={key,terms:{partner_city:Object.keys(other.cities).sort()[0],
   give:fresh(),take:fresh(),pact:'none',attack_city:'',spouses:[],secondary:false,risk:false}};
  const data=draft.agreement.terms;
  const label=k=>t(...labels[k]);
  const none=['',t('無','なし')];
  const field=(id,text,rows,value)=>`<label class="field">${esc(text)}<select id="deal-${id}">${rows.map(([k,s])=>
   `<option value="${esc(k)}" ${String(k)===String(value)?'selected':''}>${esc(s)}</option>`).join('')}</select></label>`;
  const first=id=>host.querySelector('#deal-'+id);
  const pactOptions=['none'];
  const ally=target.actions.alliance&&!target.conflict;
  if(ally)pactOptions.push('alliance');
  if(view.game.extension.households){
   pactOptions.push('marriage');
   if(other.marriage_alliance&&!target.conflict)pactOptions.push('marriage_alliance');
  }
  if(target.actions.request_attack)pactOptions.push('expedition');
  const people=(rows)=>[none,...rows.map(x=>[x.id,translate(x.name)+' · '+city(x.city)+' · '+x.points+t(' 分',' 点')])];
  const officers=parties.map((p,i)=>p.officers.filter(x=>i||x.id!==envoy.id));
  const captives=parties.map((p,i)=>p.prisoners.filter(x=>x.origin===(i?player:target.id)));
  host.innerHTML=`<div class="diplomacy-fields">
   ${field('partner',t('對方交割城','相手の受渡都市'),Object.keys(other.cities).sort().map(k=>[k,city(k)]),data.partner_city)}
   ${field('pact',t('附加條款','付帯条件'),pactOptions.map(k=>[k,label(k)]),data.pact)}</div>
   <div data-clauses class="diplomacy-fields"></div><div data-chart></div>
   <label class="exchange-risk exchange-pool"><input type="checkbox" id="deal-pool"> ${poolText(t)}</label>
   <div class="exchange-duo">${sides.map((side,i)=>`<fieldset><legend>${t(i?'對方交付':'我方交付',i?'相手の提供':'自勢力の提供')}</legend>
    <b data-seat="${side}"></b>
    ${field(side+'-officer',t('轉仕武將','移籍武将'),people(officers[i]),data[side].officer??'')}
    ${field(side+'-prisoner',t('遣返戰俘','捕虜返還'),people(captives[i]),data[side].prisoner??'')}
    <div data-gear="${side}"></div>
    ${resources.map(k=>`<label class="field">${label(k)} · <span data-max="${side}-${k}"></span>
    <input type="number" required min="0" step="${q.units[k]}" id="deal-${side}-${k}" value="${data[side][k]}"></label>`).join('')}</fieldset>`).join('')}</div>
    <label class="exchange-risk" hidden><input type="checkbox" id="deal-risk"> ${riskText(t)}</label>
    <output id="deal-guide"></output>`;
  maxima(host,t);
  let family=[],ready=false;
  const choices=host.querySelector('[data-clauses]'),scoreOut=host.closest('dialog').querySelector('#exchange-rate');
  const pool=first('pool');
  pool.checked=!!data.give.pool;
  const spouses=()=>data.spouses.map(k=>family.find(x=>x.key===k));
  function clauses(){
   choices.innerHTML='';
   if(data.pact==='expedition'){
    data.attack_city=data.attack_city||target.attack_cities[0];
    choices.innerHTML=field('objective',t('進攻目標','攻撃目標'),target.attack_cities.map(k=>[k,city(k)]),data.attack_city)+
     '<p>'+t('兵力、軍糧或路線不符時整筆取消。','兵力・兵糧・経路が不足の場合、取引全体を取り消します。')+'</p>';
   }else if(wedding(data.pact)){
    const local=family.filter(x=>x.owner===player);
    const a=local.find(x=>x.key===data.spouses[0])||local[0];
    const foreign=family.filter(b=>a&&b.owner===target.id&&a.female!==b.female&&a.surname!==b.surname&&
       !a.kin.includes(b.identity)&&!b.kin.includes(a.identity)&&!a.parents.some(k=>b.parents.includes(k)));
    const b=foreign.find(x=>x.key===data.spouses[1])||foreign[0];
    data.spouses=[a?.key,b?.key];data.secondary=!!(a?.wife||b?.wife);
    const names=rows=>rows.map(x=>[x.key,translate(x.name)+' · '+x.age+' · '+city(x.city)]);
    choices.innerHTML=field('first',t('我方宗室','自勢力の一門'),names(local),a?.key)+field('second',t('對方宗室','相手の一門'),names(foreign),b?.key)+
     '<p>'+(!a||!b?t('暫無合適配對','該当する組み合わせがありません'):t(data.secondary?'納妾聯姻':'正妻聯姻',data.secondary?'側室':'正室')+t(' · 雙方留任，另付 ',' · 所属維持、別途 ')+'<span data-marriage-cost></span>')+'</p>';
   }
  }
  function update(){
   const wed=wedding(data.pact),[a,b]=spouses();
   let valid=!wed||!!(a&&b),message='';
   const seats=[retained(own.cities,data.give.cities,row.city.id),retained(other.cities,data.take.cities,data.partner_city)];
   const balances=parties.map((p,i)=>p.cities[seats[i]]);
   const amounts=sides.map((side,i)=>{
    const obj=data[side],cities=parties[i].cities,seat=balances[i],otherSide=data[sides[1-i]];
    host.querySelector('[data-seat='+side+']').textContent=city(seats[i])+t(' · 空位 ',' · 空き ')+seat.room;
    const gear=host.querySelector('[data-gear='+side+']');
    if(gear.dataset.city!==seats[i]){
     const items=seat.items.filter(x=>!parties[1-i].owned.includes(x.slot+':'+x.item));
     if(!items.some(x=>x.token===obj.equipment))obj.equipment='';
     gear.dataset.city=seats[i];
     gear.innerHTML=field(side+'-equipment',t('裝備 · 收方君主入庫','装備・受取側君主の予備へ'),
      [none,...items.map(x=>[x.token,translate(x.name)+' · '+t(x.label,x.ja)+(x.equipped?t('（卸下）','（外す）'):'')+' +'+x.points])],obj.equipment);
    }
    const officer=person(officers[i],obj.officer),prisoner=person(captives[i],obj.prisoner);
    const item=seat.items.find(x=>x.token===obj.equipment);
    let price=sum(obj.cities.map(k=>cities[k].points))+(officer?.points||0)+(prisoner?.points||0)+(item?.points||0);
    const incoming=Number(otherSide.officer!==null)+Number(otherSide.prisoner!==null);
    obj.overflow=Math.max(0,incoming+sum(obj.cities.map(k=>cities[k].count+cities[k].room))
      -sum(Object.values(cities).map(x=>x.room))-Number(!!officer));
    if(obj.overflow)host.querySelector('[data-seat='+side+']').textContent+=' · '+releaseText(obj.overflow,t);
    if(incoming>seat.room+Number(officer?.city===seats[i]))message=t('交割城安置名額不足','受渡都市の受入枠が不足しています');
    if(wed&&obj.officer!==null&&data.spouses.includes(obj.officer))message=t('聯姻者須留任','婚姻当事者の移籍はできません');
    const fee=!i&&wed?q.wedding_fee:0;
    const charge=weddingCost(seat,fee,q.units);
    if(fee&&choices.querySelector('[data-marriage-cost]'))choices.querySelector('[data-marriage-cost]').textContent=charge.text;
    if(charge.poor)message=t('交割城不足以支付聯姻費','受渡都市の婚姻費用が不足しています');
    const stock=available(cities,seats[i],obj,fee,q.units);
    for(const k of resources){
     const input=first(side+'-'+k),unit=q.units[k],net=stock[k];
     const limit=Math.floor(Math.min(net,balances[1-i][k+'_room'])/unit)*unit;
     input.max=Math.max(0,limit);
     host.querySelector('[data-max='+side+'-'+k+']').textContent=t('上限 ','上限 ')+input.max+t('，每次 ','、単位 ')+unit;
     if(net<0||!input.validity.valid)message=t('請核對單位、庫存及費用','単位・在庫・費用を確認してください');
     obj[k]=Number(input.value);
     price+=obj[k]/unit*(k==='treasure'?q.treasure_points:1);
    }
    return price;
   });
   if(resources.some(k=>data.give[k]&&data.take[k]))message=t('同一物資只能單向交付','同一物資は片方のみ指定してください');
   const bond=50+(a?.bond_required?(a.bonds[b?.key]||0):0);
   const politics=wed&&a&&b?political(other,a,b,bond,t,faction):null;
   const strength=Math.max(0,Math.floor(other.gap/2));
   const cost=q.costs[data.pact]+(politics?q.wedding_resistance-50-politics.points:other.resistance+strength);
   const score=amounts[0]-amounts[1]-cost;
   if(data.pact==='none'&&!(amounts[0]&&amounts[1])&&!sides.some(s=>data[s].cities.length||data[s].officer!==null||data[s].prisoner!==null))
    message=t('請選擇交換條件、城池、人員或附加條款。','交換条件・都市・人物・付帯条件を選択してください。');
   valid=valid&&!message;
   const rate=valid?chance(amounts[0],score):0;
   first('risk').parentElement.hidden=rate===100||!rate;
   data.risk=rate>0&&rate<100&&first('risk').checked;
   ready=valid&&(rate===100||data.risk);
   scoreOut.textContent=t('成功率 ','成功率 ')+rate+'% · '+(message||t('我方 ','自勢力 ')+amounts[0]+t(' ／ 對方 ',' ／ 相手 ')+amounts[1]+t(' · 淨分 ',' · 評価 ')+score);
   scoreOut.style.backgroundColor=rateColor(rate);
   first('guide').textContent=(politics?politics.line+' ／ '+politics.fronts:t('實力差 ','戦力差 ')+signed(-strength)+
    t(' · 交涉阻力 ',' · 交渉抵抗 ')+other.resistance)+' · '+(valid?guide(t,1-score,{...q.units,treasure_points:q.treasure_points},own.cities,data.give.cities):message);
   onChange();
  }
  function changed(){first('risk').checked=false;update();}
  territories(host.querySelector('[data-chart]'),{view,target:target.id,t,city,faction,map,change:changed,
    own:{land:own.cities,picks:data.give.cities},other:{land:other.cities,picks:data.take.cities}});
  host.onchange=e=>{
   const id=e.target.id.slice(5),value=e.target.value;
   if(id==='partner')data.partner_city=value;
   if(id==='pool')data.give.pool=pool.checked;
   if(id==='pact'){Object.assign(data,{pact:value,spouses:[],secondary:false,attack_city:''});clauses();}
   if(id==='objective')data.attack_city=value;
   if(id==='first'||id==='second'){data.spouses[id==='first'?0:1]=family.find(x=>String(x.key)===value)?.key;clauses();}
   const [side,k]=id.split('-');
   if(k==='equipment')data[side].equipment=value;
   if(k==='officer'||k==='prisoner')data[side][k]=person((k==='officer'?officers:captives)[sides.indexOf(side)],value)?.id??null;
   if(id==='risk')update();else changed();
  };
  host.oninput=e=>{if(e.target.type==='number')changed();};
  clauses();update();
  if(view.game.extension.households&&readFamily)readFamily(view).then(rows=>{
   if(!host.isConnected)return;
   family=[...rows.values()].filter(x=>x.dynasty&&!x.recruit);
   if(wedding(data.pact)){clauses();update();}
  }).catch(()=>{if(host.isConnected&&wedding(data.pact))choices.textContent=t('家譜讀取失敗','家系図の読み込み失敗');});
  return ()=>ready?data:null;
 }
 function confirm(view,p,locale,options){
  const t=(a,b)=>locale==='ja'?b:a, tr=s=>options.translate?.(s,locale)??s;
  const city=k=>tr(options.cityName?.(k)||k),board=view.catalog.diplomacy.exchange;
  const party=view.catalog.factions.find(x=>x.id===p.target);
  const detail=(side,owner,seat)=>{
   const row=board.owners[owner],offer=p[side];
   const home=retained(row.cities,offer.cities,seat),item=row.cities[home].items.find(x=>x.token===offer.equipment);
   return [side==='give'?t('我方交付','自勢力の提供'):t('對方交付','相手の提供'),city(home),
    offer.pool?poolText(t):'',item?tr(item.name)+' · '+t(item.label,item.ja)+(item.equipped?t('（卸下）','（外す）'):''):'',
    releaseText(offer.overflow,t),offer.cities.length?t('割讓 ','割譲 ')+offer.cities.map(city).join('、'):'',
    offer.officer!==null?t('轉仕 ','移籍 ')+tr(person(row.officers,offer.officer).name):'',
    offer.prisoner!==null?t('遣返 ','返還 ')+tr(person(row.prisoners,offer.prisoner).name):'',
    ...resources.filter(k=>offer[k]).map(k=>offer[k]+' '+t(...labels[k]))].filter(Boolean).join(' · ');
  };
  return [tr(party?.display_name||party?.name||p.target),t(...labels[p.pact]),
   p.pact.includes('alliance')?board.turns+' 旬':'',
   p.spouses.length?[...p.spouses.map(k=>tr(root.GameStrategy.familyCandidate(view,k).name)),
    p.secondary?t('納妾','側室'):t('正妻','正室'),weddingCost(board.owners[view.game.player].cities[retained(board.owners[view.game.player].cities,p.give.cities,p.city)],board.wedding_fee,board.units).text].join(' · '):'',
   p.attack_city?city(p.attack_city):'',detail('give',view.game.player,p.city),detail('take',p.target,p.partner_city),
   p.risk?riskText(t):''].filter(Boolean).join(' ／ ');
 }
 const api={mount,territories,confirm,chance,rateColor,guide,riskText,political,releaseText,maxima,poolText,available,weddingCost};
 root.GameExchange=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
