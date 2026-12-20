/* Move the existing report, retaining its controls and scroll position. */
'use strict';
(()=>{
 const header=document.querySelector('.topbar'),heading=header?.querySelector('.topbar-heading'),nav=header?.querySelector('nav');
 const journal=document.querySelector('.journal'),home=journal?.parentElement,main=document.querySelector('main');
 if(!header||!heading||!nav||!journal||!home||!main)return;
 const anchor=document.createComment('report position on compact screens');
 home.insertBefore(anchor,journal);
 const wide=matchMedia('(min-width:1280px) and (min-height:720px)');
 const compact=matchMedia('(max-width:1000px), (max-height:540px)'),inspector=document.querySelector('#inspector');
 const bar=document.createElement('div');bar.className='mobile-inspector-bar';bar.hidden=true;
 const toggle=document.createElement('button');toggle.type='button';toggle.id='inspector-toggle';toggle.setAttribute('aria-controls','inspector');
 const information=document.createElement('button');information.type='button';information.id='inspector-compact-information';
 bar.append(toggle,information);inspector?.before(bar);
 let collapsed=false;
 function updateInspector(){
  // Setup and battle retain their full controls. Only the campaign command panel
  // can be collapsed, by an explicit player action; its DOM and handlers remain.
  const eligible=compact.matches&&!!inspector?.querySelector('.city-command-tabs')&&!inspector.classList.contains('setup-menu')&&!!document.querySelector('#world-map');
  const language=globalThis.GameI18n?.locale==='ja'?'ja':'zh-Hant',ja=language==='ja';
  bar.hidden=!eligible;
  document.body.classList.toggle('mobile-inspector-collapsed',eligible&&collapsed);
  const city=inspector?.querySelector('.inspector-heading h2')?.textContent?.trim()||'';
  toggle.textContent=ja?`${collapsed?'命令を開く':'命令を折りたたむ'}${city?'・'+city:''}`:`${collapsed?'展開命令':'收合命令'}${city?' · '+city:''}`;
  toggle.setAttribute('aria-expanded',String(!eligible||!collapsed));toggle.setAttribute('data-l10n-native',language);
  information.textContent='都市情報';information.setAttribute('data-l10n-native',language);
  information.disabled=!inspector?.querySelector('#city-information');
 }
 toggle.onclick=()=>{collapsed=!collapsed;updateInspector();};
 information.onclick=()=>inspector?.querySelector('#city-information')?.click();
 let queued=false;
 function update(){
  queued=false;
  updateInspector();
  const style=getComputedStyle(header),gap=parseFloat(style.columnGap)||0;
  const available=header.clientWidth-(parseFloat(style.paddingLeft)||0)-(parseFloat(style.paddingRight)||0)-heading.offsetWidth-nav.offsetWidth-2*gap;
  const frame=['paddingTop','paddingBottom','borderTopWidth','borderBottomWidth'].reduce((sum,key)=>sum+(parseFloat(style[key])||0),0);
  const headerHeight=Math.max(88,heading.offsetHeight,nav.offsetHeight)+frame;
  // Account for the future header height before moving the report. This keeps
  // the threshold stable and rejects tall windows that would letterbox the map.
  const mapHeight=main.clientHeight+header.offsetHeight-headerHeight;
  const mapWidth=(mapHeight-8)*1352/1024+8;
  const docked=!document.body.hasAttribute('data-map-screen')&&wide.matches&&available>=320&&home.clientWidth>=mapWidth+8+336;
  if(header.classList.contains('has-journal')===docked)return;
  const focused=journal.contains(document.activeElement)?document.activeElement:null;
  const scroll=journal.querySelector('ol').scrollTop;
  if(docked)header.insertBefore(journal,nav);else home.insertBefore(journal,anchor.nextSibling);
  header.classList.toggle('has-journal',docked);
  document.body.classList.toggle('wide-map-layout',docked);
  journal.querySelector('ol').scrollTop=scroll;
  focused?.focus({preventScroll:true});
 }
 function schedule(){if(!queued){queued=true;requestAnimationFrame(update);}}
 wide.addEventListener('change',schedule);
 compact.addEventListener('change',schedule);
 const observer=new ResizeObserver(schedule);
 for(const element of [header,heading,nav,main])observer.observe(element);
 if(inspector){
  const contentObserver=new MutationObserver(schedule);
  contentObserver.observe(inspector,{childList:true,subtree:true,attributes:true,attributeFilter:['class']});
 }
 document.addEventListener('game-language-change',schedule);
 // Use the same menu, report, route and order elements in both layouts.
 // Their focus, command handlers, preview results and scroll positions survive.
 const body=document.body,stage=document.querySelector('#stage');
 const tray=document.createElement('nav');
 tray.id='map-tray';tray.hidden=true;
 body.append(tray);
 const buttons=new Map();
 const actions=[
  ['fold','收合','格納'],['menu','選單','メニュー'],['tools','工具','地図'],
  ['orders','命令','命令'],['journal','戰報','報告'],['route','路線','経路'],['exit','退出','戻る']
 ];
 const controls={menu:'map-menu',tools:'map-dock',orders:'inspector',journal:'map-report',route:'map-march-panel'};
 header.id=controls.menu;journal.id=controls.journal;
 for(const [key] of actions){
  const button=document.createElement('button');
  button.type='button';button.dataset.mapPanel=key;
  if(controls[key])button.setAttribute('aria-controls',controls[key]);
  tray.append(button);buttons.set(key,button);
 }
 const inMap=()=>body.hasAttribute('data-map-screen');
 const panel=()=>body.dataset.mapPanel||'';
 let folded=false,native=false,previousScroll=0;
 function refreshTray(){
  const ja=globalThis.GameI18n?.locale==='ja',locale=ja?'ja':'zh-Hant';
  tray.setAttribute('aria-label',ja?'全画面の地図':'全螢幕地圖');
  const route=!!stage.querySelector('.map-march-panel');
  for(const [key,tc,jp] of actions){
   const button=buttons.get(key);
   button.hidden=key!=='fold'&&(folded||key==='route'&&!route);
   const text=key==='orders'&&inspector.classList.contains('setup-menu')?(ja?'開始':'劇本'):ja?jp:tc;
   button.dataset.l10nNative=locale;
   const label=key==='fold'?(folded?'☰':'−'):text;
   if(button.textContent!==label)button.textContent=label;
   button.title=key==='fold'&&folded?(ja?'操作を開く':'展開操作列'):text;
   button.setAttribute('aria-label',button.title);
   if(key!=='exit')button.setAttribute('aria-expanded',String(key==='fold'?!folded:key===panel()));
  }
  tray.classList.toggle('folded',folded);
 }
 function showPanel(key=''){
  if(key)folded=false;
  body.dataset.mapPanel=key;
  if(key!=='menu')document.querySelector('#utility-menu')?.removeAttribute('open');
  refreshTray();
 }
 function leave(){
  if(!inMap())return;
  const owned=native&&document.fullscreenElement===document.documentElement;
  native=false;tray.hidden=true;
  if(stage.querySelector('#map-fill[aria-pressed=true]'))stage.querySelector('#all-map').click();
  delete body.dataset.mapScreen;delete body.dataset.mapPanel;
  if(owned)document.exitFullscreen().catch(()=>{});
  update();
  window.scrollTo(0,previousScroll);
  stage.querySelector('#map-fullscreen')?.focus({preventScroll:true});
 }
 function enter(){
  if(inMap()||!stage.querySelector('#world-map'))return;
  previousScroll=window.scrollY;folded=false;tray.hidden=false;
  body.dataset.mapScreen='window';lastPreview=null;
  const map=stage.querySelector('#world-map');
  if(map.dataset.projection!=='eqc'&&Number(map.dataset.zoom)<=1)stage.querySelector('#map-fill').click();
  update();showPanel();buttons.get('tools').focus({preventScroll:true});
  // Browser policies and mobile WebKit may only support filling this window.
  if(document.fullscreenEnabled&&!document.fullscreenElement){
   document.documentElement.requestFullscreen().catch(()=>{ /* window mode stays usable */ });
  }
 }
 document.addEventListener('fullscreenchange',()=>{
  if(document.fullscreenElement===document.documentElement&&inMap()){
   native=true;body.dataset.mapScreen='native';
  }else if(native)leave();
 });
 tray.onclick=e=>{
  const key=e.target.closest('button')?.dataset.mapPanel;
  if(!key)return;
  if(key==='exit')return leave();
  if(key==='fold'){folded=!folded;showPanel();return;}
  showPanel(key===panel()?'':key);
  if(panel()){
   const box=document.getElementById(controls[key]);
   if(box){box.tabIndex=-1;box.focus({preventScroll:true});}
  }
 };
 document.addEventListener('click',e=>{
  if(e.target.closest('#map-fullscreen')){enter();return;}
  if(!inMap())return;
  if(e.target.closest('#main-menu,#restart'))showPanel('orders');
  if(e.target.closest('#map-road-key button,#map-matches button,#region,#all-map,#map-fill'))showPanel();
 });
 stage.addEventListener('map-road-inspect',()=>{if(inMap())showPanel('tools');});
 document.addEventListener('pointerdown',e=>{
  if(inMap()&&panel()&&e.target.closest('#world-map'))showPanel();
 },true);
 document.addEventListener('keydown',e=>{
  if(!inMap()||e.key!=='Escape'||e.isComposing||e.defaultPrevented||
     document.querySelector('dialog[open],#utility-menu[open]'))return;
  e.preventDefault();e.stopImmediatePropagation();
  if(panel()){
   const active=buttons.get(panel());showPanel();active?.focus({preventScroll:true});
  }else if(!folded){folded=true;showPanel();buttons.get('fold').focus();}
  else leave();
 },true);
 // A route reply can arrive after the action has been cancelled. Only a
 // mounted, visible preview may open the route panel.
 let lastPreview=null;
 const syncScreen=()=>{
  if(!inMap())return;
  if(!stage.querySelector('#world-map')){leave();return;}
  const preview=stage.querySelector('#map-march-preview:not([hidden])');
  const target=preview?.dataset.target||null;
  if(target&&target!==lastPreview)showPanel('route');
  else if(panel()==='route'&&!stage.querySelector('.map-march-panel'))showPanel();
  else if(panel()==='orders'&&stage.querySelector('#cancel-map-action'))showPanel();
  else refreshTray();
  lastPreview=target;
 };
 // Ignore pan, zoom and relabeling inside the SVG. Only mounted panels
 // and the preview target can change which actions are available.
 const changes=new MutationObserver(records=>{
  if(inMap()&&records.some(({target})=>target===stage||target===inspector||target.id==='map-march-preview'))syncScreen();
 });
 changes.observe(stage,{childList:true,subtree:true,attributes:true,attributeFilter:['data-target']});
 changes.observe(inspector,{attributes:true,attributeFilter:['class']});
 document.addEventListener('game-language-change',syncScreen);
 document.fonts?.ready.then(schedule);
 update();
})();
