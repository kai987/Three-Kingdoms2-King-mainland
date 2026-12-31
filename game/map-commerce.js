/* Public production potential and visible market activity. No trade quotes,
 * pathfinding or order mutations are made when a map or filter changes. */
'use strict';
(function(root){
 const strategy=()=>root?root.GameStrategy:require('./strategy.js');
 const special={grain:['糧','兵糧'],oxen:['耕牛','耕牛'],horses:['馬產','馬産'],shipwright:['造船','造船']};
 const deposits={coal:'#546178',fire_well:'#ff893b',gold_ore:'#ffd351',silver_ore:'#e3edff',copper_ore:'#fa9052',iron_ore:'#86afca',tin_ore:'#9ed2b0',lead_ore:'#ad95cc',
  sea_salt:'#68d8db',well_salt:'#ffeabc',lake_salt:'#88c0ef',rock_salt:'#ffbda9'};
 const evidence={site:['遺址附近','遺跡周辺'],region:['區域推定','地域推定'],geology:['地質推定','地質推定']};
 const resources={fuels:['燃料','燃料'],fire_well:['火井','火井'],all:['全部產地','全産地'],workshop:['工坊與特產','工房と特産品'],minerals:['礦場與鹽場','鉱山・塩場'],
  ores:['金屬礦產','金属鉱物'],salts:['鹽場','製塩地'],herds:['畜產','畜産'],materials:['地方原料','地域の原料'],crafts:['工藝與造船','工芸・造船']};
 const foods=['cereals','meat','fish','river_fish','sea_fish','chicken','waterfowl','mixed_fowl','hill_chicken'];
 Object.assign(resources,{foods:['糧肉魚','糧・肉・魚'],cereals:['主糧','穀物'],meat:['乳肉','乳・肉'],fish:['魚類','魚類'],river_fish:['淡水魚','淡水魚'],sea_fish:['近海魚','近海魚']});
 const categories={
  foods,
  ores:Object.keys(deposits).filter(k=>k.endsWith('_ore')),
  salts:Object.keys(deposits).filter(k=>k.endsWith('_salt')),
  fuels:['coal','fire_well'],
  herds:['horses','oxen'],materials:['silk','timber','hide','rattan','tea','spice','iron','salt'],
  crafts:['shipwright','brocade','bow','catapult','woodox','horsecart','shield','tools','vine']
 };
 const trade={buy:['糧食買價','兵糧の買値'],sell:['糧食賣價','兵糧の売値'],stock:['市場存糧','市場の在庫'],
  transit:['在途貨物','輸送中の貨物'],supply:['長期供貨','定期取引'],border:['邊境互市','国境の互市']};
 // One pin per working. Secondary ore and local gas use the same entrance.
 const products=m=>m.associated?[m.kind,m.associated]:m.id==='huojing'?[m.kind,'fire_well']:[m.kind];
 const shade=(m,filter)=>filter==='fuels'&&m.id==='huojing'?'fire_well':products(m).includes(filter)?filter:m.kind;
 const number=n=>Number.isFinite(n)?n.toLocaleString('en-US'):'—';
 const text=(key,ja)=>(resources[key]||trade[key]||special[key]||strategy().items[key]||[key,key])[+ja];
 function options(report,topic,filter,ja){
  const option=(key,name=text(key,ja))=>`<option value="${key}"${filter===key?' selected':''}>${name}</option>`;
  if(topic==='trade')return Object.keys(trade).map(k=>option(k)).join('');
  const all=ja?'すべての':'全部';
  return option('all')+option('minerals')+Object.entries(categories).map(([group,keys])=>{
   if(group==='foods'&&!report.food)return '';
   const title=text(group,ja);
   const choices=keys.filter(k=>report.stage<8||!['iron','salt'].includes(k));
   return `<optgroup label="${title}">${option(group,all+title)}${choices.map(k=>option(k)).join('')}</optgroup>`;
  }).join('')+option('workshop');
 }

 function prepare(context){
  const {active,game,catalog}=context;
  const mesh=context.realms?.districts?.(context);
  const ext=game.extension||{},council=ext.strategy_council,industry=council?.industry;
  const freight=ext.agriculture?.freight,market=catalog.regional_market;
  const rows=new Map(),traffic=[],borders=[],contracts=[];
  const observer=game.player==='observer';
  const mine=(...owners)=>observer||owners.includes(game.player);
  for(const site of active){
   const id=site.id,owner=game.cities[id]?.owner,local=catalog.local_products?.[id];
   const traits=industry?.stage>=8&&local?{...local,raw:local.raw.filter(k=>k!=='iron'&&k!=='salt')}:local;
   const goods=traits?[...traits.raw,...traits.crafts,...Object.keys(special).filter(key=>traits[key])]:[];
   if(catalog.food_origins?.[id])goods.push(...catalog.food_origins[id]);
   rows.set(id,{site,goods,local:traits,mines:[],path:mesh?.paths[rows.size],market:mine(owner)?market?.cities[id]:null});
  }
  const mines=catalog.mineral_sites?.filter(m=>rows.has(m.city));
  for(const m of mines||[])rows.get(m.city).mines.push(m);
  function shipment(from,to,good,amount,path,held=false,back=false,order=null,privateTrade=false){
   if(!rows.has(from)||!rows.has(to))return;
   const leg=order?.legs?.[order.step],start=order?.legs?.[order.step-1]?.until||0;
   const progress=leg?.until>start?Math.max(0,Math.min(1,(order.elapsed-start)/(leg.until-start))):0;
   traffic.push({from,to,good,amount,path,held,back,leg,progress,...(privateTrade?{privateTrade}:{}),elapsed:order?.elapsed,days:order?.days});
  }
  // Regional orders have an associated logistics team. Read its current
  // destination and itinerary without counting it as a second shipment.
  const byTeam=new Map();
  for(const team of catalog.logistics?.convoys??ext.logistics?.convoys??[]){
   if(mine(team.owner))byTeam.set(team.id,team);
  }
  for(const o of market?.orders||[]){
   if(!mine(o.owner)||o.status!=='dispatched')continue;
   const team=byTeam.get(o.convoy);
   if(team?.delivery_done)continue;
   const leg=team?.journeys?.at(-1);
   const supply=leg?.supply??team?.supply,quote=leg?.quote??team?.quote;
   const days=supply?.winter?supply.winter.work/catalog.weather?.work_per_day:supply?.route_days??supply?.elapsed_days;
   const pos=quote&&root?.GameMarchSupply?.position(quote,days);
   const ix=quote?.path?.indexOf(pos?.from??pos?.city)??-1;
   const route=quote?.routes?.[ix];
   const held=team?.status==='waiting'||supply?.waiting||supply?.winter?.blocked||catalog.weather?.convoys?.[team?.id]?.safety?.blocked;
   shipment(pos?.from??pos?.city??leg?.source??o.source,team?.target??o.target,'grain',team?.regional?.cargo??team?.cargo?.grain??o.purchased,
    ix<0?quote?.path:quote.path.slice(ix),!!held,team?.status==='returning',pos?.leg_days?
     {step:0,legs:[{until:pos.leg_days,route:route?.id??route?.route_id,mode:route?.mode}],elapsed:pos.progress_days,days:pos.leg_days}:null);
  }
  for(const o of freight?.contracts||[]){
   if(!mine(o.buyer,o.seller))continue;
   shipment(o.node,o.returning?o.source:o.target,'oxen',o.amount,
    [o.node,...o.legs.slice(o.step).map(l=>l.city)],!!o.reason,o.returning,o);
  }
  for(const o of industry?.orders||[]){
   if(!mine(o.buyer,o.seller))continue;
   for(const a of o.cargo){
    if(a.step>=a.legs.length)continue;
    shipment(a.node,o.returning?a.from:a.to,a.good,a.good==='grain'?a.amount*100:a.amount,
     [a.node,...a.legs.slice(a.step).map(l=>l.city)],!!o.reason,o.returning,a,!!o.private);
   }
  }
  for(const o of ext.food?.orders||[]){
   if(mine(o.buyer,o.seller))shipment(o.node,o.target,o.good,o.amount,[o.node,...o.legs.slice(o.step).map(l=>l.city)],!!o.wait,false,o);
  }
  for(const c of industry?.contracts||[]){
   if(c.left&&mine(c.seller,c.buyer)&&rows.has(c.source)&&rows.has(c.target))
    contracts.push({from:c.source,to:c.target,good:c.good,amount:c.good==='grain'?100*c.amount:c.amount,months:c.left,due:c.next-game.turn,held:!!c.reason});
  }
  for(const ends of Object.values(freight?.markets||{})){
   const ids=Object.keys(ends);
   if(mine(...Object.values(ends))&&ids.every(id=>rows.has(id)&&game.cities[id].owner===ends[id]))
    borders.push({from:ids[0],to:ids[1]});
  }
  for(const [from,work] of Object.entries(council?.works||{})){
   const to=work.target;
   if(to&&mine(work.owner,work.buyer)&&rows.has(from)&&rows.has(to)&&
      game.cities[from].owner===work.owner&&game.cities[to].owner===work.buyer)
    contracts.push({from,to,product:rows.get(from).local?.product});
  }
  return {rows,mines,traffic,borders,contracts,food:!!catalog.city_food,stage:industry?.stage||0};
 }

 function project(report,topic,filter,ja){
  const values=new Map(),routes=[];
  const links={border:report.borders,transit:report.traffic,supply:report.contracts};
  const grouped=report.stage>=8&&['iron','salt'].includes(filter);
  const group=categories[filter];
  const detail=topic==='resources'&&!!report.mines&&(filter==='minerals'||filter in deposits||grouped||filter==='ores'||filter==='salts'||filter==='fuels');
  const pins=topic!=='resources'||!report.mines?[]:report.mines.filter(m=>
    filter==='minerals'||filter==='all'||products(m).some(k=>filter===k||group?.includes(k))||grouped&&(filter==='iron'?m.kind==='iron_ore':m.kind.endsWith('_salt')));
  const matched=new Map();
  if(detail){
   for(const m of pins){
    if(!matched.has(m.city))matched.set(m.city,new Set());
    for(const kind of products(m)){
     if(filter==='minerals'||filter===kind||group?.includes(kind)||grouped&&kind===m.kind)matched.get(m.city).add(kind);
    }
   }
   for(const [city,kinds] of matched)values.set(city,[...kinds].map(k=>text(k,ja).slice(0,1)).join('·'));
  }else if(topic==='trade'&&links[filter]){
   for(const route of links[filter]){
    routes.push(route);
    for(const key of new Set([route.from,route.to]))values.set(key,(values.get(key)||0)+1);
   }
  }else for(const [id,{goods,local,market}] of report.rows){
   if(topic==='trade'){
    if(Number.isFinite(market?.[filter]))values.set(id,market[filter]);
   }else if(local){
    if(filter==='workshop')values.set(id,strategy().goods[local.product][+ja]);
    else if(filter==='all'){
     const kinds=report.rows.get(id).mines.flatMap(m=>products(m).map(k=>text(k,ja)[0]));
     values.set(id,[production(local,ja,true),...new Set(kinds)].filter(Boolean).join('·'));
    }
    else if(filter==='minerals'){
     const raw=local.raw.filter(k=>k==='iron'||k==='salt');
     if(raw.length)values.set(id,raw.map(k=>text(k,ja)).join(''));
    }else if(group){
     const kinds=group.filter(k=>goods.includes(k));
     if(!kinds.length)continue;
     matched.set(id,kinds);
     values.set(id,kinds.map(k=>k==='horses'?(local.pony?text('pack',ja)[0]:'馬'):k==='oxen'?'牛':text(k,ja)[0]).join('·'));
    }else if(filter==='horses'&&local.horses)values.set(id,horse(local,ja));
    else if(goods.includes(filter))values.set(id,text(filter,ja));
   }
  }
  return {values,routes,detail,pins,matched};
 }

 function horse(local,ja){
  return (local.pony?text('pack',ja):'軍馬')+' × '+local.horses;
 }
 function production(local,ja,short=false){
  const raw=local.raw.map(k=>text(k,ja));
  if(local.oxen)raw.push('耕牛');
  if(local.horses)raw.push(horse(local,ja));
  if(local.shipwright)raw.push('造船');
  return short?raw.map(g=>g==='耕牛'?'牛':g.startsWith('軍馬')?'馬':g[0]).join('·'):raw.join('、');
 }
 const palette={iron:'#449dd7',salt:'#f8ce69',horses:'#d48256',timber:'#7db156',spice:'#c282cd',
  tea:'#3cad83',silk:'#e37c9a',hide:'#c1976a',rattan:'#a5be5b',tools:'#889fc8'};
 const workshops={horses:'stable',silk:'weaving',brocade:'weaving',salt:'salt',timber:'timber',tea:'tea',spice:'spice',
  shipwright:'shipyard',bow:'bow',catapult:'catapult',woodox:'cart',horsecart:'cart',shield:'shield',vine:'shield'};
 // Fixed geographic anchor. The icon changes size on screen, never the catchment.
 function point(m,world){
  const e=globalThis.GameMapExtent;
  return world?.projection==='eqc'?m.pin:e.equalArea(...e.inverse(m.pin));
 }
 function caption(m,ja,enabled){
  const reserve=m.remaining==null?(ja?'再生可':'可再生'):(ja?'残':'餘')+m.remaining+'/'+m.capacity;
  const status=!enabled?'':m.remaining===0?(ja?'枯渇':'枯竭'):m.left?
    (m.running?(ja?'工事中':'施工中'):(ja?'休止':'停工'))+' · '+m.left*10+' 日':
    m.running?(ja?'操業中':'開工中'):m.project?.kind==='ruined'?(ja?'荒廃鉱山（推定）':'荒廢舊礦（推定）'):
    m.project?.kind==='old'?(ja?'休廃鉱山（推定）':'舊礦待修（推定）'):
    m.level?(ja?'休止':'停工'):(ja?'未開発':'未開發');
  return [products(m).map(k=>text(k,ja)).join('・'),reserve,status,evidence[m.evidence][+ja]].filter(Boolean).join(' · ');
 }
 function mark(m,world,ja,enabled,escape,filter){
  const [x,y]=point(m,world),c=deposits[shade(m,filter)];
  const rock=m.kind==='rock_salt',pit=rock||m.kind==='coal'||m.kind.endsWith('_ore');
  const icon=m.id==='huojing'?'fire':pit?'mine':m.kind==='well_salt'?'well':'salt';
  const drawing=pit?
   '<path fill="#887361" d="M-12 6-9-3-5-6-3-10 4-9 8-3 12 6Z"/>'+
   '<path fill="#c2aa83" d="M-12 6-9-3-4-5-2-9 0-6-5 4Z"/>'+
   '<path fill="#201916" d="M-5 6-4-3Q0-7 4-3L5 6Z"/>'+
   '<path stroke="#edbc77" stroke-width="1.7" d="M-5 6-4-4H4L5 6M-6-4H6"/>'+
   '<path fill="'+c+'" d="M-10 7-7 3-4 4-1 1 3 3 7 2 10 6 2 9Z"/>'+
   '<path stroke="#fff7cd" d="M-6 5-4 5-1 2 2 3M5 4 7 3"/>':
   '<path fill="'+c+'" d="M-12 4-3-2 11 1 12 5 3 10-11 7Z"/>'+
   '<path fill="none" stroke="#956439" d="M-7 1 7 7M1-1-8 7M7 0-2 9"/>'+
   (m.kind==='well_salt'?'<path fill="none" stroke="#633b21" stroke-width="3" d="M-8 4-3-9 2 4M-9-6H6V0"/><path stroke="#ffd69a" d="M-8 3-3-9 2 3M-9-6H6"/>':
    m.kind==='sea_salt'?'<path stroke="#cdfbff" fill="none" d="M-10-3q3-4 6 0t6 0t6 0M-10-6q3-4 6 0t6 0t6 0"/>':
    '<ellipse cx="-2" cy="-3" rx="8" ry="4" fill="#88c0ef" stroke="#f6efca"/>')+
   '<path d="M-3 5 3-4 9 5 3 7Z" fill="#fff9df"/><path d="M3-4 9 5 3 7Z" fill="#b4c8cd"/>';
  const status=m.remaining===0?'empty':m.left&&m.running?'building':m.running?'on':'idle';
  return '<g data-mine="'+escape(m.id)+'" data-host="'+escape(m.city)+'" data-status="'+status+'" transform="translate('+x+' '+y+')">'+
   '<title>'+escape(m.name[+ja]+' · '+caption(m,ja,enabled))+'</title><g class="mine-symbol"><circle class="market-hit" r="13"/>'+
   '<path class="mine-focus" fill="none" stroke="#ffe699" stroke-width="2" d="M-14-7v-6h6m16 0h6v6m0 13v6H8m-16 0h-6V6"/>'+
   '<ellipse cy="6" rx="11" ry="4" fill="#271b12" opacity=".68"/><g class="court-icon">'+drawing+'</g>'+
   '<g class="oil-icon"><use href="#oil-'+icon+'" transform="scale(24)"/><circle cx="-8" cy="7" r="3" fill="'+c+'"/></g>'+
   (m.id==='huojing'?'<path fill="#f5752c" stroke="#743613" d="M6 2Q1 0 5-5L6-11Q13-4 10 0Z"/><path fill="#ffdf73" d="M6 0L7-6 9-1Z"/>':'')+
   (m.running?'<path fill="'+(m.left?'#ffba53':'#8ff49a')+'" d="M5-8 9-12 13-8 9-4Z"/>':'')+'</g></g>';
 }
 // Only measure one directed leg per distinct itinerary in this paint.
 function caravans(layer,report,position,escape,ja){
  if(!layer)return;
  const paths=new Map(),seen=new Set();
  const point=id=>position(report.rows.get(id).site);
  const html=[],lines=[];
  for(const [index,r] of report.traffic.entries()){
   const next=r.path?.[1]||r.to;
   if(!report.rows.has(next))continue;
   const key=[r.leg?.route,r.from,next].join('/');
   if(!paths.has(key)){
    const route=r.leg?.route;
    const parts=route&&root?.GameMapRegistration?.gis?.journey(route,r.from,next);
    // Unregistered legs stay at their last known node. Never draw a
    // straight shortcut through a river, island or mountain.
    const d=parts?.map(p=>p.d).join('')||'';
    const path=layer.ownerDocument.createElementNS('http://www.w3.org/2000/svg','path');
    path.setAttribute('d',d);
    paths.set(key,{path,d,length:d?path.getTotalLength():0});
   }
   const {path,d,length}=paths.get(key);
   const [sx,sy]=point(r.from);
   const {x,y}=length?path.getPointAtLength(length*(r.progress||0)):{x:sx,y:sy};
   const kind=r.held?'held':r.back?'back':'out';
   if(length&&!seen.has(key)){
    lines.push('<path class="caravan-leg" d="'+escape(d)+'"/>');
    seen.add(key);
   }
   const art=r.leg?.mode==='river'?'merchant-river':r.leg?.mode==='sea'?'merchant-sea':'wagon';
   const status=r.held?(ja?'待機':'等待'):r.back?(ja?'帰路':'返程'):(ja?'輸送中':'在途');
   const tag=r.held||r.back||!length?status:Math.floor(100*(r.progress||0))+'%';
   const title=(r.privateTrade?'民間商隊 · ':'')+[report.rows.get(r.from).site.name,'→',report.rows.get(r.to).site.name,text(r.good,ja),'×',r.amount,status,r.days?r.elapsed+'/'+r.days+' 日':''].join(' ');
   html.push('<g data-shipment="'+index+'" data-caravan="'+kind+'" transform="translate('+x+' '+y+')"><title>'+escape(title)+'</title>'+
    '<g class="cargo-pin"><circle class="market-hit" cy="-10" r="13"/><circle r="3"/><use class="oil-icon" href="#oil-'+art+'" transform="translate(0 -12) scale(22)"/>'+
    '<g class="cargo-status"><rect x="-17" y="-38" width="34" height="15" rx="4"/><text y="-27">'+tag+'</text></g>'+
    '<g class="court-icon"><rect x="-9" y="-19" width="18" height="14" rx="4"/><text y="-8">'+(r.held?'Ⅱ':r.back?'↩':art==='wagon'?'車':'舟')+'</text></g></g></g>');
  }
  layer.innerHTML=lines.join('')+html.join('');
 }
 // A map marker describes a producing town. Trade is settled against its
 // physical city stock, never against the unmined ore shown on the pin.
 function siteOrder(report,game,site,home,good,direction,qty,months){
  if(!['buy','sell'].includes(direction)||!['1','3','6','12'].includes(String(months))||
     !['1','2','3'].includes(String(qty)))return;
  if(!game.player||!report.rows.has(home)||game.cities[home]?.owner!==game.player||game.player==='observer')return;
  const owner=game.cities[site]?.owner;
  if(!owner||owner==='neutral'||!report.rows.has(site))return;
  if(home!==site&&direction==='sell'&&owner===game.player)return;
  return [home,direction,good,{qty:String(qty),months:String(months),peer:home===site?'':site,origin:site}];
 }
 function shop(ctx,report,node,filter,nearby){
  const {stage,game,market,escape,translate,language,locate}=ctx;
  const {host:id,mine}=node.dataset,ja=language==='ja',t=(zh,jp)=>ja?jp:zh;
  const row=report.rows.get(id),local=row.local;
  const m=mine&&row.mines.find(o=>o.id===mine);
  const homeChoice=stage.querySelector('[name=trade-city]');
  if(!market||!homeChoice||game.cities[id]?.owner==='neutral'||
     report.stage<(m?8:4)){
   locate(id,mine);
   return;
  }
  const known=new Set(Object.keys(strategy().items));
  const first=m?shade(m,filter):filter==='workshop'?local.product:filter;
  const productsHere=m?products(m):[local.product,...local.crafts,...local.raw];
  const available=[...new Set([first,...productsHere])].filter(g=>known.has(g)&&productsHere.includes(g));
  const name=escape(translate(row.site.name||id));
  const own=game.cities[id].owner===game.player;
  const label=m?escape(m.name[+ja]):name+t('工坊','の工房');
  const panel=stage.ownerDocument.createElement('dialog');
  panel.className='site-market';
  panel.setAttribute('aria-labelledby','site-market-name');
  panel.dataset.l10nNative=language;
  const select=(key,title,choices)=>'<label>'+title+'<select name="'+key+'">'+choices+'</select></label>';
  const opt=(value,title)=>'<option value="'+escape(String(value))+'">'+escape(String(title))+'</option>';
  // Nearby workings can share a hit target at low zoom. Keep the GIS
  // coordinates intact and let the player pick the intended origin.
  const switcher=nearby.length>1?select('location',t('此處產地','近接する産地'),nearby.map((pin,i)=>{
   const place=report.rows.get(pin.dataset.host);
   const source=place.mines.find(m=>m.id===pin.dataset.mine);
   const title=source?source.name[+ja]:translate(place.site.name)+t('工坊','の工房');
   return opt(i,title);
  }).join('')):'';
  const goods=available.map(g=>opt(g,text(g,ja))).join('');
  const periods=[1,3,6,12].map(n=>opt(n,n===1?t('單次','今回のみ'):n+t(' 個月 · 每月供貨','か月・月次'))).join('');
  panel.innerHTML='<header><span>'+t('產地交易','産地取引')+'</span><button type="button" data-dismiss aria-label="'+t('關閉','閉じる')+'">×</button></header>'+
   '<h2 id="site-market-name">'+label+'</h2><p>'+name+' · '+escape(ctx.owner(id))+(m?' · '+escape(caption(m,ja,true)):'')+'</p>'+
   switcher+(available.length?'<form><div class="site-fields">'+
    select('home',t('本方城池','自都市'),homeChoice.innerHTML)+select('item',t('貨物','品目'),goods)+
    select('qty',t('每次數量','毎回の数量'),[1,2,3].map(n=>opt(n,n+t(' 批',' 組'))).join(''))+
    select('months',t('供貨期數','契約期間'),periods)+'</div>'+
    '<p data-route aria-live="polite"></p><div class="site-actions">'+
    '<button name="buy" type="submit" value="buy">'+t('採購詢價','購入見積')+'</button>'+
    '<button name="sell" type="submit" value="sell">'+t('出售詢價','売却見積')+'</button></div></form>':
    '<p>'+t('本局尚無可交易的對應貨物。','この戦役では対象商品を取引できません。')+'</p>')+
   '<footer><button data-show-site>'+t('定位產地','産地を見る')+'</button><button data-contract>'+t('查看合同','契約一覧')+'</button></footer>';
  stage.append(panel);
  const get=k=>panel.querySelector('[name="'+k+'"]');
  const close=()=>{panel.close();panel.remove()};
  if(switcher)get('location').onchange=e=>{
   const next=nearby[+e.target.value];
   close();
   shop(ctx,report,next,filter,[next,...nearby.filter(pin=>pin!==next)]);
  };
  panel.oncancel=e=>{e.preventDefault();close()};
  panel.querySelector('[data-dismiss]').onclick=close;
  panel.querySelector('[data-show-site]').onclick=()=>{close();locate(id,mine)};
  panel.querySelector('[data-contract]').onclick=()=>{
   const home=get('home')?.value||homeChoice.value;
   close();market(home,'contracts',available[0]);
  };
  if(available.length){
   const form=panel.querySelector('form');
   get('home').value=own?id:homeChoice.value;
   const refresh=()=>{
    const home=get('home').value;
    const localTrade=home===id;
    const regionalSale=game.extension?.strategy_council?.industry?.market&&get('item').value!=='grain';
    get('sell').disabled=own&&!localTrade;
    panel.querySelector('[data-route]').textContent=localTrade?
     (regionalSale?t('本城向各地採購，或向有需求的通商城池出售。','各地から購入、または需要のある通商先に売却。'):
      t('本城向各地採購，或向有需求的鄰城出售。','各地から購入、または需要のある隣接都市に売却。')):
     own?t('從產地調入本方城池，仍需支付運費。','産地から自都市へ移送。運賃が必要です。'):
     regionalSale?t('僅查此城報價，依供需、預算與路權成交。','この都市だけを照会。需給・予算・通行権に応じて取引します。'):
     t('僅查此城的報價。出售限有需求的鄰城。','この都市のみ照会。売却先は需要のある隣接都市のみ。');
   };
   get('item').onchange=get('home').onchange=refresh;
   refresh();
   form.onsubmit=e=>{
    e.preventDefault();
    const order=siteOrder(report,game,id,get('home').value,get('item').value,e.submitter?.value||'buy',get('qty').value,get('months').value);
    if(!order||ctx.busy())return;
    homeChoice.value=order[0];close();market(...order);
   };
  }
  panel.showModal();
 }
 function paint(ctx,report,{values,routes,pins,detail,matched},topic,filter){
  const {stage,position,escape,language,world,market,selected,game,translate}=ctx;
  const layer=stage.querySelector('#commerce-areas');
  if(!layer||!position)return;
  const ja=language==='ja',key=stage.querySelector('#commerce-key');
  const fleet=stage.querySelector('#trade-caravans');
  caravans(fleet,report,position,escape,ja);
  const symbols=stage.querySelector('#mineral-marks');
  if(symbols){
   symbols.dataset.filter=filter;
   let facilities='';
   if(topic==='resources'&&(filter==='all'||filter==='workshop'||filter==='crafts'||categories.crafts.includes(filter))){
    for(const id of values.keys()){
     const {site,local}=report.rows.get(id),[x,y]=position(site);
     if(!local||filter==='all'&&!local.crafts.length)continue;
     const product=filter==='workshop'||filter==='all'?local.product:filter==='crafts'?matched.get(id)?.[0]:filter;
     const icon=workshops[product]||'forge';
     facilities+='<g data-workshop="'+escape(id)+'" data-host="'+escape(id)+'" transform="translate('+x+' '+y+')">'+
      '<title>'+escape(translate(site.name||id))+(ja?' 工房':' 工坊')+'</title><g class="mine-symbol">'+
      '<g transform="translate(19 -14)"><use class="oil-icon" href="#oil-'+icon+'" transform="scale(21)"/>'+
      '<g class="court-icon"><rect x="-9" y="-9" width="18" height="18" rx="3" fill="#214441" stroke="#f6dc99"/>'+
      '<text y="4" text-anchor="middle" fill="#ffedb8" stroke="none" font-size="12">坊</text></g>'+
      '<circle r="12" class="market-hit"/></g></g></g>';
    }
   }
   symbols.innerHTML=facilities+pins.map(m=>mark(m,world,ja,report.stage>=8,escape,filter)).join('');
   symbols.onclick=e=>{
    const row=e.target.closest('[data-mine],[data-workshop]');
    if(!row||ctx.busy()||ctx.suppress?.(e))return;
    e.stopPropagation();
    const nearby=new Set([row]);
    for(const el of stage.ownerDocument.elementsFromPoint(e.clientX,e.clientY)){
     const pin=el.closest('[data-mine],[data-workshop]');
     if(pin&&symbols.contains(pin))nearby.add(pin);
    }
    shop(ctx,report,row,filter,[...nearby]);
   };
  }
  const outbound=new Set(routes.map(r=>r.from)),inbound=new Set(routes.map(r=>r.to));
  const scale=['buy','sell','stock'].includes(filter);
  const maximum=scale?Math.max(1,...values.values()):1,minimum=scale&&values.size?Math.min(...values.values()):0;
  const ramp=['#387ab9','#29b4bb','#7fcd97','#ffce6b','#ef8053'];
  const legend=scale?(filter==='stock'?'':ja?'金 / 千糧　':'金／千糧　')+(ja?'青→橙':'藍→橙'):
   detail?pins.length+(ja?'か所':'處')+(report.stage>=8?(ja?'　橙 工事 · 緑 操業':'　橙 施工 · 綠 開工'):''):
   filter==='transit'||filter==='supply'?(ja?'橙 発・緑 着・紫 両方':'橙 發 · 綠 收 · 紫 雙向'):'';
  if(key){
   const label=topic==='resources'?(ja?'産地の絞り込み':'篩選物產'):(ja?'交易の表示':'商路顯示');
   const prefix='<select id="resource-filter" aria-label="'+label+'">'+options(report,topic,filter,ja)+'</select>';
   const regional=topic==='trade'&&report.stage<3;
   const own=market&&(report.stage>=3||regional)?[...report.rows.values()].filter(r=>game.cities[r.site.id]?.owner===game.player&&(!regional||r.market)):[];
   const previous=key.querySelector('[name=trade-city]')?.value;
   const home=own.some(r=>r.site.id===previous)?previous:selected?.();
   const deals=!own.length?'':'<div class="trade-shortcuts"><select name="trade-city" aria-label="'+(ja?'自都市':'本方城池')+'">'+
    own.map(({site})=>'<option value="'+escape(site.id)+'"'+(site.id===home?' selected':'')+'>'+escape(translate(site.name||site.id))+'</option>').join('')+'</select>'+
    (regional?'<button type="button" data-deal="regional">'+(ja?'地域市場':'區域市場')+'</button>':
    '<button type="button" data-deal="buy">'+(ja?'購入':'採購')+'</button><button type="button" data-deal="sell">'+(ja?'売却':'出售')+'</button>'+
    '<button type="button" data-deal="contracts">'+(ja?'契約':'合同')+'</button>')+'</div>';
   key.innerHTML=prefix+'<strong>'+values.size+(ja?'都市':'城')+'</strong>'+(legend?'<span>'+legend+'</span>':'')+deals;
  }
  layer.innerHTML=Array.from(values,([id,value])=>{
   const {path,local}=report.rows.get(id);
   if(!path)return '';
   let fill='#43c8ac';
   if(topic==='resources'){
    let primary=filter;
    if(filter==='workshop')primary=local.product;
    if(filter==='all')primary=local.horses?'horses':local.raw.includes('salt')?'salt':local.raw[0];
    if(matched.has(id))primary=matched.get(id).values().next().value;
    fill=deposits[primary]||palette[primary]||'#44bcb1';
   }else if(scale)fill=ramp[maximum===minimum?2:Math.round(4*(value-minimum)/(maximum-minimum))];
   else if(filter!=='border'&&outbound.has(id))fill=inbound.has(id)?'#c69adf':'#ff9956';
   return `<path data-commerce-city="${escape(id)}" fill="${fill}" d="${path}"/>`;
  }).join('');
 }

 function list(context,report,projection,topic,filter,city,t){
  const {escape,language}=context,ja=language==='ja',resource=topic==='resources';
  const label=k=>text(k,ja),name=id=>escape(city(id));
  const {values,routes,detail,pins}=projection;
  const factory=report.stage>=4?t('本局採用實物生產。','この戦役は現物生産です。'):
   t('此存檔僅供查閱原料與工藝產地。','このセーブでは原料と工芸の産地を閲覧できます。');
  const notes=resource?(detail?(report.stage>=8?t('在軍議「生產」經營。橙菱施工，綠菱開工。','軍議の「生産」で管理。橙は工事中、緑は操業中。'):
   t('此存檔僅供查閱礦場與鹽場。','このセーブでは鉱山と塩場を閲覧できます。'))+
   t('儲量為遊戲批次。座標為參考點，推定地不代表當時已開採。','埋蔵量はゲーム内の単位。座標は目安で、推定地の当時の操業は未確認です。'):
   factory+t('選「礦場與鹽場」可逐處定位。馬產按每季批次上限，藤甲限假想劇本。',
   '「鉱山・塩場」で各地点を表示。馬産は季節ごとの上限。籐甲は仮想シナリオ限定です。')):
   t('顯示可查市場，每千糧買價／賣價（金）。在途按貨批計，互市只列已開設者。',
    '閲覧できる市場の兵糧千あたりの買値／売値（金）。輸送は貨物ごとに集計。互市は開設済みのみ。');
  const locate=(id,title,detail)=>`<button type="button" data-locate="${escape(id)}"><b>${title}</b><span>${detail}</span></button>`;
  let lines='';
  if(detail){
   for(const m of pins){
    const tag='<i style="background:'+deposits[shade(m,filter)]+'"></i>';
    const body=caption(m,ja,report.stage>=8)+'<small>'+name(m.city)+'　'+m.lon+'°E '+m.lat+'°N</small>';
    lines+=locate(m.city,tag+escape(m.name[+ja]),body).replace('data-locate=', 'data-deposit="'+escape(m.id)+'" data-locate=');
   }
  }else if(['transit','border','supply'].includes(filter)){
   for(const r of routes){
    const title=(r.path?.length?r.path:[r.from,r.to]).map(name).join(filter==='border'?' ⇄ ':' → ');
    const good=r.good==='grain'?t('糧','兵糧'):r.good?escape(label(r.good)):'';
    const detail=r.good?good+' × '+number(r.amount)+(r.back?t(' · 返程','・帰路'):'')+(r.held?t(' · 等待','・待機'):''):r.product?strategy().goods[r.product][+ja]:label(filter);
    const progress=r.months?' · '+t('餘 ','残り ')+r.months+t(' 期，下次距今 ',' 回、次回まで ')+r.due+t(' 旬',' 旬'):
     r.days?' · '+r.elapsed+'/'+r.days+t(' 日',' 日')+' · '+t('本段 ','区間 ')+Math.floor(r.progress*100)+'%':'';
    lines+=locate(r.to,filter==='border'?'<span class="oil-caravan" aria-hidden="true"></span>'+title:title,detail+progress);
   }
  }else for(const id of values.keys()){
   const {local,market}=report.rows.get(id);
   const kinds=projection.matched.get(id);
   const detail=kinds?kinds.map(k=>k==='horses'?horse(local,ja):label(k)).join('、'):
    resource&&filter!=='all'?values.get(id):resource?production(local,ja)+
    report.rows.get(id).mines.map(m=>'　'+label(m.kind)).join('')+
    (local.crafts.length?t('　擅長 ','　得意 ')+local.crafts.map(label).join('、'):''):
    number(market.buy)+' / '+number(market.sell)+'　'+label('stock')+' '+number(market.stock);
   lines+=locate(id,name(id),detail);
  }
  return `<div class="commerce-body"><label>${t('地圖顯示','地図表示')} <select id="commerce-filter">${options(report,topic,filter,ja)}</select>
   <strong>${detail?pins.length+' '+t('處','か所'):values.size+' '+t('城','都市')}</strong></label><p>${notes}</p>
   <div class="topic-rows">${lines||'<p>'+t('目前沒有可顯示的紀錄。','該当する記録はありません。')+'</p>'}</div></div>`;
 }
 const api={prepare,project,paint,list,point,siteOrder};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapCommerce=api;
})(typeof window==='object'?window:null);
