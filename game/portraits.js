/* Presentation-only portrait lookup. Runtime IDs never become NES byte IDs. */
'use strict';
(function(root){
 const SIZES=new Set(['roster','library','battle','duel','detail']);
 const escape=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const personPattern=/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/;
 // Use the same dated national standards as the map. Neither ownership nor
 // year alone establishes a reign. Cao Pi, Liu Shan, etc. keep their own art.
 const ceremonial=new Set(['0345','0501','0526','0529','0530','0554','0578','0945'].map(n=>'san14-candidate-'+n));
 const reigns=new Map([
  ['san14-candidate-0521',['wei','魏','historical_arc_wei']],
  ['san14-candidate-0952',['shu','漢','historical_arc_han']],
  ['san14-candidate-0553',['wu','吳','historical_arc_wu']],
  ['historical-han-ling',['han','漢']],
  ['historical-han-shao',['han','漢']],
  ['historical-han-xian',['han','漢']],
  ['san14-candidate-0503',['wei','魏','historical_arc_wei']],
  ['san14-candidate-0548',['wu','吳','historical_arc_wu']],
  ['san14-candidate-0032',['yuan_shu','仲',null]]
 ]);
 function imperial(faction,date,pending){
  const rule=reigns.get(faction?.ruler_person_id);
  if(!rule||rule[0]!==faction.id||!date||!faction.standard)return false;
  const [mark,year,month]=faction.standard;
  return mark===rule[1]&&date.year*12+date.month>=year*12+month&&
   !(rule[2]&&pending?.has(rule[2]));
 }
 // The grant in Jian'an 22 conferred ceremonial dress, not an accession.
 function mayWearMian(faction,date,pending){
  if(!date)return false;
  const id=faction?.ruler_person_id;
  if(id==='san14-candidate-0521'&&faction.id==='wei'&&faction.standard?.[0]==='魏'&&
     date.year*12+date.month>=217*12+10)return true;
  if(ceremonial.has(id)){
   const code=id.slice(-4);
   const mark=code==='0345'?'晉':code==='0945'?'漢':['0554','0578'].includes(code)?'吳':'魏';
   const [name,y,m]=faction.standard||[];
   const owner=mark==='漢'?'shu':mark==='吳'?'wu':'wei';
   const choice=mark==='漢'?'han':mark==='吳'?'wu':mark==='晉'?'jin':'wei';
   return faction.id===owner&&mark===name&&date.year*12+date.month>=y*12+m&&
    !pending?.has('historical_arc_'+choice);
  }
  return imperial(faction,date,pending);
 }
 const frontier=(key,side=224)=>({kind:'generated',fictional:true,original_id:null,
  path:'/assets/frontier/'+key+'.webp',width:side,height:side});
 function civilEntry(key){
  if(typeof key!=='string')return null;
  if(root.ClerkBusts&&Object.hasOwn(root.ClerkBusts,key)){
   if(key.startsWith('clerk-'))return {kind:'generated',fictional:true,original_id:null,
    path:'/assets/court/people/bust/'+key+'.webp',width:274,height:274};
   // Legacy entries mark presence with 1. New busts store the native square size.
   const side=root.ClerkBusts[key];
   return frontier('bust/'+key,side>1?side:key.startsWith('local-')?274:224);
  }
  if(/^kin-(?:0[1-9]|[1-9][0-9]|[12][0-9]{2}|3[0-5][0-9]|360)$/.test(key)){
   const n=Number(key.slice(4));
   return frontier(key,n<=32&&n%2===1?224:274);
  }
  // Retired v1 templates have a same-region, same-gender successor in slots
  // 13..17. Only redirect when that exact replacement is registered.
  const legacy=/^(local-[a-z_]{2,24}-)([1-5])$/.exec(key);
  if(legacy){
   const current=legacy[1]+(Number(legacy[2])+12);
   if(root.ClerkBusts&&Object.hasOwn(root.ClerkBusts,current))return frontier('bust/'+current,274);
  }
  if(/^local-[a-z_]{2,24}-(?:[1-9]|1[0-7])$/.test(key))return frontier(key);
  // Existing saves and expired candidate snapshots keep their original keys.
  if(!/^clerk-(?:[123]|0[1-9]|10)$/.test(key))return null;
  const slot=key.slice(6).padStart(2,'0');
  return {kind:'generated',fictional:true,original_id:null,
   path:'/assets/court/people/clerk-'+slot+'.webp',width:274,height:274};
 }
 function create(options={}){
  const doc=options.document||root.document,i18n=options.i18n||root.GameI18n;
  const catalogMaps=new WeakMap(),failedPaths=new Set(),generated=new Map(),paintings=new Map();
  let loading=null;
  const crowned=new Set();
  let liveYear=null;
  const costumes=options.courtDress===false?null:root.CourtCostumes;
  // Rebuild once per live render, including restores and same-turn decisions.
  // The server removes the standard for a rejected accession. Setup previews
  // are evaluated separately, never changing this set.
  function registerReigns(catalog,date){
   crowned.clear();
   liveYear=date?.year??null;
   if(!date)return;
   const pending=new Set((catalog?.history_choices||[]).map(choice=>choice.kind));
   for(const row of catalog?.factions||[])if((costumes?mayWearMian:imperial)(row,date,pending))crowned.add(row.ruler_person_id);
  }
  const locale=()=>i18n?.locale==='ja'?'ja':'zh-Hant';
  const text=(tc,ja)=>locale()==='ja'?ja:tc;
  const labelName=value=>i18n?.t?i18n.t(String(value??''),locale()):String(value??'');
  const displayedPath=path=>root.GamePaths?.asset(path)||path;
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
    generated.set(person.id,Object.freeze(row));
   }
  }
  // One source per costume. Keep IDs stable across commanders changing sides.
  // The crop is normalized to the square source, independent of the UI scale.
  // Ruler-only previews can run without the officer framing registry.
  // These complete busts share one native side for all dates and costumes.
  const fullRulers=new Set(['san14-candidate-0521','san14-candidate-0952','san14-candidate-0553','san14-candidate-0032']);
  function framed(id,art,data=root.PortraitFraming?.[art.imperial?id+'@royal':id]){
   if(!data&&root.CourtRulers?.[id])data=[500,500,1000,art.imperial&&(id==='san14-candidate-0521'||id==='san14-candidate-0952')?1:0];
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
   if(typeof id!=='string')return null;
   if(generated.has(id))return generated.get(id);
   if(paintings.has(id))return paintings.get(id);
   const side=root.CourtRulers?.[id],court=Number.isInteger(side);
   const width=court?side:root.OfficerPaintings?.[id];
   // The two later island additions already have modern regional paintings.
   if(id==='world-zhouhu-chief'||id==='world-zhouhu-guard')return {...frontier(id,id==='world-zhouhu-chief'?1080:274),fictional:false};
   if(!Number.isInteger(width))return null;
   const dir=court?'/assets/court/rulers/':'/assets/officers/';
   const ratio=court ? .76 : .69;
   const row={id,kind:'painting',painting:framed(id,{path:dir+id+'.webp',width,height:width,crop:[(1-ratio)/2,.07,ratio]})};
   row.later=later(id,row.painting);
   if(court&&fullRulers.has(id)){
    row.royal=framed(id,{path:dir+'imperial/'+id+'.webp',width,height:width,imperial:true});
    row.laterRoyal=later(id,row.royal);
   }
   const dress=costumes?.[id];
   if(dress){
    const look=(type,width,from)=>width&&({width,height:width,from,
     imperial:type==='ceremony',daily:type==='daily',
     path:'/assets/court/rulers/'+type+'/'+(from?'later/':'')+id+'.webp'});
    row.daily=look('daily',dress.daily);
    row.laterDaily=look('daily',dress.laterDaily,dress.from);
    if(dress.ceremony){
     row.royal=look('ceremony',dress.ceremony);
     row.laterRoyal=look('ceremony',dress.laterCeremony,dress.from);
    }
   }
   // Only immutable costume metadata is cached. Year, throne and failures
   // are evaluated again for each view, even within the same turn.
   paintings.set(id,row);
   return row;
  }
  function selectedAsset(row,size,enthroned=false,year=liveYear){
   if(row?.painting){
    const compact=size==='roster'||size==='library'||size==='battle';
    const available=art=>art&&!failedPaths.has(art.path);
    const dated=art=>available(art)&&year>=art.from;
    let art=dated(row.later)?row.later:row.painting;
    if(!enthroned&&available(row.daily)&&(ceremonial.has(row.id)||crowned.has(row.id))){
     art=dated(row.laterDaily)?row.laterDaily:row.daily;
    }
    if(enthroned&&row.royal){
     if(dated(row.laterRoyal))art=row.laterRoyal;
     else if(available(row.royal))art=row.royal;
    }
    const completeHead=costumes&&(art.imperial||art.daily||ceremonial.has(row.id));
    if(available(art))return {...art,enhanced:true,painted:true,crop:compact&&!completeHead?art.crop:null};
    return null;
   }
   return row?.path&&!failedPaths.has(row.path)?row:null;
  }
  function asset(id,size){return selectedAsset(entry(id),size,!costumes&&crowned.has(id));}
  function ceremonyAvailable(id){return crowned.has(id)&&!!(entry(id)?.royal||ceremonial.has(id));}
  const assetPaths=row=>[row.daily?.path,row.laterDaily?.path,row.laterRoyal?.path,row.later?.path,row.royal?.path,row.painting?.path,row.path];
  function failAsset(id,path){
   const row=entry(id);
   if(!row||typeof path!=='string'||!assetPaths(row).includes(path))return false;
   if(!failedPaths.has(path)){failedPaths.add(path);refresh(doc,path);}
   return true;
  }
  function civilAsset(key){
   return selectedAsset(civilEntry(key));
  }
  function civilHtml(key,rawName,{className='civil-staff-portrait',locale:language=locale()}={}){
   if(!['civil-staff-portrait','event-staff-face'].includes(className))className='civil-staff-portrait';
   const value=civilAsset(key),title=value?.path.includes('/frontier/')
    ?(language==='ja'?'架空の文吏・地域肖像':'架空文吏・在地繪像')
    :(language==='ja'?'架空の文吏・共通肖像':'架空文吏・共用肖像'),name=i18n?.generatedName?.(rawName,language)??i18n?.t?.(String(rawName||''),language)??String(rawName||'');
   return value?`<img data-civil-portrait="${escape(key)}" data-civil-name="${escape(rawName||'')}" class="${className}" src="${escape(root.GamePaths?.asset(value.path)||value.path)}" width="${value.width}" height="${value.height}" alt="${escape(name?name+'・'+title:title)}" loading="lazy" decoding="async">`:`<span class="${className} civil-staff-placeholder" role="img" aria-label="${escape(title)}"></span>`;
  }
  function description(row,asset=null){
   if(asset?.daily)return text('朝會常服・繪像','朝会の常服・肖像');
   if(asset?.imperial)return text('帝服繪像・非史實容貌','即位後の肖像・史実の容貌ではありません');
   if(asset?.painted&&asset.path.startsWith('/assets/officers/'))return text('武將繪像・非史實容貌','武将肖像・史実の容貌ではありません');
   if(asset?.painted)return text('君主繪像・非史實容貌','君主肖像・史実の容貌ではありません');
   if(row?.path?.startsWith('/assets/frontier/'))return text('在地人物・繪像・非史實容貌','現地人物・肖像・史実の容貌ではありません');
   if(row?.fictional)return text('架空武將・共用繪像','架空の武将・共通肖像');
   return text('肖像待補','肖像は未設定です');
  }
  function contents(id,rawName,source,size,enthroned,year){
   const row=entry(id),asset=selectedAsset(row,size,enthroned,year),available=!!asset,name=labelName(rawName),width=asset?.width,height=asset?.height;
   if(!available&&id.startsWith('historical-lady-')){
    return '<span class="portrait-frame"><span class="portrait-monogram" role="img" aria-label="'+escape(name)+'" data-l10n-literal>'+escape(Array.from(name)[0])+'</span></span>';
   }
   const missing=row&&!available?text('肖像載入失敗','肖像を読み込めませんでした'):description(row);
   const alt=available?`${name}${text('的肖像','の肖像')}`:`${name} · ${missing}`;
   // Keep CSP-compatible attributes and the old presets for standalone registries.
   const preset=asset?.crop&&(asset.center?'s'+asset.center[2]:Math.round(asset.crop[2]*100));
   let crop=preset?` data-face-crop="${preset}"`:'';
   if(preset&&asset.center)crop+=` data-face-x="${asset.center[0]}" data-face-y="${asset.center[1]}"`;
   if(asset?.daily)crop+=' data-court-daily';
   else if(!preset&&(asset?.imperial||ceremonial.has(id)))crop+=' data-mian';
   if(asset?.mirror)crop+=' data-face-mirror';
   const image=available?`<img data-portrait-image${crop} src="${escape(displayedPath(asset.path))}" width="${width}" height="${height}" alt="${escape(alt)}" loading="lazy" decoding="async" draggable="false">`:
    `<span class="portrait-placeholder" role="img" aria-label="${escape(alt)}"></span>`;
   // The frame is rebuilt on locale changes and image failures. Never stamp a placeholder.
   const stamp=available&&(size==='detail'||size==='duel')?name.replace(/\s+/gu,''):'';
   const mark=stamp?
    `<span aria-hidden="true" class="portrait-seal${Array.from(stamp).length>3?' long-name':''}"><span>${escape(stamp)}</span></span>`:'';
   return `<span class="portrait-frame">${image}${mark}</span>${source?`<span class="portrait-source" data-l10n-native="${locale()}">${escape(available?description(row,asset):missing)}</span>`:''}`;
  }
  function html(id,name,{size='roster',source=false,enthroned=!costumes&&crowned.has(id),year}={}){
   if(!SIZES.has(size))size='roster';
   const safeId=typeof id==='string'&&personPattern.test(id)?id:'';
   const preview=Number.isInteger(year)?`data-portrait-year="${year}" `:'';
   return `<span class="officer-portrait portrait-${size}" data-portrait-size="${size}" data-portrait-person="${escape(safeId)}" data-portrait-name="${escape(name)}" data-portrait-source="${source?'1':'0'}" ${enthroned?'data-portrait-imperial="1" ':''}${preview}data-l10n-native="${locale()}">${contents(safeId,name,source,size,enthroned,preview?year:undefined)}</span>`;
  }
  function refresh(surface=doc,failed=null){
   if(!surface?.querySelectorAll)return;
   for(const node of surface.querySelectorAll('[data-portrait-person]')){
    if(failed){
     const record=entry(node.dataset.portraitPerson);
     if(!record||!assetPaths(record).includes(failed))continue;
    }
    node.setAttribute('data-l10n-native',locale());
    node.innerHTML=contents(node.dataset.portraitPerson,node.dataset.portraitName,node.dataset.portraitSource==='1',node.dataset.portraitSize,node.dataset.portraitImperial==='1',node.dataset.portraitYear);
   }
  }
  function imageError(event){
   const image=event.target;
   if(image?.hasAttribute?.('data-civil-portrait')){
    const key=image.getAttribute?.('data-civil-portrait')||image.dataset?.civilPortrait,attempted=image.getAttribute?.('src');
    const row=civilEntry(key);
    if(!row||(attempted!==row.path&&attempted!==displayedPath(row.path)))return;
    if(!failedPaths.has(row.path)){failedPaths.add(row.path);refresh(doc,row.path);}
    const holder=doc?.createElement?.('span');
    if(holder){
     holder.className=image.className+' civil-staff-placeholder';
     holder.setAttribute('role','img');
     holder.setAttribute('aria-label',image.getAttribute?.('alt')||'');
     image.replaceWith?.(holder);
    }
    return;
   }
   if(!image?.hasAttribute?.('data-portrait-image'))return;
   const frame=image.closest?.('[data-portrait-person]'),row=entry(frame?.dataset?.portraitPerson);
   if(!row)return;
   const attempted=image.getAttribute?.('src')||selectedAsset(row,frame.dataset.portraitSize,frame.dataset.portraitImperial==='1',frame.dataset.portraitYear)?.path;
   const canonical=assetPaths(row).find(path=>typeof path==='string'&&(path===attempted||displayedPath(path)===attempted));
   if(!canonical)return;
   failAsset(frame.dataset.portraitPerson,canonical);
  }
  function load(){
   if(!loading){
    doc?.addEventListener?.('error',imageError,true);
    doc?.addEventListener?.('game-language-change',()=>refresh());
    loading=Promise.resolve(true);
   }
   return loading;
  }
  return Object.freeze({load,html,personId,entry,asset,failAsset,civilEntry,civilAsset,civilHtml,registerGenerated,imperial,mayWearMian,ceremonyAvailable,registerReigns,refresh,imageError,get status(){return loading?'ready':'idle';}});
 }
 if(typeof module==='object'&&module.exports)module.exports={create,civilEntry};else root.GamePortraits=create();
})(typeof window==='object'?window:globalThis);
