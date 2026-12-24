/* Presentation-only portrait lookup. Runtime IDs never become NES byte IDs. */
'use strict';
(function(root){
 const INDEX='/assets/portraits/index.json',SIZES=new Set(['roster','library','battle','duel','detail']);
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const pathPattern=/^\/assets\/portraits\/(?:original|generated)\/[A-Za-z0-9_-]+\.png$/;
 const enhancedPathPattern=/^\/assets\/portraits\/enhanced\/[A-Za-z0-9_-]{1,128}\.png$/;
 const personPattern=/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/;
 // Use the same dated national standards as the map. Neither ownership nor
 // year alone establishes a reign. Cao Pi, Liu Shan, etc. keep their own art.
 const reigns=new Map([
  ['san14-candidate-0521',['wei','魏','historical_arc_wei']],
  ['san14-candidate-0952',['shu','漢','historical_arc_han']],
  ['san14-candidate-0553',['wu','吳','historical_arc_wu']],
  ['san14-candidate-0032',['yuan_shu','仲',null]]
 ]);
 function imperial(faction,date,pending){
  const rule=reigns.get(faction?.ruler_person_id);
  if(!rule||rule[0]!==faction.id||!date||!faction.standard)return false;
  const [mark,year,month]=faction.standard;
  return mark===rule[1]&&date.year*12+date.month>=year*12+month&&
   !(rule[2]&&pending?.has(rule[2]));
 }
 const frontier=key=>({kind:'generated',fictional:true,original_id:null,
  path:'/assets/frontier/'+key+'.webp',width:224,height:224});
 const northern=new Map([
  ['san14-candidate-0201','north-wuhuan-qiuliju'],['san14-candidate-0740','north-wuhuan-tadun']
 ]);
 for(const [realm,keys] of Object.entries({
  wuhuan:'nanlou supuyan wuyan sufuwan',
  goguryeo:'gogukcheon sansang dongcheon jungcheon gyesu queen-u ugeo yeonin annyu eulpaso goyuru myeongnim-eosu bak-wigeo deungnae miru yu-okgu nyuyu dayu eumu myeongnim-holdo'
 }))for(const key of keys.split(' '))northern.set('historical-'+realm+'-'+key,'north-'+realm+'-'+key);
 function civilEntry(key){
  if(typeof key!=='string')return null;
  if(/^local-[a-z_]{2,24}-[1-5]$/.test(key))return frontier(key);
  const base='/assets/civil-staff';
  const identity={kind:'generated',fictional:true,original_id:null};
  if(/^clerk-[123]$/.test(key))return {...identity,path:`${base}/${key}.png`,width:32,height:40,
   enhanced:{path:`${base}/enhanced/${key}.png`,width:128,height:160}};
  if(/^clerk-(?:0[1-9]|10)$/.test(key))return {...identity,path:`${base}/white/${key}.png`,width:512,height:640};
  return null;
 }
 function validIndex(value){
  if(!value||value.schema!=='tk2-portraits-v1'||!Number.isInteger(value.width)||value.width<1||value.width>256||
   !Number.isInteger(value.height)||value.height<1||value.height>256||!value.people||typeof value.people!=='object'||Array.isArray(value.people))throw new Error('Invalid portrait index');
  const people=Object.create(null);
  for(const[id,row]of Object.entries(value.people)){
   if(!personPattern.test(id)||!row)throw new Error('Invalid portrait entry');
   if(row.kind==='generic_placeholder'){
    if(row.original_id!==null||['path','enhanced','refined','white'].some(key=>Object.hasOwn(row,key)))throw new Error('Invalid generic portrait entry');
    people[id]=Object.freeze({kind:row.kind,original_id:null});
    continue;
   }
   if(!['nes_original','generated'].includes(row.kind)||!pathPattern.test(row.path)||
    (row.kind==='nes_original'&&(!Number.isInteger(row.original_id)||row.original_id<0||row.original_id>236)))throw new Error('Invalid portrait entry');
   const entry={path:row.path,kind:row.kind,original_id:row.kind==='nes_original'?row.original_id:null};
   if(Object.prototype.hasOwnProperty.call(row,'enhanced')){
    const variant=row.enhanced;
    if(!variant||typeof variant!=='object'||Array.isArray(variant)||typeof variant.path!=='string'||!enhancedPathPattern.test(variant.path)||variant.width!==128||variant.height!==160||
     (Object.prototype.hasOwnProperty.call(variant,'rendering')&&!['nearest4x','redrawn128'].includes(variant.rendering)))throw new Error('Invalid enhanced portrait entry');
    entry.enhanced=Object.freeze({path:variant.path,width:variant.width,height:variant.height,...(variant.rendering?{rendering:variant.rendering}:{})});
   }
   for(const kind of ['refined','white']){
    if(!Object.prototype.hasOwnProperty.call(row,kind))continue;
    const variant=row[kind];
    if(!entry.enhanced||!/^[a-z0-9-]{1,128}$/.test(id)||!variant||typeof variant!=='object'||Array.isArray(variant)||
      variant.path!==`/assets/portraits/${kind}/${id}.png`||variant.width!==512||variant.height!==640)throw new Error(`Invalid ${kind} portrait entry`);
    entry[kind]=Object.freeze({path:variant.path,width:variant.width,height:variant.height});
   }
   if(entry.white)entry.thumbnail=Object.freeze({path:`/assets/portraits/thumb/${id}.webp`,width:128,height:160});
   people[id]=Object.freeze(entry);
  }
  const sourceVersion=value.sources?.['portrait-white.json'];
  const thumbnailVersion=typeof sourceVersion==='string'&&/^[0-9a-f]{64}$/.test(sourceVersion)?sourceVersion:null;
  return Object.freeze({schema:value.schema,width:value.width,height:value.height,people:Object.freeze(people),thumbnailVersion});
 }
 const caiYang=Object.freeze({kind:'nes_original',original_id:83,path:'/assets/portraits/original/083.png'});
 function create(options={}){
  const doc=options.document||root.document,i18n=options.i18n||root.GameI18n,fetcher=options.fetch||root.fetch?.bind(root);
  const timeout=Number.isFinite(options.timeoutMs)&&options.timeoutMs>0?options.timeoutMs:10000;
  const catalogMaps=new WeakMap(),failedPaths=new Set(),generated=new Map();let index=null,loading=null,status='idle',attached=false;
  const crowned=new Set();
  let liveYear=null;
  // Rebuild once per live render, including restores and same-turn decisions.
  // The server removes the standard for a rejected accession. Setup previews
  // are evaluated separately, never changing this set.
  function registerReigns(catalog,date){
   crowned.clear();
   liveYear=date?.year??null;
   if(!date)return;
   const pending=new Set((catalog?.history_choices||[]).map(choice=>choice.kind));
   for(const row of catalog?.factions||[])if(imperial(row,date,pending))crowned.add(row.ruler_person_id);
  }
  const locale=()=>i18n?.locale==='ja'?'ja':'zh-Hant';
  const text=(tc,ja)=>locale()==='ja'?ja:tc;
  const labelName=value=>i18n?.t?i18n.t(String(value??''),locale()):String(value??'');
  const displayedPath=path=>root.GamePaths?.asset(path)||path;
  const imageUrl=path=>displayedPath(path)+(path.startsWith('/assets/portraits/thumb/')&&index?.thumbnailVersion?`?v=${index.thumbnailVersion}`:'');
  function personId(catalog,runtimeId){
   if(typeof runtimeId==='string'&&/^clerk-[0-9]{6,12}$/.test(runtimeId))return runtimeId;
   if(!catalog||typeof catalog!=='object'||!Array.isArray(catalog.library))return null;
   let map=catalogMaps.get(catalog);
   if(!map){map=new Map(catalog.library.filter(p=>p&&typeof p.person_id==='string').map(p=>[String(p.id),p.person_id]));catalogMaps.set(catalog,map);}
   return map.get(String(runtimeId))||null;
  }
  function registerGenerated(pool){
   generated.clear();const people=Array.isArray(pool?.people)?pool.people:Object.values(pool?.people||{});
   for(const person of people){
    const row=civilEntry(person?.portrait);
    if(!row||!/^clerk-[0-9]{6,12}$/.test(person?.id||''))continue;
    if(row.enhanced)Object.freeze(row.enhanced);
    generated.set(person.id,Object.freeze(row));
   }
  }
  function baseEntry(id){
   if(northern.has(id))return {...frontier(northern.get(id)),fictional:false};
   return typeof id==='string'?(generated.get(id)||index?.people[id]||
   (/^world-[a-z_]{2,24}-(?:chief|guard)$/.test(id)?frontier(id):
   id==='historical-cai-yang-runan'?caiYang:null)):null;}
  // One source per costume. Keep IDs stable across commanders changing sides.
  // The crop is normalized to the square source, independent of the UI scale.
  const closeUps={'san14-candidate-0521':.55,'san14-candidate-0952':.51,'san14-candidate-0553':.56};
  const royalLeft={'san14-candidate-0521':190,'san14-candidate-0952':133,'san14-candidate-0553':102,'san14-candidate-0032':159};
  function framed(id,art,data=root.PortraitFraming?.[art.imperial?id+'@royal':id]){
   if(!data)return art;
   // The same center and square span (in thousandths) drive both renderers.
   const [x,y,s,mirror]=data;
   return {...art,center:[x,y,s],mirror:!!mirror,crop:[(x-s/2)/1000,(y-s/2)/1000,s/1000]};
  }
  // The variant carries its own crop. Never use the coordinates of the younger face.
  function later(id,art){
   const data=root.PortraitLater?.[art.imperial?id+'@royal':id];
   if(!data)return;
   const [from,width,...frame]=data;
   const path=art.path.replace('/'+id+'.webp','/later/'+id+'.webp');
   return framed(id,{path,width,height:width,from,imperial:art.imperial},frame);
  }
  function entry(id){
   const base=baseEntry(id),side=root.CourtRulers?.[id],size=root.OfficerPaintings?.[id];
   const court=Number.isInteger(side),width=court?side:size;
   if(!Number.isInteger(width))return base;
   const dir=court?'/assets/court/rulers/':'/assets/officers/';
   const ratio=court?(closeUps[id]||.76):.69;
   const row={...base,painting:framed(id,{path:dir+id+'.webp',width,height:width,crop:[(1-ratio)/2,.07,ratio]})};
   row.later=later(id,row.painting);
   if(reigns.has(id)&&court){
    row.royal=framed(id,{path:dir+'imperial/'+id+'.webp',width:1254,height:1254,imperial:true,
     crop:[royalLeft[id]/1254,0,935/1254]});
    row.laterRoyal=later(id,row.royal);
   }
   return row;
  }
  function selectedAsset(row,size,enthroned=false,year=liveYear){
   if(row?.painting){
    const compact=size==='roster'||size==='library'||size==='battle';
    const available=art=>art&&!failedPaths.has(art.path);
    const dated=art=>available(art)&&year>=art.from;
    let art=dated(row.later)?row.later:row.painting;
    if(enthroned&&row.royal){
     if(dated(row.laterRoyal))art=row.laterRoyal;
     else if(available(row.royal))art=row.royal;
    }
    if(!failedPaths.has(art.path))return {...art,enhanced:true,painted:true,crop:compact?art.crop:null};
   }
   if(!row?.path)return null;
   if(!row.painting&&(size==='roster'||size==='library')&&row.thumbnail&&!failedPaths.has(row.thumbnail.path))return{...row.thumbnail,enhanced:true};
   const variant=[!row.painting&&row.white,row.refined,row.enhanced].find(item=>item&&!failedPaths.has(item.path));
   if(variant)return{...variant,enhanced:true};
   return failedPaths.has(row.path)?null:{path:row.path,width:row.width||index?.width||32,height:row.height||index?.height||40,enhanced:false};
  }
  function asset(id,size){return selectedAsset(entry(id),size,crowned.has(id));}
  const assetPaths=row=>[row.laterRoyal?.path,row.later?.path,row.royal?.path,row.painting?.path,row.path,row.enhanced?.path,row.refined?.path,row.white?.path,row.thumbnail?.path];
  function failAsset(id,path){const row=entry(id);if(!row||typeof path!=='string'||!assetPaths(row).includes(path))return false;failedPaths.add(path);refresh();return true;}
  function civilAsset(key){
   return selectedAsset(civilEntry(key));
  }
  function civilHtml(key,rawName,{className='civil-staff-portrait',locale:language=locale()}={}){
   if(!['civil-staff-portrait','event-staff-face'].includes(className))className='civil-staff-portrait';
   const value=civilAsset(key),title=value?.path.includes('/frontier/')
    ?(language==='ja'?'架空の文吏・正面肖像':'架空文吏・正面繪像')
    :(language==='ja'?'架空の文吏・共通肖像':'架空文吏・共用肖像'),name=i18n?.t?i18n.t(String(rawName||''),language):String(rawName||'');
   return value?`<img data-civil-portrait="${escape(key)}" data-civil-name="${escape(rawName||'')}" class="${className}" src="${escape(root.GamePaths?.asset(value.path)||value.path)}" width="${value.width}" height="${value.height}" alt="${escape(name?name+'・'+title:title)}" loading="lazy" decoding="async">`:`<span class="${className} civil-staff-placeholder" role="img" aria-label="${escape(title)}">吏</span>`;
  }
  function description(row,asset=null){
   if(asset?.imperial)return text('帝服繪像・非史實容貌','即位後の肖像・史実の容貌ではありません');
   if(asset?.painted&&asset.path.startsWith('/assets/officers/'))return text('武將繪像・非史實容貌','武将肖像・史実の容貌ではありません');
   if(asset?.painted)return text('君主繪像・非史實容貌','君主肖像・史実の容貌ではありません');
   if(!row)return text(status==='idle'||status==='loading'?'肖像準備中':'肖像待補',status==='idle'||status==='loading'?'肖像を準備中':'肖像は未設定です');
   if(row.kind==='generic_placeholder')return text('共用武將占位肖像','共通の武将用仮肖像');
   if(row.thumbnail&&asset?.path===row.thumbnail.path)return row.kind==='nes_original'
    ?text('原版像素肖像・128×160縮圖','原作のドット肖像・128×160サムネイル')
    :text('新增繪製像素肖像・128×160縮圖・非史實容貌','新規制作のドット肖像・128×160サムネイル・史実の容貌ではありません');
   if(row.white&&asset?.path===row.white.path)return row.kind==='nes_original'
    ?text('原版像素肖像・512×640白底','原作のドット肖像・512×640白背景')
    :text('新增繪製像素肖像・512×640白底・非史實容貌','新規制作のドット肖像・512×640白背景・史実の容貌ではありません');
   if(row.refined&&asset?.path===row.refined.path)return text('新增繪製像素肖像・512×640輪廓細化・非史實容貌','新規制作のドット肖像・512×640輪郭調整・史実の容貌ではありません');
   const enhanced=asset?.enhanced;
   if(enhanced&&row.enhanced?.rendering==='nearest4x')return text('新增繪製像素肖像・4倍放大・非史實容貌','新規制作のドット肖像・4倍拡大・史実の容貌ではありません');
   if(enhanced&&row.enhanced?.rendering==='redrawn128')return text('新增繪製像素肖像・128×160補繪・非史實容貌','新規制作のドット肖像・128×160描き直し・史実の容貌ではありません');
   if(row.path?.startsWith('/assets/frontier/'))return text('在地人物・正面繪像・非史實容貌','現地人物・正面肖像・史実の容貌ではありません');
   if(row.fictional){
    if(row.width===512)return text('架空武將・512×640白底共用肖像','架空の武将・512×640白背景の共通肖像');
    return enhanced?text('架空武將・共用像素肖像・明暗強化','架空の武将・共通ドット肖像・陰影強化'):text('架空武將・共用原版像素肖像','架空の武将・共通の原作ドット肖像');
   }
   if(enhanced)return row.kind==='nes_original'?text('原版像素肖像・明暗強化','原作のドット肖像・陰影強化'):text('新增繪製肖像・明暗強化・非史實容貌','新規制作の肖像・陰影強化・史実の容貌ではありません');
   return row.kind==='nes_original'?text('原版像素肖像','原作のドット肖像'):text('新增繪製肖像・非史實容貌','新規制作の肖像・史実の容貌ではありません');
  }
  function contents(id,rawName,source,size,enthroned,year){
   const row=entry(id),asset=selectedAsset(row,size,enthroned,year),available=!!asset,name=labelName(rawName),width=asset?.width||index?.width||32,height=asset?.height||index?.height||40;
   const missing=row&&!available&&row.kind!=='generic_placeholder'?text('肖像載入失敗','肖像を読み込めませんでした'):description(row);
   const alt=available?`${name}${text('的肖像','の肖像')}`:`${name} · ${missing}`;
   // Keep CSP-compatible attributes and the old presets for standalone registries.
   const preset=asset?.crop&&(asset.center?'s'+asset.center[2]:asset.imperial?'royal-'+royalLeft[id]:Math.round(asset.crop[2]*100));
   let crop=preset?` data-face-crop="${preset}"`:'';
   if(preset&&asset.center)crop+=` data-face-x="${asset.center[0]}" data-face-y="${asset.center[1]}"`;
   if(asset?.mirror)crop+=' data-face-mirror';
   const image=available?`<img data-portrait-image${crop} src="${escape(imageUrl(asset.path))}" width="${width}" height="${height}" alt="${escape(alt)}" loading="lazy" decoding="async" draggable="false">`:
    `<span class="portrait-placeholder" role="img" aria-label="${escape(alt)}"><span aria-hidden="true">？</span></span>`;
   // The frame is rebuilt on locale changes and image failures. Never stamp a placeholder.
   const stamp=available&&(size==='detail'||size==='duel')?name.replace(/\s+/gu,''):'';
   const mark=stamp?
    `<span aria-hidden="true" class="portrait-seal${Array.from(stamp).length>3?' long-name':''}"><span>${escape(stamp)}</span></span>`:'';
   return `<span class="portrait-frame">${image}${mark}</span>${source?`<span class="portrait-source" data-l10n-native="${locale()}">${escape(available?description(row,asset):missing)}</span>`:''}`;
  }
  function html(id,name,{size='roster',source=false,enthroned=crowned.has(id),year}={}){
   if(!SIZES.has(size))size='roster';
   const safeId=typeof id==='string'&&personPattern.test(id)?id:'';
   const preview=Number.isInteger(year)?`data-portrait-year="${year}" `:'';
   return `<span class="officer-portrait portrait-${size}" data-portrait-size="${size}" data-portrait-person="${escape(safeId)}" data-portrait-name="${escape(name)}" data-portrait-source="${source?'1':'0'}" ${enthroned?'data-portrait-imperial="1" ':''}${preview}data-l10n-native="${locale()}">${contents(safeId,name,source,size,enthroned,preview?year:undefined)}</span>`;
  }
  function refresh(surface=doc){
   if(!surface?.querySelectorAll)return;
   for(const node of surface.querySelectorAll('[data-portrait-person]')){
    node.setAttribute('data-l10n-native',locale());
    node.innerHTML=contents(node.dataset.portraitPerson,node.dataset.portraitName,node.dataset.portraitSource==='1',node.dataset.portraitSize,node.dataset.portraitImperial==='1',node.dataset.portraitYear);
   }
  }
  function imageError(event){
   const image=event.target;
   if(image?.hasAttribute?.('data-civil-portrait')){
    const key=image.getAttribute?.('data-civil-portrait')||image.dataset?.civilPortrait,attempted=image.getAttribute?.('src');
    const row=civilEntry(key);
    if(!row)return;
    const canonical=assetPaths(row).find(path=>typeof path==='string'&&(path===attempted||displayedPath(path)===attempted));
    if(!canonical)return;
    failedPaths.add(canonical);const next=civilAsset(key);
    if(next){image.setAttribute('src',displayedPath(next.path));image.setAttribute('width',String(next.width));image.setAttribute('height',String(next.height));}
    else{const holder=doc?.createElement?.('span');if(holder){holder.className=image.className+' civil-staff-placeholder';holder.setAttribute('role','img');holder.setAttribute('aria-label',image.getAttribute?.('alt')||'');holder.textContent='吏';image.replaceWith?.(holder);}}
    return;
   }
   if(!image?.hasAttribute?.('data-portrait-image'))return;
   const frame=image.closest?.('[data-portrait-person]'),row=entry(frame?.dataset?.portraitPerson);
   if(!row)return;
   const attempted=image.getAttribute?.('src')||selectedAsset(row,frame.dataset.portraitSize,frame.dataset.portraitImperial==='1',frame.dataset.portraitYear)?.path;
   const canonical=assetPaths(row).find(path=>typeof path==='string'&&(path===attempted||imageUrl(path)===attempted));
   if(!canonical)return;
   failAsset(frame.dataset.portraitPerson,canonical);
  }
  function attach(){
   if(attached||!doc?.addEventListener)return;attached=true;
   doc.addEventListener('error',imageError,true);
   doc.addEventListener('game-language-change',()=>refresh());
  }
  function load(){
   if(loading)return loading;
   status='loading';attach();
   loading=(async()=>{
    const controller=new AbortController();let timer;
    try{
     if(typeof fetcher!=='function')throw new Error('Portrait index unavailable');
     const read=(async()=>{const response=await fetcher(INDEX,{signal:controller.signal});if(!response.ok)throw new Error('Portrait index unavailable');return validIndex(await response.json());})();
     index=await Promise.race([read,new Promise((_resolve,reject)=>{timer=setTimeout(()=>{controller.abort();reject(new Error('Portrait index timeout'));},timeout);})]);
     status='ready';refresh();return true;
    }catch{status='unavailable';refresh();return false;}
    finally{clearTimeout(timer);}
   })();
   return loading;
  }
  return Object.freeze({load,html,personId,entry,asset,failAsset,civilEntry,civilAsset,civilHtml,registerGenerated,imperial,registerReigns,refresh,imageError,get status(){return status;}});
 }
 if(typeof module==='object'&&module.exports)module.exports={create,validIndex,civilEntry};else root.GamePortraits=create();
})(typeof window==='object'?window:globalThis);
