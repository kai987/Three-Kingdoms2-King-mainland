/* Public production potential and visible market activity. No trade quotes,
 * pathfinding or order mutations are made when a map or filter changes. */
'use strict';
(function(root){
 const strategy=()=>root?root.GameStrategy:require('./strategy.js');
 const special={oxen:['耕牛','耕牛'],horses:['馬產','馬産'],shipwright:['造船','造船']};
 const resources={all:['全部產地','全産地'],workshop:['原有工坊特產','従来の工房特産'],minerals:['鐵材與鹽','鉄材と塩'],iron:null,salt:null,
  horses:null,oxen:null,silk:null,timber:null,hide:null,rattan:null,tea:null,spice:null,
  shipwright:null,brocade:null,bow:null,catapult:null,woodox:null,horsecart:null,shield:null,tools:null,vine:null};
 const trade={buy:['糧食買價','兵糧の買値'],sell:['糧食賣價','兵糧の売値'],stock:['市場存糧','市場の在庫'],
  transit:['在途貨物','輸送中の貨物'],supply:['工坊月供','工房の定期供給'],border:['邊境互市','国境の互市']};
 const number=n=>Number.isFinite(n)?n.toLocaleString('en-US'):'—';
 const text=(key,ja)=>(resources[key]||trade[key]||special[key]||strategy().items[key]||[key,key])[+ja];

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
   const goods=local?[...local.raw,...local.crafts,...Object.keys(special).filter(key=>local[key])]:[];
   rows.set(id,{site,goods,local,path:mesh?.paths[rows.size],market:mine(owner)?market?.cities[id]:null});
  }
  function shipment(from,to,good,amount,path,held=false,back=false){
   if(!rows.has(from)||!rows.has(to))return;
   traffic.push({from,to,good,amount,path,held,back});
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
   shipment(leg?.source??o.source,team?.target??o.target,'grain',team?.regional?.cargo??team?.cargo?.grain??o.purchased,
    leg?.quote?.path,team?.status==='waiting',team?.status==='returning');
  }
  for(const o of freight?.contracts||[]){
   if(!mine(o.buyer,o.seller))continue;
   shipment(o.node,o.returning?o.source:o.target,'oxen',o.amount,
    [o.node,...o.legs.slice(o.step).map(l=>l.city)],!!o.reason,o.returning);
  }
  for(const o of industry?.orders||[]){
   if(!mine(o.buyer,o.seller))continue;
   for(const a of o.cargo){
    if(a.step>=a.legs.length)continue;
    shipment(a.node,o.returning?a.from:a.to,a.good,a.good==='grain'?a.amount*100:a.amount,
     [a.node,...a.legs.slice(a.step).map(l=>l.city)],!!o.reason,o.returning);
   }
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
  return {rows,traffic,borders,contracts,stage:industry?.stage||0};
 }

 function project(report,topic,filter,ja){
  const values=new Map(),routes=[];
  const links={border:report.borders,transit:report.traffic,supply:report.contracts};
  if(topic==='trade'&&links[filter]){
   for(const route of links[filter]){
    routes.push(route);
    for(const key of new Set([route.from,route.to]))values.set(key,(values.get(key)||0)+1);
   }
  }else for(const [id,{goods,local,market}] of report.rows){
   if(topic==='trade'){
    if(Number.isFinite(market?.[filter]))values.set(id,market[filter]);
   }else if(local){
    if(filter==='workshop')values.set(id,strategy().goods[local.product][+ja]);
    else if(filter==='all')values.set(id,production(local,ja,true));
    else if(filter==='minerals'){
     const raw=local.raw.filter(k=>k==='iron'||k==='salt');
     if(raw.length)values.set(id,raw.map(k=>text(k,ja)).join(''));
    }else if(filter==='horses'&&local.horses)values.set(id,horse(local,ja));
    else if(goods.includes(filter))values.set(id,text(filter,ja));
   }
  }
  return {values,routes};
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
 function paint({stage,position,escape,language},report,{values,routes},topic,filter){
  const layer=stage.querySelector('#commerce-areas');
  if(!layer||!position)return;
  const ja=language==='ja',key=stage.querySelector('#commerce-key');
  const outbound=new Set(routes.map(r=>r.from)),inbound=new Set(routes.map(r=>r.to));
  const scale=['buy','sell','stock'].includes(filter);
  const maximum=scale?Math.max(1,...values.values()):1,minimum=scale&&values.size?Math.min(...values.values()):0;
  const ramp=['#387ab9','#29b4bb','#7fcd97','#ffce6b','#ef8053'];
  const legend=scale?(filter==='stock'?'':ja?'金 / 千糧　':'金／千糧　')+(ja?'青→橙':'藍→橙'):
   filter==='minerals'?(ja?'青 鉄材・黄 塩':'藍 鐵材 · 黃 鹽'):
   filter==='transit'||filter==='supply'?(ja?'橙 発・緑 着・紫 両方':'橙 發 · 綠 收 · 紫 雙向'):'';
  if(key)key.innerHTML='<strong>'+text(filter,ja)+' · '+values.size+(ja?'都市':'城')+'</strong>'+legend;
  layer.innerHTML=Array.from(values,([id,value])=>{
   const {path,local}=report.rows.get(id);
   if(!path)return '';
   let fill='#43c8ac';
   if(topic==='resources'){
    let primary=filter;
    if(filter==='workshop')primary=local.product;
    if(filter==='all')primary=local.horses?'horses':local.raw.includes('salt')?'salt':local.raw[0];
    if(filter==='minerals')primary=local.raw.includes('iron')?'iron':'salt';
    fill=palette[primary]||'#44bcb1';
   }else if(scale)fill=ramp[maximum===minimum?2:Math.round(4*(value-minimum)/(maximum-minimum))];
   else if(filter!=='border'&&outbound.has(id))fill=inbound.has(id)?'#c69adf':'#ff9956';
   return `<path data-commerce-city="${escape(id)}" fill="${fill}" d="${path}"/>`;
  }).join('');
 }

 function list(context,report,projection,topic,filter,city,t){
  const {escape,language}=context,ja=language==='ja',resource=topic==='resources';
  const label=k=>text(k,ja),name=id=>escape(city(id));
  const {values,routes}=projection;
  const options=Object.keys(resource?resources:trade).map(k=>
   `<option value="${k}" ${filter===k?'selected':''}>${label(k)}</option>`).join('');
  const factory=report.stage>=4?t('本局採用實物生產。','この戦役は現物生産です。'):
   t('地域原料與工藝需開啟「④ 地域生產與工坊」。','地域の原料と技術は「④ 地域生産と工房」で有効になります。');
  const notes=resource?factory+t('產地表示潛力，馬產按每季批次上限。鐵材與鹽按城計，無獨立礦點。藤甲限假想劇本。',
   '産地は生産適性、馬産は季節ごとの上限。鉄材・塩は都市単位で独立した鉱山はありません。籐甲は仮想シナリオ限定です。'):
   t('顯示可查市場，每千糧買價／賣價（金）。在途按貨批計，互市只列已開設者。',
    '閲覧できる市場の兵糧千あたりの買値／売値（金）。輸送は貨物ごとに集計。互市は開設済みのみ。');
  const locate=(id,title,detail)=>`<button type="button" data-locate="${escape(id)}"><b>${title}</b><span>${detail}</span></button>`;
  let lines='';
  if(['transit','border','supply'].includes(filter)){
   for(const r of routes){
    const title=(r.path?.length?r.path:[r.from,r.to]).map(name).join(filter==='border'?' ⇄ ':' → ');
    const good=r.good==='grain'?t('糧','兵糧'):r.good?escape(label(r.good)):'';
    const detail=r.good?good+' × '+number(r.amount)+(r.back?t(' · 返程','・帰路'):'')+(r.held?t(' · 等待','・待機'):''):r.product?strategy().goods[r.product][+ja]:label(filter);
    lines+=locate(r.to,title,detail);
   }
  }else for(const id of values.keys()){
   const {local,market}=report.rows.get(id);
   const detail=filter==='workshop'?values.get(id):resource?production(local,ja)+
    (local.crafts.length?t('　擅長 ','　得意 ')+local.crafts.map(label).join('、'):''):
    number(market.buy)+' / '+number(market.sell)+'　'+label('stock')+' '+number(market.stock);
   lines+=locate(id,name(id),detail);
  }
  return `<div class="commerce-body"><label>${t('地圖顯示','地図表示')} <select id="commerce-filter">${options}</select>
   <strong>${values.size} ${t('城','都市')}</strong></label><p>${notes}</p>
   <div class="topic-rows">${lines||'<p>'+t('目前沒有可顯示的紀錄。','該当する記録はありません。')+'</p>'}</div></div>`;
 }
 const api={prepare,project,paint,list};
 if(typeof module==='object'&&module.exports)module.exports=api;
 if(root)root.GameMapCommerce=api;
})(typeof window==='object'?window:null);
