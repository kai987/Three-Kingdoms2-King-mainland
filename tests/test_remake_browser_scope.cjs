/* Pure Node coverage of scope selection; no optional Playwright dependency. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),{spawnSync}=require('node:child_process');
const scopes=require('../tools/browser-tests/scope.cjs');
const source=scopes.acceptanceSource(),known=scopes.knownScenarioIds();
const directory=fs.mkdtempSync(path.join(os.tmpdir(),'tk2-browser-scope-'));
const plan=(groups,scenario_ids=[],extra={})=>({full:false,mode:'scoped',groups,scenario_ids,...extra});
let count=0;
function load(value,options={}){
 const file=path.join(directory,'plan-'+(++count)+'.json');fs.writeFileSync(file,JSON.stringify(value));
 return scopes.loadBrowserScope({planPath:file,...options});
}
try{
 // The final aggregator runs outside the full checkout used by the shards.
 // Rebuild its scenario list with only the indexes declared by that job.
 const root=path.resolve(__dirname,'..');
 const workflow=fs.readFileSync(path.join(root,'.github/workflows/web-checks.yml'),'utf8');
 const sparse=workflow.match(/FULL_GATE_SPARSE_PATHS: \|\n((?: +\/[^\n]+\n)+)/);
 assert(sparse,'The full gate must declare its browser inputs');
 for(const entry of sparse[1].trim().split(/\s+/)){
  if(!entry.startsWith('/game/data/')||!entry.endsWith('/index.json'))continue;
  const target=path.join(directory,entry);
  fs.mkdirSync(path.dirname(target),{recursive:true});
  fs.copyFileSync(path.join(root,entry),target);
 }
 assert.deepEqual(scopes.knownScenarioIds(directory),known,'The gate must see every scenario tested in the browser');
 const full=scopes.loadBrowserScope({planPath:''});
 assert.equal(full.full,true);assert.equal(full.selectedCases.length,86);
 for(const group of ['map','save','scenarios']){
  for(const scenario of ['mainland190-01','mainland208-10'])
   assert.equal(load(plan([group],[scenario])).selectedCases.filter(row=>row.id==='world-campaign').length,1);
  assert(!load(plan([group],['mainland184-02'])).selectedCases.some(row=>row.id==='world-campaign'));
 }
 assert.deepEqual(new Set(scopes.readCaseTitles(source)),new Set(scopes.CASE_REGISTRY.cases.map(row=>row.title)));
 const union=new Set();
 for(const group of scopes.CANONICAL_GROUPS){
  const selection=load(plan([group]));assert(selection.selectedCases.length>0,group+' must retain its registered coverage');
  for(const row of selection.selectedCases)union.add(row.id);
 }
 assert.deepEqual(union,new Set(full.selectedCases.map(row=>row.id)),'The canonical groups cover the same complete suite as full mode');
 assert.deepEqual(load(plan([...scopes.CANONICAL_GROUPS])).selectedCases.map(row=>row.id),full.selectedCases.map(row=>row.id),'A shared app change requesting all groups retains every full-suite case');
 for(const group of ['map','economy','logistics','save']){
  const selected=load(plan([group],['mainland190-01'])).selectedCases;
  for(const id of ['quake-aftershocks','quake-damage','quake-tsunami','map-military','map-realms','map-topics','map-disasters','map-disaster-detail','map-disaster-lake','map-field-response','map-regional-hazards'])assert(selected.some(row=>row.id===id));
 }
 for(const group of ['map','save'])assert(load(plan([group],['mainland190-01'])).selectedCases.some(row=>row.id==='island-earthquake'));
 for(const group of ['map','logistics'])assert(load(plan([group],['mainland190-01'])).selectedCases.some(row=>row.id==='vietnam-earthquake'));
 for(const id of ['mainland194-06','mainland208-10','mainland217-07'])
  assert(load(plan(['map'],[id])).selectedCases.some(row=>row.id==='map-disaster-chronicle'));
 for(const group of ['map','economy','save'])assert(load(plan([group],['mainland194-06'])).selectedCases.some(row=>row.id==='map-crop-failure'));
 for(const group of ['map','economy','logistics','save'])
  for(const id of ['map-grain','disaster-refugees'])
   assert(load(plan([group],['mainland208-10'])).selectedCases.some(row=>row.id===id));
 for(const group of ['map','economy','logistics','save'])
  assert(load(plan([group],['mainland217-07'])).selectedCases.some(row=>row.id==='map-people'));
 const portraits=load(plan(['portraits']));
 assert.deepEqual(portraits.selectedCases.map(row=>row.id),[...scopes.OPENING_CASES,'person-encyclopedia']);
 const portraitOpenings=scopes.OPENING_CASES.flatMap(id=>scopes.selectOpeningScenarioIds(known,portraits,id));
 assert.deepEqual([...portraitOpenings].sort(),[...known].sort());
 const eventScenes=load(plan(['event-scenes']));
 assert.deepEqual(eventScenes.selectedCases.map(row=>row.id),
  ['disaster-linked-weather','map-harvest-scenes','map-disaster-chronicle','drought','event-backdrop-decoding','dong-zhuo-relocation','liu-bei-three-visits']);
 const boot=load(plan(['boot'])),audio=load(plan(['audio']));
 const audioExpected=['title-cover','recovery-title','dialogs-save','boot-retry'],expected=[...audioExpected,'first-session-guide'];
 assert.deepEqual(boot.selectedCases.map(row=>row.id),expected);assert.deepEqual(audio.selectedCases.map(row=>row.id),audioExpected);
 for(const group of ['economy','logistics'])assert(load(plan([group],['mainland208-10'])).selectedCases.some(row=>row.id==='logistics-v21-overview'));
 for(const group of ['economy','logistics','battle','save'])assert(load(plan([group],['mainland217-07'])).selectedCases.some(row=>row.id==='city-development-and-battle-grain'));
 for(const group of ['map','battle'])for(const scenario of ['mainland188-06','mainland235-01']){
  assert(load(plan([group],[scenario])).selectedCases.some(row=>row.id==='map-march-preview'));
 }
 for(const group of ['battle','map','people','save'])assert(load(plan([group],['mainland208-10'])).selectedCases.some(row=>row.id==='general-tactic-gate'),'General tactic forecasts retain actual distance/tier acceptance in '+group);
 for(const group of ['logistics','map','save'])assert(load(plan([group],['mainland227-02'])).selectedCases.some(row=>row.id==='transport-infrastructure'));
 const battle=new Set(load(plan(['battle'])).selectedCases.map(row=>row.id));
 assert(boot.selectedCases.every(row=>!battle.has(row.id)),'Boot and audio changes never pull unrelated battle acceptance');
 const soldierMedia=load(plan(['boot','battle','cloud']));
 const soldierIds=new Set(soldierMedia.selectedCases.map(row=>row.id));
 for(const id of [...expected,'battle-layout','battle-movement','soldier-orders','soldier-field-frames','soldier-castle-frames','battle-siege']){
  assert(soldierIds.has(id),'Soldier animation media retains real boot, field and castle coverage: '+id);
 }
 for(const id of [...scopes.OPENING_CASES,'person-encyclopedia','recruitment','ruler-succession-display']){
  assert(!soldierIds.has(id),'Soldier animation media excludes unrelated opening and people loops: '+id);
 }
 for(const id of ['soldier-orders','soldier-field-frames','soldier-castle-frames','battle-siege']){
  const row=full.selectedCases.find(row=>row.id===id);
  assert(soldierMedia.grep.test('desktop-chromium browser_ui.spec.mjs '+row.title));
  assert(soldierMedia.grep.test('touch-chromium browser_ui.spec.mjs '+row.title));
 }
 for(const group of ['economy','people','logistics','save'])assert(load(plan([group],['mainland217-07'])).selectedCases.some(row=>row.id==='command-books'));
 for(const group of ['battle','map','save'])assert(load(plan([group],['mainland208-10'])).selectedCases.some(row=>row.id==='battle-movement'));
 assert(battle.has('battle-layout'),'Battle changes exercise the real battlefield controls');
 for(const group of ['map','save'])assert(load(plan([group],['mainland208-10'])).selectedCases.some(row=>row.id==='battle-layout'));
 assert(!load(plan(['battle'],['mainland217-07'])).selectedCases.some(row=>row.id==='battle-layout'),'The fixed natural battle does not broaden unrelated scenario-local checks');
 for(const group of ['people','map','save'])assert(load(plan([group],['mainland217-07'])).selectedCases.some(row=>row.id==='ruler-succession-display'));
 for(const row of full.selectedCases){
  assert(full.grep.test('desktop-chromium browser_ui.spec.mjs '+row.title));
  assert.equal(boot.grep.test('touch-chromium browser_ui.spec.mjs '+row.title),expected.includes(row.id));
 }
 const local=load(plan(['scenarios'],['mainland184-02'],{schema:'shared-plan',head:'opaque-provenance',web:{enabled:true}}));
 assert.deepEqual(local.selectedCases.map(row=>row.id),['transport-coordination','observer-speed','opening-catalog-first','first-session-guide']);
 assert.deepEqual(scopes.selectScenarioIds(known,local),['mainland184-02'],'A local scenario plan cannot silently expand the deep opening loop to all 30');
 assert.deepEqual(scopes.selectScenarioIds(known,full),known);
 const historical=load(plan(['scenarios'],['mainland188-06']));
 assert.deepEqual(historical.selectedCases.map(row=>row.id),['han-sui-shu','opening-catalog-first']);
 assert.deepEqual(scopes.selectScenarioIds(known,historical),['mainland188-06']);
 for(const group of ['people','scenarios'])assert(load(plan([group],['mainland190-01'])).selectedCases.some(row=>row.id==='dong-zhuo-relocation'));
 assert(!historical.selectedCases.some(row=>row.id==='dong-zhuo-relocation'));
 const openingBatches=scopes.OPENING_CASES.map(id=>scopes.selectOpeningScenarioIds(known,full,id));
 assert.deepEqual(openingBatches.map(batch=>batch.length),[18,12]);
 assert.deepEqual([...openingBatches.flat()].sort(),[...known].sort());
 assert.deepEqual(scopes.selectOpeningScenarioIds(known,local,'opening-catalog-first'),['mainland184-02']);
 assert.throws(()=>scopes.selectOpeningScenarioIds(known,local,'opening-catalog-second'),/outside the selected test scope/);
 const mixed=load(plan(['scenarios'],['mainland184-02','mainland263-05']));
 assert.deepEqual(scopes.OPENING_CASES.map(id=>scopes.selectOpeningScenarioIds(known,mixed,id)),[['mainland184-02'],['mainland263-05']]);
 assert.throws(()=>scopes.selectOpeningScenarioIds(known.filter(id=>id!=='mainland263-05'),local,'opening-catalog-first'),/real opening menu differs/);
 const duplicateBatch=JSON.parse(JSON.stringify(scopes.CASE_REGISTRY));
 const [first,second]=scopes.OPENING_CASES.map(id=>duplicateBatch.cases.find(row=>row.id===id));
 second.scenario_ids[0]=first.scenario_ids[0];
 assert.throws(()=>load(plan(['boot']),{registry:duplicateBatch}),/opening batch scenarios must be a nonempty unique string array/);
 second.scenario_ids.shift();
 assert.throws(()=>load(plan(['boot']),{registry:duplicateBatch}),/cover every canonical scenario/);
 assert.throws(()=>scopes.selectScenarioIds(known.filter(id=>id!=='mainland184-02'),local),/absent from the real menu/);
 assert.throws(()=>load(plan(['not-a-group'])),/unknown groups/);
 assert.throws(()=>load(plan(['scenarios'],['mainland999-01'])),/unknown scenario_ids/);
 assert.throws(()=>load(plan(['boot','boot'])),/unique string array/);
 assert.throws(()=>load(plan(['boot'],['mainland184-02','mainland184-02'])),/unique string array/);
 assert.throws(()=>load(plan(['logistics'],['mainland188-06'])),/selects no browser cases/);
 assert.throws(()=>load({full:false,mode:'docs',groups:[],scenario_ids:[]}),/docs-only plan has no browser suite/);
 assert.throws(()=>load({full:true,mode:'scoped',groups:[],scenario_ids:[]}),/full and mode must agree/);
 assert.throws(()=>load(plan(['boot']),{source:source+"\ntest('unregistered acceptance',async()=>{});\n"}),/unregistered acceptance case/,'Completeness is checked before a boot-only grep can conceal a new case');
 assert.throws(()=>load(plan(['boot']),{source:source.replace(/^test\(/m,'test.skip(')}),/cannot use test.skip/);
 assert.throws(()=>load(plan(['boot']),{source:source.replace(/^test\('([^']+)'/m,'test(`dynamic case`')}),/literal registered title/);
 const registry=JSON.parse(JSON.stringify(scopes.CASE_REGISTRY));registry.cases.pop();
 assert.throws(()=>load(plan(['boot']),{registry}),/unregistered acceptance case/);
 const broken=path.join(directory,'broken.json');fs.writeFileSync(broken,'{bad');
 assert.throws(()=>scopes.loadBrowserScope({planPath:broken}),/cannot read plan JSON/);
 const cli=spawnSync(process.execPath,[path.join(__dirname,'../tools/browser-tests/scope.cjs'),'--plan',broken],{encoding:'utf8'});
 assert.notEqual(cli.status,0);assert(cli.stderr.includes('Browser test scope:'));
 console.log(`browser scopes: all ${full.selectedCases.length} cases registered, both opening batches cover 30 exactly once, scenario-local intersections, full/group union, scoped media and fail-closed invalid plans passed`);
}finally{fs.rmSync(directory,{recursive:true,force:true});}
