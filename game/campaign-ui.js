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
   if(image.dataset.oil==='lambert'&&image.ownerSVGElement?.dataset.gis&&root.GameLambert){
    root.GameLambert.relief(image,artPath('relief'));
    continue;
   }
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
 root.GameCampaignUI={appearance,bindAppearance,bindMap,labelMap,syncArt,post};
})(globalThis);
