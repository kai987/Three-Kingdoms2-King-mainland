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
 // Only reviewed alternate openings have paintings. Keep their captions
 // distinct from the historical episodes even before the catalog loads.
 const alternate=new Map([
  ['mainland197-07',['皇帝呂布','皇帝呂布','lubu']],
  ['mainland201-05',['華北霸者・袁紹','華北の覇者・袁紹','yuan_shao']],
  ['mainland209-06',['志在千里','志在千里','wei']],
  ['mainland210-11',['二分天下之計','天下二分計','wu']],
  ['mainland212-06',['錦馬超展翅高飛','錦馬超飛翔','ma_teng']],
  ['mainland235-01',['越過秋風','秋風越えて','shu']]
 ]);
 function historicalArt(row,fullSize=false){
  const key=/^mainland(\d{3}-\d{2}(?:-[a-z]+)?)$/.exec(row.id);
  if(!key||(row.main_scenario?.fictional&&!alternate.has(row.id)))return null;
  return asset('/assets/loading/history/'+(fullSize?'4k/':'')+key[1]+'.webp');
 }
 // The menu groups paintings by opening. The carousel orders what they depict.
 // The final letter breaks ties within a month (e.g. the sortie before the retreat).
 const episodes=[
  ['mainland184-02','zhang-jiao','184-02a','184年起事前・張角傳道','184年の蜂起前、張角の布教'],
  ['mainland184-02','changshe','184-05','184年・長社，皇甫嵩火攻','184年・長社、皇甫嵩の火攻め'],
  ['mainland184-02','guangzong','184-10','184年・廣宗，張梁戰死','184年・広宗、張梁の戦死'],
  ['mainland196-06','spring-town','196-08','196年・曹操奉迎漢獻帝','196年・曹操、献帝を迎える'],
  ['mainland207-09','winter-beacon','207-08','207年・白狼山，曹操北征烏桓','207年・白狼山、曹操の烏桓遠征'],
  ['mainland208-10','river-dusk','208-07','208年・曹操南征荊州','208年・曹操の荊州南征'],
  ['mainland208-10','red-fleet','208-12a','208年・赤壁，周瑜督戰','208年・赤壁、周瑜の指揮'],
  ['mainland200-01','baima','200-04','200年・白馬之戰，萬眾取首','200年・白馬の戦い、関羽が顔良の首を取る'],
  ['mainland207-09','longzhong','207-09b','207年・隆中對','207年・隆中対'],
  ['mainland208-10','changban','208-09','208年・長坂，趙雲護主脫險','208年・長坂、趙雲が幼主を救う'],
  ['mainland215-08','xiaoyao','215-08a','215年・逍遙津，張遼突陣','215年・逍遥津、張遼の突撃'],
  ['mainland219-07','white-robes','219-11','219年・白衣渡江','219年・白衣の渡江'],
  ['mainland221-07','yiling','222-06','222年・夷陵，陸遜火燒連營','222年・夷陵の戦い、陸遜の火計'],
  // Hanzhong is the setting, not a claim that the diagram was devised in 227.
  ['mainland227-02','eight-formations','227-02b','227年・漢中演兵，推演八陣圖','227年・漢中の練兵、八陣の図'],
  ['mainland234-02','wooden-ox','231-01','231–234年・巧思，連弩與木牛流馬','231–234年・巧みな工夫、連弩と木牛流馬'],
  ['mainland249-01','ganlu','260-05','260年・甘露之變','260年・甘露の変']
 ];
 const openingScenes=new Map([
  ['mainland184-02',['184-02b','184年・黃巾起義','184年・黄巾の乱']],
  ['mainland196-06',['196-09','196年・漢獻帝遷都許縣','196年・献帝、許へ遷都']],
  ['mainland198-03',['198-10','198年・下邳，呂布被圍','198年・下邳、呂布包囲戦']],
  ['mainland200-01',['200-10','200年・官渡之戰，夜襲烏巢','200年・官渡の戦い、烏巣夜襲']],
  ['mainland207-09',['207-09a','207年・三顧茅廬','207年・三顧の礼']],
  ['mainland208-10',['208-12b','208年・赤壁，黃蓋火攻','208年・赤壁、黄蓋の火攻め']],
  ['mainland215-08',['215-08b','215年・合肥撤軍，孫權躍津','215年・合肥撤退、孫権の跳躍']],
  ['mainland217-07',['219-01','219年・定軍山，黃忠出擊','219年・定軍山、黄忠の出撃']],
  ['mainland219-07',['219-08','219年・樊城，水淹七軍','219年・樊城、水没する七軍']],
  ['mainland234-02',['234-08','234年・秋風五丈原','234年・五丈原の秋風']],
  ['mainland263-05',['263-10','263年・鄧艾偷渡陰平','263年・鄧艾、陰平を越える']],
  ['mainland279-11',['279-11','279年・晉軍伐吳','279年・晋軍の呉征討']]
 ]);
 // The four former title paintings have a refined tier and a smaller fallback.
 const tiered=new Set(['spring-town','winter-beacon','river-dusk','red-fleet']);
 function episodeArts(row){
  if(row.main_scenario?.fictional)return [];
  return episodes.filter(([id])=>id===row.id).map(([,key,when,zh,ja])=>{
   const path=folder=>asset('/assets/loading/'+folder+key+'.webp');
   const base=tiered.has(key)?'':'history/';
   return {key,when,title:[zh,ja],url:path(base),large:path(base+'4k/'),
    refined:tiered.has(key)?path('refined/'):null};
  }).sort(byDate);
 }
 function byDate(a,b){return a.when.localeCompare(b.when);}
 function openingArt(row){
  const url=historicalArt(row);
  if(!url)return null;
  if(alternate.has(row.id)){
   const [zh,ja]=alternate.get(row.id),when=row.id.slice('mainland'.length);
   const prefix=when.slice(0,3)+'年・';
   return {when,title:[prefix+'假想・'+zh,prefix+'仮想・'+ja],url,large:historicalArt(row,true)};
  }
  const depiction=openingScenes.get(row.id);
  return {when:depiction?.[0]??row.id.slice('mainland'.length),title:depiction?depiction.slice(1):row.title,url};
 }
 // These are playable faction IDs in the linked opening, not the year or
 // the ruler's name in the caption. For instance, 279's wei slot is Jin.
 const openingLeads={
  '184-02':'yellow_turban','188-06':'han','190-01':'yuan_shao','191-10':'yuan_shao',
  '194-06':'wei','196-06':'wei','198-03':'lubu','200-01':'wei','202-06':'yuan_shang',
  '207-09':'shu','208-10':'wu','211-07-tongguan':'ma_teng','212-12':'shu',
  '215-08':'wu','217-07':'shu','219-07':'shu','221-07':'shu','225-07':'shu',
  '227-02':'shu','234-02':'shu','238-01':'wei','249-01':'wei','263-05':'wei','279-11':'wei'
 };
 // A gallery can show several sides of the same campaign.
 const episodeLeads={
  changshe:'han','winter-beacon':'wei','river-dusk':'wei',changban:'shu',
  xiaoyao:'wei','white-robes':'wu',yiling:'wu'
 };
 function scenarioLead(id){
  return alternate.get(id)?.[2]??(id?.startsWith('mainland')?openingLeads[id.slice('mainland'.length)]:undefined);
 }
 function paintings(row){
  const opening=openingArt(row);
  if(!opening)return [];
  const lead=scenarioLead(row.id);
  return [opening,...episodeArts(row)].map(art=>({
   ...art,scenario:row.id,faction:episodeLeads[art.key]??lead
  }));
 }
 // Start before the campaign catalog arrives. Its first four entries are
 // identical, so loading it never resets or replays the current scene.
 const standard=paintings({id:'mainland184-02'}).sort(byDate);
 const alternateOnly=root.location?.hash==='#if';
 // A direct link to the illustrated Chibi menu uses the same opening and
 // faction mapping as its carousel entry. Leave normal chronology untouched.
 const pinned=root.location?.hash==='#red-fleet'
  ?paintings({id:'mainland208-10'}).find(row=>row.key==='red-fleet'):null;
 // A deep link chooses the first painting, not a frozen cover.
 const initial=alternateOnly?Array.from(alternate.keys(),id=>paintings({id})[0]):
  pinned?[pinned,...standard]:standard;
 const first=initial[0];
 const alternateLead=id=>alternate.get(id)?.[2];
 let scenes=initial,currentScene=null,pendingImage,sceneTimer,chooseOpening;
 function setScenarios(rows,choose){
  chooseOpening=choose;
  if(alternateOnly||scenes!==initial||!rows.length)return;
  const timeline=standard.concat(rows.filter(row=>row.id!=='mainland184-02').flatMap(paintings)).sort(byDate);
  const i=pinned?timeline.findIndex(row=>row.key===pinned.key):-1;
  scenes=i<0?timeline:[pinned,...timeline.slice(i+1),...timeline.slice(0,i)];
  if(pinned&&!currentScene&&!pendingImage)warm(scenes[1]);
 }
 const duration=6000;
 function warm(row){
  if(row&&root.Image&&!classic&&!dismissed&&!doc.hidden&&!root.navigator?.connection?.saveData){
   const img=new root.Image();
   img.fetchPriority='low';
   loadPainting(img,row);
  }
 }
 function schedule(index){
  if(!cover||dismissed||classic||doc.hidden)return;
  warm(scenes[index]);
  sceneTimer=root.setTimeout?.(()=>advanceScene(index),duration);
 }
 function retire(node){
  if(!node)return;
  if(motion?.matches)node.remove();
  else{
   node.classList.add('leaving');
   node.onanimationend=()=>node.remove();
  }
 }
 function restartScenes(){
  root.clearTimeout?.(sceneTimer);
  pendingImage=null;currentScene=null;
  if(!cover)return;
  cover.querySelectorAll?.('.history-slide').forEach(node=>node.remove());
  schedule(1);
  render();
 }
 function advanceScene(index){
  if(dismissed||classic||doc.hidden)return;
  // The clock runs independently of network latency. A late request must
  // never replace a newer painting or change the selection behind Start.
  pendingImage=null;
  const previous=cover.querySelector('.history-slide');
  if(index>=scenes.length){
   currentScene=null;render();retire(previous);schedule(1);
   return;
  }
  const row=scenes[index],node=element('img','cover-painting history-slide');
  pendingImage=node;node.alt='';node.draggable=false;
  node.onload=()=>{
   if(node!==pendingImage)return;
   pendingImage=null;
   if(motion?.matches)previous?.remove();
   else node.onanimationend=()=>{previous?.remove();node.onanimationend=null;};
   cover.append(node);currentScene=row;render();
  };
  node.onerror=()=>{
   if(node!==pendingImage)return;
   if(node.originalArt){node.src=node.originalArt;delete node.originalArt;}
   else pendingImage=null;
  };
  schedule(index+1);
  loadPainting(node,row);
 }
 function loadPainting(node,row){
  const width=Math.max(root.innerWidth||0,(root.innerHeight||0)*16/9)*(root.devicePixelRatio||1);
  const detailed=width>1800&&!root.navigator?.connection?.saveData;
  const url=row===pinned&&!detailed?asset('/assets/court/red-cliffs.webp'):
   (row.refined||row===standard[0]||row.key==='baima'||alternate.has(row.scenario))&&detailed?row.large:row.refined||row.url;
  if(url!==row.url)node.originalArt=row.url;
  node.src=url;
 }
 function element(tag,className,text){
  const node=doc.createElement(tag);if(className)node.className=className;if(text)node.textContent=text;return node;
 }
 function image(path,className){
  const node=element('img',className);node.src=asset(path);node.alt='';node.draggable=false;node.setAttribute('aria-hidden','true');return node;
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
  switchArt.textContent=language==='ja'?(classic?'絵巻の表紙':'旧版の表紙'):(classic?'繪卷封面':'經典封面');
  switchArt.setAttribute('aria-pressed',String(classic));
  subtitle.textContent=words.subtitle;description.textContent=words.description;
  const title=classic?null:(currentScene??first).title;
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
   if(node===cover||node.tagName==='DIALOG'||node.tagName==='SCRIPT'||node.tagName==='STYLE')continue;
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
  // Changing motion preferences can cancel a crossfade without firing
  // animationend. Keep only the painting that owns the current caption.
  const slides=cover.querySelectorAll?.('.history-slide');
  slides?.forEach((node,i)=>{
   if(!currentScene||i!==slides.length-1)node.remove();
   else node.onanimationend=null;
  });
  cover.setAttribute('data-motion',motion?.matches||doc.hidden?'still':'animated');
  root.clearTimeout?.(sceneTimer);
  pendingImage=null;
  if(!doc.hidden)schedule(currentScene?scenes.indexOf(currentScene)+1:1);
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
  restartScenes();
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
 function returnToTitle(){
  if(!dismissed||!cover)return;
  dismissed=false;cover.hidden=false;cover.removeAttribute('aria-hidden');
  audio?.setCoverActive(true);
  listen();startButton.focus?.({preventScroll:true});
 }
 function enterGame(){
  checkReady();if(!openingReady||state.failed||dismissed)return;
  // Capture the captioned image, never a pending download or the next timer.
  const scene=classic?standard[0]:(currentScene??first),choose=chooseOpening;
  void audio?.unlock();audio?.play('confirm');dismiss();
  choose?.(scene.scenario,scene.faction);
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
  if(target.className==='loading-cover-art')cover.setAttribute('data-art-failed','true');
 }
 function start(){
  if(cover||!doc.body)return;
  cover=element('section','loading-cover');cover.id='game-loading-cover';cover.setAttribute('role','region');
  cover.setAttribute('aria-labelledby','game-loading-title');cover.setAttribute('aria-describedby','game-loading-description');
  const shell=element('div','loading-cover-shell'),heading=element('header','loading-cover-heading'),title=element('h1','loading-cover-title');title.id='game-loading-title';
  mapLayer=element('div','loading-cover-map');mapLayer.setAttribute('aria-hidden','true');
  title.append(element('span','loading-cover-name','三國志'),element('span','loading-cover-number','Ⅱ'));
  // The two text spans remain the accessible title and the fallback for a failed image.
  const brush=image('/assets/ui20/title.webp','court-title-art');
  brush.onload=()=>title.setAttribute('data-brush','ready');
  title.append(brush);
  subtitle=element('p','loading-cover-subtitle');scenario=element('p','loading-cover-scenario');
  description=element('p','loading-cover-description');description.id='game-loading-description';heading.append(title,subtitle,scenario,description);
  const stage=element('div','loading-cover-stage');stageNode=stage;stage.setAttribute('aria-hidden','true');
  const scene=element('div','loading-cover-scene');sceneNode=scene;
  const painting=element('img','cover-painting');
  painting.alt='';painting.draggable=false;painting.setAttribute('aria-hidden','true');
  switchArt=element('button','cover-switch');switchArt.id='cover-switch';switchArt.type='button';
  function changeArt(value){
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
  painting.onerror=()=>{
   if((pinned||alternateOnly)&&painting.originalArt){painting.src=painting.originalArt;delete painting.originalArt;return;}
   if(!dismissed){changeArt(true);switchArt.hidden=true;}
  };
  switchArt.onclick=()=>changeArt(!classic);
  cover.setAttribute('data-cover','river');
  cover.append(painting);loadPainting(painting,first);
  const footer=element('footer','loading-cover-footer');message=element('p','loading-cover-message');message.setAttribute('role','status');message.setAttribute('aria-live','polite');slot=element('div','loading-cover-status-slot');
  startButton=element('button','loading-cover-start');startButton.id='game-loading-start';startButton.type='button';startButton.hidden=true;startButton.disabled=true;startButton.onclick=enterGame;
  const audioControls=element('div','loading-cover-audio');soundButton=element('button','loading-cover-sound');soundButton.id='game-loading-sound';soundButton.type='button';soundButton.onclick=toggleMusic;
  audioNote=element('p','loading-cover-audio-note');audioNote.id='game-loading-audio-note';soundButton.setAttribute('aria-describedby',audioNote.id);audioControls.append(soundButton,audioNote);
  footer.append(message,slot,startButton,audioControls);shell.append(heading,stage,footer);cover.append(shell,switchArt);doc.body.append(cover);
  listen();
 }
 function listen(){
  fitScene();root.addEventListener?.('resize',fitScene);
  if(typeof root.ResizeObserver==='function'){sceneObserver=new root.ResizeObserver(fitScene);sceneObserver.observe(stageNode);}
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
 root.GameLoadingCover=Object.freeze({update,attachStatus,historicalArt,openingArt,episodeArts,alternateLead,scenarioLead,setScenarios,returnToTitle,dismiss,whenEntered:()=>entered});
 if(doc.readyState==='loading')doc.addEventListener('DOMContentLoaded',start,{once:true});else start();
})(window);
