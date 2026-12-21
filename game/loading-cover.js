/* Presentation-only title screen. Real controls enable an explicit start. */
'use strict';
(function(root){
 const doc=root.document;if(!doc)return;
 const copy={
  'zh-Hant':{subtitle:'大陸戰役',scenario:'184年・黃巾之亂',description:'正在整備兵馬，準備進入戰役。',manifest:'讀取遊戲版本清單……',loading:'下載遊戲資料並準備執行環境……',initializing:'準備戰役畫面……',ready:'兵馬已整備，請開始遊戲。',start:'開始遊戲',failed:'遊戲載入失敗。請檢查連線，再重試載入。',runtime:'執行環境',working:'準備中',done:'已就緒',bytes:'遊戲資料已讀取',excludes:'不含執行環境',playMusic:'播放音樂',musicOn:'音樂：開',musicOff:'音樂：關',gesture:'點擊畫面或按鍵，即可播放原版標題音樂。',musicHint:'音量與遊戲內設定共用；切換分頁時暫停播放。',noAudio:'此瀏覽器不支援音訊播放。'},
  ja:{subtitle:'大陸戦役',scenario:'184年・黄巾の乱',description:'兵馬を整え、戦役の開始を準備しています。',manifest:'ゲームのバージョン情報を確認しています……',loading:'ゲームデータのダウンロードと実行環境の準備中です……',initializing:'戦役画面を準備しています……',ready:'準備が整いました。ゲームを開始してください。',start:'ゲーム開始',failed:'ゲームを読み込めません。接続を確認して、もう一度お試しください。',runtime:'実行環境',working:'準備中',done:'準備完了',bytes:'ゲームデータの読み込み量',excludes:'実行環境を除く',playMusic:'音楽を再生',musicOn:'音楽：入',musicOff:'音楽：切',gesture:'画面のクリック・タッチかキー操作で、原版のタイトル曲を再生します。',musicHint:'音量はゲーム内設定と共通です。別のタブでは再生を一時停止します。',noAudio:'このブラウザーでは音声を再生できません。'}
 };
 const state={phase:'manifest',receivedBytes:0,runtimeReady:false,failed:false,ready:false,canRetry:false};
 let switchArt,classic=false,classicReady=false;
 let cover,subtitle,scenario,description,message,slot,observer,attached,home,pendingPanel,dismissed=false,motion;
 let startButton,soundButton,audioNote,audio,openingReady=false,mapLayer,lastMapMarkup,stageNode,sceneNode,sceneObserver;
 const background=new Map();
 let resolveEntered;const entered=new Promise(resolve=>{resolveEntered=resolve;});
 function locale(){
  if(root.GameI18n?.locale==='ja'||root.GameI18n?.locale==='zh-Hant')return root.GameI18n.locale;
  try{return root.localStorage?.getItem('three-kingdoms-language')==='ja'?'ja':'zh-Hant';}catch{return 'zh-Hant';}
 }
 function asset(value){
  if(typeof root.GamePaths?.asset==='function')return root.GamePaths.asset(value);
  try{return new URL(value.slice(1),doc.baseURI).href;}catch{return value;}
 }
 function historicalArt(row,fullSize=false){
  const key=/^mainland(\d{3}-\d{2}(?:-[a-z]+)?)$/.exec(row.id);
  if(!key||row.main_scenario?.fictional)return null;
  return asset('/assets/loading/history/'+(fullSize?'4k/':'')+key[1]+'.webp');
 }
 // The menu groups paintings by opening. The carousel orders what they depict.
 // The final letter breaks ties within a month (e.g. the sortie before the retreat).
 const episodes=new Map([
  ['mainland200-01',['baima','200-04','200年・白馬之戰，萬眾取首','200年・白馬の戦い、関羽が顔良の首を取る']],
  ['mainland207-09',['longzhong','207-09b','207年・隆中對','207年・隆中対']],
  ['mainland208-10',['changban','208-09','208年・長坂，趙雲護主脫險','208年・長坂、趙雲が幼主を救う']],
  ['mainland215-08',['xiaoyao','215-08a','215年・逍遙津，張遼突陣','215年・逍遥津、張遼の突撃']],
  ['mainland219-07',['white-robes','219-11','219年・白衣渡江','219年・白衣の渡江']],
  ['mainland221-07',['yiling','222-06','222年・夷陵，陸遜火燒連營','222年・夷陵の戦い、陸遜の火計']],
  // Hanzhong is the setting, not a claim that the diagram was devised in 227.
  ['mainland227-02',['eight-formations','227-02b','227年・漢中演兵，推演八陣圖','227年・漢中の練兵、八陣の図']],
  ['mainland234-02',['wooden-ox','231-01','231–234年・巧思，連弩與木牛流馬','231–234年・巧みな工夫、連弩と木牛流馬']],
  ['mainland249-01',['ganlu','260-05','260年・甘露之變','260年・甘露の変']]
 ]);
 const openingScenes=new Map([
  ['mainland200-01',['200-10','200年・官渡之戰，夜襲烏巢','200年・官渡の戦い、烏巣夜襲']],
  ['mainland215-08',['215-08b','215年・合肥撤軍，孫權躍津','215年・合肥撤退、孫権の跳躍']],
  ['mainland219-07',['219-08','219年・樊城，水淹七軍','219年・樊城、水没する七軍']],
  ['mainland234-02',['234-08','234年・秋風五丈原','234年・五丈原の秋風']]
 ]);
 function episodeArt(row,fullSize=false){
  const episode=episodes.get(row.id);
  if(!episode||row.main_scenario?.fictional)return null;
  const [name,when,zh,ja]=episode;
  return {when,title:[zh,ja],url:asset('/assets/loading/history/'+(fullSize?'4k/':'')+name+'.webp')};
 }
 // Keep the four opening paintings, then load only the next dated scene.
 // The campaign selector still works if a painting cannot be decoded.
 const chibiTitle=['208年・赤壁，周瑜督戰','208年・赤壁、周瑜の指揮'];
 let scenes=[],currentScene=null,pendingImage,sceneTimer,chibiSlide=null;
 function setScenarios(rows){
  if(dismissed||scenes.length)return;
  scenes=rows.flatMap(row=>{
   const url=historicalArt(row);
   if(!url)return [];
   const depiction=openingScenes.get(row.id);
   const opening={when:depiction?.[0]??row.id.slice('mainland'.length),title:depiction?depiction.slice(1):row.title,url};
   const episode=episodeArt(row);
   return episode?[opening,episode]:[opening];
  }).sort((a,b)=>a.when.localeCompare(b.when));
  restartScenes();
 }
 function restartScenes(){
  root.clearTimeout?.(sceneTimer);
  pendingImage=null;currentScene=null;
  if(!cover)return;
  cover.removeAttribute('data-history');
  cover.querySelectorAll?.('.history-slide').forEach(node=>node.remove());
  if(!dismissed&&!classic&&!motion?.matches&&!doc.hidden&&scenes.length){
   sceneTimer=root.setTimeout(()=>advanceScene(0),22500);
  }
  render();
 }
 function advanceScene(index){
  if(index===scenes.length){
   currentScene=null;render();
   cover.removeAttribute('data-history');
   const last=cover.querySelector('.history-slide');
   if(last){last.classList.add('leaving');last.onanimationend=()=>last.remove();}
   sceneTimer=root.setTimeout(()=>advanceScene(0),22500);
   return;
  }
  const row=scenes[index],node=element('img','cover-painting history-slide');
  pendingImage=node;node.alt='';node.draggable=false;node.fetchPriority='low';
  node.onload=()=>{
   if(node!==pendingImage)return;
   const previous=cover.querySelector('.history-slide');
   node.onanimationend=()=>{
    previous?.remove();node.onanimationend=null;
    if(node.isConnected)cover.setAttribute('data-history','true');
   };
   cover.append(node);currentScene=row;render();
   sceneTimer=root.setTimeout(()=>advanceScene(index+1),6000);
  };
  node.onerror=()=>{
   if(node===pendingImage)sceneTimer=root.setTimeout(()=>advanceScene(index+1),6000);
  };
  node.src=row.url;
 }
 function element(tag,className,text){
  const node=doc.createElement(tag);if(className)node.className=className;if(text)node.textContent=text;return node;
 }
 function image(path,className){
  const node=element('img',className);node.src=asset(path);node.alt='';node.draggable=false;node.setAttribute('aria-hidden','true');return node;
 }
 // Use the rendered pixel width of a 16:9 cover, including portrait crops.
 // Only fetch one variant per slide. Keep the original art as a fallback.
 function openingArt(name,classes){
  const node=element('img',classes);
  node.alt='';node.draggable=false;node.setAttribute('aria-hidden','true');
  const path=folder=>asset('/assets/loading/'+folder+name+'.webp');
  const width=Math.max(root.innerWidth||0,(root.innerHeight||0)*16/9)*(root.devicePixelRatio||1);
  const detailed=width>1800&&!root.navigator?.connection?.saveData;
  node.originalArt=path('');
  if(name!=='river-dusk'){node.decoding='async';node.fetchPriority='low';}
  node.src=path(detailed?'4k/':'refined/');
  return node;
 }
 function figure(type){
  const node=element('span','loading-cover-figure loading-cover-'+type);
  node.append(image('/assets/loading/march-'+(type==='rider'?'rider':'infantry')+'-v2.png','loading-cover-frame'));
  return node;
 }
 function render(){
  if(!cover||dismissed)return;
  const language=locale(),words=copy[language];
  cover.setAttribute('data-l10n-native',language);cover.setAttribute('lang',language);
  cover.setAttribute('data-phase',state.failed?'failed':openingReady?'ready':state.ready?'initializing':state.phase);
  switchArt.textContent=language==='ja'?(classic?'夕景に戻す':'旧版の表紙'):(classic?'江城夕照':'經典封面');
  switchArt.setAttribute('aria-pressed',String(classic));
  subtitle.textContent=words.subtitle;description.textContent=words.description;
  const title=currentScene?.title??(chibiSlide&&!chibiSlide.hidden?chibiTitle:null);
  scenario.textContent=Array.isArray(title)?title[language==='ja'?1:0]:
   currentScene?(root.GameI18n?.t?.(title,language)??title):words.scenario;
  let text=state.failed?words.failed:openingReady?words.ready:words[state.ready?'initializing':state.phase]||words.loading;
  if(!state.failed&&!state.ready&&state.phase==='loading'){
   text+='\n'+words.runtime+'：'+(state.runtimeReady?words.done:words.working);
   if(state.receivedBytes>0)text+=' · '+words.bytes+' '+(state.receivedBytes/1024).toFixed(1)+' KiB（'+words.excludes+'）';
  }
  message.textContent=text;message.hidden=!openingReady&&!!attached&&!attached.hidden;
  startButton.textContent=words.start;startButton.hidden=!openingReady||state.failed;startButton.disabled=!openingReady||state.failed;
  renderAudio();
 }
 function prepareAudio(){
  if(!audio&&typeof root.GameAudio?.page==='function'){audio=root.GameAudio.page();audio.setCoverActive(true);}
  return audio;
 }
 function renderAudio(){
  if(!soundButton||dismissed)return;
  const words=copy[locale()],player=prepareAudio(),settings=player?.getSettings(),status=player?.getStatus();
  const supported=!!status?.supported,on=!!status?.unlocked&&!settings?.muted&&settings?.bgmVolume>0;
  soundButton.hidden=!supported;soundButton.setAttribute('aria-pressed',String(on));
  soundButton.textContent=on?words.musicOn:settings?.muted||settings?.bgmVolume===0?words.musicOff:words.playMusic;
  audioNote.textContent=!supported?words.noAudio:status.unlocked||settings?.muted||settings?.bgmVolume===0?words.musicHint:words.gesture;
 }
 function unlockMusic(event){
  if(!event?.isTrusted||dismissed||!cover||event.type==='pointerdown'&&!cover.contains(event.target))return;
  // Button handlers finish the gesture before updating text or layout. In
  // particular, title-audio hints must not move Start between touch down/up.
  for(let node=event.target;node&&node!==cover;node=node.parentNode)if(node.tagName==='BUTTON')return;
  void prepareAudio()?.unlock().then(renderAudio);
 }
 function toggleMusic(){
  const player=prepareAudio();if(!player)return;
  const enable=soundButton.getAttribute('aria-pressed')!=='true',settings=player.getSettings();
  player.configure({muted:!enable,...(enable&&settings.bgmVolume===0?{bgmVolume:.35}:{})});
  if(enable)void player.unlock().then(renderAudio);else renderAudio();
 }
 function blockBackground(){
  for(const node of doc.body.children){
   if(node===cover||node.tagName==='SCRIPT'||node.tagName==='STYLE')continue;
   if(!background.has(node))background.set(node,node.getAttribute('inert'));
   node.setAttribute('inert','');
  }
 }
 function restoreNode(node){
  if(!background.has(node))return;
  const value=background.get(node);if(value===null)node.removeAttribute('inert');else node.setAttribute('inert',value);
  background.delete(node);
 }
 function motionChanged(){
  if(!cover||dismissed)return;
  chibiSlide=null;
  cover.setAttribute('data-motion',motion?.matches||doc.hidden?'still':'animated');
  restartScenes();
 }
 function fitScene(){
  const width=stageNode?.clientWidth,height=stageNode?.clientHeight;
  if(dismissed||!classic||!(width>0&&height>0))return;
  const unit=Math.min(width/16,height/9);
  sceneNode.style.width=16*unit+'px';sceneNode.style.height=9*unit+'px';
 }
 function refreshMap(){
  if(!classic)return;
  const source=doc.querySelector('#world-map');
  if(!mapLayer||!source||typeof source.cloneNode!=='function')return;
  const markup=source.outerHTML;if(markup===lastMapMarkup)return;
  // Copy the current renderer, including its latest terrain, roads and dated
  // city positions. Never redraw geography or use a historical bitmap here.
  lastMapMarkup=markup;
  const clone=source.cloneNode(true),ids=new Map();
  for(const node of [clone,...clone.querySelectorAll('[id]')]){
   const id=node.getAttribute('id');if(!id)continue;
   const next='loading-cover-'+id;ids.set(id,next);node.setAttribute('id',next);
  }
  clone.setAttribute('class','loading-cover-world-map');clone.setAttribute('aria-hidden','true');
  for(const node of [clone,...clone.querySelectorAll('*')]){
   for(const name of ['tabindex','role','aria-label','aria-describedby'])node.removeAttribute(name);
   for(const attribute of [...node.attributes]){
    let value=attribute.value;
    if((attribute.name==='href'||attribute.name==='xlink:href')&&ids.has(value.slice(1))&&value.startsWith('#'))value='#'+ids.get(value.slice(1));
    value=value.replace(/url\(#([^)]+)\)/g,(match,id)=>ids.has(id)?'url(#'+ids.get(id)+')':match);
    if(value!==attribute.value)node.setAttribute(attribute.name,value);
   }
  }
  for(const node of clone.querySelectorAll('title,text,.city-tablet,.map-city-name,.city-hit-area,.city-outline,.realm-title'))node.remove();
  for(const city of clone.querySelectorAll('[data-city]')){
   city.setAttribute('class','loading-cover-city');
   city.querySelector('.castle-fill')?.setAttribute('fill','#dcb65c');
   city.querySelector('.castle-border')?.setAttribute('fill','#201808');
  }
  mapLayer.replaceChildren(clone);
 }
 function releaseStatus(){
  if(!attached||attached.parentNode!==slot)return;
  if(home?.parent&&home.parent.isConnected!==false)home.parent.insertBefore(attached,home.next?.parentNode===home.parent?home.next:null);
  else doc.querySelector('#notice')?.insertAdjacentElement('afterend',attached);
 }
 function dismiss(){
  if(dismissed||!cover)return;
  dismissed=true;cover.hidden=true;cover.setAttribute('aria-hidden','true');
  doc.removeEventListener('visibilitychange',motionChanged);
  scenes=[];restartScenes();
  // Release the decorative city tree before campaign selectors become active.
  mapLayer?.replaceChildren?.();lastMapMarkup=null;
  sceneObserver?.disconnect();root.removeEventListener?.('resize',fitScene);
  for(const node of [...background.keys()])restoreNode(node);
  releaseStatus();observer?.disconnect();observer=null;
  audio?.setCoverActive(false);
  resolveEntered();
  doc.removeEventListener('game-language-change',render);doc.removeEventListener('error',imageError,true);
  doc.removeEventListener('pointerdown',unlockMusic,true);doc.removeEventListener('keydown',unlockMusic,true);
  motion?.removeEventListener?.('change',motionChanged);
 }
 function enterGame(){
  checkReady();if(!openingReady||state.failed||dismissed)return;
  void audio?.unlock();audio?.play('confirm');dismiss();
  (doc.querySelector('#scenario')||doc.querySelector('#begin')||doc.querySelector('#allocate'))?.focus?.({preventScroll:true});
 }
 function checkReady(){
  if(dismissed||!cover)return;
  blockBackground();refreshMap();
  const inspector=doc.querySelector('#inspector');if(!inspector)return;
  const controls=[inspector.querySelector('#begin'),inspector.querySelector('#allocate')];
  const notice=doc.querySelector('#notice'),appError=/(?:^|\s)error(?:\s|$)/.test(notice?.className||'')&&(!root.GameBrowserEngine||root.GameBrowserEngine.ready);
  if(appError){dismiss();return;}
  const wasReady=openingReady;
  openingReady=!state.failed&&controls.some(node=>node&&!node.disabled&&!node.hidden);
  if(openingReady!==wasReady){
   render();
   if(openingReady&&(!doc.activeElement||doc.activeElement===doc.body||!cover.contains(doc.activeElement)))startButton.focus?.({preventScroll:true});
  }
 }
 function attachStatus(panel){
  if(!panel||panel.id!=='game-engine-status'||dismissed)return false;
  if(!cover){pendingPanel=panel;return false;}
  if(attached!==panel){releaseStatus();attached=panel;home={parent:panel.parentNode,next:panel.nextSibling};}
  restoreNode(panel);if(panel.parentNode!==slot)slot.append(panel);
  render();return true;
 }
 function update(next={}){
  if(!next||typeof next!=='object'||dismissed)return;
  if(['manifest','loading','initializing'].includes(next.phase))state.phase=next.phase;
  if(Number.isSafeInteger(next.receivedBytes)&&next.receivedBytes>=0)state.receivedBytes=next.receivedBytes;
  for(const key of ['runtimeReady','failed','ready','canRetry'])if(typeof next[key]==='boolean')state[key]=next[key];
  checkReady();render();
 }
 function imageError(event){
  const target=event?.target;if(!cover||!target||!cover.contains(target)||target.tagName!=='IMG')return;
  if(target.originalArt){
   // The capture listener runs before the first slide's classic fallback.
   event.stopPropagation();
   const original=target.originalArt;
   delete target.originalArt;
   target.src=original;
   return;
  }
  target.hidden=true;
  if(target===chibiSlide)render();
  if(target.className==='loading-cover-art')cover.setAttribute('data-art-failed','true');
 }
 function start(){
  if(cover||!doc.body)return;
  cover=element('section','loading-cover');cover.id='game-loading-cover';cover.setAttribute('role','region');
  cover.setAttribute('aria-labelledby','game-loading-title');cover.setAttribute('aria-describedby','game-loading-description');
  const shell=element('div','loading-cover-shell'),heading=element('header','loading-cover-heading'),title=element('h1','loading-cover-title');title.id='game-loading-title';
  mapLayer=element('div','loading-cover-map');mapLayer.setAttribute('aria-hidden','true');
  title.append(element('span','loading-cover-name','三國志'),element('span','loading-cover-number','Ⅱ'));
  subtitle=element('p','loading-cover-subtitle');scenario=element('p','loading-cover-scenario');
  description=element('p','loading-cover-description');description.id='game-loading-description';heading.append(title,subtitle,scenario,description);
  const stage=element('div','loading-cover-stage');stageNode=stage;stage.setAttribute('aria-hidden','true');
  const scene=element('div','loading-cover-scene');sceneNode=scene;
  const painting=openingArt('river-dusk','cover-painting');
  switchArt=element('button','cover-switch');switchArt.id='cover-switch';switchArt.type='button';
  function changeArt(value){
   chibiSlide=null;
   classic=value;cover.setAttribute('data-cover',classic?'classic':'river');
   if(classic&&!classicReady){
    classicReady=true;
    const march=element('div','loading-cover-march');
    march.append(figure('soldier'),figure('soldier'),figure('soldier'),figure('rider'));
    scene.append(mapLayer,image('/assets/loading/cover.png','loading-cover-art'),image('/assets/loading/cover.png','loading-cover-foreground'));
    stage.append(scene,march);
   }
   if(classic){fitScene();refreshMap();}
   else{mapLayer.replaceChildren?.();lastMapMarkup=null;}
   restartScenes();
  }
  painting.onerror=()=>{if(!dismissed){changeArt(true);switchArt.hidden=true;}};
  switchArt.onclick=()=>changeArt(!classic);
  cover.setAttribute('data-cover','river');
  cover.append(painting);
  // The first scene stays under the others while they decode, or if one fails.
  for(const name of ['winter-beacon','red-fleet','spring-town']){
   const slide=openingArt(name,'cover-painting cover-slide');
   // Follow the actual crossfades, including repeat cycles on slower starts.
   slide.onanimationstart=slide.onanimationiteration=()=>{
    if(dismissed||classic||cover.getAttribute('data-motion')!=='animated')return;
    chibiSlide=name==='red-fleet'?slide:null;
    render();
   };
   cover.append(slide);
  }
  const footer=element('footer','loading-cover-footer');message=element('p','loading-cover-message');message.setAttribute('role','status');message.setAttribute('aria-live','polite');slot=element('div','loading-cover-status-slot');
  startButton=element('button','loading-cover-start');startButton.id='game-loading-start';startButton.type='button';startButton.hidden=true;startButton.disabled=true;startButton.onclick=enterGame;
  const audioControls=element('div','loading-cover-audio');soundButton=element('button','loading-cover-sound');soundButton.id='game-loading-sound';soundButton.type='button';soundButton.onclick=toggleMusic;
  audioNote=element('p','loading-cover-audio-note');audioNote.id='game-loading-audio-note';soundButton.setAttribute('aria-describedby',audioNote.id);audioControls.append(soundButton,audioNote);
  footer.append(message,slot,startButton,audioControls);shell.append(heading,stage,footer);cover.append(shell,switchArt);doc.body.append(cover);
  fitScene();root.addEventListener?.('resize',fitScene);
  if(typeof root.ResizeObserver==='function'){sceneObserver=new root.ResizeObserver(fitScene);sceneObserver.observe(stage);}
  try{motion=root.matchMedia?.('(prefers-reduced-motion: reduce)');}catch{}
  motionChanged();motion?.addEventListener?.('change',motionChanged);
  doc.addEventListener('visibilitychange',motionChanged);
  doc.addEventListener('game-language-change',render);doc.addEventListener('error',imageError,true);
  doc.addEventListener('pointerdown',unlockMusic,true);doc.addEventListener('keydown',unlockMusic,true);
  if(typeof root.MutationObserver==='function'){
   observer=new root.MutationObserver(checkReady);
   observer.observe(doc.documentElement,{childList:true,subtree:true,attributes:true,attributeFilter:['disabled','hidden','class','href','viewBox']});
  }
  if(pendingPanel){attachStatus(pendingPanel);pendingPanel=null;}
  prepareAudio();render();checkReady();
 }
 root.GameLoadingCover=Object.freeze({update,attachStatus,historicalArt,episodeArt,setScenarios,whenEntered:()=>entered});
 if(doc.readyState==='loading')doc.addEventListener('DOMContentLoaded',start,{once:true});else start();
})(window);
