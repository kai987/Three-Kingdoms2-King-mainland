/* Presentation-only localization. Stable IDs, form values and saves stay raw. */
'use strict';
window.GameI18n=(()=>{
 const supported=['zh-Hant','ja'],storageKey='three-kingdoms-language';
 function initialLocale(){
  try{const preferred=typeof navigator==='object'&&(navigator.languages?.[0]||navigator.language);return typeof preferred==='string'&&/^ja(?:-|$)/i.test(preferred)?'ja':'zh-Hant';}catch{return 'zh-Hant';}
 }
 let locale=initialLocale(),stages=[],resources=[],exact=new Map(),words=new Map(),wordPattern=null,patterns=[],active=false;
 try{const saved=localStorage.getItem(storageKey);if(supported.includes(saved))locale=saved;}catch{}
 // New UI copy uses stable IDs. The legacy sentence translator remains for
 // existing screens, names and historical logs while those callers migrate.
 const messageCatalog=new Map(),messageId=/^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*$/,placeholder=/\{([A-Za-z][A-Za-z0-9_]*)\}/g;
 function parameters(template){
  const fields=[...new Set([...template.matchAll(placeholder)].map(match=>match[1]))].sort();
  if(/[{}]/.test(template.replace(placeholder,'')))throw Error('Invalid message placeholder');
  return fields;
 }
 function registerMessages(rows){
  if(!rows||typeof rows!=='object'||Array.isArray(rows))throw Error('Message catalog must be an object');
  const checked=[];
  for(const[id,row]of Object.entries(rows)){
   if(id.length>128||!messageId.test(id)||!row||typeof row!=='object'||Array.isArray(row)||Object.keys(row).sort().join(',')!=='ja,zh-Hant')throw Error('Invalid bilingual message: '+id);
   if(supported.some(language=>typeof row[language]!=='string'||!row[language].trim()||row[language].length>4000))throw Error('Invalid message text: '+id);
   const fields=parameters(row['zh-Hant']);if(fields.join(',')!==parameters(row.ja).join(','))throw Error('Message parameters differ: '+id);
   const previous=messageCatalog.get(id);
   if(previous&&supported.some(language=>previous.text[language]!==row[language]))throw Error('Conflicting message ID: '+id);
   checked.push([id,Object.freeze({text:Object.freeze({'zh-Hant':row['zh-Hant'],ja:row.ja}),fields:Object.freeze(fields)})]);
  }
  // Reject an invalid catalog atomically; do not install its valid prefix.
  for(const[id,row]of checked)messageCatalog.set(id,row);
  return checked.length;
 }
 function message(id,values={},language=locale){
  const row=messageCatalog.get(id);if(!row)throw Error('Unknown message ID: '+id);
  if(!supported.includes(language))throw Error('Unsupported message language');
  if(!values||typeof values!=='object'||Array.isArray(values)||Object.keys(values).sort().join(',')!==row.fields.join(','))throw Error('Invalid message parameters: '+id);
  for(const key of row.fields)if(typeof values[key]!=='string'&&(typeof values[key]!=='number'||!Number.isFinite(values[key])))throw Error('Invalid message parameter: '+key);
  // Plain text only. HTML callers must escape the returned text as usual.
  return row.text[language].replace(placeholder,(_,key)=>String(values[key]));
 }
 registerMessages({
  'common.cancel':{'zh-Hant':'取消',ja:'キャンセル'},
  'common.close':{'zh-Hant':'關閉',ja:'閉じる'},
  'common.next':{'zh-Hant':'下一步',ja:'次へ'},
  'common.previous':{'zh-Hant':'上一步',ja:'戻る'},
  'common.skip':{'zh-Hant':'略過',ja:'スキップ'},
  'common.progress':{'zh-Hant':'{current}／{total}',ja:'{current}／{total}'},
  'battle.duel.instructions':{
   'zh-Hant':'突擊直接進攻；防守降低損傷；佯攻克制防守，但容易被突擊克制。捨命一擊有30%機率造成雙倍基礎傷害，失敗自損10～30體力。體力耗盡者敗退，二十合仍未分勝負則返回戰場。',
   ja:'突撃は直接攻撃、防御は被害を軽減します。牽制は防御に強く、突撃に弱くなります。捨て身の攻撃は30%の確率で基本ダメージの2倍を与え、失敗すると体力を10～30失います。体力が尽きた武将は敗退し、20合で決着しなければ戦場へ戻ります。'
  }
 });
 const originals=new WeakMap(),attributeOriginals=new WeakMap(),missing=new Set(),cache=new Map(),scenarioResources=[];let scenarioSignature='';
 // Dynamic reports and paths can keep generating unique strings. Evict a
 // batch in insertion order so crossing the limit doesn't flush the whole UI.
 const entryLimit=12000;
 function makeRoom(entries){
  if(entries.size<entryLimit)return;
  const keys=entries.keys();
  for(let i=0;i<entryLimit/4;i++)entries.delete(keys.next().value);
 }
 function remember(key,result){makeRoom(cache);cache.set(key,result);return result;}
 function noteMissing(content){if(!missing.has(content)){makeRoom(missing);missing.add(content);}}
 const escapePattern=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
 const protectedDisplayTokens=/(?:[a-z][a-z0-9+.-]*:\/\/|www\.)[^\s<>"'`]+|[A-Za-z_][A-Za-z0-9_.:-]*(?:[_/-][\p{L}\d_.:/?&=%#-]+)+/giu;
 function displaySegments(text,transform){
  let cursor=0,result='';
  for(const match of text.matchAll(protectedDisplayTokens)){result+=transform(text.slice(cursor,match.index))+match[0];cursor=match.index+match[0].length;}
  return result+transform(text.slice(cursor));
 }
 function trie(entries){const root=new Map();for(const[source,target]of Object.entries(entries||{})){let node=root;for(const ch of source){if(!node.has(ch))node.set(ch,new Map());node=node.get(ch);}node.value=target;}return root;}
 function traditional(text){
  let result=String(text);
  for(const stage of stages){let out='';for(let i=0;i<result.length;){let node=stage.phrases,last=null,end=i;
   for(let j=i;j<result.length;){const ch=String.fromCodePoint(result.codePointAt(j));if(!node.has(ch))break;node=node.get(ch);j+=ch.length;if(node.value!==undefined){last=node.value;end=j;}}
   if(last!==null){out+=last;i=end;}else{const ch=String.fromCodePoint(result.codePointAt(i));out+=stage.characters[ch]??ch;i+=ch.length;}
  }result=out;}return result;
 }
 // Generated personal names are not UI sentences. Translate the entire
 // spelling before applying Japanese variants, never a partial term match.
 const nameForms={德:'徳',關:'関',傳:'伝',廣:'広',國:'国',澤:'沢',龍:'竜',櫻:'桜',
  榮:'栄',禮:'礼',實:'実',惠:'恵',樂:'楽',學:'学',靜:'静',雙:'双',豐:'豊',亞:'亜',
  萬:'万',氣:'気',寶:'宝',劍:'剣',鐵:'鉄',濱:'浜',壽:'寿',將:'将',賴:'頼',繪:'絵',
  齊:'斉',邊:'辺',黑:'黒',黃:'黄'};
 function generatedName(value,language=locale){
  const full=traditional(value??'');
  return language==='ja'?[...full].map(c=>nameForms[c]??c).join(''):full;
 }
 // Resource vocabulary belongs to the display layer. Match whole labels or
 // quantities, never a bare character inside a person, place or item name.
 // URLs and identifier-like tokens are kept byte-for-byte, including Chinese.
 function resourceText(value,language=locale){
  const labels={gold:'資金',grain:'糧',reserves:language==='ja'?'予備兵':'預備兵'};
  const label=source=>/^(?:金|錢|钱)$/.test(source)?labels.gold:labels.grain;
  const boundary='[\\s·・、，。；：:;／/|（）()「」『』【】\\[\\]{}=<>!?！？]';
  const amount='[+−-]?\\d[\\d,]*(?:\\.\\d+)?(?:\\s*[–—～~]\\s*\\d[\\d,]*(?:\\.\\d+)?)?';
  const context='花[費费]|[費费]用|[費费]|需要|需保留|需|支出|支付|收入|取得|[現现]有|[攜携][帶带]|[總总][計计]|[總总][費费]用|每月|月[俸薪]|[實实]付|[應应]付|[雇僱]用|[雇僱]用[費费]|保留|[餘余]額|[餘余]|[耗扣]';
  const aliases=/金錢|金钱|金銭|資金|资金|糧食|粮食|兵糧|兵粮|預備兵|预备兵|予備兵/gu;
  const normalize=text=>{
   let result=text.replace(aliases,source=>/^(?:金|資|资)/.test(source)?labels.gold:/^(?:糧|粮|兵)/.test(source)?labels.grain:labels.reserves);
   result=result.replace(new RegExp('(^|'+boundary+'|'+context+'|[はがをにとのでへもらり])([金錢钱糧粮])(?=\\s*(?:'+amount+'|[—–](?=$|'+boundary+')))','gu'),(_,before,unit)=>before+label(unit));
   result=result.replace(new RegExp('('+amount+')\\s*([金錢钱糧粮])(?=$|'+boundary+'|[をがはのにとで並并])','gu'),(_,number,unit)=>label(unit)+number);
   return result.replace(new RegExp('(^|'+boundary+')([金錢钱糧粮])(?=$|'+boundary+')','gu'),(_,before,unit)=>before+label(unit));
  };
  return displaySegments(String(value??''),normalize);
 }
 function rebuild(){
  exact=new Map();words=new Map();patterns=[];
  for(const data of [...resources,...scenarioResources]){
   for(const[source,target]of Object.entries(data.exact||{})){exact.set(source,target);exact.set(traditional(source),target);}
   for(const row of data.patterns||[]){for(const pattern of new Set([row.pattern,traditional(row.pattern)]))patterns.push({match:new RegExp(pattern,row.flags||'u'),replacement:row.replacement});}
   for(const[source,target]of [...Object.entries(data.names||{}),...(data.terms||[]),...Object.entries(data.exact||{})]){
    if(!source)continue;words.set(source,target);words.set(traditional(source),target);
   }
  }
  // Preserve completed Japanese phrases as whole tokens before their Chinese
  // source substrings (e.g. 官渡 -> 官渡の戦い) can match again.
  for(const target of [...exact.values(),...words.values()]){if(!exact.has(target))exact.set(target,target);if(!words.has(target))words.set(target,target);}
  wordPattern=words.size?new RegExp([...words.keys()].sort((a,b)=>b.length-a.length).map(escapePattern).join('|'),'gu'):null;
  cache.clear();missing.clear();
 }
 function replaceWords(text){if(!wordPattern)return text;wordPattern.lastIndex=0;return text.replace(wordPattern,source=>words.get(source));}
 function t(value,language=locale){
  const text=String(value??''),key=language+'\0'+text;
  const cached=cache.get(key);if(cached!==undefined)return cached;
  if(!text.trim())return text;
  if(text.search(protectedDisplayTokens)!==-1)return remember(key,displaySegments(text,part=>part?t(part,language):part));
  if(language==='zh-Hant')return remember(key,resourceText(traditional(text),language));
  const content=text.trim();let result,matched=false;
  if(exact.has(content)){result=exact.get(content);matched=true;}
  else if(words.has(content)){result=words.get(content);matched=true;}
  else{
   result=content;
   for(const row of patterns){row.match.lastIndex=0;const found=row.match.exec(result);if(found){result=row.replacement.replace(/\$(\d+)/g,(_,number)=>{const capture=found[Number(number)]||'';return capture===content?replaceWords(capture):t(capture,'ja');});matched=true;break;}}
   if(!matched&&wordPattern){
    let cursor=0,left='';wordPattern.lastIndex=0;
    result=result.replace(wordPattern,(source,offset)=>{
     left+=content.slice(cursor,offset);cursor=offset+source.length;matched=true;return words.get(source);
    });
    left+=content.slice(cursor);
    if(matched&&/[\u3400-\u9fff]{2}/u.test(left)&&!/[\u3040-\u30ff]/u.test(left))noteMissing(content);
   }
  }
  if(!matched&&/[\u3400-\u9fff]/u.test(content)&&!/[\u3040-\u30ff]/u.test(content))noteMissing(content);
  result=text.slice(0,text.length-text.trimStart().length)+(result??content)+text.slice(text.trimEnd().length);
  // Quotes and unidentified proper nouns remain readable in the source script;
  // Japanese UI prose is supplied explicitly, never invented by character swaps.
  if(!matched&&!/[\u3040-\u30ff]/u.test(content))result=traditional(result);
  return remember(key,resourceText(result,language));
 }
 function originalLanguage(element){
  if(element.closest('[data-l10n-original],[data-locale-only="zh-Hant"]'))return 'zh-Hant';
  if(element.closest('[data-l10n-native]'))return element.closest('[data-l10n-native]').dataset.l10nNative;
  return locale;
 }
 function eligible(element){return element&&!element.closest('script,style,[contenteditable=true]');}
 function renderedText(source,element){
  if(element.closest('[data-l10n-literal]'))return source;
  const language=originalLanguage(element);
  return element.closest('[data-l10n-native]')&&!element.closest('[data-l10n-original]')?resourceText(source,language):t(source,language);
 }
 function textNode(node){
  const parent=node.parentElement;if(!eligible(parent)||parent.closest('textarea,input,#language,[data-language-picker]')||!node.data.trim())return;
  const old=originals.get(node),source=old&&node.data===old.rendered?old.source:node.data;
  const rendered=renderedText(source,parent);originals.set(node,{source,rendered});if(node.data!==rendered)node.data=rendered;
 }
 const attributes=['aria-label','title','placeholder','alt','label'];
 function element(node){
  if(!eligible(node))return;
  if(node.dataset.localeOnly)node.hidden=node.dataset.localeOnly!==locale;
  let record=attributeOriginals.get(node);
  for(const key of attributes){
   const actual=node.getAttribute(key);if(actual===null)continue;
   if(!record){record={};attributeOriginals.set(node,record);}
   const old=record[key],source=old&&actual===old.rendered?old.source:actual,rendered=renderedText(source,node);
   record[key]={source,rendered};if(actual!==rendered)node.setAttribute(key,rendered);
  }
 }
 function localizeNode(node){
  if(node.nodeType===Node.TEXT_NODE)textNode(node);
  else if(node.nodeType===Node.ELEMENT_NODE)element(node);
 }
 function localize(root=document.documentElement){
  localizeNode(root);
  if(root.nodeType!==Node.ELEMENT_NODE)return;
  const walker=document.createTreeWalker(root,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT);
  while(walker.nextNode())localizeNode(walker.currentNode);
 }
 // Coalesce only this delivery. A reparented node inherits the language of
 // its final parent. Attribute changes alone never cover descendant updates.
 function localizeChanges(records){
  if(records.length===1){
   const row=records[0];
   if(row.type==='childList'){for(const node of row.addedNodes)localize(node);}
   else localizeNode(row.target);
   return;
  }
  const added=new Set(),changed=new Set();
  for(const row of records){
   if(row.type==='childList'){for(const node of row.addedNodes)added.add(node);}
   else changed.add(row.target);
  }
  function covered(node){
   if(!added.size)return false;
   for(let parent=node.parentElement;parent;parent=parent.parentElement)if(added.has(parent))return true;
   return false;
  }
  for(const node of added)if(node.isConnected!==false&&!covered(node))localize(node);
  for(const node of changed){
   if(node.isConnected===false||added.has(node)||covered(node))continue;
   localizeNode(node);
  }
 }
 const observer=new MutationObserver(records=>{
  observer.disconnect();
  try{localizeChanges(records);}
  finally{watch();}
 });
 function watch(){observer.observe(document.documentElement,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:attributes});}
 function apply(){
  observer.disconnect();localize();document.documentElement.lang=locale;
  for(const select of document.querySelectorAll('#language,[data-language-picker]'))select.value=locale;
  if(active)watch();
 }
 function setLocale(language){
  if(!supported.includes(language))return false;locale=language;
  try{localStorage.setItem(storageKey,language);}catch{}
  apply();document.dispatchEvent(new CustomEvent('game-language-change',{detail:{locale}}));return true;
 }
 function registerScenarios(rows){
  const data={exact:{}};
  for(const row of rows||[]){const scenario=row.main_scenario||row;
   for(const field of ['title','summary','story_note']){
    const values=scenario[field+'_i18n'];if(!values?.ja)continue;
    for(const source of [scenario[field],values['zh-Hant']])if(source)data.exact[source]=values.ja;
    if(field==='title'&&row.title&&row.year&&row.month)data.exact[row.title]=`${row.year}年${row.month}月 · ${values.ja}`;
   }
   if(scenario.title&&row.title&&row.year&&row.month)data.exact[row.title]=`${row.year}年${row.month}月 · ${scenario.title_i18n?.ja||t(scenario.title,'ja')}`;
   if(scenario.official_same_date_title?.ja)data.exact[scenario.official_same_date_title['zh-Hant']]=scenario.official_same_date_title.ja;
  }
  const signature=JSON.stringify(data.exact);if(signature===scenarioSignature)return;scenarioSignature=signature;scenarioResources.splice(0,scenarioResources.length,data);rebuild();if(active)apply();
 }
 const ready=Promise.all(['/locales/zh-hant.json','/locales/ui-ja.json','/locales/messages-ja.json'].map(async url=>{const response=await fetch(url);if(!response.ok)throw new Error('Language resource unavailable: '+url);return response.json();})).then(([conversion,...translations])=>{
  stages=(conversion.stages||[]).map(stage=>({phrases:trie(stage.phrases),characters:stage.characters||{}}));resources=translations;rebuild();active=true;
  document.addEventListener('change',event=>{if(event.target.matches('#language,[data-language-picker]'))setLocale(event.target.value);});apply();
 });
 return {ready,t,traditional,generatedName,resourceText,setLocale,registerScenarios,registerMessages,message,apply,missing,get messageIds(){return Object.freeze([...messageCatalog.keys()].sort());},get locale(){return locale;}};
})();
