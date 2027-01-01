'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const scripts=['paths.js','save-transfer.js','browser-engine.js'].map(name=>fs.readFileSync(require('node:path').join(__dirname,'../game',name),'utf8'));
function fixture(prefix='/Three-Kingdoms2-King-mainland/',{paths=true,workerHash}={}){
 const requests=[],workers=[],timers=[],nodes=new Map(),events=[],listeners=new Map();
 function element(tag='p'){
  const node={tagName:tag.toUpperCase(),textContent:'',hidden:false,disabled:false,attributes:{},style:{},children:[],classList:{toggle(){}},setAttribute(name,value){this.attributes[name]=value;},append(...children){this.children.push(...children);},insertAdjacentElement(where,value){nodes.set(value.id,value);}};return node;
 }
 const node=element();nodes.set('notice',node);
 const document={currentScript:{src:'https://game.example'+prefix+'paths.js',dataset:{workerSha256:workerHash}},readyState:'complete',querySelector:selector=>nodes.get(selector.slice(1)),createElement:element,addEventListener(type,fn){if(!listeners.has(type))listeners.set(type,[]);listeners.get(type).push(fn);},dispatchEvent(event){events.push(event.type);for(const fn of listeners.get(event.type)||[])fn(event);}};
 class Worker{
  constructor(url,options){this.url=String(url);this.options=options;this.messages=[];workers.push(this);}
  postMessage(message){this.messages.push(message);}
  terminate(){this.stopped=true;}
  respond(message){this.onmessage({data:message});}
 }
 const window={document,Worker,fetch:(...args)=>{requests.push(args);return Promise.resolve(new Response('{}'));}};
 const context={window,document,Worker,URL,Response,AbortController,TextEncoder,CustomEvent:class{constructor(type){this.type=type;}},setTimeout:(fn,ms)=>{const timer={fn,ms};timers.push(timer);return timer;},clearTimeout:timer=>{if(timer)timer.cancelled=true;},console};
 vm.createContext(context);for(const script of paths?scripts:scripts.slice(1))vm.runInContext(script,context);
 return{window,requests,worker:workers[0],workers,timers,node,nodes,events,document};
}
const build='b'.repeat(40), observerTurn=164;
const observerHello={type:'ready',build_commit:build,shared_scenarios:true};
const observeBody=JSON.stringify({kind:'observe_turn',payload:{},revision:166});
const observeSettings={method:'POST',body:observeBody,tk2ViewCache:'original-cache',tk2ObserverTurn:observerTurn};
function reply(worker,status,body){
 const message=worker.messages.at(-1);
 worker.respond({type:'response',id:message.id,status,body});
}
async function waitFor(check){
 for(let step=0;step<40;step++){
  const value=check();
  if(value)return value;
  await new Promise(setImmediate);
 }
 assert.fail('expected the next Worker operation');
}
function observerView(turn,phase,revision){
 const game={player:'observer',turn,phase};
 return JSON.stringify({transport:'tk2-view-v1',view:{revision,game}});
}
async function exerciseObserverRecovery({savedTurn=observerTurn,phase='city',mode='success'}={}){
 const e=fixture();
 e.worker.respond(observerHello);
 const pending=e.window.fetch('/api/command',observeSettings);
 assert.equal(e.worker.messages.at(-1).body,observeBody);
 const failure='{"error":"observer failed"}';
 reply(e.worker,500,failure);
 await waitFor(()=>e.worker.messages.length===2);
 assert.equal(e.worker.messages.at(-1).path,'/api/save?compact=1');
 await assert.rejects(e.window.fetch('/api/state'),/操作中/);
 if(mode==='timeout'){
  e.timers.at(-1).fn();
  assert.equal(await(await pending).text(),failure);
  assert(!e.worker.stopped);
  const read=e.window.fetch('/api/state');
  reply(e.worker,200,'{}');
  assert.equal((await read).status,200,'a timed-out export does not block future requests');
  return;
 }

 const rawSave='{"version":3,"state":{"player":"observer","turn":'+savedTurn
  +',"phase":"'+phase+'"},"legacy_number":315.0}';
 reply(e.worker,200,rawSave);
 const candidate=await waitFor(()=>e.workers[1]);
 assert(!e.worker.stopped,'the old Worker is retained while verification runs');
 candidate.respond(mode==='version' ? {...observerHello,build_commit:'c'.repeat(40)} : observerHello);
 if(mode==='version'){
  assert.equal(await(await pending).text(),failure);
  assert(candidate.stopped);
  assert(!e.worker.stopped);
  assert.equal(candidate.messages.length,0,'a different build never receives the save');
  return;
 }

 const load=await waitFor(()=>candidate.messages[0]);
 assert.equal(load.path,'/api/load');
 assert.equal(load.body,'{"save":'+rawSave+',"revision":0}','raw save spelling survives recovery');
 assert.equal(load.view_cache,observeSettings.tk2ViewCache);
 const needsAdvance=savedTurn===observerTurn&&phase==='city';
 const restored=observerView(savedTurn,phase,1);
 reply(candidate,200,restored);
 let accepted=restored;
 if(needsAdvance){
  const retry=await waitFor(()=>candidate.messages[1]);
  assert.equal(retry.path,'/api/command');
  assert.equal(retry.view_cache,observeSettings.tk2ViewCache);
  assert.deepEqual(JSON.parse(retry.body),{kind:'observe_turn',payload:{},revision:1});
  if(mode==='retry-failed'){
   reply(candidate,500,'{"error":"replacement failed"}');
   assert.equal(await(await pending).text(),failure);
   assert(candidate.stopped);
   assert(!e.worker.stopped);
   return;
  }
  accepted=observerView(observerTurn+1,'city',2);
  reply(candidate,200,accepted);
 }
 assert.equal(await(await pending).text(),accepted);
 assert.equal(candidate.messages.filter(row=>row.path==='/api/command').length,
  needsAdvance?1:0,'a turn already settled by the original Worker is not replayed');
 assert(e.worker.stopped);
 assert(!candidate.stopped);
 assert.equal(e.requests.length,0,'recovery snapshot remains inside the browser');
 const read=e.window.fetch('/api/state');
 assert.equal(candidate.messages.at(-1).path,'/api/state');
 reply(candidate,200,accepted);
 assert.equal((await read).status,200);
}
async function exerciseAIRecovery(phase,mode='ok'){
 const e=fixture(),ai={turn:55,player:'yuan_shao',seed:2026,campaign:'guandu'};
 const cmd={kind:'ai',payload:{turn:55},revision:45};
 const settings={method:'POST',body:JSON.stringify(cmd),tk2ViewCache:'active',tk2AiTurn:ai};
 const checkpoint={player:ai.player,seed:ai.seed,extension:{campaign_id:ai.campaign},phase,turn:phase==='arrivals'?56:55};
 e.worker.respond(observerHello);
 const result=e.window.fetch('/api/command',settings);
 reply(e.worker,500,'{"error":"AI failure"}');
 await waitFor(()=>e.worker.messages.length===2);
 if(mode==='foreign')checkpoint.player='cao_cao';
 if(mode==='different-save')checkpoint.extension.campaign_id='other';
 reply(e.worker,200,JSON.stringify({state:checkpoint}));
 if(['foreign','different-save'].includes(mode)){
  assert.equal((await result).status,500);
  assert.equal(e.workers.length,1);
  assert(!e.worker.stopped);
  return;
 }
 const replacement=await waitFor(()=>e.workers[1]);
 replacement.respond(observerHello);
 const load=await waitFor(()=>replacement.messages[0]);
 assert.equal(load.path,'/api/load');
 const outcome={...checkpoint,phase:'arrivals',turn:56};
 reply(replacement,200,JSON.stringify({view:{revision:1,game:checkpoint}}));
 if(phase==='ai'){
  const retry=await waitFor(()=>replacement.messages[1]);
  assert.deepEqual(JSON.parse(retry.body),{...cmd,revision:1});
  if(mode==='twice')reply(replacement,500,'{}');
  else reply(replacement,200,JSON.stringify({revision:2,game:mode==='stuck'?checkpoint:outcome}));
 }
 const response=await result;
 assert.equal(replacement.messages.length,phase==='ai'?2:1);
 assert.equal(e.workers.length,2);
 assert.equal(e.requests.length,0);
 if(mode==='ok'){
  assert.equal(response.status,200);
  const data=await response.json();
  assert.deepEqual((data.view??data).game,phase==='ai'?outcome:checkpoint);
  assert(e.worker.stopped&&!replacement.stopped);
 }else{
  assert.equal(response.status,500);
  assert(replacement.stopped&&!e.worker.stopped);
 }
}
(async()=>{
 for(const phase of ['ai','battle','arrivals'])await exerciseAIRecovery(phase);
 for(const mode of ['foreign','different-save','twice','stuck'])await exerciseAIRecovery('ai',mode);
 const versioned=fixture('/nested-game/',{workerHash:'a'.repeat(64)});
 assert.equal(new URL(versioned.worker.url).searchParams.get('v'),'a'.repeat(64),'the actual worker source version separates cached entry points');
 versioned.worker.respond({type:'ready',build_commit:'b'.repeat(40),shared_scenarios:true});
 assert.equal(versioned.window.GameBrowserEngine.sharedScenarios,true);
 assert.equal(versioned.window.GameBrowserEngine.version,'b'.repeat(40),'display version comes from the loaded Worker manifest');
 assert.equal(versioned.requests.length,0,'no later build.json request can relabel an already running campaign');
 const invalidVersion=fixture('/');invalidVersion.worker.respond({type:'ready',build_commit:'<script>'});
 assert.equal(invalidVersion.window.GameBrowserEngine.version,'');
 assert.equal(invalidVersion.window.GameBrowserEngine.sharedScenarios,false,'An older Worker uses the legacy tokens');
 for(const prefix of ['/nested-game/','/']){
  const fallback=fixture(prefix,{paths:false});
  await fallback.window.fetch('/locales/zh-hant.json');
  assert.equal(fallback.requests[0][0],prefix+'locales/zh-hant.json','Missing optional path helper still loads language data under the project prefix');
  await fallback.window.fetch(fallback.window.GamePaths.asset('/config/battlefield-city-bindings.json'));
  assert.equal(fallback.requests[1][0],prefix+'config/battlefield-city-bindings.json','The fallback resolves the city battlefield registry under the same prefix');
  assert(Object.isFrozen(fallback.window.GamePaths));
  for(const path of ['https://auth.example/token','/config/cloud-save-public.json','/another-project/file'])assert.equal(fallback.window.GamePaths.asset(path),path);
 }
 const e=fixture();assert.equal(e.worker.url,'https://game.example/Three-Kingdoms2-King-mainland/browser-engine-worker.js');assert.equal(e.worker.options.type,'module');
 assert.equal(e.window.GamePaths.asset('/assets/map.png'),'/Three-Kingdoms2-King-mainland/assets/map.png');
 assert.equal(e.window.GamePaths.asset('/config/duel-appearances.json'),'/Three-Kingdoms2-King-mainland/config/duel-appearances.json');
 assert.equal(e.window.GamePaths.asset('/config/battlefield-city-bindings.json'),'/Three-Kingdoms2-King-mainland/config/battlefield-city-bindings.json');
 assert.equal(e.window.GamePaths.asset('/config/cloud-save-public.json'),'/config/cloud-save-public.json','Private configuration paths are never remapped');
 for(const path of ['https://auth.example/token','//other.example/file','#sprite','/another-project/file'])assert.equal(e.window.GamePaths.asset(path),path);
 await e.window.fetch('/assets/portraits/index.json');assert.equal(e.requests[0][0],'/Three-Kingdoms2-King-mainland/assets/portraits/index.json');
 await e.window.fetch('https://auth.example/token',{method:'POST',body:'private-auth-request'});assert.equal(e.requests[1][0],'https://auth.example/token');
 await e.window.fetch('/api/cloud-config');assert.equal(String(e.requests[2][0]),'https://game.example/Three-Kingdoms2-King-mainland/cloud-config.json');
 const count=e.requests.length,pending=e.window.fetch('/api/state');assert.equal(e.requests.length,count,'Game state is never sent to a public shared server');
 const request=e.worker.messages.at(-1);assert.equal(request.method,'GET');assert.equal(request.body,null);assert(!Object.hasOwn(request,'view_cache'),'legacy callers do not opt into compact transport');
 e.worker.respond({type:'response',id:request.id,status:200,body:'{"revision":4,"game":null}'});const response=await pending;assert.equal((await response.json()).revision,4);
 const raw='{ "kind": "allocate", "payload": {"troops":999}, "revision":4 }',command=e.window.fetch('/api/command',{method:'POST',body:raw});assert.equal(e.worker.messages.at(-1).body,raw,'JSON text is not rewritten before the Python boundary');
 e.worker.respond({type:'response',id:e.worker.messages.at(-1).id,status:409,body:'{"error":"stale revision"}'});assert.equal((await command).status,409);
 const firstCompact=e.window.fetch('/api/state',{tk2ViewCache:''}),firstCompactMessage=e.worker.messages.at(-1);
 assert.equal(firstCompactMessage.view_cache,'','an explicit empty token negotiates the first compact response');
 const compactBody='{ "revision": 4, "view_cache": {"token":"catalog-token-1","catalog":{}} }';
 e.worker.respond({type:'response',id:firstCompactMessage.id,status:200,body:compactBody});assert.equal(await(await firstCompact).text(),compactBody,'adapter preserves the Worker response JSON bytes');
 const nextCompact=e.window.fetch('/api/command',{method:'POST',body:raw,tk2ViewCache:'catalog-token-1'}),nextCompactMessage=e.worker.messages.at(-1);
 assert.equal(nextCompactMessage.view_cache,'catalog-token-1');assert.equal(nextCompactMessage.body,raw,'cache negotiation never rewrites mutating JSON');
 e.worker.respond({type:'response',id:nextCompactMessage.id,status:200,body:'{}'});await nextCompact;
 for(const settings of [{},{tk2ViewCache:null},{tk2ViewCache:42},{tk2ViewCache:false}]){
  const legacy=e.window.fetch('/api/state',settings),message=e.worker.messages.at(-1);assert(!Object.hasOwn(message,'view_cache'),'cache metadata requires an explicit string option on each request');
  e.worker.respond({type:'response',id:message.id,status:200,body:'{}'});await legacy;
 }

 const panel=e.nodes.get('game-engine-status'),[label,retry]=panel.children;
 assert(label.textContent.includes('版本清單'));assert(retry.hidden);
 e.worker.respond({type:'progress',phase:'loading',receivedBytes:2048,runtimeReady:false});assert(label.textContent.includes('2.0 KiB'));assert(label.textContent.includes('不含執行環境'));assert(!label.textContent.includes('%'),'unknown Pyodide download progress never invents percentages');
 e.window.GameI18n={locale:'ja'};e.document.dispatchEvent({type:'game-language-change'});assert(label.textContent.includes('実行環境'));assert(label.textContent.includes('実行環境を除く'));assert.equal(retry.textContent,'読み込みを再試行');
 e.worker.respond({type:'ready'});await e.window.GameBrowserEngine.whenReady();assert(e.window.GameBrowserEngine.ready);assert(panel.hidden);assert(e.events.includes('game-engine-ready'));
 assert.equal(e.window.GameBrowserEngine.retry(),false,'A running campaign is never replaced by a retry');
 const failed=fixture('/'),waiting=failed.window.fetch('/api/state'),write=failed.window.fetch('/api/command',{method:'POST',body:raw}),boot=failed.window.GameBrowserEngine.whenReady();
 failed.worker.respond({type:'fatal'});await Promise.all([assert.rejects(waiting),assert.rejects(write),assert.rejects(boot)]);assert(failed.worker.stopped);await assert.rejects(failed.window.fetch('/api/state'));
 const failurePanel=failed.nodes.get('game-engine-status');assert.equal(failed.window.GameBrowserEngine.canRetry,true);assert(!failurePanel.children[1].hidden);
 failed.node.textContent='app.js failure notice';assert(failurePanel.children[0].textContent.includes('載入失敗'),'app notices cannot remove the retry surface');
 failurePanel.children[1].onclick();assert.equal(failed.workers.length,2);assert.equal(failed.workers[1].messages.length,0,'Neither reads nor mutating commands are silently replayed');assert.equal(failed.window.GameBrowserEngine.failed,false);assert(failurePanel.children[1].hidden);
 failed.worker.respond({type:'ready'});assert(!failed.window.GameBrowserEngine.ready,'Messages from a terminated boot are ignored');
 failed.workers[1].respond({type:'ready'});await failed.window.GameBrowserEngine.whenReady();assert(failed.window.GameBrowserEngine.ready);
 failed.workers[1].onerror();assert.equal(failed.window.GameBrowserEngine.canRetry,false);assert(failurePanel.children[1].hidden);assert.equal(failed.window.GameBrowserEngine.retry(),false);assert.equal(failed.workers.length,2,'An error after ready cannot destroy and replace a campaign');await assert.rejects(failed.window.GameBrowserEngine.whenReady());
 const timeout=fixture();timeout.timers[0].fn();assert(timeout.window.GameBrowserEngine.failed);assert.equal(timeout.window.GameBrowserEngine.canRetry,true);assert.equal(timeout.timers[0].ms,180000);
 await exerciseObserverRecovery();
 await exerciseObserverRecovery({savedTurn:observerTurn+1});
 await exerciseObserverRecovery({phase:'finished'});
 await exerciseObserverRecovery({mode:'version'});
 await exerciseObserverRecovery({mode:'retry-failed'});
 await exerciseObserverRecovery({mode:'timeout'});
 const playerFailure=fixture();
 playerFailure.worker.respond(observerHello);
 const playerCommand=playerFailure.window.fetch('/api/command',{method:'POST',body:raw});
 reply(playerFailure.worker,500,'{"error":"player operation failed"}');
 assert.equal((await playerCommand).status,500);
 assert.equal(playerFailure.workers.length,1,'ordinary commands are not replayed');
 const isolated=fixture();assert.equal(isolated.worker.messages.length,0,'Each window owns a separate campaign Worker');
 console.log('Browser client: prefix/Auth/raw JSON and opt-in compact-token contracts, real-byte bilingual boot feedback, bounded boot, explicit pre-ready retry, stale-worker isolation and guarded observer and player AI recovery passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
