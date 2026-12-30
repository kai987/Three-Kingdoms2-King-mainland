/* Display preferences stay on the device. A preview link doesn't alter the saved theme. */
'use strict';
(function(root){
 const storageKey='three-kingdoms-interface';
 let theme=location.hash==='#oil'?'oil':location.hash==='#court'?'court':null;
 if(!['oil','court'].includes(theme)){
  try{theme=localStorage.getItem(storageKey);}catch{}
 }
 function apply(value){
  theme=value==='oil'?'oil':'court';
  document.documentElement.dataset.interface=theme;
  for(const el of document.querySelectorAll('[data-interface-choice]'))
   el.setAttribute('aria-pressed',String(el.dataset.interfaceChoice===theme));
  const stage=document.querySelector('#stage');
  if(stage){
   labelMap(stage,root.GameI18n?.locale);
   syncArt(stage);
  }
 }
 apply(theme);
 window.addEventListener('hashchange',()=>{
  if(['#oil','#court'].includes(location.hash))apply(location.hash.slice(1));
 });
 function appearance(t){
  return '<div class="interface-choice" role="group"><strong>'+t('介面畫風','画面の様式')+'</strong>'+
   [['court','青金宮廷','青金の宮廷'],['oil','歷史油畫','歴史油彩']].map(([id,zh,ja])=>
    '<button type="button" data-interface-choice="'+id+'" aria-pressed="'+(theme===id)+'">'+t(zh,ja)+'</button>').join('')+'</div>';
 }
 function choose(value){
  apply(value);
  if(['#oil','#court'].includes(location.hash))history.replaceState(history.state,'','#'+theme);
  try{localStorage.setItem(storageKey,theme);}catch{}
 }
 function bindAppearance(node){
  for(const b of node.querySelectorAll('[data-interface-choice]'))b.onclick=()=>choose(b.dataset.interfaceChoice);
 }
 function labelMap(stage,locale){
  const button=stage.querySelector('#map-interface');
  if(!button)return;
  const ja=locale==='ja',oil=theme==='oil';
  button.setAttribute('aria-checked',String(oil));
  button.setAttribute('aria-label',ja?'画面の様式 · 歴史油彩':'介面畫風 · 歷史油畫');
  button.title=ja?(oil?'青金の宮廷に切替':'歴史油彩に切替'):(oil?'切換至青金宮廷':'切換至歷史油畫');
  button.querySelector('span').textContent=oil?(ja?'油彩':'油畫'):'青金';
 }
 // Only change artwork inside the existing symbols. Anchors, use transforms,
 // ownership, shoreline, hit targets and the camera stay with the map.
 const stamp=document.currentScript?.dataset.oilSet;
 const revision=/^[a-f0-9]{64}$/.test(stamp||'')?'?v='+stamp:'';
 const artPath=key=>{
  const path='/assets/oil/'+key+'.webp';
  return (root.GamePaths?.asset(path)??path)+revision;
 };
 function syncArt(scope){
  for(const image of scope.querySelectorAll('image[data-oil]')){
   const original=image.dataset.court;
   if(theme!=='oil'&&!original)continue; // Keep already loaded optional art cached.
   const href=theme==='oil'?artPath(image.dataset.oil):original;
   if(image.getAttribute('href')===href)continue;
   if(original)image.onerror=()=>{
    if(image.getAttribute('href')!==original)image.setAttribute('href',original);
   };
   image.setAttribute('href',href);
  }
 }
 function bindMap(stage){
  const tools=stage.querySelector('.projection-tools'),map=stage.querySelector('#world-map');
  if(tools&&!tools.querySelector('#map-interface')){
   tools.insertAdjacentHTML('beforeend','<button id="map-interface" type="button" role="switch" aria-controls="world-map">'+
    '<svg viewBox="0 0 24 24" width="17" height="17" fill="currentColor" aria-hidden="true"><path d="M20 2c2-1 3 0 2 2l-9 12-5-5zM7 13c-4 0-3 5-6 7 6 2 10-1 10-3z"/></svg><span></span></button>');
   tools.querySelector('#map-interface').onclick=()=>choose(theme==='oil'?'court':'oil');
   labelMap(stage,root.GameI18n?.locale);
  }
  if(!map||map.querySelector('#oil-symbols'))return;
  for(const key of ['fort-normal','fort-large','fort-giant','fort-outpost','quay-sea','quay-river','quay-ferry']){
   const image=map.querySelector('#'+key+' image');
   if(!image)continue;
   image.dataset.court=image.getAttribute('href');
   image.dataset.oil=key.replace(/^fort-/,'');
  }
  const icons=['gate','watch','granary','mine','salt','forge','weaving','shipyard','infantry','cavalry','wagon',
   'tent','merchant-river','merchant-sea','quay-ferry','stable','timber','tea','spice','cart','bow','shield','catapult','well','fire'];
  map.querySelector('defs').insertAdjacentHTML('beforeend','<g id="oil-symbols">'+icons.map(key=>
   '<image id="oil-'+key+'" data-oil="'+key+'" x="-.5" y="-.5" width="1" height="1"/>').join('')+'</g>');
  const bounds=map.dataset.gis&&map.dataset.projection==='eqc'?
   'data-oil="relief" x="-312" y="-300" width="2184" height="2100"':
   map.dataset.projection==='laea'?'data-oil="lambert" x="0" y="0" width="1352" height="1024"':'';
  if(bounds)map.querySelector('#map-detail').insertAdjacentHTML('afterend',
   '<image id="oil-relief" '+bounds+' pointer-events="none" aria-hidden="true"/>');
  syncArt(map);
 }
 function post(name){
  const icon=/倉|仓|邸閣|邸阁|府庫|府库/.test(name)&&name!=='陳倉'&&name!=='陈仓'?'granary':
   /津|渡/.test(name)?'quay-ferry':/關|关|塞|隘|堡|陘|陉|圍|围|陳倉|陈仓/.test(name)?'gate':'watch';
  return '<use class="oil-icon" href="#oil-'+icon+'" transform="translate(0 -1.9) scale(3.3)"/>';
 }
 const editions={
  stable:['穩定規則','標準ルール','沿用原有糧產與內政，專注調兵與攻守。','従来の収穫と内政で、兵の運用と攻防に集中。'],
  full:['完整經營試行','総合経営・試行','統籌農牧、礦冶、商運、賦役與家族。','農牧・鉱業・交易・賦役と一族をまとめて運営。'],
  custom:['自訂規則','カスタム','自行搭配家族、行軍、土地與經營階段。','一族・行軍・農地と経営の段階を選択。']
 };
 function presetName(s){
  if(!s.rotation && !s.localHan && !s.historicalWomen && !s.roads && s.terrain && !s.land && s.support==='off'){
   if(!s.stage&&s.family==='off')return 'stable';
   if(s.stage===30&&s.family==='social')return 'full';
  }
  return 'custom';
 }
 // Use the same controls and dependencies as the advanced settings in the
 // sidebar. Never duplicate a field ID or assemble a second new-game payload.
 function setup({t,get,set,remember}){
  const trigger=document.getElementById('campaign-rules');
  const inputs=document.getElementById('rule-fields');
  const home=inputs.parentElement, after=inputs.nextSibling;
  const caption=()=>{
   const [zh,ja]=editions[presetName(get())];
   trigger.innerHTML='<small>'+t('戰役規則','戦役ルール')+'</small><strong>'+t(zh,ja)+'</strong>';
  };
  caption();
  if(presetName(get())==='custom')remember.custom=get();
  inputs.onchange=()=>{remember.custom=get();caption();};
  trigger.onclick=()=>{
   const picker=document.createElement('dialog');
   picker.id='rule-picker';
   picker.setAttribute('aria-labelledby','rules-heading');
   picker.innerHTML='<header><h2 id="rules-heading">'+t('戰役規則','戦役ルール')+'</h2>'+appearance(t)+'</header>'+
    '<div class="edition-body"><div class="edition-choices">'+Object.entries(editions).map(([k,[zh,ja,copy,desc]])=>
     '<button type="button" data-rules-preset="'+k+'"><strong>'+t(zh,ja)+'</strong><span>'+t(copy,desc)+'</span></button>').join('')+
    '</div><div class="edition-effects" aria-live="polite"></div><div class="edition-form"></div></div>'+
    '<footer><small>'+t('僅影響新戰役。開局後規則隨存檔保留，無法中途切換。','新しい戦役だけに適用。開始後はセーブに記録され、途中で変更できません。')+
    '</small><button type="button" class="primary">'+t('完成','完了')+'</button></footer>';
   document.body.append(picker);
   bindAppearance(picker);
   picker.querySelector('.edition-form').append(inputs);
   const choices=picker.querySelectorAll('[data-rules-preset]');
   function update(key){
    for(const el of choices)el.setAttribute('aria-pressed',String(el.dataset.rulesPreset===key));
    inputs.hidden=key!=='custom';
    const s=get();
    let info=s.stage===30?t('含官倉災防、分層委任、水軍實裝糧及子女任職。','官倉の防災、委任の階層化、水軍の積荷と子の任官を含みます。'):
     s.stage?t('依選定的經營階段逐步啟用規則。','選択した経営段階までの機能を有効にします。'):
     t('原有糧產，未啟用分階段經營。','従来の収穫。段階別経営は無効です。');
    const features=[
     s.rotation?t('官倉糧齡輪換','穀物の循環保管'):'',
     s.localHan?t('地方漢官自治與安置','地方自治と難民受入'):'',
     s.historicalWomen?t('增補史傳女性 24 人','史書の女性24人を追加'):'',
     s.roads?t('歷史道路與關隘試行','古道と関所・試行'):'',
     s.terrain?t('十類地形行軍','地形10種'):t('三類地形行軍','地形3種'),
     s.stage>=13?t('農牧面積隨糧食規則啟用','食料と連動して農牧地を有効化'):s.land?t('農牧面積','農牧地'):'',
     s.stage>=28&&s.support==='budget'?t('郡縣財政試行、地方保俸與量入募兵','郡県財政試行・地方俸給・予算内の募兵'):
     s.stage>=28&&s.support==='local'?t('地方保俸與跨城分糧','地方俸給と都市間の現物支給'):
     s.stage>=28&&s.support==='adaptive'?t('民政、家族人際與 AI 春夏折俸','民政・一族・人間関係とAIの春夏の代給'):
     s.stage>=28&&s.support==='civic'?t('民政連動家族與人際','民政と一族・人間関係が連動'):
      s.family==='social'?t('家族與人際','一族と人間関係'):s.family==='on'?t('家族婚育','婚姻と子育て'):t('家族關閉','一族なし')
    ];
    if(s.stage>=28)features.push(s.support==='off'?t('協餉關閉','俸給支援なし'):t('跨城協餉','俸給支援'));
    picker.querySelector('.edition-effects').innerHTML='<strong>'+features.filter(Boolean).join(' · ')+'</strong><p>'+info+
     (s.stage||s.land||s.family!=='off'?t(' 試行內容仍在平衡調整中。',' 試行内容は調整中です。'):'')+'</p>';
    caption();
   }
   for(const el of choices)el.onclick=()=>{
    const key=el.dataset.rulesPreset;
    if(key==='custom'){if(remember.custom)set(remember.custom);}
    else set({stage:key==='full'?30:0,family:key==='full'?'social':'off',terrain:true,land:false,support:'off'});
    update(key);
   };
   picker.onchange=()=>update('custom');
   picker.querySelector('footer button').onclick=()=>picker.close();
   picker.onclose=()=>{
    inputs.hidden=false;
    home.insertBefore(inputs,after);
    picker.remove();
    caption();
    trigger.focus({preventScroll:true});
   };
   update(presetName(get()));
   picker.showModal();
   picker.querySelector('[aria-pressed=true][data-rules-preset]').focus({preventScroll:true});
  };
 }
 root.GameCampaignUI={setup,appearance,bindAppearance,bindMap,labelMap,syncArt,post};
})(globalThis);
