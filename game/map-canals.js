/* Public works: shared chapter text, monthly accounts and chart notes. */
'use strict';
(function(root){
 if(typeof module==='object'&&module.exports)require('./map-canal-data.js');
 const data=root.GameCanalData;
 const wiki='https://zh.wikisource.org/zh-hant/';
 const survey=['《中國大百科全書》運河','https://szzy.7lue.cn/read/fcdc7f28e76bc7877e1d17f9ba4c4f7b/02613234e08a8c970ba975f208dddc36.md'];
 const sources={
  cao:[['《三國志》武帝紀',wiki+'三國志/卷01'],survey],
  survey:[survey],
  deng:[['《三國志》鄧艾傳',wiki+'三國志/卷28'],['《晉書》宣帝紀',wiki+'晉書/卷001']],
  food:[['《晉書》食貨志',wiki+'晉書/卷026'],survey],
  wu:[['《三國志》吳主傳',wiki+'三國志/卷47']]
 };
 const index=([year,month])=>year*12+month;
 const stamp=([year,month])=>year+'年'+month+'月';
 const number=n=>n.toLocaleString('en-US');
 const zh=(a,b)=>a,ja=(a,b)=>b;
 function account(w,date){
  const elapsed=Math.min(w.months*3,Math.max(0,
   (index([date.year,date.month])-index(w.start))*3+Math.floor(((date.day||1)-1)/10)));
  const finished=elapsed===w.months*3;
  const status=finished?2:index([date.year,date.month])>=index(w.start)?1:0;
  return {status,elapsed,spent:Math.floor(w.gold*elapsed/(3*w.months)),labor:elapsed*10*w.workers};
 }
 function details(w,t){
  const workers=w.source==='wu'?t('史載','史料'):t('估算','推計');
  const change=w.course.length?t('通航','開通'):t('整修完成','整備完了');
  return t(`遊戲估算　${stamp(w.start)} 起，工期 ${w.months} 個月，${stamp(w.opens)} ${change}。工役 ${number(w.workers)} 人（${workers}），公帑 ${number(w.gold)} 金。`,
   `ゲーム推計　${stamp(w.start)} 着工、工期 ${w.months} か月、${stamp(w.opens)} ${change}。人員 ${number(w.workers)} 人（${workers}）、公費 ${number(w.gold)} 金。`);
 }
 const chapters=Object.fromEntries(Object.entries(data).map(([kind,w])=>[kind,{
  title:[w.name+'動工',w.name+'の着工'],counts:[0,0,1],front:false,scene:w.scene,
  text:[w.history[0]+details(w,zh),w.history[1]+details(w,ja)],sources:sources[w.source]
 }]));
 // Only completed increments overlay previous waterworks. Cache the static
 // opening order, never an account, route list, date or active projection.
 const works=Object.entries(data).sort(([,a],[,b])=>index(a.opens)-index(b.opens));
 // The live GIS uses the 5.54 terrain brush at world-pixel coordinates.
 // Legacy projections own separate images with different surveyed lines.
 const seasons=['spring','summer','autumn','winter'];
 function texture(reg,id,route,month){
  if(!reg.gis)return root.GameCanalArt?.[route]?.[root.GameMapExtent?.active?'eqc':'laea'];
  // The rectangular cutting cannot be placed on a curved grid. Use the surveyed bank path.
  if(reg.gis.lambert)return null;
  const bed=root.GameCanalBeds?.[id];
  if(!bed)return null;
  const i=root.GameMapLandscape.season(month);
  return {rect:bed.rect,hash:bed.hashes[i],
   file:'assets/map-waterworks/'+id.slice('historical_canal_'.length)+'-'+seasons[i]+'.webp'};
 }
 function layer(routes,date,smooth){
  const reg=root.GameMapRegistration;
  if(!reg)return '';
  const index=new Map(routes.filter(r=>r.mode==='river').map(r=>[r.canal||r.from+':'+r.to,r]));
  const lines=[];
  for(const [id,w] of works){
   const status=account(w,date).status;
   if(!status)continue;
   const route=index.get(w.course.length?id.slice('historical_canal_'.length):w.route);
   if(!route)continue;
   // Draw the surveyed channel even if one of its terminal cities has not
   // been founded yet. Only the live route layer has navigable lane marks.
   const d=reg.gis?.channel(id)||route.draw.filter(p=>p.mode==='river').map(p=>reg.path(smooth(p.points))).join('');
   if(!d)continue;
   // A dredged route already has a painted riverbed on the master.
   // Only a new cutting needs an embankment over the historical terrain.
   const cut=w.course.length>0;
   const state=status===1?'excavation':cut?'canal-bed':'canal-dredged';
   if(status===1){
    lines.push(`<path class="excavation-cut" d="${d}"/>`);
   }else if(cut&&!(reg.delta&&id==='historical_canal_xin')){
    // D2-2 already includes the completed Xin bed. Keep the live work path below.
    const patch=texture(reg,id,w.route,date.month);
    if(patch){
     const [x,y,width,height]=patch.rect;
     const file='/'+patch.file;
     const url=(root.GamePaths?.asset(file)??file)+'?v='+patch.hash;
     lines.push(`<g class="canal-bank"><image data-canal="${id}" href="${url}" x="${x}" y="${y}" width="${width}" height="${height}" preserveAspectRatio="none"/></g>`);
    }else{
     lines.push(`<path class="canal-bank" d="${d}"/>`);
    }
   }
   lines.push(`<path d="${d}" data-work-channel="${id}" class="${state}"><title>${w.name}</title></path>`);
  }
  if(!lines.length)return '';
  return `<g class="canal-water" pointer-events="none" fill="none" stroke-linejoin="round" stroke-linecap="round">${lines.join('')}</g>`;
 }
 function open(t,date){
  if(document.getElementById('canal-book'))return;
  const dialog=document.createElement('dialog');
  dialog.id='canal-book';
  dialog.dataset.l10nNative=t('zh-Hant','ja');
  dialog.setAttribute('aria-labelledby','canal-title');
  const rows=Object.entries(data);
  const states=[t('未動工','未着工'),t('施工中','工事中'),t('已竣工','完成')];
  const phase=w=>account(w,date).status;
  dialog.innerHTML=`<header><h2 id="canal-title">${t('漕渠工簿','運河工事録')}</h2>
   <span>${stamp([date.year,date.month])}${date.day||1}日</span>
   <button type="button">${t('返回','戻る')} ×</button></header>
   <div class="canal-pages"><nav aria-label="${t('工程','工事')}">${rows.map(([id,w])=>
   `<button type="button" data-work="${id}"><small>${w.start[0]} · ${states[phase(w)]}</small>${w.name}</button>`).join('')}</nav>
   <article aria-live="polite"></article></div>`;
  const article=dialog.querySelector('article');
  function select(id){
   const w=data[id],sum=account(w,date);
   const paid=Object.values(date.canalPaid?.[id.slice('historical_canal_'.length)]||{}).reduce((a,b)=>a+b,0);
   for(const item of dialog.querySelectorAll('[data-work]'))item.setAttribute('aria-current',String(item.dataset.work===id));
   const src='/assets/event-scenes/'+w.scene+'.webp';
   const reach=w.course.length?t('兩端城池設立後，竣工開放。','両端の都市が成立し、工事が完了すると開通。'):
    t('既有水道施工期間可通行。','既存水路は工事中も通行可能。');
   article.innerHTML=`<img src="${root.GamePaths?.asset(src)||src}" alt="">
    <section><h3>${w.name} <small>${states[sum.status]}</small></h3>
    <p>${t(...w.history)}</p><p>${details(w,t)}${reach}</p>
    <progress max="${w.months*3}" value="${sum.elapsed}" aria-label="${t('工期','進捗')}"></progress>
    <div class="canal-figures"><span>${sum.elapsed} / ${w.months*3} ${t('旬','旬')}</span>
    <span>${t('已支','支出')} ${number(sum.spent)} ${t('金','金')}</span>
    <span>${number(sum.labor)} ${t('人日','人日')}</span></div>
    <p class="canal-note">${date.canalPaid?t(
     `本局沿線城庫累計支出 ${number(paid)} 金。每百人每月一金，按旬分攤，缺額由公帑補足。上方列全期累計預算。`,
     `今戦役で沿線都市が支払った資金は計 ${number(paid)}。百人につき月一金を旬ごとに分担し、不足は公費で補填。上は着工からの累計予算です。`):t('按每百人每月一金逐旬列支，工役按每日在役估算。公帑獨立核算，不扣城庫。年月與渠線含推定。','百人につき月一金で旬ごとに計上。全員が毎日働く想定。公費は都市の資金と別会計。年月と経路には推定を含む。')}</p>
    ${sources[w.source].map(([name,url])=>`<a target="_blank" rel="noopener noreferrer" href="${url}">${name} ↗</a>`).join(' ')}</section>`;
   article.scrollTop=0;
  }
  dialog.querySelector('header button').onclick=()=>dialog.close();
  dialog.querySelector('nav').onclick=e=>{
   const id=e.target.closest('button')?.dataset.work;
   if(id)select(id);
  };
  dialog.onkeydown=e=>e.stopPropagation();
  dialog.onclose=()=>dialog.remove();
  document.body.append(dialog);
  select((rows.find(([,w])=>phase(w)===1)||rows.filter(([,w])=>phase(w)===2).at(-1)||rows[0])[0]);
  dialog.showModal();
  dialog.querySelector('[aria-current=true]').scrollIntoView({block:'nearest',inline:'nearest'});
 }
 const api=Object.freeze({open,account,chapters,layer});
 root.GameCanals=api;
 if(typeof module==='object'&&module.exports)module.exports=api;
})(globalThis);
