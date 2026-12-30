/* Boot presentation only: the shipped controls, progress and retry stay authoritative. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../game/loading-cover.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'../game/loading-cover.css'),'utf8');
const coverProvenance=JSON.parse(fs.readFileSync(path.join(__dirname,'../art/loading-cover-v2/index.json'),'utf8'));
assert.equal(coverProvenance.schema,'tk2-loading-cover-v2');assert.equal(coverProvenance.original_assets_retained,true);
assert.equal(coverProvenance.frames,4);assert.equal(coverProvenance.scale,4);
for(const row of [...coverProvenance.sources,...coverProvenance.runtime]){
 const raw=fs.readFileSync(path.join(__dirname,'..',row.path));
 assert.equal(require('node:crypto').createHash('sha256').update(raw).digest('hex'),row.sha256,'Generated source/runtime provenance: '+row.path);
 assert.equal(raw.length,row.bytes);assert.deepEqual([raw.readUInt32BE(16),raw.readUInt32BE(20)],row.size);
}
function fixture({hash="",width=1366,dpr=1,saveData=false,language='zh-Hant',storageThrows=false,loading=false,reduced=false,prefix='/Three-Kingdoms2-King-mainland/',paths=false,audio=null}={}){
 const listeners=new Map(),observers=[],timers=[],mediaListeners=new Set();
 class Element{
  constructor(tag){this.tagName=tag.toUpperCase();this.nodeType=1;this.children=[];this.attributes={};this.hidden=false;this.disabled=false;this.textContent='';this.parentNode=null;}
  get nextSibling(){const rows=this.parentNode?.children||[];return rows[rows.indexOf(this)+1]||null;}
  get isConnected(){for(let node=this;node;node=node.parentNode)if(node===html)return true;return false;}
  append(...nodes){for(const node of nodes){if(node.parentNode)node.parentNode.children.splice(node.parentNode.children.indexOf(node),1);node.parentNode=this;this.children.push(node);}}
  insertBefore(node,next){if(node.parentNode)node.parentNode.children.splice(node.parentNode.children.indexOf(node),1);const index=next?this.children.indexOf(next):-1;node.parentNode=this;this.children.splice(index<0?this.children.length:index,0,node);}
  insertAdjacentElement(where,node){assert.equal(where,'afterend');this.parentNode.insertBefore(node,this.nextSibling);}
  contains(value){return this===value||this.children.some(node=>node.contains(value));}
  setAttribute(name,value){this.attributes[name]=String(value);if(name==='id')this.id=String(value);}
  getAttribute(name){return name==='id'?this.id??null:this.attributes[name]??null;}
  removeAttribute(name){delete this.attributes[name];}
  focus(){document.activeElement=this;}
  querySelector(selector){if(selector==='.history-slide')return null;assert(selector.startsWith('#'),'test fixture only queries stable IDs');return descendants(this).find(node=>node.id===selector.slice(1))||null;}
 }
 const descendants=node=>node.children.flatMap(child=>[child,...descendants(child)]);
 const html=new Element('html'),body=new Element('body'),notice=new Element('p'),inspector=new Element('aside');
 notice.id='notice';inspector.id='inspector';html.append(body);body.append(notice,inspector);
 const document={body:loading?null:body,documentElement:html,baseURI:'https://game.example'+prefix,readyState:loading?'loading':'interactive',
  createElement:tag=>new Element(tag),querySelector:selector=>html.querySelector(selector),
  addEventListener(type,fn,options){if(!listeners.has(type))listeners.set(type,[]);listeners.get(type).push({fn,options});},
  removeEventListener(type,fn){listeners.set(type,(listeners.get(type)||[]).filter(row=>row.fn!==fn));}
 };
 const emit=(type,extra={})=>{for(const row of [...listeners.get(type)||[]]){row.fn({type,...extra});if(row.options?.once)document.removeEventListener(type,row.fn);}};
 class MutationObserver{
  constructor(callback){this.callback=callback;this.connected=false;observers.push(this);}
  observe(target,options){this.target=target;this.options=options;this.connected=true;}
  disconnect(){this.connected=false;}
 }
 const media={matches:reduced,addEventListener(type,fn){assert.equal(type,'change');mediaListeners.add(fn);},removeEventListener(type,fn){assert.equal(type,'change');mediaListeners.delete(fn);}};
 const window={location:{hash},innerWidth:width,devicePixelRatio:dpr,navigator:{connection:{saveData}},document,MutationObserver,localStorage:{getItem(key){assert.equal(key,'three-kingdoms-language');if(storageThrows)throw Error('blocked');return language;}},matchMedia:query=>{assert.equal(query,'(prefers-reduced-motion: reduce)');return media;}};
 if(audio)window.GameAudio={page:()=>audio};
 if(paths)window.GamePaths={asset:value=>prefix+value.slice(1)};
 vm.runInNewContext(source,{window,URL,console,setTimeout:(...args)=>timers.push(args)});
 return{window,document,body,notice,inspector,listeners,observers,timers,media,mediaListeners,all:()=>descendants(html),node:id=>document.querySelector('#'+id),
  mutate(){for(const observer of observers)if(observer.connected)observer.callback([]);},emit,
  domReady(){document.body=body;document.readyState='interactive';emit('DOMContentLoaded');},
  control(id,{disabled=false,outside=false,hidden=false}={}){const node=new Element('button');node.id=id;node.disabled=disabled;node.hidden=hidden;(outside?body:inspector).append(node);return node;},
  status(){const panel=new Element('p');panel.id='game-engine-status';panel.setAttribute('role','status');const button=new Element('button');button.textContent='Existing retry';panel.append(button);notice.insertAdjacentElement('afterend',panel);return{panel,button};},
  changeMotion(value){media.matches=value;for(const fn of mediaListeners)fn({matches:value});}
 };
}
const classNode=(f,name)=>f.all().find(node=>node.className===name);
for(const language of ['zh-Hant','ja']){
 const linked=fixture({hash:'#red-fleet',language,paths:true,dpr:2}),picks=[];
 const painting=classNode(linked,'cover-painting');
 assert.match(painting.src,/assets\/loading\/4k\/red-fleet\.webp$/);
 assert.match(classNode(fixture({hash:'#red-fleet',language,paths:true,dpr:1}),'cover-painting').src,/assets\/court\/red-cliffs\.webp$/);
 assert.match(classNode(linked,'loading-cover-scenario').textContent,/周瑜/);
 linked.window.GameLoadingCover.setScenarios([{id:'mainland208-10'}],(...pair)=>picks.push(pair));
 let firstTick;linked.window.setTimeout=(fn,ms)=>{assert.equal(ms,6000);firstTick=fn;};
 linked.control('begin');linked.mutate();linked.changeMotion(false);assert.equal(typeof firstTick,'function');
 painting.onerror();
 assert.match(painting.src,/assets\/loading\/red-fleet\.webp$/);
 linked.node('game-loading-start').onclick();
 linked.node('game-loading-start').onclick();
 assert.deepEqual(picks,[['mainland208-10','wu']]);
}

const initial=fixture(),cover=initial.node('game-loading-cover');
assert(cover&&!cover.hidden,'The first parsed page has a visible cover without waiting for any artwork');
assert.equal(cover.getAttribute('role'),'region');assert.equal(cover.getAttribute('aria-labelledby'),'game-loading-title');
assert.equal(cover.getAttribute('data-phase'),'manifest');assert.equal(classNode(initial,'loading-cover-subtitle').textContent,'大陸戰役');
assert(initial.node('game-loading-start').hidden);assert(initial.node('game-loading-start').disabled);
assert.equal(initial.inspector.getAttribute('inert'),'','The covered application cannot receive pointer or keyboard actions');
initial.node('game-loading-start').onclick();assert(!cover.hidden,'An early start cannot bypass initialization');
assert.equal(classNode(initial,'loading-cover-scenario').textContent,'184年起事前・張角傳道');
assert.equal(initial.node('game-loading-title').children.map(node=>node.textContent).join(''),'三國志Ⅱ');
assert(initial.all().filter(node=>node.tagName==='IMG').every(node=>node.alt===''&&node.getAttribute('aria-hidden')==='true'),'Decorative artwork does not compete with live boot status');
assert.equal(initial.timers.length,0,'No minimum duration, fake progress timer, or delayed dismissal is added');
assert.equal(initial.observers.length,1);assert(initial.observers[0].options.subtree);assert(initial.observers[0].options.childList);
assert.deepEqual([...initial.observers[0].options.attributeFilter],['disabled','hidden','class','href','viewBox']);
initial.window.GameLoadingCover.update({phase:'loading',receivedBytes:2048,runtimeReady:false});
let message=classNode(initial,'loading-cover-message');assert(message.textContent.includes('2.0 KiB'));assert(message.textContent.includes('不含執行環境'));assert(!message.textContent.includes('%'));
initial.window.GameLoadingCover.update({receivedBytes:Infinity});assert(message.textContent.includes('2.0 KiB'),'Invalid byte reports cannot invent progress');
initial.window.GameLoadingCover.update({ready:true});assert(!cover.hidden,'Worker readiness alone does not hide an unrendered application');
assert.equal(cover.getAttribute('data-phase'),'initializing');assert(message.textContent.includes('準備戰役畫面'));
initial.control('begin',{outside:true});initial.mutate();assert(!cover.hidden,'Unrelated controls outside the inspector cannot dismiss the cover');
const begin=initial.control('begin',{disabled:true});initial.mutate();assert(!cover.hidden,'A disabled primary control is not a usable opening');
begin.disabled=false;begin.hidden=true;initial.mutate();assert(!cover.hidden);begin.hidden=false;initial.mutate();assert(!cover.hidden);
assert.equal(cover.getAttribute('data-phase'),'ready');assert(!initial.node('game-loading-start').hidden);assert(!initial.node('game-loading-start').disabled);
assert.equal(initial.node('game-loading-start').textContent,'開始遊戲');assert.equal(initial.document.activeElement,initial.node('game-loading-start'));
initial.mutate();assert(!cover.hidden,'A fully loaded cover remains until the player starts');
initial.node('game-loading-start').onclick();assert(cover.hidden);assert.equal(initial.inspector.getAttribute('inert'),null);
assert.equal(cover.getAttribute('aria-hidden'),'true');assert(!initial.observers[0].connected);assert.equal(initial.mediaListeners.size,0);
initial.window.GameLoadingCover.update({failed:true,ready:false});assert(cover.hidden,'A later campaign error never restarts the initial cover');
assert.equal((initial.listeners.get('game-language-change')||[]).length,0);

for(const [options,size] of [[{width:3840},'4k/'],[{width:1920,dpr:2},'4k/'],[{width:3840,saveData:true},'']]){
 const screen=fixture(options);
 const slides=screen.all().filter(n=>n.className?.startsWith('cover-painting'));
 assert.deepEqual(slides.map(n=>n.src.split('/loading/')[1]),['history/'+size+'zhang-jiao.webp']);
}
const japanese=fixture({language:'ja',prefix:'/nested/game/'});assert.equal(japanese.node('game-loading-cover').getAttribute('lang'),'ja');
assert.equal(classNode(japanese,'loading-cover-subtitle').textContent,'大陸戦役');assert.equal(classNode(japanese,'loading-cover-scenario').textContent,'184年の蜂起前、張角の布教');
assert.equal(japanese.node('game-loading-cover').getAttribute('data-cover'),'river');
assert.equal(classNode(japanese,'cover-painting').src,'https://game.example/nested/game/assets/loading/history/zhang-jiao.webp');
japanese.node('cover-switch').onclick();
assert.equal(classNode(japanese,'loading-cover-art').src,'https://game.example/nested/game/assets/loading/cover.png','Early boot assets honor the actual project subpath before paths.js is ready');
for(const [kind,name,count] of [['rider','rider',1],['soldier','infantry',3]]){
 const figures=japanese.all().filter(node=>node.className==='loading-cover-figure loading-cover-'+kind);
 assert.equal(figures.length,count);
 for(const figure of figures){
  assert.equal(figure.children.length,1,'Each marching figure uses one clipped four-frame atlas');
  assert.equal(figure.children[0].className,'loading-cover-frame');
  assert.equal(figure.children[0].src,`https://game.example/nested/game/assets/loading/march-${name}-v2.png`);
 }
}
japanese.window.GameI18n={locale:'zh-Hant'};japanese.emit('game-language-change');assert.equal(classNode(japanese,'loading-cover-subtitle').textContent,'大陸戰役');
japanese.window.GameI18n.locale='ja';japanese.emit('game-language-change');japanese.window.GameLoadingCover.update({phase:'loading',receivedBytes:1024,runtimeReady:true});
assert(classNode(japanese,'loading-cover-message').textContent.includes('実行環境を除く'));assert(classNode(japanese,'loading-cover-message').textContent.includes('準備完了'));
const blocked=fixture({storageThrows:true,paths:true,prefix:'/nested/'});assert.equal(blocked.node('game-loading-cover').getAttribute('lang'),'zh-Hant');blocked.node('cover-switch').onclick();assert.equal(classNode(blocked,'loading-cover-art').src,'/nested/assets/loading/cover.png');

{
 const f=fixture({paths:true,prefix:'/nested/'}),api=f.window.GameLoadingCover;
 const timers=new Map(),pictures=[];
 f.window.setTimeout=(fn,delay)=>{timers.set(fn,delay);return fn;};
 f.window.clearTimeout=fn=>timers.delete(fn);
 const create=f.document.createElement;
 f.document.createElement=tag=>{const node=create(tag);if(tag==='img')pictures.push(node);return node;};
 function tick(delay){
  assert.equal(timers.size,1);const [[fn,ms]]=timers;
  assert.equal(ms,delay);timers.delete(fn);fn();
 }
 const early={id:'mainland184-02',title:'黃巾之亂'},late={id:'mainland211-07-tongguan',title:'潼關之戰'};
 for(const [opening,name] of [['184-02','zhang-jiao'],['184-02','changshe'],['184-02','guangzong'],['200-01','baima'],['207-09','longzhong'],['208-10','changban'],['215-08','xiaoyao'],['219-07','white-robes'],['221-07','yiling'],['227-02','eight-formations'],['234-02','wooden-ox'],['249-01','ganlu']]){
  const row={id:'mainland'+opening};
  const art=api.episodeArts(row).find(a=>a.key===name);
  assert.equal(art.url,'/nested/assets/loading/history/'+name+'.webp');
  assert.equal(art.large,'/nested/assets/loading/history/4k/'+name+'.webp');
  assert.equal(api.episodeArts({...row,main_scenario:{fictional:true}}).length,0);
 }
 assert.equal(api.episodeArts(early).length,7);
 const [envoys,fire]=api.episodeArts({id:'mainland221-07'});
 assert.deepEqual([envoys.key,envoys.when,envoys.faction],['record-201','222-02','wei']);
 assert.deepEqual([...envoys.title],['222年・西域通使與長史府復置','222年・西域との通交と長史府の再置']);
 assert.equal(fire.when,'222-06');
 assert.deepEqual([...fire.title],['222年・夷陵，陸遜火燒連營','222年・夷陵の戦い、陸遜の火計']);
 const imaginary={id:'mainland197-07',main_scenario:{fictional:true}};
 assert.equal(api.historicalArt(imaginary),'/nested/assets/loading/history/197-07.webp');
 assert.equal(api.historicalArt({...imaginary,id:'mainland299-01'}),null);
 assert.deepEqual([...api.openingArt(imaginary).title],['197年・假想・皇帝呂布','197年・仮想・皇帝呂布']);
 assert.equal(api.historicalArt({id:'mainland../184-02'}),null);
 assert.equal(api.historicalArt(late,true),'/nested/assets/loading/history/4k/211-07-tongguan.webp');
 api.setScenarios([late,imaginary,early,{id:'mainland207-09',title:'三顧茅廬'}]);f.changeMotion(false);assert.equal(pictures.length,0);
 tick(6000);assert.equal(pictures[0].src,'/nested/assets/loading/history/184-02.webp');
 pictures[0].onerror();tick(6000);
 for(const key of ['changshe','record-101','guangzong','record-003','record-102','record-004','winter-beacon','record-130']){
  const skipped=pictures.pop();
  assert(skipped.src.endsWith('/'+key+'.webp'));
  if(key==='winter-beacon'){
   assert(skipped.src.includes('/refined/'));
   skipped.onerror();
   assert.equal(skipped.src,'/nested/assets/loading/winter-beacon.webp');
  }
  skipped.onerror();tick(6000);
 }
 assert.equal(pictures[1].src,'/nested/assets/loading/history/207-09.webp');
 pictures[1].onerror();tick(6000);
 assert.equal(pictures[2].src,'/nested/assets/loading/history/longzhong.webp');
 const cover=f.node('game-loading-cover'),lookup=cover.querySelector.bind(cover);
 cover.querySelector=selector=>selector==='.history-slide'?null:lookup(selector);
 assert.deepEqual([...timers.values()],[15000],'Only a stalled-load watchdog while the next painting is still loading');
 pictures[2].onload();
 assert.deepEqual([...timers.values()],[6000],'A late image starts a new full six seconds after display');
 assert.equal(classNode(f,'loading-cover-scenario').textContent,'207年・隆中對');
 f.window.GameI18n={locale:'ja'};f.emit('game-language-change');
 assert.equal(classNode(f,'loading-cover-scenario').textContent,'207年・隆中対');
 for(const key of ['record-033','record-131','record-034','record-132']){
  tick(6000);const extra=pictures.pop();
  assert(extra.src.endsWith('/'+key+'.webp'));extra.onerror();
 }
 tick(6000);
 assert.equal(pictures[3].src,'/nested/assets/loading/history/211-07-tongguan.webp');
 f.changeMotion(true);pictures[3].onload();assert.equal(timers.size,1,'Reduced motion keeps a single six-second clock');
 assert.equal(classNode(f,'loading-cover-scenario').textContent,'207年・隆中対');
 f.changeMotion(false);tick(6000);
 f.node('cover-switch').onclick();pictures[4].onload();assert.equal(timers.size,0);
 f.node('cover-switch').onclick();assert.equal(timers.size,1);
 // Do not let a stalled or background download overwrite a newer frame.
 tick(6000);const slow=pictures.at(-1);
 tick(15000);tick(6000);const fresh=pictures.at(-1);
 assert.notEqual(slow.src,fresh.src);
 fresh.onload();const displayed=classNode(f,'loading-cover-scenario').textContent;
 slow.onload();assert.equal(classNode(f,'loading-cover-scenario').textContent,displayed);
 f.document.hidden=true;f.emit('visibilitychange');assert.equal(timers.size,0);
 f.document.hidden=false;f.emit('visibilitychange');assert.equal(timers.size,1);
 f.control('begin');f.mutate();f.node('game-loading-start').onclick();assert.equal(timers.size,0);
}

// Shuffle the actual selectable catalog and simulate a missing image at every step.
// Check that paintings stay inside their opening, regardless of depicted year.
{
 const f=fixture({paths:true,prefix:'/nested/'}),api=f.window.GameLoadingCover;
 const read=name=>JSON.parse(fs.readFileSync(path.join(__dirname,'../game/data/',name),'utf8'));
 const rows=['campaigns','supplements'].flatMap(group=>read(group+'/index.json').catalogs.map(name=>{
  const {id,title,main_scenario}=read(name);
  return {id,title,main_scenario};
 })).reverse();
 const order=rows.map(r=>r.id);
 const frames=[],queue=[];
 f.window.setTimeout=(fn,ms)=>{queue.push({fn,ms});return fn;};
 f.window.clearTimeout=fn=>{const i=queue.findIndex(t=>t.fn===fn);if(i>=0)queue.splice(i,1);};
 const create=f.document.createElement;
 f.document.createElement=tag=>{const element=create(tag);if(tag==='img')frames.push(element);return element;};
 api.setScenarios(rows);f.changeMotion(false);
 assert.deepEqual(rows.map(r=>r.id),order,'No reordering of the actual scenario menu');
 const timeline=fs.readFileSync(path.join(__dirname,'../docs/verification/map-510/timeline.tsv'),'utf8')
  .trim().split('\n').slice(1).map(line=>line.split('\t'));
 assert.equal(timeline.length,208);
 assert.equal(new Set(timeline.map(row=>row[1])).size,208);
 timeline.splice(timeline.findIndex(row=>row[1]==='yiling'),0,['mainland221-07','record-201','wei','201','history']);
 // The 188 petition now starts at court. Keep the archived Map 5.10 timeline intact.
 const petition=timeline.find(row=>row[1]==='record-004');
 assert.deepEqual(petition.slice(0,3),['mainland184-02','record-004','liu_yan']);
 petition[2]='han';
 const expected=timeline.slice(1).map(row=>row[1]);
 const sequence=api.gallery(rows);
 assert.deepEqual(Array.from(sequence,s=>s.large.split('/').at(-1)),timeline.map(r=>r[1]+'.webp'));
 for(const s of sequence)assert.match(s.large,/\/4k\//);
 for(const [i,key] of expected.entries()){
  assert.equal(queue.length,1);
  const {fn,ms}=queue.shift();
  assert.equal(ms,6000);
  fn();
  assert.equal(frames.length,i+1,'Only one preview requested at a time');
  const tiered=['river-dusk','spring-town','winter-beacon','red-fleet'].includes(key);
  assert.equal(frames[i].src,'/nested/assets/loading/'+(tiered?'refined/':'history/')+key+'.webp');
  if(tiered)frames[i].onerror();
  frames[i].onerror();
 }
 const cover=f.node('game-loading-cover'),lookup=cover.querySelector.bind(cover);
 cover.querySelector=selector=>selector==='.history-slide'?null:lookup(selector);
 queue.shift().fn();
 assert.equal(queue[0].ms,6000,'Return to the first painting before a new cycle');
 assert.equal(classNode(f,'loading-cover-scenario').textContent,'184年起事前・張角傳道');
 queue.shift().fn();
 assert.equal(frames.at(-1).src,frames[0].src);

 // Check the actual Start handler once per painting, including multiple
 // protagonists inside one gallery, against the playable opening rosters.
 const roster=['campaigns','supplements'].flatMap(group=>read(group+'/index.json').catalogs.map(read));
 // A chapter uses its opening lead, even when another general appears in
 // the adjacent painting. Verify against an independent dated roster.
 const chapters=require('../tools/map-507/cast.json');
 assert.equal(chapters.filter(row=>!row[4]).length,24);
 assert.equal(chapters.length,30);
 for(const [id,,lead,ruler,fictional] of chapters){
  assert.equal(api.scenarioLead(id),lead,id);
  const chapter=roster.find(r=>r.id===id);
  assert.equal(!!chapter.main_scenario.fictional,fictional);
  assert.equal(chapter.factions.find(r=>r.id===lead)?.captain,ruler,id);
 }
 assert.equal(api.scenarioLead('missing'),undefined);
 // Each title chapter stays contiguous. A scene's own year cannot move it
 // into another chapter, nor may an alternate split the historical sequence.
 const byChapter=[...chapters].sort((a,b)=>Number(a[4])-Number(b[4])||a[0].localeCompare(b[0]));
 assert.deepEqual(timeline.filter((r,i)=>!i||r[0]!==timeline[i-1][0]).map(r=>r[0]),byChapter.map(r=>r[0]));
 const choices=timeline.map(([id,key,lead])=>[id,lead]);
 assert.equal(choices.length,expected.length+1);
 for(const [index,[scenario,faction]] of choices.entries()){
  assert(roster.find(r=>r.id===scenario).factions.some(r=>r.id===faction),scenario+' '+faction);
  const page=fixture({language:index%2?'ja':'zh-Hant'}),calls=[];
  let tick,last;
  page.window.setTimeout=fn=>tick=fn;
  const createNode=page.document.createElement;
  page.document.createElement=tag=>{const node=createNode(tag);if(tag==='img')last=node;return node;};
  page.window.GameLoadingCover.setScenarios(rows,(...args)=>calls.push(args));
  page.control('begin');page.mutate();page.changeMotion(false);
  for(let i=0;i<index;i++){
   tick();assert(last.src.endsWith('/'+expected[i]+'.webp'));last.onload();
  }
  // A slow next download must neither select the next scene nor reopen the menu.
  if(index<expected.length)tick();
  assert.deepEqual(calls,[]);
  page.node('game-loading-start').onclick();
  if(index<expected.length)last.onload();
  page.node('game-loading-start').onclick();
  assert.deepEqual(calls,[[scenario,faction]],'Start on '+(expected[index-1]??'zhang-jiao'));
 }
 console.log(choices.length+' covers selected the expected playable factions exactly once');
}

const retried=fixture(),{panel,button}=retried.status(),oldParent=panel.parentNode,oldNext=panel.nextSibling;
let retryCount=0;button.onclick=()=>{retryCount++;retried.window.GameLoadingCover.update({phase:'manifest',failed:false,ready:false});};
retried.mutate();assert.equal(panel.getAttribute('inert'),'');
assert(retried.window.GameLoadingCover.attachStatus(panel));assert.equal(panel.parentNode,classNode(retried,'loading-cover-status-slot'));
assert.equal(panel.getAttribute('inert'),null,'An existing retry remains operable after moving inside the cover');
assert(classNode(retried,'loading-cover-message').hidden,'The existing live status remains the sole message while it is visible');
retried.window.GameLoadingCover.update({failed:true,canRetry:true});assert(!retried.node('game-loading-cover').hidden);assert.equal(retried.node('game-loading-cover').getAttribute('data-phase'),'failed');
assert.equal(panel.children[0],button,'Retry uses the existing button and handler, never a replacement request');button.onclick();assert.equal(retryCount,1);assert.equal(retried.node('game-loading-cover').getAttribute('data-phase'),'manifest');
panel.hidden=true;retried.window.GameLoadingCover.update({ready:true,canRetry:false});assert(!classNode(retried,'loading-cover-message').hidden,'The cover still explains the gap between Worker readiness and rendered controls');
retried.control('allocate');retried.mutate();assert(!retried.node('game-loading-cover').hidden);retried.node('game-loading-start').onclick();assert(retried.node('game-loading-cover').hidden);assert.equal(panel.parentNode,oldParent);assert.equal(panel.nextSibling,oldNext,'The live status returns to its original document position after starting');
assert.equal(retried.window.GameLoadingCover.attachStatus(panel),false,'A post-ready engine error stays in the document instead of moving into a hidden cover');
panel.hidden=false;assert(!retried.node('game-loading-cover').contains(panel));

const images=fixture({reduced:true,width:3840});assert.equal(images.node('game-loading-cover').getAttribute('data-motion'),'still');images.changeMotion(false);assert.equal(images.node('game-loading-cover').getAttribute('data-motion'),'animated');images.changeMotion(true);assert.equal(images.node('game-loading-cover').getAttribute('data-motion'),'still');
const firstArt=classNode(images,'cover-painting');
let stopped=false;
images.emit('error',{target:firstArt,stopPropagation(){stopped=true;}});
assert(stopped&&firstArt.src.endsWith('/loading/history/zhang-jiao.webp')&&!firstArt.hidden);
firstArt.onerror();const art=classNode(images,'loading-cover-art');images.emit('error',{target:art});assert(art.hidden);assert.equal(images.node('game-loading-cover').getAttribute('data-art-failed'),'true');
for(const img of images.all().filter(node=>node.tagName==='IMG'))images.emit('error',{target:img,stopPropagation(){}});images.control('begin');images.mutate();assert(!images.node('game-loading-cover').hidden);assert(!images.node('game-loading-start').disabled);images.node('game-loading-start').onclick();assert(images.node('game-loading-cover').hidden,'Even failure of every decoration never blocks the explicit start');
assert(/@media\s*\(prefers-reduced-motion\s*:\s*reduce\)/.test(css));assert(/\[data-motion=still\].*animation:none/.test(css));assert(/#game-loading-cover\[hidden\]\{display:none\}/.test(css));
assert(/image-rendering:pixelated/.test(css));assert(!/transition:.*(?:opacity|visibility)/.test(css),'Dismissal has no forced fade delay');

const deferred=fixture({loading:true});assert.equal(deferred.node('game-loading-cover'),null);deferred.window.GameLoadingCover.update({phase:'loading',receivedBytes:4096});const queuedStatus=deferred.status().panel;assert.equal(deferred.window.GameLoadingCover.attachStatus(queuedStatus),false);deferred.domReady();assert(deferred.node('game-loading-cover'));assert.equal(queuedStatus.parentNode,classNode(deferred,'loading-cover-status-slot'));assert.equal(deferred.node('game-loading-cover').getAttribute('data-phase'),'loading');
const resumed=fixture({loading:true});resumed.control('allocate');resumed.domReady();assert(!resumed.node('game-loading-cover').hidden);assert(!resumed.node('game-loading-start').disabled);resumed.node('game-loading-start').onclick();assert(resumed.node('game-loading-cover').hidden,'Native or already-rendered campaign pages use the same explicit start without a Worker-ready dependency');
const originallyInert=fixture({loading:true});originallyInert.inspector.setAttribute('inert','retained');originallyInert.control('begin');originallyInert.domReady();originallyInert.node('game-loading-start').onclick();assert.equal(originallyInert.inspector.getAttribute('inert'),'retained','Starting restores original inert attributes instead of removing pre-existing UI boundaries');
const nativeError=fixture(),nativePanel=nativeError.status().panel;
nativeError.window.GameLoadingCover.attachStatus(nativePanel);nativeError.notice.className='error';nativeError.notice.textContent='An existing native startup error';nativeError.mutate();
assert(nativeError.node('game-loading-cover').hidden,'A native first-render error remains reachable without usable campaign controls');assert.equal(nativeError.notice.textContent,'An existing native startup error');assert.equal(nativePanel.parentNode,nativeError.body);
const bootError=fixture();bootError.window.GameBrowserEngine={ready:false};bootError.notice.className='error';bootError.window.GameLoadingCover.update({failed:true,canRetry:true});bootError.mutate();assert(!bootError.node('game-loading-cover').hidden,'Pre-ready Worker failure retains the cover and its existing retry');
bootError.window.GameBrowserEngine.ready=true;bootError.mutate();assert(bootError.node('game-loading-cover').hidden,'A first-render error after engine readiness exposes the original error instead of blocking forever');
for(const name of ['rider','infantry']){
 const file=path.join(__dirname,'../game/assets/loading',`march-${name}-v2.png`),png=fs.readFileSync(file);
 assert.equal(png.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
 assert.equal(png.readUInt32BE(16),2048,'Four 512px frames retain the 4x 128px pixel base');assert.equal(png.readUInt32BE(20),512);
}
assert(fs.existsSync(path.join(__dirname,'../game/assets/loading/cover.png')),'The previous cover artwork remains preserved');
assert.equal(fs.readFileSync(path.join(__dirname,'../game/assets/loading/cover.png')).subarray(0,8).toString('hex'),'89504e470d0a1a0a');
async function musicChecks(){
 const settings={muted:false,bgmVolume:.35},status={supported:true,unlocked:false,playing:false,coverActive:false},calls=[];
 const player={getSettings:()=>({...settings}),getStatus:()=>({...status}),setCoverActive(value){status.coverActive=value;calls.push(['cover',value]);},
  unlock(){status.unlocked=true;status.playing=!settings.muted&&settings.bgmVolume>0;calls.push(['unlock']);return Promise.resolve(true);},
  configure(value){Object.assign(settings,value);status.playing=status.unlocked&&!settings.muted&&settings.bgmVolume>0;calls.push(['configure',value]);},play(value){calls.push(['play',value]);}
 };
 const music=fixture({audio:player}),sound=music.node('game-loading-sound'),start=music.node('game-loading-start');
 assert(status.coverActive);assert.equal(sound.textContent,'播放音樂');assert.equal(sound.getAttribute('aria-pressed'),'false');
 music.emit('pointerdown',{target:sound,isTrusted:true});assert(!status.unlocked,'The music toggle owns its intent before other shared gesture listeners unlock');
 // The app's real capture listener may finish before click; the button must
 // still carry out its displayed "play" intent rather than toggling off.
 await player.unlock();sound.onclick();await Promise.resolve();assert(!settings.muted);assert(status.playing);assert.equal(sound.getAttribute('aria-pressed'),'true');
 sound.onclick();assert(settings.muted);assert(!status.playing);assert.equal(sound.textContent,'音樂：關');
 music.emit('pointerdown',{target:classNode(music,'cover-painting'),isTrusted:true});await Promise.resolve();assert(settings.muted,'Other cover gestures never override a saved mute preference');
 player.configure({bgmVolume:0});sound.onclick();await Promise.resolve();assert(!settings.muted);assert.equal(settings.bgmVolume,.35);assert(status.playing);
 music.control('begin');music.mutate();assert(!music.node('game-loading-cover').hidden);music.window.GameI18n={locale:'ja'};music.emit('game-language-change');assert.equal(start.textContent,'ゲーム開始');assert.equal(sound.textContent,'音楽：入');
 start.onclick();await Promise.resolve();assert(!status.coverActive);assert(calls.some(row=>row[0]==='play'&&row[1]==='confirm'));assert.equal((music.listeners.get('pointerdown')||[]).length,0);assert.equal((music.listeners.get('keydown')||[]).length,0);
 status.unlocked=false;status.playing=false;
 const direct=fixture({audio:player}),directStart=direct.node('game-loading-start'),note=classNode(direct,'loading-cover-audio-note');direct.control('begin');direct.mutate();
 let entered=false;direct.window.GameLoadingCover.whenEntered().then(()=>{entered=true;});await Promise.resolve();assert(!entered,'Startup dialogs can wait without covering or bypassing the title screen');
 const callsBefore=calls.length,textBefore=note.textContent;
 direct.emit('pointerdown',{target:directStart,isTrusted:true});await Promise.resolve();assert.equal(calls.length,callsBefore);assert.equal(note.textContent,textBefore,'First-touch Start must not move when the audio hint changes before pointerup');
 const retryPanel=direct.status();direct.window.GameLoadingCover.attachStatus(retryPanel.panel);direct.emit('pointerdown',{target:retryPanel.button,isTrusted:true});await Promise.resolve();assert.equal(calls.length,callsBefore,'The existing retry button is also protected from pointerdown layout changes');
 directStart.onclick();await Promise.resolve();assert(direct.node('game-loading-cover').hidden);assert(entered,'Deferred startup dialogs resume after the cover is dismissed');assert(status.unlocked,'Start still unlocks the shared audio once the click finishes');
 console.log('loading cover: explicit bilingual start, inert application, truthful progress, shared title music and mute, retained retry/errors, pixel artwork and reduced motion passed');
}
musicChecks().catch(error=>{console.error(error);process.exitCode=1;});
