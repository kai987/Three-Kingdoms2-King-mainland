/* Shipped HTML + Worker + Pyodide in isolated Chromium contexts.
 * Campaign changes use visible controls, never injected game state.
 */
import {waitIdle,waitForEnabled} from './browser_readiness.mjs';
import {readSave as tacticalSave,decodeSnapshot} from './browser_snapshot.mjs';
import {useNativeAtlas,selectBattleCell as tacticalCell} from './browser_battle_canvas.mjs';
import {test,expect} from '../tools/browser-tests/node_modules/@playwright/test/index.mjs';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {mkdtempSync,rmSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
import browserScopes from '../tools/browser-tests/scope.cjs';
import {loadLegacyCampaign} from './browser_legacy_campaign.mjs';
import {approveVisibleOrders} from './browser_order_confirm.mjs';
import {waitForSoldierStep} from './browser_soldier_step_wait.mjs';

const browserScope=browserScopes.loadBrowserScope();

function expandedDownload(raw){
 const envelope=JSON.parse(raw);
 if(envelope.version!==3)return envelope;
 // Compare downloads to the diagnostic API using the engine's canonical number encoding.
 const script=`import json,sys
from pathlib import Path
sys.path.insert(0, 'source')
from remake.campaign import verified_save_content, digest
value=verified_save_content(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
print(json.dumps(dict(value,checksum=digest(value)),ensure_ascii=False))`;
 const directory=mkdtempSync(join(tmpdir(),'tk2-download-'));
 try{
  // Large downloads can leave a synchronous child waiting for EOF on macOS.
  const input=join(directory,'download.json');
  writeFileSync(input,raw);
  return JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',script,input],{
   cwd:new URL('../',import.meta.url),encoding:'utf8',maxBuffer:32*1024*1024,timeout:30_000,
  }));
 }finally{
  rmSync(directory,{recursive:true,force:true});
 }
}

const errors=new WeakMap();
test.beforeEach(async({page},testInfo)=>{
 const observed=[];errors.set(page,observed);
 page.on('pageerror',error=>observed.push(error.message));
 page.on('console',message=>{if(message.type()==='error')observed.push(message.text());});
 if(testInfo.title!=='Disaster 1.11 civil advice defers freely and spends one confirmed book per order'&&testInfo.title!=='command-book confirmations and one paid city allocation flow preserve cancellation and save recovery')await approveVisibleOrders(page);
});
// Check every road and crossing in the actual SVG, including the parts
// shared with another city. GIS batches roads and deduplicates crossings.
async function expectSurveyRoad(page,date,a,b){
 const report=await page.locator('#world-map[data-gis="426"]').evaluate((svg,[date,a,b])=>{
  const rows=GameGISData.dates[date].roads.map(i=>GameGISData.roads[i]).filter(r=>r[0]===a&&r[1]===b);
  const land=new Set(svg.querySelector('#gis-roads').getAttribute('d').split('M'));
  const wet=new Set([...svg.querySelectorAll('[data-short-crossing],[data-ferry]')].map(n=>n.getAttribute('d')));
  const path=ps=>ps.map(p=>p.join(' ')).join('L');
  const parts=rows.flatMap(r=>r[2]);
  return [rows.length,parts.some(p=>p[0]===1),parts.some(p=>p[0]===0),
   parts.every(([water,ps])=>water?wet.has('M'+path(ps))||wet.has('M'+path([...ps].reverse())):land.has(path(ps)))];
 },[date,a,b]);
 expect(report).toEqual([1,true,true,true]);
}
async function opening(page){
 await page.goto('./');
 await enterScenarioMenu(page);
 await expect(page.locator('#game-engine-status')).toBeHidden();
 await expect(page.locator('#world-map .city-hit')).not.toHaveCount(0);
}
async function enterScenarioMenu(page){
 await waitForEnabled(page,'#begin',180_000);
 const start=page.locator('#game-loading-start');await expect(start).toBeVisible();await expect(start).toBeEnabled();
 await start.click();await expect(page.locator('#game-loading-cover')).toBeHidden();
 await expect.poll(()=>page.locator('#inspector').evaluate(node=>!!node.closest('[inert]'))).toBe(false);
}
async function closeDialog(page){
 // Escape dismisses the topmost equipment tooltip before its parent dialog.
 const tooltip=page.locator('#game-equipment-tooltip');
 if(await tooltip.isVisible()){await page.keyboard.press('Escape');await expect(tooltip).toBeHidden();}
 await page.keyboard.press('Escape');await expect(page.locator('#dialog')).not.toBeVisible();
}
async function deliveredArt(page,key){
 const data=await page.evaluate(()=>document.querySelector('script[data-art]')?.dataset.art);
 if(!data)return new URL(key,page.url());
 const {origin,groups}=JSON.parse(data);
 const group=Object.keys(groups).find(group=>key.startsWith('assets/'+group+'/'));
 expect(origin).toBe('https://tk2-art-cdn-v1.kai987.workers.dev');
 expect(groups[group]).toMatch(/^[0-9a-f]{64}$/);
 return new URL('/v1/'+groups[group]+'/'+key,origin);
}
async function assertEventScene(page,modal,id){
 const scene=modal.locator(`img.event-scene[data-event-scene="${id}"]`);
 await expect(scene).toBeVisible();await expect(modal.locator('.event-map')).toHaveCount(0);
 await expect(modal.locator('.event-facility,.event-treasure,.event-original-icon')).toHaveCount(0);
 const size=[2172,724];
 await expect.poll(()=>scene.evaluate(node=>node.complete?[node.naturalWidth,node.naturalHeight]:[])).toEqual(size);
 const actual=new URL(await scene.getAttribute('src'),page.url());
 const expected=await deliveredArt(page,`assets/event-scenes/${id}.webp`);
 expect(actual.origin).toBe(expected.origin);expect(actual.pathname).toBe(expected.pathname);
 return actual.pathname;
}
async function assertOriginalEventArt(page,modal,kind){
 const mapped={equipment_bought:['armory','event-armory-interior'],grain_traded:['market','event-market-interior'],transport_departed:['sortie','event-sortie']};
 const [name,asset]=mapped[kind],image=modal.locator(`img.event-original-scene[data-original-ui="${asset}"]`);
 await assertEventScene(page,modal,kind.replaceAll('_','-'));
 const archive=modal.locator('details.event-archive');
 await expect(archive).toHaveAttribute('data-event-art',`scene-${name}`);
 await expect(image).toBeHidden();await archive.locator('summary').click();
 await expect(image).toBeVisible();
 await expect.poll(()=>image.evaluate(node=>node.complete&&node.naturalWidth>0)).toBe(true);
 const source=new URL(await image.getAttribute('src'),page.url()),expected=new URL(`assets/original-ui/${asset}-4x.png`,page.url());
 expect(source.origin).toBe(new URL(page.url()).origin);expect(source.pathname).toBe(expected.pathname);expect(source.pathname).toContain('/Three-Kingdoms2-King-mainland/assets/original-ui/');
 await expect(image).toHaveAttribute('data-original-ui-provenance','original-capture-derived');await expect(image).toHaveAttribute('alt',/原版/);
 const ja=await page.locator('html').getAttribute('lang')==='ja',captions={
  equipment_bought:ja?/武具店.*購入/:/武具店.*購置/,grain_traded:ja?/市場.*糧.*取引/:/市場.*米糧交易/,
  transport_departed:ja?/輸送隊.*出発/:/運輸隊出發/
 };
 await expect(modal.locator('.event-art-caption')).toContainText(captions[kind]);await expect(modal.locator('.event-map,.event-facility,.event-treasure,.event-original-icon')).toHaveCount(0);
 await archive.locator('summary').click();
 await expect(image).toBeHidden();await expect(modal.locator('img.event-scene')).toHaveCount(1);
}
async function assertFacilityFooter(page,action){
 const footer=page.locator('.facility-footer'),confirm=page.locator('#'+action),cancel=footer.locator('[data-cancel]');
 for(const scroll of ['bottom','top']){
  await page.locator('[data-facilities-dialog]').evaluate((node,edge)=>{node.scrollTop=edge==='bottom'?node.scrollHeight:0;},scroll);
  for(const control of [footer,confirm,cancel]){
   await expect(control).toBeInViewport();const r=await control.evaluate(node=>{const box=node.getBoundingClientRect();return {top:box.top,bottom:box.bottom,viewport:innerHeight};});
   expect(r.top).toBeGreaterThanOrEqual(0);expect(r.bottom).toBeLessThanOrEqual(r.viewport+1);
  }
 }
}
async function clickCityCommand(page,id){
 const group={allocate:'army',depart:'army',transfer:'army',recruit:'army','recruit-officer':'city','civil-staff':'city','city-domestic':'city','city-civic':'city','city-treasury':'warehouse','city-logistics':'warehouse','city-facilities':'town'}[id];
 if(group){const tab=page.locator('#city-command-tab-'+group);if(await tab.getAttribute('aria-selected')!=='true')await tab.click();await expect(page.locator('#city-command-panel-'+group)).toBeVisible();}
 await page.locator('#'+id).click();
}
async function vacateDomesticOffices(page){
 await clickCityCommand(page,'city-domestic');
 await page.locator('#office-civil').selectOption('');
 await page.locator('#office-military').selectOption('');
 await page.locator('#save-domestic').click();
 await expect(page.locator('.domestic-saved')).toBeVisible();
 await closeDialog(page);
}
async function openAllocation(page){await clickCityCommand(page,'allocate');await expect(page.locator('#allocation-troops')).toBeVisible();}
async function setTroops(page,value){
 await page.locator('#allocation-troops').fill(String(value));
 await page.locator('#confirm-allocation').click();
 await waitIdle(page);
 await expect(page.locator('#allocation-troops')).toHaveValue(String(value));
 await expect(page.locator('#dialog')).toBeVisible();
}
async function tacticalRead(page,viewScope){
 return decodeSnapshot(await page.evaluate(async stage=>{
  const [saveResponse,stateResponse]=await Promise.all([fetch('/api/save'),fetch('/api/state')]);
  if(!saveResponse.ok||!stateResponse.ok)throw Error('Tactical inspection failed');
  const save=await saveResponse.text();
  if(!stage)return {save,rawState:await stateResponse.text()};
  const value=await stateResponse.json(),view=value.view||value;
  if(stage==='development')return {save,view:{catalog:{city_development:view.catalog.city_development}}};

  // Keep the independent save intact and send the view fields used by each check.
  const board=view.catalog.battle_tactical;
  if(stage==='battle')return {save,view:{game:{battle:view.game.battle},catalog:{battle_tactical:board}}};
  if(!board.placement){
   const {source,target}=JSON.parse(save).state.battle;
   throw Error('Missing deployment for '+source+' → '+target);
  }
  const {pending,confirmed,total}=board.placement;
  if(stage==='before')return {save,view:{catalog:{battle_tactical:{placement:{pending,confirmed,total}}}}};

  const {player,battle}=view.game;
  const {attacker,attackers,defenders}=battle;
  const {schema,positions}=battle.extended.tactical;
  const roster=units=>units.map(({id,martial,troops})=>({id,martial,troops}));
  const actors=Object.fromEntries(Object.entries(board.actors).map(([id,{reachable,attack_targets}])=>[id,{reachable,attack_targets}]));
  return {save,view:{
   game:{player,battle:{attacker,attackers:roster(attackers),defenders:roster(defenders),extended:{tactical:{schema,positions}}}},
   catalog:{battle_tactical:{schema:board.schema,grid:board.grid,points:board.points,actors,placement:{pending}}},
  }};
 },viewScope));
}
async function tacticalDismiss(page){
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 for(let i=0;i<20&&await page.locator('#event-dialog').isVisible();i++){const modal=page.locator('#event-dialog'),skip=modal.locator('[data-event-skip]');await(await skip.count()?skip:modal.locator('[data-event-next]')).click();}
 await expect(page.locator('#event-dialog')).toBeHidden();
}
async function tacticalControl(page,id){
 const button=page.locator('#'+id);if(!await button.isVisible()&&await page.locator('#inspector-toggle').isVisible())await page.locator('#inspector-toggle').click();await button.click();
}
async function tacticalSettle(page,{returnToMacro=false}={}){
 const ready=await page.waitForFunction(()=>!document.body.classList.contains('busy')||
  !!document.querySelector('[data-battle-skip]:not([hidden])'),null,{timeout:90_000});
 await ready.dispose();
 const skip=page.locator('[data-battle-skip]');
 if(await skip.isVisible())try{await skip.click({timeout:1000});}catch(error){if(await skip.isVisible()||!await page.evaluate(()=>!document.body.classList.contains('busy')))throw error;}
 // A one-cell transition can naturally finish between the visibility probe
 // and Playwright's stable click. Its disappearance is a completed replay,
 // while a still-visible but unclickable Skip control remains a real failure.
 await waitIdle(page);await tacticalDismiss(page);
 if(returnToMacro){
  // An AI contact is now a pending soldier battle rather than an instant
  // aggregate reply. Close only through its ordinary visible Withdraw action
  // so the finite enemy AP phase can resume and finish honestly.
  for(let count=0;count<32;count++){
   const pending=await page.evaluate(async()=>{const r=await fetch('/api/save');const s=(await r.json()).state;return !!s.battle?.extended?.siege;});
   if(!pending)return;
   await tacticalControl(page,'siege-withdraw');await tacticalSettle(page);
  }
  throw Error('Enemy contact did not return to the tactical map within its AP bound');
 }
}
async function withdrawTacticalPhase(page,battle){
 const {reinforcements,placement,siege,duel}=battle.extended;
 if(placement&&placement.confirmed<placement.order.length)await tacticalControl(page,'battle-place-confirm');
 else if(siege)await tacticalControl(page,duel?'duel-withdraw':'siege-withdraw');
 else if(reinforcements?.supporting)await tacticalControl(page,'battle-decline-support');
 else{
  await tacticalControl(page,'retreat');
  await page.locator('#confirm-retreat').click();
 }
 await tacticalSettle(page);
}
async function tacticalSoldierRound(page){
 const before=await tacticalSave(page),battle=before.state.battle;
 const revision=await page.evaluate(()=>view.revision);
 await tacticalControl(page,'siege-step');
 await waitForSoldierStep(page,{battleId:battle.id,round:battle.extended.siege.round,revision});
 const committed=await tacticalSave(page);await tacticalSettle(page);
 const settled=await tacticalSave(page);
 expect(settled).toEqual(committed,'Playing or skipping a committed soldier round cannot apply its damage or RNG twice');
 return {save:settled};
}
async function tacticalSoldierExchange(page,{bothSides=false,anySide=false,testInfo=null,label='soldier-contact'}={}){
 const opened={save:await tacticalSave(page)},battle=opened.save.state.battle,pending=battle.extended.siege;
 expect(pending).toBeTruthy();const own=battle.attacker===opened.save.state.player?'attackers':'defenders',foe=own==='attackers'?'defenders':'attackers';
 await expect(page.locator('[data-battle-scene]')).toHaveAttribute('data-battle-scene-mode',pending.mode==='field'?'field-formation':'siege-formation');
 const formation=page.locator('[data-siege-formation="3"]');if(await formation.count())await formation.click();
 await tacticalControl(page,'siege-form');await waitIdle(page);
 for(const input of await page.locator('[data-siege-piece-order]').all())await input.selectOption(['a0','d0'].includes(await input.getAttribute('data-siege-piece-order'))?'wait':'advance');
 let current={save:await tacticalSave(page)},rounds=0;
 const troops=(save,side)=>save.state.battle[side].reduce((sum,u)=>sum+u.troops,0);
 const total=save=>troops(save,own)+troops(save,foe);
 while(rounds<12&&current.save.state.battle.extended.siege&&
   (anySide?total(current.save)===total(opened.save):troops(current.save,foe)===troops(opened.save,foe)||bothSides&&troops(current.save,own)===troops(opened.save,own))){
  if(current.save.state.battle.extended.duel){await tacticalControl(page,'duel-withdraw');await tacticalSettle(page);current={save:await tacticalSave(page)};continue;}
  current=await tacticalSoldierRound(page);rounds++;
 }
 if(anySide)expect(total(current.save)).toBeLessThan(total(opened.save),'The natural contact commits actual soldier casualties; stronger ranged armies may inflict one-sided losses');
 else expect(troops(current.save,foe)).toBeLessThan(troops(opened.save,foe),'Actual opposing hundred-person squads take committed contact damage');
 if(bothSides)expect(troops(current.save,own)).toBeLessThan(troops(opened.save,own),'The surviving enemy squads also attack during the same soldier encounter');
 expect(current.save.state.battle.extended.tactical.points).toEqual(battle.extended.tactical.points,'Soldier rounds do not charge a second tactical attack');
 if(current.save.state.battle.extended.siege){
  if(testInfo)await historyScreenshot(page,testInfo,label);
  const raw=JSON.stringify(current.save);await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name:'pending-soldier-contact.json',mimeType:'application/json',buffer:Buffer.from(raw)});await waitIdle(page);await expect(page.locator('#dialog')).toBeHidden();
  expect(await tacticalSave(page)).toEqual(current.save,'The pending encounter, piece positions, casualties and RNG survive the production raw-save loader');
  await tacticalControl(page,'siege-withdraw');await tacticalSettle(page,{returnToMacro:true});
 }
 await expect(page.locator('[data-battle-scene]')).toHaveAttribute('data-battle-scene-mode','tactical');
 return tacticalRead(page,'battle');
}
async function tacticalOpening(page){
 // Exercise the original Danyang map and missing-texture fallback. On
 // surveyed roads the first engagement is Anding–Xinping, not Danyang.
 await useNativeAtlas(page);
 await opening(page);await page.locator('#scenario').selectOption('mainland208-10');await page.locator('input[name=faction][value=wei]').check();
 const seed=page.locator('#seed');await seed.evaluate(node=>{for(let parent=node.parentElement;parent;parent=parent.parentElement)if(parent.tagName==='DETAILS')parent.open=true;});await seed.fill('2026');
 // Pin the pre-survey rules for this saved-game fixture, independent of the current new-game UI.
 await loadLegacyCampaign(page,{
  public_granary_version:1,disaster_rules_version:19,disaster_cost_version:1,
  weather_options:{exceptional_cold_wave:true,coastal_ice:true},transport_infrastructure_rules_version:308,
  grain_timing_rules_version:3083,monsoon_cargo_rules_version:3089,monsoon_followup_rules_version:30810,
  field_ambush_rules_version:310
 },'wei',{compiledRoads:true});
 await waitIdle(page);await tacticalDismiss(page);
 await page.locator('#city-jump').selectOption('jiujiang');await clickCityCommand(page,'depart');await page.locator('#city-jump').selectOption('danyang');
 await page.locator('#continue-map-departure').click();
 await expect(page.locator('#departure-target')).toHaveValue('danyang');const officers=page.locator('input[name=depart-officer]:enabled');expect(await officers.count()).toBeGreaterThanOrEqual(10);
 for(let i=0;i<10;i++)await officers.nth(i).check();await page.locator('#review-departure').click();await page.locator('#confirm-departure').click();await waitIdle(page);await tacticalDismiss(page);
 for(const id of ['end-turn','run-ai','process-arrivals']){await page.locator('#'+id).click();await waitIdle(page);await tacticalDismiss(page);}
 await expect(page.locator('[data-battle-scene]')).toHaveAttribute('data-battle-scene-mode','tactical');
 // The tactical scene also hosts sequential pre-battle placement. Complete
 // its real visible confirmations before exercising combat-only controls.
 const before=await tacticalRead(page,'before'),placement=before.view.catalog.battle_tactical.placement;
 expect(placement.pending).toBe(true);expect(placement.confirmed).toBe(0);
 expect(placement.total).toBeGreaterThan(0);expect(placement.total).toBeLessThanOrEqual(10);
 // A full state view includes expensive derived catalog previews. Each intermediate
 // checkpoint needs only the committed save; fetch the rich preview once.
 let saved=before.save;
 for(let index=0;index<placement.total;index++){
  expect(saved.state.battle.extended.placement.confirmed).toBe(index);
  await tacticalControl(page,'battle-place-confirm');await waitIdle(page);await tacticalDismiss(page);
  saved=await tacticalSave(page);
  expect(saved.state.battle.extended.placement.confirmed).toBe(index+1);
 }
 const current=await tacticalRead(page,'after');
 expect(current.save).toEqual(saved,'Reading the completed tactical preview cannot commit another action');
 expect(current.view.catalog.battle_tactical.placement.pending).toBe(false);
 await expect(page.locator('#battle-place-confirm')).toHaveCount(0);
 await expect(page.locator('#battle-wait')).toBeEnabled();
 for(const key of ['cities','officers','rng'])expect(current.save.state[key]).toEqual(before.save.state[key],'Attacker placement only commits positions and progress');
 for(const key of ['round','used','attackers','defenders'])expect(current.save.state.battle[key]).toEqual(before.save.state.battle[key]);
 for(const key of ['supply','support','auto_deployment'])expect(current.save.state.battle.extended[key]).toEqual(before.save.state.battle.extended[key]);
 expect(current.save.state.battle.extended.tactical.points).toEqual(before.save.state.battle.extended.tactical.points);
 expect(current.save.state.extension.command_books).toEqual(before.save.state.extension.command_books);
 return current;
}
async function tacticalApproach(page,{touch=false,preferred=null,max=18}={}){
 const trace=[];
 for(let step=0;step<max;step++){
  // The settled UI already holds the real Worker command's tactical view.
  // Route with that view and independently read the Worker again at contact.
  const {battle:b,board,phase,player}=await page.evaluate(()=>({
   battle:view.game.battle,board:view.catalog.battle_tactical,phase:view.game.phase,player:view.game.player,
  }));
  expect(phase).toBe('battle');
  const own=b.attacker===player?'attackers':'defenders';
  const rows=Object.entries(board.actors).filter(([,row])=>row.can_act),canContact=row=>row.attack_targets.length&&board.points[own]>board.attack_cost,
   direct=rows.find(([id,row])=>(preferred===null||String(preferred)===id)&&canContact(row))||rows.find(([,row])=>canContact(row));
  if(direct){
   const state=await tacticalRead(page,'battle'),[id,row]=direct;
   expect(state.view.game.battle).toEqual(b);
   expect(state.save.state.battle).toEqual(b);
   expect(state.view.catalog.battle_tactical).toEqual(board);
   console.log('tactical contact',page.viewportSize().width,{round:b.round,actor:id,target:row.attack_targets[0],points:board.points});
   await tacticalCell(page,b.extended.tactical.positions[id],touch);
   await page.locator(`[data-target="${row.attack_targets[0]}"]`).click();
   return{state,actor:Number.isNaN(Number(id))?id:Number(id),target:row.attack_targets[0],trace};
  }
  const foe=own==='attackers'?'defenders':'attackers',enemies=b[foe].filter(unit=>unit.troops>0&&b.extended.support[unit.id].health>0);
  const choices=[];
  for(const[id,row]of rows){
   const source=b.extended.tactical.positions[id],distance=point=>Math.min(...enemies.map(unit=>{const p=b.extended.tactical.positions[unit.id];return Math.abs(p.x-point.x)+Math.abs(p.y-point.y);}));
   for(const point of row.reachable)if(point.cost<board.points[own]&&distance(point)<distance(source)&&!(point.x===board.camp.x&&point.y===board.camp.y))choices.push({id,point,distance:distance(point),preferred:String(preferred)===id});
  }
  choices.sort((a,b)=>Number(b.preferred)-Number(a.preferred)||a.distance-b.distance||a.point.cost-b.point.cost||String(a.id).localeCompare(String(b.id)));
  const move=choices[0];
  console.log('tactical approach',page.viewportSize().width,{step,round:b.round,points:board.points,action:move?{actor:move.id,...move.point,distance:move.distance}:'end-side'});
  if(move){await tacticalCell(page,b.extended.tactical.positions[move.id],touch);await tacticalCell(page,move.point,touch);await tacticalControl(page,'battle-move');trace.push({kind:'move',actor:move.id,...move.point});}
  else{await tacticalControl(page,'battle-wait');trace.push({kind:'wait',round:b.round});}
  await tacticalSettle(page,{returnToMacro:true});
 }
 throw Error('No real contact reached within the bounded movement exercise: '+JSON.stringify(trace));
}

test('pixel loading cover animates, plays the original title and waits for Start before the 184 chooser',async({page,context},testInfo)=>{
 // Browser plugin not available: exercise the shipped static shell and real
 // Worker with network checkpoints, without injecting campaign state.
 let releaseManifest,releasePositions,positionsRequested;
 const manifestGate=new Promise(resolve=>{releaseManifest=resolve;});
 const positionsGate=new Promise(resolve=>{releasePositions=resolve;});
 const positionsSeen=new Promise(resolve=>{positionsRequested=resolve;});
 const titleRequests=[];page.on('request',request=>{if(new URL(request.url()).pathname.endsWith('/assets/audio/original/title.mp3'))titleRequests.push(request.url());});
 await context.route('**/runtime/engine-manifest.json*',async route=>{await manifestGate;await route.continue();});
 await context.route('**/assets/city-positions.json*',async route=>{positionsRequested();await positionsGate;await route.continue();});
 await page.emulateMedia({reducedMotion:'no-preference'});
 try{
  await page.goto('./');await expect(page).toHaveTitle('三國·大陸戰役');
  const cover=page.locator('#game-loading-cover'),rider=cover.locator('.loading-cover-rider');
  await expect(cover).toBeVisible();await expect(cover).toHaveAttribute('data-phase','manifest');
  await expect(cover.locator('#game-loading-title')).toHaveText('三國志Ⅱ');
  await expect(cover.locator('.loading-cover-scenario')).toContainText('184年');
  for(const [selector,kind] of [['link[rel="icon"][href*="favicon.ico"]','ico'],['link[rel="icon"][type="image/svg+xml"]','svg'],['link[rel="apple-touch-icon"]','touch']]){
   const address=new URL(await page.locator(selector).getAttribute('href'),page.url());
   expect(address.pathname).toContain('/Three-Kingdoms2-King-mainland/');expect(address.searchParams.get('v')).toMatch(/^[a-f0-9]{64}$/);
   const icon=await page.request.get(address.href);expect(icon.status()).toBe(200);const bytes=await icon.body();
   if(kind==='ico'){expect(bytes.readUInt16LE(2)).toBe(1);expect(bytes.readUInt16LE(4)).toBe(4);}
   else if(kind==='svg')expect(bytes.toString()).toContain('shape-rendering="crispEdges"');
   else{expect(bytes.readUInt32BE(16)).toBe(180);expect(bytes.readUInt32BE(20)).toBe(180);}
  }
  await expect(page.locator('#begin')).toHaveCount(0);
  await expect(cover).toHaveAttribute('data-cover','river');
  const firstPainting=cover.locator('.cover-painting').first();
  await expect(firstPainting).toHaveAttribute('src',/\/zhang-jiao\.webp$/);
  await expect.poll(()=>firstPainting.evaluate(n=>n.complete&&n.naturalWidth>1200)).toBe(true);
  const second=cover.locator('.history-slide').first();
  await expect(second).toHaveAttribute('src',/\/184-02\.webp$/);
  const opacity=await second.evaluate(el=>{
   const [fade]=el.getAnimations();
   fade.pause();
   return [0,750,1500].map(ms=>{fade.currentTime=ms;return Number(getComputedStyle(el).opacity);});
  });
  expect(opacity).toEqual([0,0.5,1]);
  await expect(cover.locator('.loading-cover-scenario')).toHaveText('184年・黃巾起義');
  await page.emulateMedia({reducedMotion:'reduce'});
  // Reducing motion cancels the transition, keeping the current painting and its caption.
  await expect(cover).toHaveAttribute('data-motion','still');
  await expect(cover.locator('.history-slide')).toHaveCount(1);
  await expect(second).toHaveAttribute('src',/\/184-02\.webp$/);
  await expect(second).toHaveCSS('animation-name','none');
  await expect(cover.locator('.loading-cover-scenario')).toHaveText('184年・黃巾起義');
  await page.emulateMedia({reducedMotion:'no-preference'});
  await expect(cover.locator('.loading-cover-march')).toHaveCount(0);
  await page.screenshot({path:testInfo.outputPath('zhang-jiao.png')});
  await page.locator('#cover-switch').click();
  await expect(cover).toHaveAttribute('data-cover','classic');
  await expect(cover.locator('.loading-cover-map')).toBeEmpty();
  await expect(cover.locator('.loading-cover-map img')).toHaveCount(0);
  await expect(cover.locator('.loading-cover-art')).toHaveAttribute('src',/\/assets\/loading\/cover\.png(?:\?|$)/);
  await expect.poll(()=>cover.locator('.loading-cover-art').evaluate(node=>node.complete&&node.naturalWidth>0)).toBe(true);
  const assertPanoramaBounds=async()=>{
   await expect(cover.locator('.loading-cover-scene')).toBeVisible();
   await expect(cover.locator('.loading-cover-art')).toBeVisible();
   await expect.poll(()=>cover.evaluate(node=>{
    const stage=node.querySelector('.loading-cover-stage').getBoundingClientRect();
    const scene=node.querySelector('.loading-cover-scene').getBoundingClientRect();
    const art=node.querySelector('.loading-cover-art').getBoundingClientRect();
    return[scene,art].every(rect=>rect.width>0&&rect.height>0&&rect.left>=stage.left-1&&rect.right<=stage.right+1&&rect.top>=stage.top-1&&rect.bottom<=stage.bottom+1)
     &&Math.abs(scene.width/scene.height-16/9)<.01;
   })).toBe(true);
  };
  await assertPanoramaBounds();
  await expect(rider.locator('img')).toHaveCount(1);
  await expect(rider.locator('img')).toHaveAttribute('src',/\/assets\/loading\/march-rider-v2\.png(?:\?|$)/);
  await expect(cover.locator('.loading-cover-soldier')).toHaveCount(3);
  for(const soldier of await cover.locator('.loading-cover-soldier').all()){
   await expect(soldier.locator('img')).toHaveCount(1);
   await expect(soldier.locator('img')).toHaveAttribute('src',/\/assets\/loading\/march-infantry-v2\.png(?:\?|$)/);
  }
  await expect.poll(()=>cover.locator('.loading-cover-frame').evaluateAll(nodes=>nodes.length===4&&nodes.every(node=>node.complete&&node.naturalWidth===2048&&node.naturalHeight===512))).toBe(true);
  for(const figure of await cover.locator('.loading-cover-figure').all())await expect(figure).toHaveCSS('overflow','hidden');
  const runningTime=await rider.locator('img').first().evaluate(node=>node.getAnimations()[0]?.currentTime);
  expect(typeof runningTime).toBe('number');
  await expect.poll(()=>rider.locator('img').first().evaluate(node=>node.getAnimations()[0]?.currentTime)).toBeGreaterThan(runningTime);
  // Read the real CSS timeline above before controlling only this diagnostic
  // presentation. Pausing the parent march prevents the screenshot crop from
  // moving; seeking the four atlas timelines removes CI capture-scheduling races.
  const seekFrames=async fraction=>cover.evaluate(async(node,value)=>{
   const animations=node.getAnimations({subtree:true});
   for(const animation of animations)animation.pause();
   await Promise.all(animations.map(animation=>animation.ready));
   for(const animation of animations){
    const duration=Number(animation.effect.getTiming().duration);
    if(!Number.isFinite(duration)||duration<=0)throw Error('Cover CSS animation has no finite duration');
    animation.currentTime=animation.animationName==='loading-cover-frame'?duration*value:0;
   }
   return animations.map(animation=>({name:animation.animationName,state:animation.playState,time:animation.currentTime}));
  },fraction);
  const firstTimings=await seekFrames(0);
  expect(firstTimings.filter(animation=>animation.name==='loading-cover-frame')).toHaveLength(4);
  expect(firstTimings.every(animation=>animation.state==='paused')).toBe(true);
  const firstTransform=await rider.locator('img').evaluate(node=>getComputedStyle(node).transform);
  const riderBounds=await rider.boundingBox();expect(riderBounds).not.toBeNull();
  const firstFrame=await page.screenshot({path:testInfo.outputPath('loading-rider-frame-a.png'),clip:riderBounds,animations:'allow'});
  const secondTimings=await seekFrames(.75);
  const secondTransform=await rider.locator('img').evaluate(node=>getComputedStyle(node).transform);
  expect(secondTransform).not.toBe(firstTransform);
  expect(await rider.boundingBox()).toEqual(riderBounds);
  const secondFrame=await page.screenshot({path:testInfo.outputPath('loading-rider-frame-b.png'),clip:riderBounds,animations:'allow'});
  expect(secondFrame.equals(firstFrame)).toBe(false);
  await testInfo.attach('loading-css-animation-timings',{body:Buffer.from(JSON.stringify({runningTime,firstTimings,secondTimings,firstTransform,secondTransform},null,2)),contentType:'application/json'});
  await cover.evaluate(async node=>{
   const animations=node.getAnimations({subtree:true});for(const animation of animations)animation.play();
   await Promise.all(animations.map(animation=>animation.ready));
  });
  await expect.poll(()=>rider.locator('img').first().evaluate(node=>node.getAnimations()[0]?.playState)).toBe('running');
  await page.screenshot({path:testInfo.outputPath('loading-cover-animated.png'),fullPage:false,animations:'allow'});
  const bounds=await cover.evaluate(node=>({width:node.scrollWidth,viewport:innerWidth,title:node.querySelector('h1').getBoundingClientRect().width}));
  expect(bounds.width).toBeLessThanOrEqual(bounds.viewport);expect(bounds.title).toBeLessThanOrEqual(bounds.viewport);
  await page.emulateMedia({reducedMotion:'reduce'});await expect(cover).toHaveAttribute('data-motion','still');
  const motion=await cover.locator('.loading-cover-march,.loading-cover-frame').evaluateAll(nodes=>nodes.map(node=>getComputedStyle(node).animationName));
  expect(motion.every(name=>name==='none')).toBe(true);
  const stillTransforms=await cover.locator('.loading-cover-frame').evaluateAll(nodes=>nodes.map(node=>getComputedStyle(node).transform));
  expect(stillTransforms.every(value=>value==='none')).toBe(true);
  await page.screenshot({path:testInfo.outputPath('loading-cover-reduced-motion.png'),fullPage:false});
  releaseManifest();
  await expect.poll(()=>page.evaluate(()=>window.GameBrowserEngine?.ready),{timeout:180_000}).toBe(true);
  await positionsSeen;
  // The Worker is ready while the first render still waits on its real map
  // request. Engine readiness must not expose an empty, unusable app shell.
  await expect(cover).toBeVisible();await expect(cover).toHaveAttribute('data-phase','initializing');
  await expect(page.locator('#begin')).toHaveCount(0);
  await expect(cover.locator('.loading-cover-message')).toContainText('準備戰役畫面');
  releasePositions();await expect(page.locator('#begin')).toBeEnabled({timeout:90_000});
  await expect(cover).toBeVisible();await expect(cover).toHaveAttribute('data-phase','ready');
  // Title geography comes from the rendered campaign rather than a separately
  // generated cartographic painting. Every decorative castle keeps the actual
  // city's identity and coordinates, including both original sprite layers.
  const sourceMap=page.locator('#world-map'),coverMap=cover.locator('.loading-cover-map svg.loading-cover-world-map');
  await expect(coverMap).toHaveCount(1);
  const mapSignature=node=>({
   viewBox:node.getAttribute('viewBox'),
   terrain:[...node.querySelectorAll('image')].map(image=>Object.fromEntries(['href','x','y','width','height'].map(key=>[key,image.getAttribute(key)]))),
   cities:[...node.querySelectorAll('[data-city]')].map(city=>({
    id:city.getAttribute('data-city'),
    coordinates:[...city.querySelectorAll('use')].map(sprite=>({x:sprite.getAttribute('x'),y:sprite.getAttribute('y')}))
   })).sort((a,b)=>a.id.localeCompare(b.id))
  });
  await expect.poll(()=>page.evaluate(()=>window.GameMapTerrain?.controller?.ready)).toBe(true);
  await expect.poll(()=>page.evaluate(()=>window.GameMapTerrain?.controller?.active)).toBe(true);
  const actualGeography=await sourceMap.evaluate(mapSignature);
  const painted=actualGeography.terrain.map(row=>row.href);
  const month=Number(await sourceMap.getAttribute('data-map-month'));
  expect(month).toBeGreaterThanOrEqual(1);expect(month).toBeLessThanOrEqual(12);
  const season=month===12||month<=2?'winter/':month<=5?'spring/':month<=8?'summer/':'';
  const overview=new RegExp('/assets/map-426/(?:atlas[124]/)?'+season+'expanded[.]webp[?]v=[a-f0-9]{64}$');
  expect(painted.filter(href=>overview.test(href))).toHaveLength(1);
  for(const tier of ['normal','large','giant','outpost']){
   expect(painted.filter(href=>new RegExp('/assets/map-426/'+tier+'[.]webp[?]v=[a-f0-9]{64}$').test(href))).toHaveLength(1);
  }
  expect(actualGeography.cities.length).toBeGreaterThan(0);
  expect(new Set(actualGeography.cities.map(city=>city.id)).size).toBe(actualGeography.cities.length);
  await expect.poll(()=>coverMap.evaluate(mapSignature)).toEqual(actualGeography);
  await expect(cover.locator('.loading-cover-map img')).toHaveCount(0);
  await expect(coverMap.locator('text')).toHaveCount(0);
  await expect(coverMap.locator('[role],[tabindex],.city-hit,.city-outline,title')).toHaveCount(0);
  await expect(coverMap).toHaveAttribute('aria-hidden','true');
  const referenceIntegrity=await coverMap.evaluate(node=>{
   const elements=[node,...node.querySelectorAll('*')],ids=elements.map(element=>element.id).filter(Boolean),references=[];
   for(const element of elements)for(const attribute of element.attributes){
    if((attribute.name==='href'||attribute.name==='xlink:href')&&attribute.value.startsWith('#'))references.push(attribute.value.slice(1));
    for(const match of attribute.value.matchAll(/url\(\s*['"]?#([^)'"\s]+)['"]?\s*\)/g))references.push(match[1]);
   }
   const documentIds=[...document.querySelectorAll('[id]')].map(element=>element.id);
   return{ids,references,duplicateIds:ids.filter(id=>documentIds.filter(value=>value===id).length!==1)};
  });
  expect(new Set(referenceIntegrity.ids).size).toBe(referenceIntegrity.ids.length);
  expect(referenceIntegrity.ids.every(id=>id.startsWith('loading-cover-'))).toBe(true);
  expect(referenceIntegrity.references.length).toBeGreaterThan(0);
  expect(referenceIntegrity.references.every(id=>id.startsWith('loading-cover-')&&referenceIntegrity.ids.includes(id))).toBe(true);
  expect(referenceIntegrity.duplicateIds).toEqual([]);
  await expect(sourceMap).toHaveAttribute('id','world-map');
  expect(await sourceMap.locator('[id^="loading-cover-"]').count()).toBe(0);
  await assertPanoramaBounds();
  await testInfo.attach('loading-cover-actual-city-geography',{body:Buffer.from(JSON.stringify(actualGeography,null,2)),contentType:'application/json'});
  const start=page.locator('#game-loading-start'),sound=page.locator('#game-loading-sound');
  await expect(start).toBeVisible();await expect(start).toBeEnabled();await expect(start).toHaveText('開始遊戲');
  await expect(sound).toBeVisible();await expect(sound).toBeEnabled();await expect(page.locator('#game-loading-audio-note')).toBeVisible();
  await page.screenshot({path:testInfo.outputPath('loading-cover-ready-before-audio.png'),fullPage:false});
  const coverViewport=page.viewportSize();
  await page.setViewportSize({width:coverViewport.height,height:coverViewport.width});await assertPanoramaBounds();
  await page.setViewportSize(coverViewport);await assertPanoramaBounds();
  await expect.poll(()=>page.locator('#inspector').evaluate(node=>!!node.closest('[inert]'))).toBe(true);
  expect(await page.evaluate(()=>gameAudio.getStatus().unlocked)).toBe(false);
  await sound.click();
  await expect.poll(()=>page.evaluate(()=>({scene:gameAudio.getStatus().scene,source:gameAudio.getStatus().musicSource,playing:gameAudio.getStatus().playing,unlocked:gameAudio.getStatus().unlocked,coverActive:gameAudio.getStatus().coverActive}))).toEqual({scene:'menu',source:'original',playing:true,unlocked:true,coverActive:true});
  expect(titleRequests.length).toBeGreaterThan(0);
  await expect(sound).toHaveAttribute('aria-pressed','true');
  await expect(sound).toHaveCSS('background-color','rgb(248, 216, 120)');
  await expect(sound).toHaveCSS('color','rgb(24, 16, 0)');
  await page.screenshot({path:testInfo.outputPath('loading-cover-ready-title-music.png'),fullPage:false});
  await start.click();await expect(cover).toBeHidden();
  await expect(cover.locator('[data-city],svg.loading-cover-world-map')).toHaveCount(0);
  await expect.poll(()=>page.locator('#inspector').evaluate(node=>!!node.closest('[inert]'))).toBe(false);
  await expect.poll(()=>page.evaluate(()=>gameAudio.getStatus().coverActive)).toBe(false);
  await expect(page.locator('#game-engine-status')).toBeHidden();
  await expect(page.locator('#scenario')).toHaveValue('mainland184-02');
  await expect(page.locator('input[name=faction]:checked')).toHaveValue('yellow_turban');
  await expect(page.locator('#map-date')).toHaveAttribute('datetime','0184-02-01');
  await expect(page.locator('#world-map .city-hit')).not.toHaveCount(0);
  await expect(page.locator('#allocate')).toHaveCount(0);
  expect(await page.evaluate(async()=>{const response=await fetch('/api/state');const value=await response.json();return(value.view||value).game;})).toBeNull();
  await page.screenshot({path:testInfo.outputPath('loading-cover-dismissed-184.png'),fullPage:false});
  // A language preference chosen in the real menu also applies to the next
  // title screen. Enter activates its native button without starting a war.
  await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
  await page.reload();await waitForEnabled(page,'#begin',180_000);
  await expect(cover).toBeVisible();await expect(cover).toHaveAttribute('data-phase','ready');
  await expect(start).toHaveText('ゲーム開始');await expect(start).toBeEnabled();
  await page.screenshot({path:testInfo.outputPath('loading-cover-ready-ja.png'),fullPage:false});
  // Pin the classic 184 opening for the keyboard assertion. On a slow boot
  // the captioned carousel can already be several chapters ahead.
  await page.locator('#cover-switch').click();
  await expect(cover).toHaveAttribute('data-cover','classic');
  await start.focus();await page.keyboard.press('Enter');await expect(cover).toBeHidden();
  await expect(page.locator('#scenario')).toHaveValue('mainland184-02');await expect(page.locator('#allocate')).toHaveCount(0);
  expect(await page.evaluate(async()=>{const response=await fetch('/api/state');const value=await response.json();return(value.view||value).game;})).toBeNull();
  expect(errors.get(page)).toEqual([]);
 }finally{releaseManifest();releasePositions();}
});

test('recovery callback waits for title Start',async({page},testInfo)=>{
 // A three-character callback is invalid in the real local parser (<8).
 // It fails before creating a recovery SDK client; no provider is mocked,
 // no valid authorization code is supplied, and no account write is attempted.
 const requests=[];page.on('request',request=>requests.push({url:request.url(),method:request.method(),request}));
 await page.goto('./?code=bad');await expect(page).toHaveTitle('三國·大陸戰役');
 await waitForEnabled(page,'#begin',180_000);
 await expect.poll(()=>page.evaluate(()=>typeof appInitialized!=='undefined'&&appInitialized)).toBe(true);
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 expect(new URL(page.url()).searchParams.has('code')).toBe(false);
 const cover=page.locator('#game-loading-cover'),dialog=page.locator('#dialog');
 await expect(cover).toBeVisible();await expect(cover).toHaveAttribute('data-phase','ready');
 await expect(dialog).not.toBeVisible();expect(await dialog.evaluate(node=>node.open)).toBe(false);
 const readOpening=()=>page.evaluate(async()=>{const response=await fetch('/api/state');const value=await response.json(),state=value.view||value;return{game:state.game,revision:state.revision};});
 const before=await readOpening();expect(before.game).toBeNull();
 await page.screenshot({path:testInfo.outputPath('recovery-callback-waits-on-title.png'),fullPage:false});
 const start=page.locator('#game-loading-start');await expect(start).toBeEnabled();await start.click();
 await expect(cover).toBeHidden();await expect(dialog).toBeVisible();await expect(dialog.locator('[data-cloud-panel]')).toBeVisible();
 await expect(dialog.locator('#cloud-status')).toContainText('重設連結已失效或不屬於此瀏覽器');
 expect(await dialog.evaluate(node=>!!node.closest('[inert]'))).toBe(false);
 await page.screenshot({path:testInfo.outputPath('recovery-expired-after-title-start.png'),fullPage:false});
 await dialog.locator('.dialog-actions [data-cancel]').click();await expect(dialog).not.toBeVisible();
 await expect(page.locator('#scenario')).toHaveValue('mainland184-02');await expect(page.locator('#begin')).toBeEnabled();
 await expect(page.locator('#allocate')).toHaveCount(0);expect(await readOpening()).toEqual(before);
 const origin=new URL(page.url()).origin;
 expect(requests.filter(request=>{const url=new URL(request.url);return url.hostname.endsWith('.supabase.co')&&url.pathname.startsWith('/auth/v1/');})).toEqual([]);
 // The CDN may serve an opening cover or ruler, never a callback URL,
 // auth request, arbitrary path, referrer, query parameter or session.
 const external=requests.filter(r=>new URL(r.url).origin!==origin);
 if(external.length){
  const inventory=await page.evaluate(async()=>await (await fetch('./runtime/art.json')).json());
  // Opening rulers have dress and age variants. Exercise every registered
  // portrait even when this particular run only selected a base portrait.
  const openingArt=/^assets\/(?:court\/rulers(?:\/(?:ceremony|daily|imperial))?(?:\/later)?|loading\/history\/4k)\/[\w-]+\.webp$/;
  for(const key of Object.keys(inventory.files).filter(key=>key.startsWith('assets/court/rulers/')))expect(key).toMatch(openingArt);
  for(const {url,method,request} of external){
   const key=new URL(url).pathname.split('/').slice(3).join('/');
   expect(method).toBe('GET');
   expect(key).toMatch(openingArt);
   expect(Object.hasOwn(inventory.files,key)).toBe(true);
   expect(url).toBe((await deliveredArt(page,key)).href);
   const headers=await request.allHeaders();
   for(const name of ['authorization','cookie','referer'])expect(headers[name]).toBeUndefined();
  }
 }
 expect(requests.filter(request=>!['GET','HEAD'].includes(request.method))).toEqual([]);
 expect(errors.get(page)).toEqual([]);
});

test('logistics V2.1 displays faction and city budgets in both languages',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();
 await waitIdle(page);await tacticalDismiss(page);
 const campaign=await page.evaluate(()=>({title:document.title,path:location.pathname}));
 expect(campaign.path).toContain('/Three-Kingdoms2-King-mainland/');
 expect(campaign.title).toContain('戰役');
 const overview=page.locator('#inspector [data-faction-logistics]');
 await overview.locator('summary').click();
 await expect(overview.getByRole('columnheader',{name:'軍糧承諾'})).toBeVisible();
 await expect(overview.getByRole('rowheader').filter({hasText:'曹操'})).toBeVisible();
 await historyScreenshot(page,testInfo,'faction-logistics-v21',{fullPage:false});
 const recovery=page.locator('#inspector [data-war-recovery]');
 await recovery.locator('summary').click();
 await expect(recovery.getByRole('columnheader',{name:'準備狀態'})).toBeVisible();
 await expect(recovery.getByRole('rowheader').filter({hasText:'曹操'})).toBeVisible();
 await recovery.scrollIntoViewIfNeeded();
 await historyScreenshot(page,testInfo,'war-recovery-v211',{fullPage:false});
 await page.locator('#city-information').click();
 const detail=page.locator('.city-information');
 const summary=detail.locator('[data-city-logistics][data-locale-only="zh-Hant"]');
 await summary.locator('summary').click();
 await expect(summary.getByText('最低生存儲糧',{exact:true})).toBeVisible();
 await expect(summary.getByText('實駐現役／超出供養',{exact:true})).toBeVisible();
 await page.locator('#dialog-language').selectOption('ja');
 const japanese=detail.locator('[data-city-logistics][data-locale-only="ja"]');
 if(!await japanese.evaluate(node=>node.open))await japanese.locator('summary').click();
 await expect(japanese.getByText('最低生活備蓄',{exact:true})).toBeVisible();
 const forecast=japanese.getByText('次の不足見込み',{exact:true});
 await forecast.scrollIntoViewIfNeeded();
 await expect(forecast).toBeInViewport();
 expect(errors.get(page)).toEqual([]);
 await historyScreenshot(page,testInfo,'city-logistics-v21',{fullPage:false});
});

test('faction resources show current allies and large factions receive 40 command books',async({page})=>{
 await opening(page);
 const scenarios=page.locator('#scenario');
 const marker=id=>page.locator(`#world-map .city-hit[data-city="${id}"]`);
 const choice=id=>page.locator(`.faction-choice:has(input[value="${id}"]) .faction-city-icon`);
 const expectColors=async(element,border,fill)=>{
  await expect(element.locator('.castle-border')).toHaveAttribute('fill',border);
  await expect(element.locator('.castle-fill')).toHaveAttribute('fill',fill);
 };
 await scenarios.selectOption('mainland190-01');
 await expectColors(choice('sun_jian'),'#000','#f85898');
 await expectColors(choice('dong_zhuo'),'#000','#a40000');
 await expectColors(choice('gongsun_zan'),'#a00000','#ffffff');
 for(const [scenario,marks] of [
  ['mainland198-03',{yuan_shu:'仲'}],
  ['mainland200-01',{goguryeo:'高',wuhuan:/[烏乌]/}],
  ['mainland221-07',{wei:'魏',shu:/[漢汉]/,wu:/[孫孙]/}],
  ['mainland234-02',{wei:'魏',shu:/[漢汉]/,wu:/[吳吴呉]/}]
 ]){
  await scenarios.selectOption(scenario);
  for(const [id,mark] of Object.entries(marks)){
   await expect(choice(id).locator('.banner-mark')).toHaveText(mark);
   const fort=page.locator('#world-map .city-hit[data-owner="'+id+'"] .map-fort').first();
   await expect(fort.locator('.banner-mark')).toHaveText(mark);
  }
 }
 for(const [scenario,yuan] of [['mainland200-01','yuan_shao'],['mainland202-06','yuan_shang']]){
  await scenarios.selectOption(scenario);
  await expect(marker('wei')).toHaveAttribute('data-owner',yuan);
  await expectColors(marker('wei'),'#ffffff','#000000');
  await expectColors(choice(yuan),'#ffffff','#000000');
  await expectColors(choice('wei'),'#000','#0078f8');
  for(const id of ['wei','shu','wu']){
   const fort=page.locator('#world-map .city-hit[data-owner="'+id+'"] .map-fort').first();
   await expect(choice(id)).toHaveAttribute('color',await fort.getAttribute('color'));
   await expect(choice(id).locator('.castle-fill')).toBeVisible();
   const banner=choice(id).locator('.banner-mark');
   await expect(banner).toHaveText({wei:'曹',shu:/[刘劉]/,wu:/[孙孫]/}[id]);
   await expect(fort.locator('.banner-mark')).toHaveText(await banner.textContent());
   await expect(choice(id).locator('.fort-walls')).toHaveCount(0);
  }
  await expectColors(choice('wu'),'#000','#f85898');
  await expectColors(choice('shu'),'#000','#f8b800');
  await expectColors(choice('song_jian'),'#000','#f000ff');
  await expectColors(choice('ma_teng'),'#000','#ffffff');
 }
 await scenarios.selectOption('mainland208-10');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();
 await waitIdle(page);await tacticalDismiss(page);

 const ledger=page.locator('#inspector .faction-ledger');
 const allies=id=>ledger.locator('[data-faction-allies="'+id+'"]');
 await ledger.locator('summary').click();
 await expect(ledger.getByRole('columnheader')).toHaveText(['勢力','都市','同盟','現役','兵士','預備兵','金','糧']);
 await expect(allies('shu')).toHaveText('孫權');
 await expect(allies('wu')).toHaveText('劉備');
 await expect(allies('wei')).toHaveText('—');
 const weiLedgerIcon=ledger.locator('tr[data-faction-resources="wei"] .faction-city-icon');
 await expectColors(weiLedgerIcon,'#000','#0078f8');
 await expect(weiLedgerIcon).toHaveAttribute('color','#2467ac');
 await expect(weiLedgerIcon.locator('.banner-mark')).toHaveText('曹');
 await expect(weiLedgerIcon.locator('.fort-walls')).toHaveCount(0);
 const maLedgerIcon=ledger.locator('tr[data-faction-resources="ma_teng"] .faction-city-icon');
 await expectColors(maLedgerIcon,'#000','#ffffff');
 await expectColors(page.locator('#world-map .city-hit[data-owner="ma_teng"]').first(),'#000','#ffffff');
 const nativeBorder=marker('wei').locator('.castle-border');
 await expect(nativeBorder).toHaveAttribute('fill','#000');
 expect(await weiLedgerIcon.locator('.castle-border').evaluate(part=>part.getBBox().width)).toBe(
  await nativeBorder.evaluate(part=>part.getBBox().width));

 await page.locator('#utility-menu summary').click();
 await page.locator('#faction-diplomacy').click();
 const diplomacy=page.locator('#dialog [data-diplomacy-dialog]');
 await expect(diplomacy.locator('[data-command-books]')).toHaveAttribute('data-command-books-remaining','40');
 await diplomacy.locator('#diplomacy-target').selectOption('wu');
 await diplomacy.locator('#diplomacy-action').selectOption('alliance');
 await expect(diplomacy.locator('[data-diplomacy-stage]')).toHaveAttribute('data-diplomacy-stage','hateful');
 await expect(page.locator('#diplomacy-submit')).toBeDisabled();
 await diplomacy.locator('#diplomacy-target').selectOption('ma_teng');
 await expect(diplomacy.locator('[data-diplomacy-stage]')).toContainText('普通');
 await diplomacy.locator('#diplomacy-duration').fill('3');
 await page.locator('#diplomacy-submit').click();
 await expect(diplomacy.locator('[data-command-books]')).toHaveAttribute('data-command-books-remaining','39');
 await waitIdle(page);
 await closeDialog(page);
 await expect(page.locator('#event-dialog')).toBeVisible();
 await tacticalDismiss(page);

 if(await ledger.getAttribute('open')===null)await ledger.locator('summary').click();
 await expect(allies('wei')).toHaveText('馬超');
 await expect(allies('wu')).toHaveText('劉備');

 await page.locator('#utility-menu summary').click();
 await page.locator('#faction-diplomacy').click();
 await diplomacy.locator('#diplomacy-target').selectOption('ma_teng');
 await expect(diplomacy.locator('[data-goodwill-journey]')).toContainText(/預計 [1-9]\d* 日抵達/);
 const envoys=[];
 for(let dispatched=0;dispatched<2;dispatched++){
  envoys.push(await diplomacy.locator('#diplomacy-envoy').inputValue());
  await diplomacy.locator('#diplomacy-amount').fill('100');
  await page.locator('#diplomacy-submit').click();
  await waitIdle(page);
  await expect(diplomacy.locator('[data-diplomacy-envoys] li')).toHaveCount(dispatched+1);
  await expect(diplomacy.locator(`#diplomacy-envoy option[value="${envoys.at(-1)}"]`)).toHaveCount(0);
 }
 const pending=(await tacticalSave(page)).state.extension.diplomacy;
 expect(new Set(envoys).size).toBe(2);
 expect(pending.relations['ma_teng|wei']).toBeUndefined();
 expect(Object.values(pending.envoys).map(row=>row.target)).toEqual(['ma_teng','ma_teng']);
 await closeDialog(page);
 expect(errors.get(page)).toEqual([]);
});

function assertCurrentRules(saved){
 expect(saved.state.extension).toMatchObject({
  public_granary:{version:2,rotation:{version:1}},road_disasters:{version:19,epidemics:{}},
  agriculture:{mode:5,freight:{}},terrain_march:true,farmland:true,battle_rules_version:536,
  households:{social:{}},han_autonomy:{},strategy_council:{industry:{stage:8}},
  food:{stage:3},city_revenue:{version:1},taxation:{stage:5},fiscal_balance:4,grain_delivery:2,
  operational_rules:{stage:24,support:true,winter_supply:true},civic_affairs:{version:4},
  weather_rules_version:23,weather_forecast_version:231,winter_weather:{options:{exceptional_cold_wave:true}},
  transport_emergency_rules_version:222,regional_market_rules_version:301,regional_trade_automation:true,
  strategic_granary_rules_version:3021,strategic_granary:{features:{proactive:true,winter:true,relay:true,coordination:true,return_safety:true}},
  transport_capacity_rules_version:303,transport_capacity:{features:{concurrency:true,double_dispatch:true}},
  transshipment_rules_version:304,transport_infrastructure_rules_version:308,transport_coordination_rules_version:30412,
  route_safety_rules_version:3053,route_safety_mode:'full',army_ration_budget_rules_version:306,
  node_refill_rules_version:3062,node_wait_rules_version:307,ai_logistics_strategy_version:212,
  ai_logistics_policy:{occupation:true,after_six:60,no_source:55},grain_timing_rules_version:3083,
  monsoon_cargo_rules_version:3089,monsoon_followup_rules_version:30810,field_ambush_rules_version:310
 });
}

test('new campaigns select the latest experiments and localize the observer transport ledger',async({page})=>{
 await opening(page);
 await expect(page.locator('#setup-experiments,#disaster-options,.setup-winter,#campaign-rules,#survey-battles,#rule-fields')).toHaveCount(0);
 await expect(page.locator('#inspector')).not.toContainText(/実験ルール|實驗規則/);
 await expect(page.locator('#lifespan')).toBeVisible();
 await expect(page.locator('#difficulty')).toBeVisible();
 await page.locator('#begin-observation').click();
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','playing');
 await page.locator('#observer-toggle').click();
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','paused');
 const ledger=page.locator('#inspector [data-transport-coordination]');
 await expect(ledger.locator('summary')).toHaveText('輸送統籌',{useInnerText:true});
 if(!await ledger.locator('tbody tr').count()){
  await page.locator('#observer-step').click();
 }
 await expect(ledger.locator('tbody tr')).not.toHaveCount(0,{timeout:120_000});
 await waitIdle(page);
 await tacticalDismiss(page);
 const saved=await tacticalSave(page);
 assertCurrentRules(saved);
 expect(saved.state.extension.transport_coordination.features.pagination).toBe(true);
 expect(saved.state.extension.transport_coordination.features.meal_priority).toBe(true);
 expect(saved.state.extension.transport_coordination.features.route_reuse).toBe(true);
 if(await ledger.getAttribute('open')===null)await ledger.locator('summary').click();
 await expect(ledger.getByRole('columnheader',{name:'未覆蓋糧'})).toBeVisible();
 await ledger.screenshot({path:test.info().outputPath('coordination-zh-Hant.png')});
 await page.locator('#utility-menu summary').click();
 await page.locator('#language').selectOption('ja');
 await expect(ledger.locator('summary')).toHaveText('輸送調整',{useInnerText:true});
 if(await ledger.getAttribute('open')===null)await ledger.locator('summary').click();
 await expect(ledger.getByRole('columnheader',{name:'未充足糧'})).toBeVisible();
 await ledger.screenshot({path:test.info().outputPath('coordination-ja.png')});
 const rightmostVisible=await ledger.locator('.faction-ledger-scroll').evaluate(scroller=>{
  scroller.scrollLeft=scroller.scrollWidth;
  const tableEdge=scroller.querySelector('thead th:last-child').getBoundingClientRect().right;
  return tableEdge<=scroller.getBoundingClientRect().right+2;
 });
 expect(rightmostVisible).toBe(true);
 await expect(ledger.getByRole('columnheader',{name:'主な制約'})).toBeVisible();
 await ledger.screenshot({path:test.info().outputPath('coordination-ja-last-columns.png')});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2)).toBe(true);
 expect(errors.get(page)).toEqual([]);
});

test('city intelligence shows the development figures and uses the map name for headquarters',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland200-01');
 await page.locator('input[name=faction][value=wei]').check();
 const city='yingchuan';
 const mapLabel=()=>page.locator(`#world-map [data-city-label="${city}"]`).textContent();
 const assertFigures=async(source,locale)=>{
  const stats=page.locator(`#dialog [data-city-development="${city}"]:visible`);
  await expect(stats).toBeInViewport({ratio:0.75});
  await expect(stats.locator('dt')).toHaveText(['土地',locale==='ja'?'産業':'產業','人口','統治度']);
  await expect(stats.locator('dd')).toHaveText([
   `${source.land} / 999`,`${source.industry} / 999`,String(source.population),`${source.governance} / 100`
  ]);
 };
 await expect(page.locator(`#setup-summary [data-setup-faction-base="${city}"]`)).toHaveText(await mapLabel());
 await page.locator('#city-jump').selectOption(city);
 const previewCity=await page.evaluate(async id=>
  (await (await fetch('/api/city-preview?scenario=mainland200-01&city='+id)).json()).city,city);
 await assertFigures(previewCity.city_development,'zh-Hant');
 await page.locator('#dialog-language').selectOption('ja');
 await assertFigures(previewCity.city_development,'ja');
 await closeDialog(page);
 await expect(page.locator(`#setup-summary [data-setup-faction-base="${city}"]`)).toHaveText(await mapLabel());

 // With dynamic diplomacy seed 3 produces a real Longxi personnel report
 // on turn 4 under the earlier dispatch policy. No report is injected.
 await loadLegacyCampaign(page,{seed:3,ai_logistics_strategy_version:undefined,transport_coordination_rules_version:undefined},'observer');
 await waitIdle(page);
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','paused');
 await tacticalControl(page,'observer-toggle');
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','playing');
 await tacticalControl(page,'observer-toggle');
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','paused');
 await page.locator('#city-jump').selectOption(city);
 const ledger=page.locator('#inspector .faction-ledger');
 await ledger.locator('summary').click();
 await expect(ledger.locator('[data-faction-base="wei"]')).toHaveText(await mapLabel());
 const before=await tacticalSave(page);
 const ruler=before.state.extension.leaders.wei;
 const roster=before.state.cities[city].roster.officer_ids;
 expect(roster).toContain(ruler);
 await tacticalControl(page,'observer-city');
 await assertFigures(before.state.extension.city_development.cities[city],'ja');
 await page.locator('#dialog-language').selectOption('zh-Hant');
 await assertFigures(before.state.extension.city_development.cities[city],'zh-Hant');
 await page.locator('#dialog').screenshot({path:testInfo.outputPath('city-intelligence.png')});
 await page.locator(`[data-city-information-officer="${ruler}"]`).click();
 await expect(page.locator('[data-officer-payroll]:visible')).toHaveText('君主免領月俸',{useInnerText:true});
 await page.locator('#back-city-roster').click();
 await page.locator(`[data-city-information-officer="${roster.find(id=>id!==ruler)}"]`).click();
 await expect(page.locator('[data-officer-payroll]:visible')).toContainText(/月俸 資金\d+、糧\d+/,{useInnerText:true});
 await closeDialog(page);
 await expect(ledger.locator('[data-faction-base="wei"]')).toHaveText(await mapLabel());
 expect(await tacticalSave(page)).toEqual(before);
 const recordedCity=()=>page.evaluate(()=>Object.keys(view.catalog.logistics.personnel_decisions)[0]||null);
 let source=await recordedCity();
 for(let step=0;!source&&step<8;step++){
  await tacticalControl(page,'observer-step');await waitIdle(page);await tacticalDismiss(page);
  source=await recordedCity();
 }
 expect(source).toBeTruthy();
 await page.locator('#city-jump').selectOption(source);
 const report=page.locator('#inspector [data-transfer-decision]');
 await expect(report).toContainText('押運中',{useInnerText:true});
 await tacticalControl(page,'observer-city');
 await page.locator('#dialog-language').selectOption('ja');
 await expect(page.locator('#dialog [data-transfer-decision]')).toContainText('護送中',{useInnerText:true});
 expect(errors.get(page)).toEqual([]);
});

test('observer speed changes cadence without resuming a pause and city counts follow ownership',async({page})=>{
 await opening(page);
 // This resource fixture belongs to Liu Hong, irrespective of the title painting.
 await page.locator('#scenario').selectOption('mainland184-02');
 await page.locator('input[name=faction][value=han]').check();
 // Lady Liu is on the Henan roster with zero troops. Stock totals stay fixed.
 const hanResources=/金\s*24,?270\s*·\s*糧\s*808,?610\s*·\s*兵士\s*124,?000\s*·\s*預備兵\s*20,?717\s*·\s*現役\s*55/;
 const openingResources=page.locator('.faction-choice [data-faction-resources="han"]');
 const openingSummary=page.locator('#setup-summary');
 const openingHan=page.locator('.faction-choice:has(input[value="han"])');
 await expect(openingResources.locator(':scope > span').first()).toHaveText('都市 20');
 await expect(openingHan.locator('.faction-choice-heading .faction-choice-cities')).toHaveCount(0);
 await expect(openingResources).toHaveText(new RegExp('^\\s*都市\\s*20\\s*·\\s*'+hanResources.source));
 const layout=await openingHan.evaluate(row=>{
  const heading=row.querySelector('.faction-choice-heading').getBoundingClientRect();
  const resources=row.querySelector('.faction-choice-resources').getBoundingClientRect();
  const cities=row.querySelector('.faction-choice-cities').getBoundingClientRect();
  return {headingBottom:heading.bottom,resourceTop:resources.top,cityIndent:cities.left-resources.left};
 });
 expect(layout.resourceTop).toBeGreaterThanOrEqual(layout.headingBottom);
 expect(Math.abs(layout.cityIndent)).toBeLessThanOrEqual(1);
 for(const resources of [openingResources,openingSummary]){
  if(resources===openingResources)await expect(resources).toContainText(hanResources);
  else for(const [key,value] of Object.entries({gold:'24,270',grain:'808,610',troops:'124,000',reserve:'20,717',officers:'55人'})){
   await expect(resources.locator('[data-resource="'+key+'"] b')).toHaveText(value);
  }
  await expect(resources).not.toContainText('文吏');
 }
 const lifespan=page.locator('#lifespan');
 await expect(lifespan).toHaveAccessibleName('武將壽命');
 await expect(lifespan).toHaveValue('historical');
 await lifespan.selectOption('none');
 await page.locator('#scenario').selectOption('mainland217-07');
 await expect(lifespan).toHaveValue('none');
 await page.locator('#scenario').selectOption('mainland184-02');
 await expect(page.locator('#chapter-loading')).toHaveCount(0);
 // Freeze the clock before observation starts. A busy renderer may take
 // longer than one second between the two browser protocol messages.
 await page.clock.install({time:new Date('2026-01-01T00:00:00Z')});
 await page.clock.pauseAt(new Date('2026-01-01T00:01:00Z'));
 await page.locator('#begin-observation').press('Enter');
 const speed=page.locator('#observer-speed'),status=page.locator('#observer-status');
 const toggle=page.locator('#observer-toggle'),step=page.locator('#observer-step');
 const ledger=page.locator('#inspector .faction-ledger');
 const turn=async()=>(await tacticalSave(page)).state.turn;
 await expect(speed).toHaveValue('normal');
 await expect(speed).toHaveAccessibleName('觀戰速度');
 await expect(speed.locator('option')).toHaveText(['慢速','普通','快速','無等待']);
 await page.clock.runFor(180);
 await expect(status).toHaveAttribute('data-observer-state','playing');
 const openingSave=await tacticalSave(page);
 expect(openingSave.state.player).toBe('observer');
 expect(openingSave.state.extension.lifespan).toBe('none');
 const openingTurn=openingSave.state.turn;
 const readCityCounts=async save=>{
  const owned=Object.values(save.state.cities).reduce((counts,city)=>{
   if(city.owner!=='neutral')counts[city.owner]=(counts[city.owner]||0)+1;
   return counts;
  },{});
  const rows=await ledger.locator('tbody tr').evaluateAll(rows=>rows.map(row=>({
   faction:row.dataset.factionResources,
   count:Number(row.querySelector('[data-faction-cities]')?.textContent),
   base:row.querySelector('[data-faction-base]')?.dataset.cityId
  })));
  const expectedSeats=rows.map(r=>r.base).filter(Boolean).sort();
  const mapSeats=await page.locator('#realm-marks [data-headquarters]').evaluateAll(
   pins=>pins.map(pin=>pin.dataset.headquarters).sort());
  expect(mapSeats).toEqual(expectedSeats);
  const sorted=rows.map(row=>row.count);
  expect(sorted).toEqual([...sorted].sort((a,b)=>b-a));
  const shown=Object.fromEntries(rows.map(row=>[row.faction,row.count]));
  const declared=await page.evaluate(()=>Object.fromEntries(view.catalog.factions.map(row=>[row.id,row.city])));
  expect(Object.keys(shown)).toEqual(expect.arrayContaining(Object.keys(owned)));
  for(const {faction,count,base} of rows){
   expect(count,faction).toBe(owned[faction]||0);
   if(!count)expect(base).toBe('');
   else if(save.state.cities[declared[faction]]?.owner===faction)expect(base).toBe(declared[faction]);
   else expect(save.state.cities[base]?.owner).toBe(faction);
  }
  return shown;
 };
 await ledger.locator('summary').press('Enter');
 const headers=ledger.getByRole('columnheader');
 await expect(headers).toHaveText(['勢力','都市','本據','同盟','現役','兵士','預備兵','金','糧'],{useInnerText:true});
 const han=ledger.locator('tr[data-faction-resources="han"]');
 await expect(han.locator('[data-faction-allies]')).toHaveText('丁原、董卓、公孫瓚、馬騰、士燮、劉備、孫堅');
 await expect(ledger.locator('[data-faction-allies="yellow_turban"]')).toHaveText('—');
 await expect(han.locator('[data-faction-officers]')).toHaveText('55');
 await expect(han.locator('th + td')).toHaveAttribute('data-faction-cities','han');
 await expect(han.locator('[data-faction-troops]')).toHaveText(/^124,?000$/);
 await expect(han.locator('[data-faction-troops] + td')).toHaveText(/^20,?717$/);
 const checkLedgerColumns=async()=>{
  const columns=await headers.evaluateAll(nodes=>nodes.map(node=>({
   width:node.getBoundingClientRect().width,padding:getComputedStyle(node).paddingInline
  })));
  const widths=columns.map(column=>column.width);
  expect(Math.max(...widths)-Math.min(...widths)).toBeLessThanOrEqual(1);
  const alignments=await ledger.locator('th,td').evaluateAll(
   cells=>[...new Set(cells.map(cell=>getComputedStyle(cell).textAlign))]
  );
  expect(alignments).toEqual(['center']);
  expect(columns[1].padding).toBe(columns[2].padding);
  const [cityPadding,basePadding]=await han.locator('[data-faction-cities],[data-faction-base]').evaluateAll(
   nodes=>nodes.map(node=>getComputedStyle(node).paddingInline)
  );
  expect(cityPadding).toBe(basePadding);
 };
 await checkLedgerColumns();
 const openingCounts=await readCityCounts(openingSave);
 const finishTurn=async expected=>{
  await expect.poll(turn).toBe(expected);
  await expect.poll(()=>page.evaluate(()=>view.game.turn)).toBe(expected);
  await page.clock.runFor(180);
  await waitIdle(page);
 };
 const expectNextAfter=async(delay,previous)=>{
  await page.clock.runFor(delay-1);
  expect(await turn()).toBe(previous);
  await page.clock.runFor(1);
  await finishTurn(previous+1);
 };

 // Change before the original 1.8-second timer expires and exercise the
 // first slow boundary. A stale pending timer would cause an early turn.
 const speedControl=await speed.elementHandle();
 await speed.selectOption('slow');
 await expectNextAfter(3600,openingTurn);
 // Each scheduled chapter must pause autoplay until it is acknowledged.
 const acknowledgeChapters=async(...keys)=>{
  await page.clock.runFor(16);
  for(const key of keys){
   const chapter=page.locator('#event-dialog [data-event-kind="historical_arc_'+key+'"]');
   await expect(chapter).toBeVisible();
   await chapter.locator('[data-event-next]').press('Enter');
  }
  await expect(page.locator('#event-dialog')).toBeHidden();
 };
 await acknowledgeChapters('scarves','zhuo');
 await readCityCounts(await tacticalSave(page));
 expect(await speed.evaluate((node,original)=>node===original,speedControl)).toBe(true);
 await speedControl.dispose();
 await expect(speed).toHaveValue('slow');
 await speed.selectOption('fast');
 await expectNextAfter(600,openingTurn+1);
 const countsAfterCapture=await readCityCounts(await tacticalSave(page));
 expect(countsAfterCapture).not.toEqual(openingCounts);
 await expect(speed).toHaveValue('fast');

 await toggle.press('Enter');
 await expect(status).toHaveAttribute('data-observer-state','paused');
 const paused=await tacticalSave(page);
 await speed.selectOption('normal');
 await page.locator('#utility-menu summary').press('Enter');
 await page.locator('#language').selectOption('ja');
 await expect(speed).toHaveAccessibleName('観戦速度');
 await expect(speed.locator('option')).toHaveText(['低速','標準','高速','待機なし']);
 await expect(speed).toHaveValue('normal');
 await expect(headers).toHaveText(['勢力','都市','本拠','同盟','現役','兵士','予備兵','金','糧'],{useInnerText:true});
 await checkLedgerColumns();
 await page.locator('#utility-menu summary').press('Enter');
 await page.clock.runFor(3600);
 expect(await tacticalSave(page)).toEqual(paused);
 await expect(status).toHaveAttribute('data-observer-state','paused');
 await step.press('Enter');
 await finishTurn(openingTurn+3);
 await page.clock.runFor(3600);
 expect(await turn()).toBe(openingTurn+3);
 await toggle.press('Enter');
 await expectNextAfter(1800,openingTurn+3);
 await acknowledgeChapters('zoujing');
 await toggle.press('Enter');
 await expect(status).toHaveAttribute('data-observer-state','paused');
 const resumed=await tacticalSave(page);
 expect(resumed.state.extension.lifespan).toBe('none');
 await page.locator('#load').press('Enter');
 await page.locator('#save-file').setInputFiles({name:'observer-lifespan.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(resumed))});
 await expect(page.locator('#dialog')).toBeHidden();await page.clock.runFor(180);await waitIdle(page);
 expect(await tacticalSave(page)).toEqual(resumed);
 await speed.selectOption('instant');
 await step.press('Enter');
 await expect.poll(turn).toBe(resumed.state.turn+1);
 await waitIdle(page); // The clock is paused, so a fixed command delay would stall here.
 await expect(status).toHaveAttribute('data-observer-state','paused');
 expect(errors.get(page)).toEqual([]);
});

test('city road beds survive hidden castles, shared inland reaches draw once and ruler portraits stay centered',async({page},testInfo)=>{
 await opening(page);await page.locator('#scenario').selectOption('mainland207-09');await page.locator('input[name=faction][value=shu]').check();
 // Check the new default first. The channel samples below use campaign projection coordinates.
 await expect(page.locator('#world-map #map-landscape')).toHaveAttribute('data-season','autumn');
 await expect(page.locator('#world-map #map-landscape > image')).toHaveCount(0);
 await expect(page.locator('#world-map')).toHaveAttribute('data-rim','510');
 await expect(page.locator('#world-map > image').first()).toHaveAttribute('href',/map-426\/(?:atlas[124]\/)?expanded[.]webp[?]v=[a-f0-9]{64}$/);
 const wash=page.locator('#map-realm-colour');
 await expect(wash).toHaveAttribute('aria-pressed','true');
 const tint=page.locator('#realm-areas .realm-tints');
 const pigments=()=>tint.evaluate(el=>[getComputedStyle(el).opacity,getComputedStyle(el).filter]);
 const atlas=await pigments();
 await page.locator('#map-closeup').click();
 await expect(page.locator('#map-detail image').first()).toBeVisible();
 const stamp=await page.locator('script[data-gis]').getAttribute('data-gis');
 expect(stamp).toMatch(/^[a-f0-9]{64}$/);
 for(const href of await page.locator('#map-detail image').evaluateAll(nodes=>nodes.map(n=>n.getAttribute('href')))){
  expect(href).toMatch(new RegExp('/assets/map-426/(?:(?:d4|d6|mid|d12)/)?eqc-[0-9]+-[0-9]+[.]webp[?]v='+stamp+'$'));
 }
 expect(await pigments()).toEqual(atlas);
 for(const selector of ['#world-map > image','#map-detail image']){
  const layer=page.locator(selector).first();
  await expect(layer).toHaveCSS('filter','none');
  await expect(layer).toHaveCSS('image-rendering','auto');
 }
 await expect(page.locator('#world-map :is(.fort-ground,#fort-foot,#shore-brushes)')).toHaveCount(0);
 await page.locator('#all-map').click();
 await wash.click();
 await expect(page.locator('#realm-areas .realm-tints')).toHaveCSS('opacity','0');
 await page.locator('#map-projection').click();
 await expect(page.locator('#world-map[data-projection=laea][data-gis] > image[data-atlas]')).toHaveAttribute('data-projected','ready');
 await expect(page.locator('#world-map #gis-roads')).toHaveCount(1);
 await expect(wash).toHaveAttribute('aria-pressed','false');
 await page.locator('#map-projection').click();
 await expect(page.locator('#world-map')).toHaveAttribute('data-projection','eqc');
 // The fixed 4x pixel samples and old road beds below are specifically the
 // compatibility renderer, used when the projection module is unavailable.
 await page.evaluate(()=>{delete globalThis.GameLambert;});
 await page.locator('#map-projection').click();
 await expect(wash).toHaveAttribute('aria-pressed','false');
 await expect(page.locator('#realm-areas .realm-tints')).toHaveCSS('opacity','0');
 await wash.click();
 await expect(page.locator('#realm-areas .realm-tints')).not.toHaveCSS('opacity','0');
 const portrait=page.locator('#setup-summary .portrait-frame');await portrait.scrollIntoViewIfNeeded();
 const aligned=await page.locator('#setup-summary').evaluate(node=>{const a=node.querySelector('.portrait-frame').getBoundingClientRect(),b=node.querySelector('.setup-summary-copy').getBoundingClientRect();return {portrait:(a.left+a.right)/2,copy:(b.left+b.right)/2,height:a.height,gap:b.top-a.bottom};});
 expect(aligned.height).toBeGreaterThanOrEqual(108);expect(aligned.gap).toBeGreaterThanOrEqual(0);expect(Math.abs(aligned.portrait-aligned.copy)).toBeLessThan(.6);
 await historyScreenshot(page,testInfo,'ruler-portrait-centered',{fullPage:false});
 const map=page.locator('#world-map');await expect(map.locator('[data-city-road-bed]')).toHaveCount(1);await expect(map.locator('.city-hit[data-city=yidu]')).toHaveCount(0);await expect(map.locator('[data-inactive-city=yidu]')).toHaveCount(1);
 // Sample fixed projected channel cells on the final 4x painting, including under bridges.
 // A correct hydrology source alone does not prove that players can see it.
 await expect.poll(()=>page.evaluate(async()=>await GameMapTerrain.controller.ready)).toBe(true);
 await expect(map.locator('#map-landscape')).toHaveAttribute('data-season','autumn');
 await expect(map.locator('#map-landscape > image')).toHaveCount(0);
 await expect(map.locator('.city-tablet').first()).toBeVisible();
 await expect(map.locator('.map-fort').first()).toBeVisible();
 const allArt=await map.locator('image.fort-art').evaluateAll(nodes=>Promise.all(nodes.map(async node=>{
  const img=new Image();img.src=node.getAttribute('href');await img.decode();
  return {src:img.src,width:img.naturalWidth,filter:getComputedStyle(node).imageRendering};
 })));
 const fortArt=allArt.filter(f=>!f.src.includes('/assets/regional/'));
 const regional=allArt.filter(f=>f.src.includes('/assets/regional/'));
 expect(regional.filter(f=>f.src.includes('/town-'))).toHaveLength(48);
 expect(regional.filter(f=>f.src.includes('/port-'))).toHaveLength(21);
 expect(new Set(regional.map(f=>f.src)).size).toBe(69);
 const localNames=regional.map(f=>new URL(f.src).pathname.split('/').at(-1));
 for(const asset of ['town-xiongnu-outpost','town-xiongnu-normal','town-xiongnu-large',
                     'town-xiongnu-giant','port-xiongnu-river','port-xiongnu-sea']){
  expect(localNames).toContain(asset+'.webp');
 }
 for(const icon of regional){
  expect(icon.width).toBeGreaterThanOrEqual(192);
  expect(icon.filter).toBe('auto');
 }
 expect(fortArt).toHaveLength(4);
 for(const fort of fortArt){
  expect(fort.src).toMatch(/\/assets\/map-fort-(normal|large|giant|outpost)\.webp\?v=[a-f0-9]{64}$/);
  expect(fort.width).toBeGreaterThanOrEqual(192);
  expect(fort.filter).toBe('auto');
 }
 expect(new Set(fortArt.map(f=>f.src)).size).toBe(4);
 const visibleWater=await map.evaluate(async svg=>{
  const background=[...svg.children].find(node=>node.localName==='image');
  const href=background.getAttribute('href'),image=new Image();image.src=href;await image.decode();
  const canvas=document.createElement('canvas');canvas.width=image.naturalWidth;canvas.height=image.naturalHeight;
  const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(image,0,0);
  return {href,size:[image.naturalWidth,image.naturalHeight],filter:getComputedStyle(background).imageRendering,
   retired:[[458,424],[460,442]].map(([x,y])=>[...ctx.getImageData(x*4+4,y*4+4,1,1).data]),
   points:[[490,414],[498,434],[506,438],[510,448],[514,450],[516,456],[522,458],[530,466],[828,158],[758,192],[796,166],[806,146],[816,370],[456,424],[466,442],[400,546],[395,566],[435,546],[704,206],[608,312],[900,330],[944,392],[902,382]].map(([x,y])=>({x,y,rgba:[...ctx.getImageData(x*4+4,y*4+4,1,1).data]}))};
 });
 expect(visibleWater.href).toMatch(/\/assets\/map-regions\.webp\?v=[a-f0-9]{64}$/);
 expect(visibleWater.size).toEqual([5408,4096]);
 expect(visibleWater.filter).toBe('auto');
 // Old Min headwater and Qingyi bends must be dry in the same image.
 for(const [r,g,b,a] of visibleWater.retired){
  expect(a).toBe(255);
  expect(b-g).toBeLessThan(0);
 }
 for(const {x,y,rgba:[r,g,b,a]} of visibleWater.points){
  expect(a).toBe(255);
  expect(b-r,`River at ${x},${y}`).toBeGreaterThan(65);
  expect(b-g,`River at ${x},${y}`).toBeGreaterThan(8);
 }
 await expect(map.locator('#city-road-bed-mask,[data-terrain-repair],image[href*="map-city-ground"]')).toHaveCount(0);
 const paths=await map.locator('[data-city-road-bed] #map-land-geometry').getAttribute('d');expect(paths).toMatch(/(?:M|L)678\.608 455\.395/);expect(paths).toMatch(/(?:M|L)712\.909 310\.053/);expect(paths).toMatch(/(?:M|L)669 313/);
 await expect(map.locator('use.road-line[href="#map-land-geometry"]')).toHaveCount(1);
 const ink=await map.locator('#map-land-geometry,path.road-underlay').evaluateAll(nodes=>{
  const edges=new Set(),duplicates=[];
  for(const node of nodes){
   for(const part of node.getAttribute('d').split(/(?=M)/)){
    const points=part.slice(1).split('L');
    for(let i=1;i<points.length;i++){
     const key=[points[i-1],points[i]].sort().join(':');
     if(edges.has(key))duplicates.push(key);
     edges.add(key);
    }
   }
  }
  return {count:edges.size,duplicates};
 });
 expect(ink.count).toBeGreaterThan(500);
 expect(ink.duplicates).toEqual([]);
 const reachKeys=await map.locator('path.river-lane').evaluateAll(nodes=>nodes.map(node=>node.getAttribute('data-river-reach')));expect(reachKeys.length).toBeGreaterThan(15);expect(reachKeys.every(Boolean)).toBe(true);expect(new Set(reachKeys).size).toBe(reachKeys.length);
 const layers=await map.evaluate(svg=>{const nodes=[...svg.children];return {bed:nodes.findIndex(n=>n.hasAttribute('data-city-road-bed')),firstCastle:nodes.findIndex(n=>n.classList.contains('city-hit'))};});expect(layers.bed).toBeLessThan(layers.firstCastle);
 // Diagnostic camera changes affect only SVG presentation in this isolated
 // browser. They never inject campaign state, move cities or execute orders.
 for(const [id,x,y] of [['hedong',673.537,295.221],['henei',730.92,298.904],['xiangyang',699.01,402.823]]){
  const hit=map.locator('.city-hit[data-city="'+id+'"] .city-hit-area');
  await expect(hit).toHaveAttribute('x',String(x-21));
  await expect(hit).toHaveAttribute('y',String(y-21));
  expect(paths).toContain(x+' '+y);
 }
 const originalBox=await map.getAttribute('viewBox');await map.scrollIntoViewIfNeeded();
 expect(await map.evaluate(svg=>svg.querySelector('.banner-silk').getBBox().width)).toBeGreaterThanOrEqual(13);
 await expect(map.locator('.banner-silk').first()).toHaveAttribute('fill','currentColor');
 const geometry=await map.evaluate(svg=>Array.from(svg.querySelectorAll('.city-hit'),hit=>{
  const image=hit.querySelector('.fort-walls');
  if(!image)return null;
  const outline=hit.querySelector('.city-outline').getBoundingClientRect(),castle=image.getBoundingClientRect();
  const scale=hit.querySelector('.city-outline').getScreenCTM().a;
  // Only walls shrink for crowding. Undo that transform about the seat
  // before checking the original one-unit gap on all four sides.
  const fit=Number(getComputedStyle(image).getPropertyValue('--wall-fit'));
  if(!(fit>0&&fit<=1))throw Error('invalid wall scale '+hit.dataset.city);
  const dx=(outline.width-2*scale)*(1-fit)/2,dy=(outline.height-2*scale)*(1-fit)/2;
  const topShift=scale*(1-fit);
  return [hit.dataset.city,hit.querySelector('.map-fort').dataset.tier,image.getAttribute('href').startsWith('#town-'),
   hit.querySelector('.city-hit-area').getBBox().width,hit.querySelector('.city-outline').getBBox().width,
   [castle.left-outline.left-dx,castle.top-outline.top-dy+topShift,
    outline.right-castle.right-dx,outline.bottom-castle.bottom-dy-topShift].map(n=>n/scale)];
 }).filter(Boolean));
 for(const [id,tier,regional,hit,width,gaps] of geometry){
  expect(hit,id).toBe(42);
  const widths=regional?{giant:38,large:32,normal:26,outpost:15.5}:{giant:44,large:38,normal:31,outpost:26};
  expect(width,id).toBe(widths[tier]);
  for(const gap of gaps)expect(Math.abs(gap-1),id).toBeLessThan(.1);
 }
 for(const[name,box]of [
  ['haihe','684 44 300 221'],
  ['huai-basin','708 261 292 204'],
  ['standards','679 213 160 108'],
  ['taiwan-strait','837 552 277 208'],
  ['isan','284 826 283 198'],
  ['luzon-plains','904 801 208 223'],
  ['southern','408 628 421 316'],
  ['leizhou','472 645 354 237'],
  ['leizhou-matched','526 692 215 164'],
  ['pearl-estuary','669 655 160 114'],
  ['ryukyu','1005 460 301 213'],
  ['han-yangtze','457 292 448 306'],
  ['yellow-course','155 68 772 489'],
  ['pujin','547 250 198 144'],
  ['qinshu','410 262 270 178'],
  ['regional-overview','0 0 1352 1024'],
  ['regional-north','377 9 742 416'],
  ['hexi','119 2 405 265'],
  ['sichuan-rivers','293 332 373 262'],
  ['plains','648 187 300 228'],
  ['painted-qinling','447 237 306 205'],
  ['painted-city','350 375 230 144'],
  ['luoyang-hongnong-roads','593 261 196 126'],
  ['linjiang-absent-road-junction','602 395 176 128'],
 ]){
  await map.evaluate((svg,viewBox)=>svg.setAttribute('viewBox',viewBox),box);const path=join(testInfo.outputDir,name+'.png');await map.screenshot({path});await testInfo.attach(name,{path,contentType:'image/png'});
 }
 const hidden=await page.addStyleTag({content:'#world-map .city-hit,#world-map .map-city-name{visibility:hidden}'});const emptyPath=join(testInfo.outputDir,'road-junction-without-city-icons.png');await map.screenshot({path:emptyPath});await testInfo.attach('road-junction-without-city-icons',{path:emptyPath,contentType:'image/png'});await hidden.evaluate(node=>node.remove());await map.evaluate((svg,viewBox)=>svg.setAttribute('viewBox',viewBox),originalBox);
 await page.locator('#begin').click();await waitForEnabled(page,'#allocate',90_000);await waitIdle(page);await dismissHistoryOpening(page);await expect(page.locator('#map-date')).toHaveAttribute('datetime','0207-09-01');await expect(page.locator('#world-map [data-city-road-bed]')).toHaveCount(1);
 if(!testInfo.project.use.hasTouch){
  const city=map.locator('.city-hit[data-city=wei]');
  await map.evaluate(svg=>{
   const hit=svg.querySelector('[data-city="wei"] .city-hit-area').getBBox();
   svg.setAttribute('viewBox',[hit.x-74,hit.y-39,190,120].join(' '));
  });
  await city.locator('.city-hit-area').hover();
  await expect(city.locator('.city-outline')).toHaveCSS('stroke','rgb(255, 220, 118)');
  await map.screenshot({path:join(testInfo.outputDir,'hover.png')});
 }
 expect(errors.get(page)).toEqual([]);
});

test('dialogs, language, limits, save/load and automatic recovery use the real campaign',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland217-07');
 const shu=page.locator('input[name=faction][value=shu]');
 await expect(shu).toHaveCount(1);await shu.check();
 const selectedPortrait=page.locator('#setup-summary .setup-ruler-portrait [data-portrait-person]');await expect(selectedPortrait).toHaveAttribute('data-portrait-person','san14-candidate-0952');await selectedPortrait.scrollIntoViewIfNeeded();await expect.poll(()=>selectedPortrait.locator('img').evaluate(node=>node.complete&&node.naturalWidth>0)).toBe(true);
 await historyScreenshot(page,testInfo,'selected-faction-ruler',{fullPage:false});
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);
 // A real new campaign presents its illustrated opening event before commands.
 // Acknowledge that visible modal instead of forcing clicks through its backdrop.
 const openingEvent=page.locator('#event-dialog');
 await expect(openingEvent).toBeVisible();
 await expect(openingEvent.locator('#event-title')).not.toBeEmpty();
 await assertEventScene(page,openingEvent,'campaign-start');
 const dismissBatch=openingEvent.locator('[data-event-skip]');
 await (await dismissBatch.count()?dismissBatch:openingEvent.locator('[data-event-next]')).click();
 await expect(openingEvent).not.toBeVisible();
 await expect(page.locator('.city-command-tabs [role=tab]')).toHaveCount(4);
 const boxes=await page.locator('.court-orders button').evaluateAll(nodes=>nodes.map(node=>{const r=node.getBoundingClientRect();return {top:Math.round(r.top),left:Math.round(r.left),width:r.width,height:r.height};}));
 expect(boxes).toHaveLength(6);
 expect(new Set(boxes.map(b=>b.top)).size).toBe(2);
 expect(new Set(boxes.map(b=>b.left)).size).toBe(3);
 expect(new Set(boxes.map(b=>b.left+'-'+b.top)).size).toBe(6);
 for(const box of boxes){expect(box.width).toBeGreaterThanOrEqual(44);expect(box.height).toBeGreaterThanOrEqual(44);}
 expect(await page.locator('#inspector .resources dt').allTextContents()).toEqual(['資金','糧','預備兵']);
 const pairs=await page.locator('#inspector .resources .resource-pair').evaluateAll(nodes=>nodes.map(node=>{const a=node.querySelector('dt').getBoundingClientRect(),b=node.querySelector('dd').getBoundingClientRect();return{a:a.top,b:b.top};}));expect(pairs).toHaveLength(3);for(const pair of pairs)expect(Math.abs(pair.a-pair.b)).toBeLessThanOrEqual(3);
 const icons=page.locator('.city-command-tabs .command-icon');
 await expect(icons).toHaveCount(4);
 for(const icon of await icons.all()){
  await expect(icon).toBeVisible();await expect(icon).toHaveCSS('background-image',/court-orders[.]webp/);
  await expect.poll(()=>icon.locator('img[data-original-ui]').evaluate(node=>node.complete&&node.naturalWidth>0)).toBe(true);
 }
 await page.locator('#city-command-tab-army').focus();await page.keyboard.press('End');
 await expect(page.locator('#city-command-tab-town')).toBeFocused();await expect(page.locator('#city-command-panel-town')).toBeVisible();
 await page.keyboard.press('Home');await expect(page.locator('#city-command-tab-city')).toBeFocused();
 await page.keyboard.press('ArrowRight');await expect(page.locator('#city-command-tab-army')).toBeFocused();
 if(testInfo.project.name==='touch-chromium'){
  const toggle=page.locator('#inspector-toggle');await expect(toggle).toBeVisible();await expect(toggle).toHaveAttribute('aria-expanded','true');
  await toggle.click();await expect(page.locator('#inspector')).toBeHidden();await expect(toggle).toHaveAttribute('aria-expanded','false');
  await page.locator('#inspector-compact-information').click();await expect(page.locator('.city-information')).toBeVisible();await closeDialog(page);
  await expect(page.locator('#inspector')).toBeHidden();await toggle.click();await expect(page.locator('#inspector')).toBeVisible();
 }
 if(testInfo.project.name==='desktop-chromium'){
  const originalViewport=page.viewportSize();await page.setViewportSize({width:1280,height:720});
  await expect(page.locator('#recruit')).toBeInViewport();
  const boundary=await page.locator('#recruit').evaluate(node=>({bottom:node.getBoundingClientRect().bottom,footer:document.querySelector('#city-command-footer').getBoundingClientRect().top}));
  expect(boundary.bottom).toBeLessThanOrEqual(boundary.footer);
  await historyScreenshot(page,testInfo,'original-city-commands',{fullPage:false});await page.setViewportSize(originalViewport);
 }else await historyScreenshot(page,testInfo,'original-city-commands',{fullPage:false});
 const city=await page.locator('#city-jump').inputValue();
 await page.locator('#load').click();
 await expect(page.locator('[data-autosave-recover]').first()).toBeVisible();
 await closeDialog(page);

 await openAllocation(page);
 const officer=await page.locator('#allocation-officer').inputValue();
 const original=Number(await page.locator('#allocation-troops').inputValue());
 expect(original).toBeGreaterThan(0);
 const maximum=await page.locator('#allocation-troops').getAttribute('max');
 await page.locator('#allocation-troops').fill('999999999');
 await expect(page.locator('#allocation-troops')).toHaveValue(maximum);
 await page.locator('#allocation-max').click();
 await expect(page.locator('#allocation-troops')).toHaveValue(maximum);
 await page.locator('#dialog-language').selectOption('ja');
 await expect(page.locator('html')).toHaveAttribute('lang','ja');
 await expect(page.locator('#dialog-title')).toContainText('兵の編制',{useInnerText:true});
 expect(await page.locator('#inspector .resources dt').allTextContents()).toEqual(['資金','糧','予備兵']);
 await expect(page.locator('#allocation-officer')).toHaveValue(officer);
 await page.locator('#dialog-language').selectOption('zh-Hant');
 await expect(page.locator('html')).toHaveAttribute('lang','zh-Hant');
 await expect(page.locator('#allocation-officer')).toHaveValue(officer);
 await closeDialog(page);

 const downloaded=page.waitForEvent('download');
 await page.locator('#save').click();
 const baseline=await readFile(await(await downloaded).path(),'utf8');
 expect(JSON.parse(baseline)).toMatchObject({format:'three-kingdoms-remake-save',version:3});
 await openAllocation(page);await setTroops(page,0);await closeDialog(page);
 await page.locator('#load').click();await page.locator('#load-local').click();
 await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 await page.locator('#city-jump').selectOption(city);
 await openAllocation(page);await page.locator('#allocation-officer').selectOption(officer);
 await expect(page.locator('#allocation-troops')).toHaveValue(String(original));
 await setTroops(page,0);await closeDialog(page);
 await page.locator('#load').click();
 await page.locator('[data-autosave-recover]').first().click();
 await expect(page.locator('#recover-confirm')).toBeVisible();
 await page.locator('#dialog-language').selectOption('ja');
 await expect(page.locator('#dialog-title')).toHaveText('復元の確認',{useInnerText:true});
 await page.locator('#recover-cancel').click();
 await expect(page.locator('[data-autosave-recover]').first()).toBeVisible();
 await page.locator('[data-autosave-recover]').first().click();
 await page.locator('#recover-confirm').click();
 await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 await page.locator('#city-jump').selectOption(city);
 await openAllocation(page);await page.locator('#allocation-officer').selectOption(officer);
 await expect(page.locator('#allocation-troops')).toHaveValue(String(original));
 await closeDialog(page);
 // Compare another visible export, rather than accepting matching labels alone.
 const restoredDownload=page.waitForEvent('download');await page.locator('#save').click();
 const restored=await readFile(await(await restoredDownload).path(),'utf8');
 expect(restored).toBe(baseline);

 // Only the browser-copy write fails. The actual download must still contain the raw save.
 await page.evaluate(()=>{
  const original=Storage.prototype.setItem;
  Storage.prototype.setItem=function(key,value){
   if(key!=='three-kingdoms-save')return original.call(this,key,value);
   Storage.prototype.setItem=original;
   throw new DOMException('Storage quota reached','QuotaExceededError');
  };
 });
 const quotaDownload=page.waitForEvent('download');
 await page.locator('#save').click();
 expect(await readFile(await(await quotaDownload).path(),'utf8')).toBe(baseline);
 await expect(page.locator('#notice')).toHaveText('JSONファイルのダウンロードを開始しました。このブラウザーには保存できませんでした。');
 expect(await page.evaluate(()=>localStorage.getItem('three-kingdoms-save'))).toBe(baseline);

 // Re-sign the unchanged campaign state for a different catalog using the save format's JSON rules.
 const olderSave=execFileSync('python3',['-B','-c',`
import hashlib, json, sys
save = json.load(sys.stdin)
save.pop('checksum')
save['catalog_sha256'] = '1' * 64
canonical = json.dumps(save, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
save['checksum'] = hashlib.sha256(canonical.encode()).hexdigest()
print(json.dumps(save, ensure_ascii=False))
`],{input:baseline,encoding:'utf8'});
 await page.locator('#load').click();
 await page.locator('#dialog-language').selectOption('ja');
 const fileInput=page.locator('#save-file'),loadError=page.locator('#load-save-error');
 await fileInput.setInputFiles({name:'older.json',mimeType:'application/json',buffer:Buffer.from(olderSave)});
 await expect(loadError).toBeVisible();
 await expect(loadError).toContainText('現在のシナリオの版と互換性がありません');
 await waitIdle(page);
 const tamperedSave=JSON.parse(olderSave);
 tamperedSave.checksum='0'.repeat(64);
 await fileInput.setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(tamperedSave))});
 await expect(loadError).toContainText('破損しているか、形式が正しくありません');
 await expect(page.locator('#notice')).toHaveClass(/\berror\b/);
 await waitIdle(page);
 await closeDialog(page);
 const rejectedDownload=page.waitForEvent('download');await page.locator('#save').click();
 expect(await readFile(await(await rejectedDownload).path(),'utf8')).toBe(baseline);
 // A new Worker after reload must recover from browser storage, not old memory.
 await page.reload();await enterScenarioMenu(page);
 await page.locator('#load').click();await page.locator('[data-autosave-recover]').first().click();
 await page.locator('#recover-confirm').click();await waitIdle(page);
 await expect(page.locator('#dialog')).not.toBeVisible();
 const reloadedDownload=page.waitForEvent('download');await page.locator('#save').click();
 expect(await readFile(await(await reloadedDownload).path(),'utf8')).toBe(baseline);
 await page.locator('#load').click();
 await page.screenshot({path:testInfo.outputPath('save-recovery.png'),fullPage:true});
 expect(errors.get(page)).toEqual([]);
});

test('map mouse/touch pan and zoom stay bounded without accidental city inspection',async({page},testInfo)=>{
 await opening(page);
 const map=page.locator('#world-map');
 await expect(map).toHaveAttribute('data-zoom','1');
 await expect(page.locator('#map-zoom-out')).toBeDisabled();
 for(let step=0;step<3;step++)await page.locator('#map-zoom-in').click();
 const before=await map.getAttribute('viewBox'),box=await map.boundingBox();
 const x=box.x+box.width*.5,y=box.y+box.height*.4;
 if(testInfo.project.use.hasTouch){
  const cdp=await page.context().newCDPSession(page);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
  for(let step=1;step<=8;step++)await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:x+step*6,y:y+step*3}]});
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await expect(map).not.toHaveAttribute('viewBox',before);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{id:1,x:x-20,y},{id:2,x:x+20,y}]});
  for(let step=1;step<=7;step++)await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{id:1,x:x-20-step*10,y},{id:2,x:x+20+step*10,y}]});
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  expect(Number(await map.getAttribute('data-zoom'))).toBeGreaterThan(4);
  await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{id:1,x:x-90,y},{id:2,x:x+90,y}]});
  for(let step=1;step<=8;step++){const radius=90-step*10.75;await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{id:1,x:x-radius,y},{id:2,x:x+radius,y}]});}
  await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await expect(map).toHaveAttribute('data-zoom','1');await cdp.detach();
 }else{
  await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+48,y+24,{steps:8});await page.mouse.up();
  await expect(map).not.toHaveAttribute('viewBox',before);
  for(let step=0;step<6;step++)await page.mouse.wheel(0,-1200);
  await expect(map).toHaveAttribute('data-zoom','32');
  for(let step=0;step<6;step++)await page.mouse.wheel(0,1200);
  await expect(map).toHaveAttribute('data-zoom','1');
 }
 await expect(page.locator('#dialog')).not.toBeVisible();
 let saw24=false;
 for(let step=0;step<20;step++){
  if(await map.getAttribute('data-zoom')==='24')saw24=true;
  if(await page.locator('#map-zoom-in').isDisabled())break;
  await page.locator('#map-zoom-in').click();
 }
 await expect(map).toHaveAttribute('data-zoom','32');
 expect(saw24).toBe(true);
 await expect(page.locator('#map-zoom-in')).toBeDisabled();
 await expect(page.locator('#map-zoom')).toHaveText('3200%');
 await page.locator('#all-map').click();
 await expect(map).toHaveAttribute('data-zoom','1');
 await expect(page.locator('#map-zoom-out')).toBeDisabled();
 await map.locator('.city-hit').first().focus();await page.keyboard.press('Enter');
 await expect(page.locator('#dialog')).toBeVisible();
 await expect(page.locator('#dialog-title')).not.toBeEmpty();await closeDialog(page);
 const width=await page.evaluate(()=>({body:document.documentElement.scrollWidth,viewport:document.documentElement.clientWidth}));
 expect(width.body).toBeLessThanOrEqual(width.viewport);
 await page.screenshot({path:testInfo.outputPath('map-navigation.png'),fullPage:true});
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=liu_yan]').check();
 const checkDock=async()=>{
  const mapBox=await map.boundingBox(),dockBox=await page.locator('.map-dock').boundingBox();
  expect(dockBox.y).toBeGreaterThanOrEqual(mapBox.y+mapBox.height-.5);
  expect(await page.locator('.map-dock').evaluate(el=>el.scrollWidth-el.clientWidth)).toBeLessThanOrEqual(0);
 };
 await checkDock();
 // The GIS projection paints all four classes in one shared path.
 await expect(map).toHaveAttribute('data-gis','426');
 await expect(map.locator('use.road-line[href="#gis-roads"]')).toHaveCount(1);
 await expect(map.locator('#gis-roads')).toHaveAttribute('vector-effect','non-scaling-stroke');
 // The larger northern/western extent falls below the small-ink threshold on a phone.
 await expect(map).toHaveAttribute('data-ink',testInfo.project.use.hasTouch?'small':'normal');
 await expect(map.locator('use.road-line[href="#gis-roads"]')).toHaveCSS('stroke-width',testInfo.project.use.hasTouch?'1px':'1.25px');
 await page.locator('#map-projection').click();
 await expect(map).toHaveAttribute('data-projection','laea');
 await expect(map.locator('image[data-projected=ready]')).toHaveCount(1);
 await expect(map.locator('use.road-line[href="#gis-roads"]')).toHaveCount(1);
 await expect(map.locator('#gis-roads')).toHaveAttribute('vector-effect','non-scaling-stroke');
 const stroke=await map.evaluate(svg=>getComputedStyle(svg).getPropertyValue('--road-ink').trim());
 expect(parseFloat(stroke)).toBeGreaterThanOrEqual(1);
 await expect(map.locator('use.road-line[href="#gis-roads"]')).toHaveCSS('stroke-width',stroke+'px');
 await page.locator('#map-projection').click();
 await expect(map).toHaveAttribute('data-gis','426');
 await page.locator('#region').click();
 for(const id of ['hanzhong','zitong'])await expect(map.locator(`[data-city-label="${id}"]`)).toBeVisible();
 await page.locator('#all-map').click();
 await page.setViewportSize({width:390,height:844});await checkDock();
 if(testInfo.project.use.hasTouch){
  const area=await map.locator('[data-city=shujun] .city-hit-area').boundingBox();
  await page.touchscreen.tap(area.x+area.width/2,area.y+area.height/2);
  await expect(page.locator('#map-near-title')).toBeVisible();
  expect(await page.locator('#map-matches button').count()).toBeGreaterThan(1);
  await page.locator('#map-picker-close').click();
 }
 await page.locator('#map-find').click();await page.locator('#map-query').fill('missing-city');
 await expect(page.locator('#map-empty')).toBeVisible();await page.keyboard.press('Escape');
 await expect(page.locator('#map-picker')).toBeHidden();
 await page.locator('#map-find').click();await page.locator('#map-query').fill('汉中');
 await page.locator('#map-query').press('Enter');
 await expect(page.locator('#city-jump')).toHaveValue('hanzhong');
 await expect(map).toHaveAttribute('data-zoom','3');
 // Setup selection shows city information before returning to the map.
 await expect(page.locator('#dialog')).toBeVisible();await closeDialog(page);
 const tray=page.locator('#map-tray'),panel=key=>tray.locator(`[data-map-panel="${key}"]`);
 await page.locator('#map-fullscreen').click();
 await expect(tray).toBeVisible();await expect(page.locator('#map-dock')).toBeHidden();
 await expect(page.locator('#inspector')).toBeHidden();
 await expect(map).toHaveAttribute('data-zoom','3');
 await panel('orders').click();await expect(page.locator('#scenario')).toBeVisible();
 await panel('tools').click();await expect(page.locator('#scenario')).toBeHidden();
 await expect(page.locator('#region')).toBeInViewport({ratio:1});
 await page.locator('#map-roads').click();await expect(page.locator('#map-road-key')).toBeVisible();
 await page.locator('#map-roads').click();await page.locator('#all-map').click();
 await expect(page.locator('#map-dock')).toBeHidden();
 await panel('tools').click();await page.locator('#map-fill').click();
 for(const [width,height] of [[390,844],[844,390],[390,844]]){
  await page.setViewportSize({width,height});
  await expect.poll(()=>map.evaluate(svg=>{
   const view=svg.viewBox.baseVal,art=svg.querySelector(':scope > image:not([data-oil])'),rect=svg.getBoundingClientRect();
   // The projected world leaves the topic and command bars outside the viewport.
   const reserved=parseFloat(getComputedStyle(svg.closest('.map-viewport')??svg).marginBottom);
   return Math.abs(view.width/view.height-rect.width/rect.height)<.001&&
    (svg.dataset.projection!=='eqc'||reserved>=128)&&rect.top===0&&
    Math.abs(rect.width-innerWidth)<1&&Math.abs(rect.height+reserved-innerHeight)<1&&
    view.width<=art.width.baseVal.value+.01&&view.height<=art.height.baseVal.value+.01;
  })).toBe(true);
 }
 await panel('journal').click();await expect(page.locator('#journal')).toBeVisible();
 await panel('journal').click();await expect(page.locator('#journal')).toBeHidden();
 await panel('fold').click();await expect(tray.locator('button:visible')).toHaveCount(1);
 await page.screenshot({path:testInfo.outputPath('folded-map.png')});
 await panel('fold').click();await panel('exit').click();
 await expect(tray).toBeHidden();await expect(page.locator('#inspector')).toBeVisible();
 await expect(map).toHaveAttribute('data-zoom','1');
 await checkDock();
 await expect(page.locator('#city-jump')).toHaveValue('hanzhong');
 // A real seeded earthquake exercises the Pyodide bundle and the second
 // route-quote Worker, with the weather layer left off.
 await page.locator('.setup-options > summary').click();
 await page.locator('.seed-settings > summary').click();
 await page.locator('#seed').fill('212740');
 await loadLegacyCampaign(page,{disaster_rules_version:1});
 await openSavedEvent(page,'road_interrupted');
 const report=page.locator('#event-dialog [data-event-kind="road_interrupted"]');
 await expect(report.locator('.event-overlay .dialogue-turn')).toHaveCount(2);
 await expect(report.locator('.event-facts')).toContainText('M6.2');
 await expect(report.locator('.event-footer')).toBeInViewport({ratio:1});
 await assertEventScene(page,report,'road-interrupted');
 await dismissHistoryOpening(page);
 const sign=map.locator('[data-road-sign^="quake-"]');
 await expect(sign).toHaveCount(1);await expect(sign).toBeVisible();
 await expect(sign).toHaveAttribute('aria-label',/漢中.*葭萌.*地震.*3旬.*190年2月上旬.*27日.*\+15日/);
 await sign.press('Enter');
 const note=page.locator('#map-road-key .closed').filter({hasText:'地震'});
 await expect(note).toBeVisible();await note.click();
 await expect(map).toHaveAttribute('data-zoom','3');
 await expect(sign).toBeInViewport();
 await page.screenshot({path:testInfo.outputPath('road-earthquake.png')});
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await expect(sign).toHaveAttribute('aria-label',/地震.*残り3旬/);
 await expect(page.locator('#map-road-key .closed').filter({hasText:'残り3旬'})).toBeVisible();
 await expect(map).toHaveAttribute('data-zoom','3');
 expect(errors.get(page)).toEqual([]);
});

test('graded city granary expands once and survives a browser save',async({page})=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=liu_yan]').check();
 await page.locator('#begin').click();await waitIdle(page);await dismissHistoryOpening(page);
 await page.locator('#city-jump').selectOption('shujun');
 const before=await tacticalSave(page);
 const open=async()=>{
  await clickCityCommand(page,'city-civic');await page.locator('#facility-civic-granary').click();
  await page.locator('#facility-warehouse-choice').selectOption('expand');
 };
 await open();
 const panel=page.locator('#facility-granary-info');
 await expect(panel).toContainText(/9 \/ 9.*本拠.*480000.*560000/s);
 await expect(page.locator('#facility-total')).toContainText('400');
 await closeDialog(page);
 expect(await tacticalSave(page)).toEqual(before);
 await open();
 await page.locator('#facility-granary').click();await waitIdle(page);
 await expect(panel).toContainText(/560000.*640000/s);
 const after=await tacticalSave(page);
 expect(after.state.extension.public_granary.levels.shujun).toBe(1);
 expect(after.state.cities.shujun.gold).toBe(before.state.cities.shujun.gold-400);
 expect(after.state.cities.shujun.grain).toBe(before.state.cities.shujun.grain);
 expect(after.state.extension.command_books.factions.liu_yan.used).toBe(before.state.extension.command_books.factions.liu_yan.used+1);
 await closeDialog(page);
 const download=page.waitForEvent('download');await page.locator('#save').click();
 const buffer=await readFile(await(await download).path());
 await page.reload();await enterScenarioMenu(page);
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'granary.json',mimeType:'application/json',buffer});
 await waitIdle(page);
 expect(await tacticalSave(page)).toEqual(after);
 expect(errors.get(page)).toEqual([]);
});

async function openSavedEvent(page,kind){
 const events=page.locator('#event-dialog');
 const receipt=(await tacticalSave(page)).state.extension.events.items.find(row=>row.kind===kind);
 expect(receipt).toBeTruthy();
 if(await events.locator('[data-event-history-back]').isVisible()){
  await events.locator('[data-event-history-back]').click();
 }else{
  await page.locator('#utility-menu summary').click();
  await page.locator('#event-history').click();
 }
 await events.locator('[data-event-history-entry="'+receipt.id+'"]').click();
}

async function openBeltEarthquake(page,seed,version){
 await opening(page);
 await page.locator('#scenario').selectOption('mainland190-01');
 const faction=version>=5?'ma_teng':version===4?'shi_xie':'liu_yan';
 await page.locator(`input[name=faction][value=${faction}]`).check();
 await page.locator('.setup-options > summary').click();
 await page.locator('.seed-settings > summary').click();
 await page.locator('#seed').fill(seed);
 await loadLegacyCampaign(page,{disaster_rules_version:version,...(version>=3?{public_granary_version:1}:{})});
 await openSavedEvent(page,'earthquake');
 const report=page.locator('#event-dialog [data-event-kind="earthquake"]');
 await expect(report.locator('.event-overlay .dialogue-turn')).toHaveCount(2);
 return report;
}

test('Disaster 1.5 reports losses and repairs the city wall once',async({page},testInfo)=>{
 const report=await openBeltEarthquake(page,'63996',6);
 await expect(report.locator('.event-facts')).toContainText(/姑臧 Ⅶ.*9 旬內可能有餘震/);
 const modal=page.locator('#event-dialog');
 await openSavedEvent(page,'quake_damage');
 const damage=modal.locator('[data-event-kind="quake_damage"]');
 await expect(damage.locator('.event-facts')).toContainText(/姑臧.*城牆耐久 −5.*駐軍 −23.*武將受傷 4/);
 await expect(damage.locator('.dialogue-turn')).toHaveCount(2);
 await page.screenshot({path:testInfo.outputPath('damage.png'),scale:'css',animations:'disabled'});
 await dismissHistoryOpening(page);
 await page.locator('#city-jump').selectOption('wuwei');
 const original=await tacticalSave(page);
 const open=async()=>{
  await clickCityCommand(page,'city-civic');
  await page.locator('#facility-civic-recovery').click();
  await page.locator('#recovery-select-rebuild').click();
 };
 await open();
 const panel=page.locator('#facility-recovery-info');
 await expect(panel).toContainText('城牆耐久 95/100');
 await expect(panel).toContainText('重建後耐久 100');
 await expect(panel).toContainText('水源受損 3 旬');
 await expect(page.locator('#facility-total')).toContainText('金120');
 await panel.scrollIntoViewIfNeeded();
 expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await page.screenshot({path:testInfo.outputPath('rebuild.png'),scale:'css',animations:'disabled'});
 await closeDialog(page);
 expect(await tacticalSave(page)).toEqual(original);
 await open();
 await page.locator('#facility-rebuild').click();await waitIdle(page);
 await expect(panel).toContainText('城牆耐久 100/100');
 await expect(page.locator('#facility-rebuild')).toBeDisabled();
 await closeDialog(page);
 const checkMapRepair=async()=>{
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
  await page.locator('#map-layers').click();
  const atlas=page.locator('#map-disasters');
  await atlas.locator('[data-report=wuwei]').click();
  await expect(atlas.locator('dl').first()).toContainText(/城牆耐久100\/100.*待安置100/);
  await expect(atlas.locator('[data-receipt]')).toContainText(/城牆耐久5.*武將受傷4/);
  await atlas.locator('[data-dismiss]').click();
 };
 await checkMapRepair();
 const saved=await tacticalSave(page);
 expect(saved.state.cities.wuwei.gold).toBe(original.state.cities.wuwei.gold-120);
 expect(saved.state.extension.road_disasters.aftermath.wuwei.wall).toBe(0);
 expect(saved.state.extension.road_disasters.recovery.wuwei).toMatchObject({waiting:100,damage:0});
 const download=page.waitForEvent('download');await page.locator('#save').click();
 const buffer=await readFile(await(await download).path());
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'damage.json',mimeType:'application/json',buffer});
 await waitIdle(page);await checkMapRepair();
 expect(await tacticalSave(page)).toEqual(saved);
 expect(errors.get(page)).toEqual([]);
});

test('Map 2.2 garrisons, reserves, pressure and columns stay on the current campaign',async({page},testInfo)=>{
 await openBeltEarthquake(page,'63996',6);
 await dismissHistoryOpening(page);
 const original=await tacticalSave(page),map=page.locator('#world-map'),stage=page.locator('#stage');
 const tab=id=>page.locator('#map-topics [data-topic='+id+']');
 const open=page.locator('#topic-index'),list=page.locator('#map-topic-list');
 const marker=map.locator('[data-army-city=wuwei]'),label=map.locator('[data-city-label=wuwei]');
 const garrison=original.state.cities.wuwei.roster.officer_ids.reduce((n,id)=>n+original.state.officers[id].troops,0);
 const reserves=original.state.cities.wuwei.reserves;
 await page.locator('#city-jump').selectOption('wuwei');
 await page.locator('#region').click();
 const box=await map.getAttribute('viewBox');
 await tab('army').click();
 await expect(stage).toHaveAttribute('data-army','ready');
 await expect(map.locator('[data-army-city]')).toHaveCount(Object.keys(original.state.cities).length);
 await expect(marker).toHaveAttribute('data-risk','rear');
 await expect(label).toContainText(garrison.toLocaleString('en-US'));
 await open.click();await list.locator('[data-army-metric=reserves]').click();
 await expect(list.locator('[data-locate=wuwei] b')).toHaveText(reserves.toLocaleString('en-US'));
 await expect(label).toContainText(reserves.toLocaleString('en-US'));
 await list.locator('[data-army-filter=front]').click();
 await expect(list.locator('[data-locate=wuwei]')).toHaveCount(0);
 await list.locator('[data-army-filter=march]').click();
 await expect(list).toContainText('目前沒有可見的在途部隊');
 await list.locator('[data-army-filter=danger]').click();
 await list.locator('[data-army-metric=active]').click();
 const danger=map.locator('[data-risk=pressure]');
 expect(await danger.count()).toBeGreaterThan(0);
 await expect(list.locator('[data-locate]')).toHaveCount(await danger.count());
 expect(await list.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await page.screenshot({path:testInfo.outputPath('front.png'),animations:'disabled',scale:'css'});
 await page.keyboard.press('Escape');
 await expect(map).toHaveAttribute('viewBox',box);
 const pins=map.locator('#army-marks');
 await tab('disaster').click();await expect(pins).toBeHidden();await expect(marker).toBeHidden();
 await tab('army').click();await expect(pins).toBeVisible();
 // The WebGL snapshot hides its source groups. Check the painted garrison
 // bar at this city's coordinates, including after the asynchronous swap.
 await expect.poll(()=>marker.evaluate(node=>{
  const track=node.querySelector('.army-track');
  if(!track)return false;
  if(!node.hasAttribute('data-gpu-source'))return track.checkVisibility()&&track.getBoundingClientRect().width>0;
  const canvas=node.parentNode.querySelector('[data-gpu-layer="army"] canvas');
  if(!canvas?.checkVisibility())return false;
  const bar=track.getBoundingClientRect(),layer=canvas.getBoundingClientRect();
  const x=Math.floor((bar.x+bar.width/2-layer.x)*canvas.width/layer.width);
  const y=Math.floor((bar.y+bar.height/2-layer.y)*canvas.height/layer.height);
  if(!(x>=0&&x<canvas.width&&y>=0&&y<canvas.height))return false;
  const sample=document.createElement('canvas').getContext('2d');
  sample.drawImage(canvas,x,y,1,1,0,0,1,1);
  return sample.getImageData(0,0,1,1).data[3]>0;
 })).toBe(true);
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await page.locator('#map-fullscreen').click();await open.click();
 await expect(list.locator('h2')).toHaveText('軍事情勢');
 await expect(list.locator('[data-army-filter=danger]')).toHaveAttribute('aria-pressed','true');
 const city=await list.locator('[data-locate]').first().getAttribute('data-locate');
 await list.locator('[data-locate]').first().click();
 await expect(page.locator('#city-jump')).toHaveValue(city);
 await expect(map.locator('[data-army-city="'+city+'"]')).toBeInViewport();
 await page.screenshot({path:testInfo.outputPath('military.png'),animations:'disabled',scale:'css'});
 await page.locator('#map-tray [data-map-panel=exit]').click();
 expect(await tacticalSave(page)).toEqual(original);
 expect(errors.get(page)).toEqual([]);
});

test('Map 2.1 realm boundaries, capitals and visibility share the campaign camera',async({page},testInfo)=>{
 await openBeltEarthquake(page,'63996',6);
 await dismissHistoryOpening(page);
 const original=await tacticalSave(page),stage=page.locator('#stage'),map=page.locator('#world-map');
 const zones=map.locator('[data-territory]'),marks=map.locator('#realm-marks');
 const index=page.locator('#topic-index'),list=page.locator('#map-topic-list');
 await expect(stage).toHaveAttribute('data-realms','on');
 const owners=await zones.evaluateAll(all=>Object.fromEntries(all.map(p=>[p.dataset.territory,p.dataset.faction])));
 expect(owners).toEqual(Object.fromEntries(Object.entries(original.state.cities).map(([id,c])=>[id,c.owner])));
 await expect(marks.locator('[data-headquarters=wuwei]')).toBeVisible();
 const baseCount=await marks.locator('[data-headquarters]').count();
 expect(baseCount).toBe(new Set(Object.values(owners).filter(owner=>owner!=='neutral')).size);
 const border=await map.locator('#realm-border').getAttribute('d');
 expect(border.length).toBeGreaterThan(0);
 const viewBox=await map.getAttribute('viewBox');
 // Hiding the wash leaves the faction borders, headquarters and camera intact.
 const wash=page.locator('#map-realm-colour');
 await wash.click();
 await expect(map.locator('.realm-tints')).toHaveCSS('opacity','0');
 await expect(marks).toBeVisible();
 await expect(map.locator('#realm-border')).toHaveAttribute('d',border);
 await expect(map).toHaveAttribute('viewBox',viewBox);
 await wash.click();
 await expect(map.locator('.realm-tints')).not.toHaveCSS('opacity','0');
 await index.click();
 await expect(list.locator('button[data-only=conflict]')).toBeDisabled();
 await expect(list.locator('h3 .realm-banner').first()).toBeVisible();
 await list.locator('button[data-only=seat]').click();
 await expect(list.locator('[data-locate]:visible')).toHaveCount(baseCount);
 await list.locator('[data-realm-toggle]').click();
 await page.keyboard.press('Escape');
 await expect(marks).toBeHidden();
 await expect(map).toHaveAttribute('viewBox',viewBox);
 await page.locator('#map-topics [data-topic=grain]').click();
 await page.locator('#map-topics [data-topic=realm]').click();
 await expect(marks).toBeHidden();
 await index.click();await list.locator('[data-realm-toggle]').click();
 await list.locator('[data-locate=anding]').click();
 await expect(page.locator('#city-jump')).toHaveValue('anding');
 await expect(map).toHaveAttribute('data-zoom','3');
 await expect(marks).toBeVisible();
 await expect(map.locator('#realm-border')).toHaveAttribute('d',border);
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await page.locator('#map-fullscreen').click();
 await index.click();
 await expect(list.locator('[data-realm-toggle]')).toHaveText('領域表示');
 expect(await list.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await list.locator('button[data-only=seat]').click();
 await list.locator('[data-locate=wuwei]').click();
 await expect(page.locator('#city-jump')).toHaveValue('wuwei');
 await expect(marks.locator('[data-headquarters=wuwei]')).toBeInViewport();
 await page.locator('#map-topics [data-topic=disaster]').click();
 await expect(marks).toBeHidden();
 await page.locator('#map-topics [data-topic=realm]').click();await expect(marks).toBeVisible();
 await page.screenshot({path:testInfo.outputPath('realm-map.png'),animations:'disabled'});
 await page.locator('#map-tray [data-map-panel=exit]').click();
 expect(await tacticalSave(page)).toEqual(original);
 expect(errors.get(page)).toEqual([]);
});

test('Map 2.0 switches live topics without resetting the camera or changing saves',async({page},testInfo)=>{
 const terrain=[];
 page.on('response',response=>{if(/\/assets\/map-426\/(?:atlas[124]\/)?winter\/expanded[.]webp$/.test(new URL(response.url()).pathname))terrain.push(response.url());});
 await openBeltEarthquake(page,'63996',6);
 await dismissHistoryOpening(page);
 const original=await tacticalSave(page),city=original.state.cities.wuwei;
 const bar=page.locator('#map-topics'),tab=id=>bar.locator('[data-topic='+id+']');
 const index=bar.locator('#topic-index'),list=page.locator('#map-topic-list'),map=page.locator('#world-map');
 const label=map.locator('[data-city-label=wuwei]');
 await expect(tab('realm')).toHaveAttribute('aria-pressed','true');
 await page.locator('#map-fullscreen').click();
 await expect(page.locator('#map-tray')).toBeVisible();
 await page.screenshot({path:testInfo.outputPath('regional-campaign.png'),scale:'css',animations:'disabled'});
 await page.locator('#map-tray [data-map-panel=exit]').click();
 await page.locator('#city-jump').selectOption('wuwei');
 await page.locator('#region').click();
 await expect(map).toHaveAttribute('data-zoom','3');
 const before=await map.getAttribute('viewBox'),svg=await map.elementHandle();
 for(const [topic,n] of [['grain',city.grain],['army',city.roster.officer_ids.reduce((n,id)=>n+original.state.officers[id].troops,0)],
      ['people',original.state.extension.city_development.cities.wuwei.population]]){
  await tab(topic).click();
  await expect(tab(topic)).toHaveAttribute('aria-pressed','true');
  await expect(bar.locator('button[aria-pressed=true]')).toHaveCount(1);
  await expect(label).toContainText(n.toLocaleString('en-US'));
  await index.click();
  await expect(list.locator('[data-locate=wuwei] b')).toHaveText(n.toLocaleString('en-US'));
  await page.keyboard.press('Escape');
  await expect(list).toBeHidden();
  await expect(map).toHaveAttribute('viewBox',before);
 }
 await tab('grain').click();await index.click();
 await list.locator('[data-grain-panel=teams]').click();
 await expect(list).toContainText('目前沒有運輸隊');
 await list.locator('[data-dismiss]').click();
 await tab('disaster').click();await index.click();
 await expect(page.locator('#map-disasters')).toBeVisible();
 await page.keyboard.press('Escape');await expect(page.locator('#map-disasters')).toBeHidden();
 await tab('realm').click();
 await expect(page.locator('#stage')).toHaveAttribute('data-network','false');
 await expect(label).toHaveText('武威');
 await expect(map).toHaveAttribute('viewBox',before);
 expect(await svg.evaluate(el=>el.isConnected)).toBe(true);
 await page.locator('#map-roads').click();await tab('disaster').click();await tab('army').click();
 await expect(page.locator('#map-road-key')).toBeVisible();
 await expect(page.locator('#stage')).toHaveAttribute('data-network','true');
 await page.locator('#map-roads').click();
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await expect(index).toHaveAccessibleName('軍事情勢');
 await expect(tab('realm')).toHaveText('領域');
 await expect(tab('grain')).toHaveText('糧運');
 await page.locator('#map-fullscreen').click();
 const panel=key=>page.locator('#map-tray [data-map-panel='+key+']');
 await expect(index).toBeInViewport({ratio:1});
 expect(await bar.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await panel('fold').click();await expect(bar).toBeHidden();
 await panel('fold').click();await expect(bar).toBeVisible();
 await panel('tools').click();await expect(bar).toBeHidden();
 await panel('tools').click();await expect(bar).toBeVisible();
 await tab('people').click();await index.click();
 await expect(list.locator('h2')).toHaveText('都市人口');
 await list.locator('[data-locate=anding]').click();
 await expect(list).toBeHidden();await expect(page.locator('#city-jump')).toHaveValue('anding');
 await expect(map.locator('[data-city=anding]')).toBeInViewport();
 await expect(tab('people')).toHaveAttribute('aria-pressed','true');
 await page.screenshot({path:testInfo.outputPath('map-topics.png'),scale:'css',animations:'disabled'});
 expect(terrain.length).toBeGreaterThan(0);
 expect(new Set(terrain).size).toBe(terrain.length);
 const href=await map.locator(':scope > image:not([data-oil])').getAttribute('href');
 const url=new URL(href,page.url());
 expect(terrain).toContain(url.href);
 await expect(map.locator(':scope > image:not([data-oil])')).toHaveAttribute('href',url.pathname+url.search);
 await expect(map.locator('[data-terrain-repair]')).toHaveCount(0);
 await panel('exit').click();
 expect(await tacticalSave(page)).toEqual(original);
 expect(errors.get(page)).toEqual([]);
});

test('Map 1.2 combines filtered routes and neutral city losses without changing saves',async({page},testInfo)=>{
 await openBeltEarthquake(page,'94730',6);
 await dismissHistoryOpening(page);
 const original=await tacticalSave(page);
 const modal=page.locator('#map-disasters'),button=page.locator('#map-layers');
 const map=page.locator('#world-map'),badge=map.locator('[data-disaster-city="yizhou"]');
 await page.locator('#map-roads').click();await button.click();
 await expect(modal.locator('[data-layer]')).toHaveCount(15);
 await expect(modal.locator('[data-layer=history]')).toHaveAttribute('aria-pressed','false');
 await page.screenshot({path:testInfo.outputPath('layers.png'),scale:'css',animations:'disabled'});
 for(const [layer,selector] of [['land','.road-line'],['sea','.coastal-lane'],['river','.river-lane'],
  ['closed','[data-road-sign^="water-"]'],['quake','[data-epicentre]']]){
  const item=map.locator(selector).first(),filter=modal.locator('[data-layer='+layer+']');
  await expect(item).toBeVisible();await filter.click();await expect(item).toBeHidden();
  await filter.click();await expect(item).toBeVisible();
 }
 await modal.locator('[data-report=yizhou]').click();
 await expect(modal.locator('h2')).toContainText(/夷洲.*空城/);
 await expect(modal.locator('dl').first()).toContainText(/城牆耐久91\/100.*待安置100/);
 await expect(modal.locator('[data-receipt]')).toContainText(/地震.*海嘯.*糧1598/);
 await expect(modal.locator('[data-warning=port]')).toContainText('2 旬');
 await expect(modal.locator('[data-route]')).toHaveCount(2);
 await page.screenshot({path:testInfo.outputPath('island.png'),scale:'css',animations:'disabled'});
 await modal.locator('[data-locate]').click();
 await expect(map).toHaveAttribute('data-zoom','3');
 await expect(badge).toHaveAttribute('data-symbol','tsunami');
 await expect(badge).toContainText(/牆91.*民100/);
 await badge.click();await expect(modal).toBeVisible();
 await modal.locator('[data-route]').first().click();
 await expect(modal).toBeHidden();
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await button.click();
 await expect(modal.locator('h2')).toHaveText('経路と災害');
 await modal.locator('[data-report=yizhou]').click();
 await expect(modal.locator('[data-receipt]')).toContainText('津波');
 await page.keyboard.press('Escape');await expect(modal).toBeHidden();
 await page.locator('#map-fullscreen').click();
 await page.locator('#map-tray [data-map-panel=tools]').click();
 await button.click();await modal.locator('[data-report=yizhou]').click();
 expect(await modal.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await modal.locator('[data-locate]').click();
 await expect(badge).toBeInViewport();
 await badge.click();await expect(modal.locator('h2')).toContainText('空白地');
 await modal.locator('[data-dismiss]').click();
 await page.locator('#map-tray [data-map-panel=exit]').click();
 expect(await tacticalSave(page)).toEqual(original);
 expect(errors.get(page)).toEqual([]);
});

test('Map 1.3 distinguishes intensity, active fire, warnings and history across turns',async({page},testInfo)=>{
 await openBeltEarthquake(page,'24670',6);
 await dismissHistoryOpening(page);
 const modal=page.locator('#map-disasters'),map=page.locator('#world-map');
 await page.locator('#map-roads').click();
 await expect(map.locator('[data-intensity-band="8"]')).toBeVisible();
 await page.locator('#map-layers').click();
 await modal.locator('[data-report=jingzhao]').click();
 await expect(modal.locator('[data-warning=embers]')).toContainText('1 旬');
 await modal.locator('[data-locate]').click();
 const mark=map.locator('[data-disaster-city=jingzhao]');
 await expect(mark).toHaveAttribute('data-symbol','fire');
 const burn=map.locator('[data-footprint=jingzhao] [data-impact=fire]');
 await expect(burn).toBeVisible();
 await expect(mark).toBeInViewport();
 expect(await mark.evaluate(el=>{
  const rect=el.querySelector('rect').getBoundingClientRect();
  return el.contains(document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2));
 })).toBe(true);
 await map.scrollIntoViewIfNeeded();
 await page.screenshot({path:testInfo.outputPath('atlas.png'),scale:'css',animations:'disabled'});
 await mark.press('Enter');await expect(modal).toBeVisible();
 await modal.locator('[data-back]').click();
 await modal.locator('[data-layer=fire]').click();
 await expect(burn).toBeHidden();
 await modal.locator('[data-layer=fire]').click();
 await expect(burn).toBeVisible();
 await modal.locator('[data-layer=history]').click();
 await modal.locator('[data-dismiss]').click();
 for(let i=0;i<2;i++){
  for(const id of ['end-turn','run-ai']){
   await tacticalControl(page,id);await waitIdle(page);await tacticalDismiss(page);
  }
  if(i===0&&await page.locator('#process-arrivals').count()){
   await tacticalControl(page,'process-arrivals');await waitIdle(page);await tacticalDismiss(page);
  }
 }
 await expect(map.locator('[data-intensity-band]')).toHaveCount(0);
 await expect(map.locator('[data-symbol=fire]')).toHaveCount(0);
 await expect(burn).toHaveCount(0);
 await page.locator('#map-layers').click();
 await expect(modal.locator('[data-layer=history]')).toHaveAttribute('aria-pressed','true');
 await modal.locator('[data-report=jingzhao]').click();
 await expect(modal.locator('[data-warning=embers]')).toHaveCount(0);
 await modal.locator('details summary').click();
 await expect(modal.locator('details')).toContainText('失火');
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.11 civil advice defers freely and spends one confirmed book per order',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_historical_disasters import campaign
case=campaign('190-01','ma_teng',version=12)
case.open(63996,12,'ma_teng')
print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const buffer=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),timeout:60000,maxBuffer:4*1024*1024
 });
 await opening(page);
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=ma_teng]').check();
 await page.locator('#begin').click();await waitIdle(page);
 if(await page.locator('#event-dialog').isVisible())await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'relief.json',mimeType:'application/json',buffer});
 const modal=page.locator('#dialog'),enter=page.locator('#disaster-advice'),confirm=page.locator('#order-confirm-dialog');
 await expect(modal).toBeHidden();await waitIdle(page);
 expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(12);
 const before=await tacticalSave(page),books=save=>save.state.extension.command_books.factions.ma_teng;
 const offer=kind=>modal.locator(`[data-advice-city=wuwei][data-advice-kind=${kind}]`);
 await enter.click();
 await expect(modal.locator('.advice-heading')).toContainText('民政官');
 await expect(offer('relieve_city').locator('small')).toContainText('糧100');
 await expect(offer('rebuild_city').locator('small')).toContainText('資金120');
 await expect(offer('rebuild_city')).toContainText('95% → 100%');
 expect(await modal.evaluate(el=>el.scrollWidth<=el.clientWidth&&el.getBoundingClientRect().bottom<=innerHeight)).toBe(true);
 await page.screenshot({path:testInfo.outputPath('disaster-advice.png')});
 await modal.locator('#dialog-language').selectOption('ja');
 await expect(modal.locator('h2')).toHaveText('救災の提案');
 await expect(offer('relieve_city').locator('[data-adopt]')).toContainText('採用・命令書 1 枚',{useInnerText:true});
 await modal.locator('#dialog-language').selectOption('zh-Hant');
 await modal.locator('[data-cancel]').click();
 expect(await tacticalSave(page)).toEqual(before);
 await enter.click();
 const all=modal.locator('[data-advice-all]'),apply=modal.locator('[data-advice-apply]');
 const picks=modal.locator('[data-advice-pick]');
 await all.click();await expect(apply).toBeDisabled();
 await expect(modal.locator('.advice-total')).toHaveClass(/over-budget/);
 await all.click();await expect(modal.locator('[data-advice-pick]:checked')).toHaveCount(0);
 const later=offer('treat_officer').locator('[data-advice-pick]');
 await later.check();
 const adopt=offer('relieve_city').locator('[data-adopt]');
 await adopt.click();
 await expect(confirm).toHaveAttribute('data-command-book-kind','relieve_city');
 await expect(confirm).toHaveAttribute('data-command-book-cost','1');
 await confirm.locator('#order-confirm-cancel').click();
 await expect(confirm).toBeHidden();await expect(adopt).toBeVisible();
 expect(await tacticalSave(page)).toEqual(before);
 await adopt.click();
 await confirm.locator('#order-confirm-accept').click();await waitIdle(page);await expect(modal).toBeVisible();
 await expect(offer('relieve_city')).toHaveCount(0);
 await expect(later).toBeChecked();
 const after=await tacticalSave(page);
 expect(books(after).used-books(before).used).toBe(1);
 expect(after.state.cities.wuwei.grain).toBe(before.state.cities.wuwei.grain-100);
 expect(after.state.extension.road_disasters.recovery.wuwei.waiting).toBe(0);

 await offer('rebuild_city').locator('[data-adopt]').click();
 await expect(confirm).toHaveAttribute('data-command-book-kind','rebuild_city');
 await confirm.locator('#order-confirm-accept').click();await waitIdle(page);await expect(modal).toBeVisible();
 await expect(offer('rebuild_city')).toHaveCount(0);
 await expect(later).toBeChecked();
 const repaired=await tacticalSave(page);
 expect(books(repaired).used-books(before).used).toBe(2);
 expect(repaired.state.cities.wuwei.gold).toBe(before.state.cities.wuwei.gold-120);
 expect(repaired.state.extension.road_disasters.aftermath.wuwei.wall).toBe(0);
 await modal.locator('#dialog-language').selectOption('ja');
 await expect(modal.locator('h2')).toHaveText('救災の提案');
 await expect(later).toBeChecked();
 await apply.click();
 await expect(confirm).toHaveAttribute('data-command-book-kind','disaster_batch');
 await confirm.locator('#order-confirm-accept').click();
 await expect(modal.locator('.advice-total')).toContainText('0/1',{useInnerText:true});
 await expect(modal.locator('[data-advice-pick]:checked')).toHaveCount(0);
 await expect(modal.locator('h2')).toHaveText('救災の提案');
 await picks.first().check();await apply.click();
 await confirm.locator('#order-confirm-accept').click();
 await expect(modal).toBeHidden();await waitIdle(page);
 expect(books(await tacticalSave(page)).used-books(before).used).toBe(4);
 expect(errors.get(page)).toEqual([]);
});

test('Map 1.8 shows a total crop failure and recovery under Disaster 1.10',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_historical_disasters import campaign
case=campaign('194-06','wei',version=11)
case.open(151514,11,'wei')
for turn in (5,6,7):
    case.at(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 await opening(page);
 await page.locator('#scenario').selectOption('mainland194-06');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitIdle(page);
 const modal=page.locator('#map-disasters'),events=page.locator('#event-dialog');
 if(await events.isVisible())await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 for(const [i,rate] of [92,100,0].entries()){
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'harvest.json',mimeType:'application/json',buffer:Buffer.from(saves[i])});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(11);
  const before=await tacticalSave(page);
  if(rate===100){
   const report=before.state.extension.events.items.find(r=>r.turn===6&&r.kind==='regional_disaster'&&r.details.hazard==='hail');
   await page.locator('#utility-menu summary').click();
   await page.locator('#event-history').click();
   await events.locator(`[data-event-history-entry="${report.id}"]`).click();
   await assertEventScene(page,events,'weather-hail');
   await expect(events.locator('.event-facts')).toContainText('100%');
   await expect(events.locator('.event-facts')).not.toContainText('30%');
   await events.locator('[data-event-history-back]').click();
   await events.locator('[data-event-history-close]').click();
  }
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
  await page.locator('#map-layers').click();
  const row=modal.locator('[data-report=jiyin]');
  if(rate===0){
   await expect(row).toHaveCount(0);
   await modal.locator('[data-layer=history]').click();
   await expect(row).toBeVisible();
  }
  if(rate===100){
   await expect(row).toContainText('本月絕收');
   const layer=modal.locator('[data-layer=cropFailure]');
   await layer.click();await expect(row).not.toContainText('本月絕收');await layer.click();
  }else await expect(row).not.toContainText('本月絕收');
  await row.click();
  const box=modal.locator('[data-crop-total]');
  if(rate){
   await expect(box).toHaveAttribute('data-crop-total',String(rate));
   await expect(box).toContainText('史載災情 75%');
   await expect(box).toContainText('地域天災 '+(rate===100?26:17)+'%');
   await expect(modal).not.toContainText('取最重值');
   if(rate===100){
    await expect(box).toContainText('本月新糧為 0');
    await expect(modal.locator('[data-chronicle=famine] img')).toHaveJSProperty('naturalWidth',2172);
    await page.screenshot({path:testInfo.outputPath('crop-failure.png'),scale:'css',animations:'disabled'});
   }
  }else await expect(box).toHaveCount(0);
  await modal.locator('[data-locate]').click();
  await expect(page.locator('[data-disaster-city=jiyin][data-symbol=cropFailure]')).toHaveCount(rate===100?1:0);
  expect(await tacticalSave(page)).toEqual(before);
 }
 expect(errors.get(page)).toEqual([]);
});

test('Map 1.7 shows crop rates and illustrated Disaster 1.9 reports',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_historical_disasters import campaign
case=campaign('190-01','dong_zhuo',version=10)
for turn in (5,29):
    case.at(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 await opening(page);
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=dong_zhuo]').check();
 await page.locator('#begin').click();await waitIdle(page);
 const modal=page.locator('#map-disasters'),events=page.locator('#event-dialog');
 if(await events.isVisible())await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 const labels={dust:'沙塵暴',cold:'寒潮',snow:'雪災',hail:'雹災',locust:'蝗災',typhoon:'颱風',frost:'霜災'};
 for(const [i,keys] of [['dust','cold','snow'],['hail','locust','typhoon','frost']].entries()){
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'weather.json',mimeType:'application/json',buffer:Buffer.from(saves[i])});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(10);
  const before=await tacticalSave(page);
  await page.locator('#utility-menu summary').click();
  await page.locator('#event-history').click();
  for(const key of keys){
   const receipt=before.state.extension.events.items.findLast(r=>r.kind==='regional_disaster'&&r.details.hazard===key);
   await events.locator(`[data-event-history-entry="${receipt.id}"]`).click();
   await expect(events.locator('#event-title')).toContainText(labels[key]);
   await assertEventScene(page,events,'weather-'+key);
   await expect(events.locator('.event-facts')).toContainText('30%');
   if(key==='dust'){
    await expect(events.locator('.event-facts')).toContainText('減產 3%');
    await page.screenshot({path:testInfo.outputPath('dust.png'),scale:'css',animations:'disabled'});
    await events.locator('[data-scene-open]').click();
    await expect(events.locator('[data-scene-mode=fit]')).toBeVisible();
    await events.locator('[data-scene-return]').click();
   }
   await events.locator('[data-event-history-back]').click();
  }
  await events.locator('[data-event-history-close]').click();
  if(i===0){
   if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
   await page.locator('#map-layers').click();
   await modal.locator('[data-report=jingzhao]').click();
   const detail=modal.locator('[data-weather-report]');
   await expect(detail.locator('[data-weather=dust]')).toContainText('減產 3%');
   await expect(detail.locator('[data-weather=snow]')).toContainText('減產 1%');
   await expect(detail.locator('dd').first()).toHaveText('3%');
   await expect(detail.locator('img.disaster-panorama')).toHaveCount(2);
   await detail.locator('img').first().scrollIntoViewIfNeeded();
   await expect.poll(()=>detail.locator('img').first().evaluate(node=>node.naturalWidth)).toBe(2172);
   await page.screenshot({path:testInfo.outputPath('jingzhao.png'),scale:'css',animations:'disabled'});
   await modal.locator('[data-locate]').click();
  }
  expect(await tacticalSave(page)).toEqual(before);
 }
 expect(errors.get(page)).toEqual([]);
});

test('Map 1.6 links historical drought and epidemics to Disaster 1.8 records',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_regional_hazards import Regional
from remake.session import CampaignSession
from pathlib import Path
for name,turn in [('194-06',4),('208-10',7),('217-07',13)]:
    case=Regional()
    case.session=CampaignSession([Path('game/data/campaigns/'+name+'.json')],record_journal=False)
    case.open(1,9,'wei')
    case.at(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 await opening(page);
 await page.locator('#scenario').selectOption('mainland194-06');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitIdle(page);
 const modal=page.locator('#map-disasters'),events=page.locator('#event-dialog');
 await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 for(const [i,key,city,label] of [[0,'famine','jiyin','關中與兗州'],[1,'chibi','nanjun','赤壁軍疫'],[2,'jianan','wei','北方大疫']]){
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'dated.json',mimeType:'application/json',buffer:Buffer.from(saves[i])});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(9);
  const before=await tacticalSave(page);
  const receipt=before.state.extension.events.items.find(r=>r.kind==='disaster_chronicle'&&r.details.episode===key);
  await page.locator('#utility-menu summary').click();
  await page.locator('#event-history').click();
  await events.locator(`[data-event-history-entry="${receipt.id}"]`).click();
  await expect(events.locator('#event-title')).toContainText(label);
  await assertEventScene(page,events,'chronicle-'+key);
  await expect(events.locator('[data-chronicle-story='+key+'] a').first()).toBeVisible();
  if(i===1)await page.screenshot({path:testInfo.outputPath('chibi.png'),scale:'css',animations:'disabled'});
  await events.locator('[data-event-history-back]').click();
  await events.locator('[data-event-history-close]').click();
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
  await page.locator('#map-layers').click();
  const layer=modal.locator('[data-layer=chronicle]'),row=modal.locator('[data-report='+city+']');
  await expect(row).toContainText(label);
  await layer.click();await expect(layer).toHaveAttribute('aria-pressed','false');
  await layer.click();await row.click();
  const detail=modal.locator('[data-chronicle='+key+']');
  await expect(detail).toBeVisible();
  await expect(detail.locator('img')).toHaveAttribute('src',new RegExp('chronicle-'+key+'[.]webp$'));
  await expect(detail).toContainText(['+14','−3 / −3 / −3','人口減少'][i]);
  if(!i)await page.screenshot({path:testInfo.outputPath('famine.png'),scale:'css',animations:'disabled'});
  await modal.locator('[data-locate]').click();
  const located=page.locator('[data-disaster-city='+city+']');
  await expect(located).toHaveAttribute('data-symbol','chronicle');
  await expect(located).toBeInViewport();
  expect(await tacticalSave(page)).toEqual(before);
 }
});

test('Map 1.5 marks regional weather, crowding and sea delays in Disaster 1.7',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_regional_hazards import Regional
Regional.setUpClass()
case=Regional()
for seed,turns in [(1,(5,12,14)),(2,(20,))]:
    case.open(seed,8,'shi_xie' if seed==2 else 'dong_zhuo')
    for turn in turns:
        case.at(turn)
        print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 await opening(page);
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=liu_yan]').check();
 await page.locator('.setup-options > summary').click();
 await page.locator('.seed-settings > summary').click();
 await page.locator('#seed').fill('1');
 await page.locator('#begin').click();await waitIdle(page);
 if(await page.locator('#event-dialog').isVisible())await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 const modal=page.locator('#map-disasters'),map=page.locator('#world-map');
 for(const [i,city] of ['jingzhao','liang','fufeng','jiaozhi'].entries()){
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'climate.json',mimeType:'application/json',buffer:Buffer.from(saves[i])});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(8);
  const before=await tacticalSave(page);
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
  await page.locator('#map-layers').click();
  const cityRow=modal.locator('[data-report='+city+']');
  if(i===0){
   await expect(modal.locator('[data-layer]')).toHaveCount(24);
   for(const key of ['dust','typhoon','locust','cold','hail','snow','frost']){
    const layer=modal.locator('[data-layer='+key+']');
    await layer.click();await expect(layer).toHaveAttribute('aria-pressed','false');
    if(key==='dust')await expect(cityRow).not.toContainText('沙塵暴');
    await layer.click();
   }
   await expect(cityRow).toContainText('沙塵暴');
  }
  if(i===1)await expect(cityRow).toContainText('聚集警戒');
  if(i===2)await expect(modal.locator('[data-report=bajun]')).toContainText('雹災');
  await cityRow.click();
  const panel=modal.locator('[data-weather-report]');
  await expect(panel).toBeVisible();
  if(i===0){
   await expect(panel.locator('[data-weather=snow]')).toHaveCount(1);
   await expect(panel).toContainText('−2 / −2');
  }
  if(i===1)await expect(panel.locator('[data-crowding]')).toContainText('尚未');
  if(i===2)await expect(panel.locator('[data-weather=locust]')).toHaveCount(1);
  if(i===3){
   await expect(panel).toContainText('旬初6日');
   await expect(panel).toContainText('12%');
   await page.screenshot({path:testInfo.outputPath('typhoon.png'),scale:'css',animations:'disabled'});
  }
  await modal.locator('[data-locate]').click();
  if(i===0||i===3){
   const mark=map.locator('[data-disaster-city='+city+']');
   await expect(mark).toBeInViewport();
   await expect(mark).toHaveAttribute('data-symbol',i===0?'dust':'typhoon');
   await map.scrollIntoViewIfNeeded();
   if(!i)await page.screenshot({path:testInfo.outputPath('dust.png'),scale:'css',animations:'disabled'});
   await mark.press('Enter');await expect(panel).toBeVisible();
   await modal.locator('[data-dismiss]').click();
  }
  expect(await tacticalSave(page)).toEqual(before);
 }
});

test('Map 1.4 shows trapped troops, repair and current migration in Disaster 1.6',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_seismic_damage import FieldDamage
FieldDamage.setUpClass()
case=FieldDamage()
case.blocked()
for turn in (16,19):
    case.until(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 await openBeltEarthquake(page,'63996',7);
 await dismissHistoryOpening(page);
 expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(7);
 const modal=page.locator('#map-disasters'),mark=page.locator('[data-field-unit]'),path=page.locator('[data-flow=rescue]');
 const load=async save=>{
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'field.json',mimeType:'application/json',buffer:Buffer.from(save)});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
 };
 await load(saves[0]);
 const before=await tacticalSave(page);
 await expect(path).toHaveCount(1);
 await page.locator('#map-layers').click();
 await expect(modal.locator('[data-team]')).toContainText(/受困.*3 旬/s);
 await expect(modal.locator('[data-response-action]')).toHaveCount(4);
 await modal.locator('[data-layer=rescue]').click();await expect(path).toHaveCount(0);
 await modal.locator('[data-layer=rescue]').click();await expect(path).toHaveCount(1);
 await modal.locator('[data-find-team]').click();
 await expect(mark).toBeVisible();
 await page.screenshot({path:testInfo.outputPath('field-map.png'),scale:'css',animations:'disabled'});
 await mark.click();
 await page.screenshot({path:testInfo.outputPath('field-report.png'),scale:'css',animations:'disabled'});
 await modal.locator('[data-layer=field]').click();await expect(mark).toHaveCount(0);
 await modal.locator('[data-layer=field]').click();
 expect(await tacticalSave(page)).toEqual(before);
 await page.removeLocatorHandler(page.locator('#order-confirm-dialog[open]'));
 await modal.locator('[data-response-action=repair]').click();
 await expect(page.locator('#order-confirm-message')).toContainText('120');
 await page.locator('#order-confirm-cancel').click();
 expect(await tacticalSave(page)).toEqual(before);
 await mark.click();
 await modal.locator('[data-response-action=repair]').click();
 await page.locator('#order-confirm-accept').click();await waitIdle(page);
 await expect(path).toHaveCount(0);
 // The following Nanguang–Zhuti break is still active.
 await expect(mark).toHaveAttribute('aria-label',/前路中斷/);
 await mark.click();
 await expect(modal.locator('[data-response-action]')).toHaveCount(0);
 await expect(modal.locator('[data-response]')).toHaveCount(1);
 await modal.locator('[data-dismiss]').click();
 const after=await tacticalSave(page);
 expect(after.state.cities.qianwei.gold).toBe(before.state.cities.qianwei.gold-120);
 expect(after.state.extension.road_disasters.field.orders).toHaveLength(1);
 await load(saves[1]);
 await expect(page.locator('[data-flow=people]')).toHaveCount(2);
 await page.locator('#map-layers').click();
 await expect(modal.locator('[data-migration]')).toHaveCount(2);
 await modal.locator('[data-layer=people]').click();
 await expect(page.locator('[data-flow=people]')).toHaveCount(0);
});

test('Map 1.3 tracks downstream risk, breach and cumulative migration from native saves',async({page},testInfo)=>{
 // Export unedited engine saves. Import each through the same file control as a player.
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_seismic_damage import EarthquakeDamage
EarthquakeDamage.setUpClass()
case=EarthquakeDamage()
case.start(116863, 'liu_yan')
for turn in range(16,20):
    case.until(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,sort_keys=True,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 expect(saves).toHaveLength(4);
 await opening(page);
 const modal=page.locator('#map-disasters'),lake=page.locator('[data-flow=lake]');
 for(const [i,save] of saves.entries()){
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'river.json',mimeType:'application/json',buffer:Buffer.from(save)});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  const before=await tacticalSave(page);expect(before.state.turn).toBe(16+i);
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
  await expect(lake).toHaveCount(i<2?1:0);
  await page.locator('#map-layers').click();
  if(i===0){
   await modal.locator('[data-layer=lake]').click();await expect(lake).toHaveCount(0);
   await modal.locator('[data-layer=lake]').click();await expect(lake).toHaveCount(1);
  }
  if(i===3){
   await expect(page.locator('[data-flow=people]')).toHaveCount(0);
   await modal.locator('[data-layer=history]').click();
   await expect(page.locator('[data-flow=people]')).toHaveCount(2);
  }
  await modal.locator('[data-report=jiangyang]').click();
  if(i<2){
   await expect(modal.locator('[data-warning=downstream]')).toContainText(/南廣/);
   await expect(modal.locator('[data-warning=downstream]')).toContainText((2-i)+' 旬');
   const current=modal.locator(':scope > [data-receipt]');
   if(i===0){
    // The ordinary monthly flood (turn 15, June 1) precedes the breach.
    await expect(current).toHaveCount(1);
    await expect(current).toContainText(/本旬損失 · 水災.*糧3729/);
    await expect(current).not.toContainText('潰決');
   }else await expect(current).toHaveCount(0);
  }else{
   await expect(modal.locator('[data-warning=downstream]')).toHaveCount(0);
   await expect(modal.locator(':scope > [data-receipt]')).toContainText(i===2?'堰塞湖潰決':'震後疫病');
  }
  if(i===0){
   await modal.locator('[data-locate]').click();
   await page.locator('#world-map').scrollIntoViewIfNeeded();
   await expect(lake).toBeInViewport();
   const label=page.locator('[data-disaster-city=jiangyang]');
   await expect(label).toContainText('潰決警戒2旬');
   expect(await label.evaluate(node=>{
    const box=node.querySelector('rect').getBBox();
    return [...node.querySelectorAll('text')].every(line=>{
     const text=line.getBBox();
     return text.x>=box.x&&text.x+text.width<=box.x+box.width;
    });
   })).toBe(true);
   await page.screenshot({path:testInfo.outputPath('lake.png'),scale:'css',animations:'disabled'});
  }else await modal.locator('[data-dismiss]').click();
  expect(await tacticalSave(page)).toEqual(before);
 }
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.5 tsunami closes ports and shows reopening dates',async({page},testInfo)=>{
 const report=await openBeltEarthquake(page,'94730',6);
 await expect(report.locator('.event-facts')).toContainText('臺灣東北');
 const modal=page.locator('#event-dialog');
 await openSavedEvent(page,'quake_damage');
 await expect(modal.locator('.event-facts')).toContainText(/夷洲.*海嘯.*封港 2 旬/);
 await page.screenshot({path:testInfo.outputPath('wave.png'),scale:'css',animations:'disabled'});
 await dismissHistoryOpening(page);
 const signs=page.locator('#world-map [data-road-sign^="water-"]');
 await expect(signs).toHaveCount(2);
 await signs.first().press('Enter');
 await expect(page.locator('#map-road-key .closed').filter({hasText:'海嘯封港'})).toHaveCount(2);
 await page.screenshot({path:testInfo.outputPath('ports.png'),scale:'css',animations:'disabled'});
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await expect(signs.first()).toHaveAttribute('aria-label',/津波で港が閉鎖.*残り2旬.*1月下旬に再開予定/);
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.4 aftershocks damage unrepaired homes and close restored roads',async({page},testInfo)=>{
 const warnings=[];
 page.on('console',m=>{if(m.type()==='warning')warnings.push(m.text());});
 const report=await openBeltEarthquake(page,'63996',5);
 await expect(page).toHaveTitle('三國·大陸戰役');
 await expect(page).toHaveURL(/\/Three-Kingdoms2-King-mainland\/$/);
 await expect(page.locator('vite-error-overlay,nextjs-portal')).toHaveCount(0);
 await expect(report.locator('.event-facts')).toContainText(/M6\.5.*姑臧 Ⅶ.*9 旬內可能有餘震/);
 await page.screenshot({path:testInfo.outputPath('mainshock.png'),scale:'css',animations:'disabled'});
 await dismissHistoryOpening(page);
 const signs=page.locator('#world-map [data-road-sign^="quake-"]');
 await expect(signs).toHaveCount(3);
 let saved;
 for(let turn=1;turn<=3;turn++){
  for(const id of ['end-turn','run-ai']){
   await tacticalControl(page,id);await waitIdle(page);await tacticalDismiss(page);
  }
  if(turn<3&&await page.locator('#process-arrivals').count()){
   await tacticalControl(page,'process-arrivals');await waitIdle(page);await tacticalDismiss(page);
  }
  saved=await tacticalSave(page);
  expect(saved.state.turn).toBe(turn+1);
  await expect(signs).toHaveCount(turn===3?3:1);
 }
 const x=saved.state.extension;
 expect(x.road_disasters.version).toBe(5);
 const shock=x.events.items.find(row=>row.kind==='earthquake'&&row.turn===4);
 expect(shock.details.aftershock).toEqual({event:'belt-190-qilian',magnitude:65,delay:3});
 expect(shock.details.losses[0]).toMatchObject({city:'wuwei',unrepaired:3,extra_damage:1,damage_added:4});
 expect(x.road_disasters.recovery.wuwei).toMatchObject({turn:4,damage:7});
 const marker=page.locator('#world-map [data-epicentre="belt-190-qilian-after-3"]');
 await expect(marker).toHaveAttribute('aria-label',/餘震.*M6\.5.*第 3 旬.*M6\.0/);
 const distinctSigns=(gap)=>signs.evaluateAll((nodes,gap)=>{
  const boxes=nodes.map(node=>node.getBoundingClientRect());
  return boxes.every((box,i)=>boxes.slice(i+1).every(other=>Math.hypot(other.x-box.x,other.y-box.y)>gap));
 },gap);
 await expect.poll(()=>distinctSigns(1)).toBe(true);
 await signs.first().press('Enter');
 await expect(page.locator('#map-road-key .closed').filter({hasText:'餘震'})).toHaveCount(3);
 await page.locator('#epicentre-note-0').click();
 await expect(page.locator('#world-map')).toHaveAttribute('data-zoom','3');
 await expect.poll(()=>distinctSigns(15)).toBe(true);
 for(let i=0;i<3;i++){
  await signs.nth(i).click();
  const focused=page.locator('#map-road-key .closed:focus');
  await expect(focused).toContainText(/餘震.*預計.*復通/);
  expect(await signs.nth(i).getAttribute('aria-label')).toContain((await focused.textContent()).slice(2));
 }
 await page.screenshot({path:testInfo.outputPath('roads.png'),scale:'css',animations:'disabled'});
 await page.locator('#utility-menu summary').click();
 await page.locator('#event-history').click();
 const modal=page.locator('#event-dialog');
 await modal.locator(`[data-event-history-entry="${shock.id}"]`).click();
 await expect(modal.locator('#event-title')).toContainText('餘震速報');
 await expect(modal.locator('.event-facts')).toContainText(/主震 M6\.5 後第 3 旬.*M6\.0.*姑臧 Ⅶ.*設施災損 \+4.*追加 1/);
 await page.screenshot({path:testInfo.outputPath('aftershock.png'),scale:'css',animations:'disabled'});
 await modal.locator('[data-event-history-back]').click();
 await modal.locator('[data-event-history-close]').click();
 const download=page.waitForEvent('download');await page.locator('#save').click();
 const buffer=await readFile(await(await download).path());
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'aftershock.json',mimeType:'application/json',buffer});
 await waitIdle(page);
 expect(await tacticalSave(page)).toEqual(saved);
 await expect(signs).toHaveCount(3);
 await expect(marker).toHaveCount(1);
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await expect(marker).toHaveAttribute('aria-label',/余震.*本震 M6\.5.*M6\.0/);
 expect(errors.get(page)).toEqual([]);
 if(warnings.length)console.log('Aftershock browser warnings',warnings);
});

test('Disaster 1.3 shelters displaced residents and rebuilds the city warehouse',async({page},testInfo)=>{
 const report=await openBeltEarthquake(page,'28106',4);
 await expect(report.locator('.event-facts')).toContainText(/九真 Ⅶ.*待安置 100.*民居受損.*2 段陸路/);
 await dismissHistoryOpening(page);
 await page.locator('#city-jump').selectOption('jiuzhen');
 const original=await tacticalSave(page);
 const open=async()=>{await clickCityCommand(page,'city-civic');await page.locator('#facility-civic-recovery').click();};
 await open();
 const panel=page.locator('#facility-recovery-info');
 await expect(panel).toContainText('本次安置 100 人');
 await expect(panel).toContainText('官倉容量 −6% · 重建後 恢復全額');
 await expect(page.locator('#facility-total')).toContainText('糧100');
 await expect(page.locator('#facility-relieve')).toBeEnabled();
 await panel.scrollIntoViewIfNeeded();
 expect(await panel.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await page.screenshot({path:testInfo.outputPath('relief.png')});
 await page.locator('#recovery-select-rebuild').click();
 await expect(page.locator('#facility-total')).toContainText('金120');
 await closeDialog(page);
 expect(await tacticalSave(page)).toEqual(original);
 await open();
 await page.locator('#facility-relieve').click();await waitIdle(page);
 const aid=await tacticalSave(page);
 expect(aid.state.cities.jiuzhen.grain).toBe(38768);
 expect(aid.state.extension.city_development.cities.jiuzhen.population).toBe(25700);
 expect(aid.state.extension.road_disasters.recovery.jiuzhen).toMatchObject({waiting:0,assisted:100,damage:3});
 await expect(page.locator('#facility-relieve')).toBeDisabled();
 await page.locator('#recovery-select-rebuild').click();
 await page.locator('#facility-rebuild').click();await waitIdle(page);
 await expect(page.locator('#facility-rebuild')).toBeDisabled();
 await page.locator('#facility-civic-granary').click();
 await expect(page.locator('#facility-granary-info')).toContainText('38768 / 80000');
 await closeDialog(page);
 const saved=await tacticalSave(page);
 expect(saved.state.cities.jiuzhen.gold).toBe(original.state.cities.jiuzhen.gold-120);
 expect(saved.state.extension.facilities.cities.jiuzhen.damage).toBe(0);
 expect(saved.state.extension.command_books.factions.shi_xie.used).toBe(original.state.extension.command_books.factions.shi_xie.used+2);
 const download=page.waitForEvent('download');await page.locator('#save').click();
 const buffer=await readFile(await(await download).path());
 await page.reload();await enterScenarioMenu(page);
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'disaster-recovery.json',mimeType:'application/json',buffer});
 await waitIdle(page);
 expect(await tacticalSave(page)).toEqual(saved);
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await page.locator('#utility-menu summary').click();
 await page.locator('#city-jump').selectOption('jiuzhen');await open();
 await expect(panel).toContainText(/救済済.*100/s);
 await expect(page.locator('#facility-rebuild')).toBeDisabled();
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.2 posts one city loss with closed roads and restores it without another debit',async({page})=>{
 const report=await openBeltEarthquake(page,'28106',3);
 await expect(report.locator('.event-facts')).toContainText(/九真 Ⅶ.*設施災損 \+3.*倉糧 −882.*人口流失 100.*2 段陸路/);
 await dismissHistoryOpening(page);
 const signs=page.locator('#world-map [data-road-sign^="quake-"]');
 await expect(signs).toHaveCount(2);
 await expect(page.locator('#world-map [data-epicentre="belt-190-songma"]')).toHaveCount(1);
 const saved=await tacticalSave(page),x=saved.state.extension;
 expect(x.events.items.filter(row=>row.kind==='earthquake')).toHaveLength(1);
 expect(x.road_disasters.version).toBe(3);
 expect(x.public_granary.version).toBe(1);
 expect(x.city_development.cities.jiuzhen.population).toBe(25600);
 expect(x.facilities.cities.jiuzhen.damage).toBe(3);
 expect(saved.state.cities.jiuzhen.grain).toBe(38868);
 await page.locator('#city-jump').selectOption('shujun');
 await clickCityCommand(page,'city-civic');await page.locator('#facility-civic-granary').click();
 await expect(page.locator('#granary-quake-protection')).toContainText('目前可減少 0%');
 await closeDialog(page);
 const download=page.waitForEvent('download');await page.locator('#save').click();
 const buffer=await readFile(await(await download).path());
 await page.reload();await enterScenarioMenu(page);
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'quake-loss.json',mimeType:'application/json',buffer});
 await waitIdle(page);await expect(signs).toHaveCount(2);
 expect(await tacticalSave(page)).toEqual(saved);
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.1 Vietnam earthquake links one bulletin to two closed roads',async({page})=>{
 const report=await openBeltEarthquake(page,'28106',2);
 await expect(report.locator('.event-facts')).toContainText(/越北馬江.*M6\.4.*九真 Ⅶ.*2 段陸路/);
 await dismissHistoryOpening(page);
 const map=page.locator('#world-map');
 await expect(map.locator('[data-epicentre="belt-190-songma"]')).toHaveCount(1);
 const signs=map.locator('[data-road-sign^="quake-"]');
 await expect(signs).toHaveCount(2);
 await signs.first().press('Enter');
 const notes=page.locator('#map-road-key .closed').filter({hasText:'地震'});
 await expect(notes).toHaveCount(2);
 await expect(notes.first()).toContainText(/M6\.4.*烈度Ⅶ.*1旬/);
 await notes.first().click();
 await expect(map).toHaveAttribute('data-zoom','3');
 const {extension}=(await tacticalSave(page)).state;
 expect(extension.events.items.filter(r=>r.kind==='earthquake'||r.kind==='road_interrupted')).toHaveLength(1);
 expect(new Set(extension.road_disasters.closures.map(r=>r.piece)).size).toBe(2);
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.1 island epicentre survives an actual save and map language change',async({page},testInfo)=>{
 const report=await openBeltEarthquake(page,'4848',2);
 await expect(report.locator('.event-facts')).toContainText(/臺灣西部.*M7\.7.*13.*夷洲 Ⅶ.*陸路未/);
 await assertEventScene(page,report,'earthquake');
 await dismissHistoryOpening(page);
 const map=page.locator('#world-map'),marker=map.locator('[data-epicentre="belt-190-taiwan-west"]');
 await expect(marker).toHaveCount(1);
 await expect(map.locator('ellipse[data-quake-contour="belt-190-taiwan-west"]')).toHaveCount(1);
 await expect(map.locator('[data-road-sign^="quake-"]')).toHaveCount(0);
 await page.locator('#map-roads').click();
 const note=page.locator('#map-road-key button.epicentre');
 await expect(note).toContainText(/臺灣西部.*烈度Ⅵ/);await note.click();
 await expect(map).toHaveAttribute('data-zoom','3');
 await expect(marker).toBeInViewport();
 await page.screenshot({path:testInfo.outputPath('island-earthquake.png')});
 const before=await tacticalSave(page);
 expect(before.state.extension.road_disasters).toEqual({version:2,settled_turn:1,closures:[]});
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await expect(marker).toHaveAttribute('aria-label',/震央.*台湾西部/);
 await expect(note).toContainText('台湾西部');
 await page.locator('#utility-menu summary').click();
 const download=page.waitForEvent('download');await page.locator('#save').click();
 const buffer=await readFile(await(await download).path());
 await page.reload();await enterScenarioMenu(page);
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'island.json',mimeType:'application/json',buffer});
 await waitIdle(page);await expect(marker).toHaveCount(1);
 expect(await tacticalSave(page)).toEqual(before);
 expect(errors.get(page)).toEqual([]);
});

test('failed manifest has an explicit retry starting a fresh real Worker',async({page,context},testInfo)=>{
 let manifestRequests=0;
 await context.route('**/runtime/engine-manifest.json*',async route=>{
  if(++manifestRequests===1)await route.fulfill({status:404,body:'controlled browser acceptance failure'});
  else await route.continue();
 });
 await page.goto('./');
 const retry=page.locator('#game-engine-status button');
 await expect(retry).toBeVisible();await expect(page.locator('#begin')).toHaveCount(0);
 await retry.click();await enterScenarioMenu(page);
 await expect(page.locator('#game-engine-status')).toBeHidden();expect(manifestRequests).toBe(2);
 await page.screenshot({path:testInfo.outputPath('boot-retried.png'),fullPage:true});
 expect(errors.get(page).filter(message=>!message.includes('404'))).toEqual([]);
});

test('daily marching grain loads once and consumes actual days through visible transfer controls',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=shu]').check();
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);
 const dismissEvents=async()=>{
  const events=page.locator('#event-dialog');
  if(await events.isVisible()){
   const skip=events.locator('[data-event-skip]');
   await (await skip.count()?skip:events.locator('[data-event-next]')).click();
   await expect(events).not.toBeVisible();
  }
 };
 const exported=async()=>{
  const download=page.waitForEvent('download');
  await page.locator('#save').click();
  return expandedDownload(await readFile(await(await download).path(),'utf8'));
 };
 await dismissEvents();
 await page.locator('#city-jump').selectOption('shujun');
 // Isolate the column and garrison bills from delegated logistics and recruiting.
 await vacateDomesticOffices(page);
 const initial=await exported(),source='shujun',target='bajun';
 expect(initial.state.extension.domestic.factions.shu.civil).toBeNull();
 expect(initial.state.extension.domestic.factions.shu.military).toBeNull();
 expect(initial.state.day).toBe(1);
 const startingGrain=initial.state.cities[source].grain;
 expect(initial.state.extension.logistics_rules_version).toBe(2);
 await page.locator('#city-information').click();
 const logistics=page.locator('#dialog [data-city-logistics]:visible');
 await expect(logistics).toHaveCount(1);
 await logistics.locator('summary').click();
 await expect(logistics.locator('dl')).toBeVisible();
 await closeDialog(page);
 await clickCityCommand(page,'transfer');
 await expect(page.locator('#transfer-city')).toBeVisible();
 await page.locator('#transfer-city').selectOption(target);
 const landOption=page.locator('#route-mode option[data-route-kind=land]');
 await expect(landOption).toHaveCount(1);await page.locator('#route-mode').selectOption(await landOption.getAttribute('value'));
 const leader=String(initial.state.extension.leaders.shu);
 const officer=page.locator(`input[name=transfer-officer]:enabled:not([value="${leader}"])`).first();
 const officerText=await officer.getAttribute('value');
 expect(officerText).toBeTruthy();
 expect(initial.state.officers[officerText].alive).toBe(true);
 await officer.check();
 const cheapest=page.locator('#route-mode option[value=minimum_grain]');
 await expect(cheapest).toHaveCount(1);
 await page.locator('#route-mode').selectOption('minimum_grain');
 await expect(page.locator('[data-logistics-quote]')).toBeVisible();
 await expect(page.locator('[data-logistics-quote]')).toContainText(/最低耗糧|最小消費/);
 await page.locator('#route-mode').selectOption(await landOption.getAttribute('value'));
 const preview=page.locator('#transfer-supply [data-supply-loaded]');
 await expect(preview).toHaveCount(1);
 const loaded=Number(await preview.getAttribute('data-supply-loaded'));
 expect(loaded).toBeGreaterThan(0);
 await expect(preview).toHaveAttribute('data-supply-consumed','0');
 await expect(preview).toHaveAttribute('data-supply-remaining',String(loaded));
 await expect(page.locator('#confirm-transfer')).toBeEnabled();
 await page.locator('#confirm-transfer').click();
 await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 const departing=await exported();
 const column=departing.state.extension.travel.marches.find(row=>row.source===source&&row.target===target);
 expect(column).toBeTruthy();
 expect(column.officers.map(String)).toEqual([officerText]);
 expect(departing.state.officers[officerText].health).toBe(initial.state.officers[officerText].health);
 expect(departing.state.officers[officerText].loyalty).toBe(initial.state.officers[officerText].loyalty);
 expect(column.quote.routes.every(leg=>leg.mode==='land'&&!leg.hazard)).toBe(true);
 const units=initial.state.officers[officerText].troops+100;
 let firstStage=0;
 for(let index=0;index<column.quote.routes.length;index++){
  firstStage+=column.quote.routes[index].days;
  if(initial.state.cities[column.quote.path[index+1]]?.owner===initial.state.player)break;
 }
 expect(firstStage).toBeLessThan(column.quote.days);
 const weighted=(duration)=>{
  let days=duration,total=0;
  for(const leg of column.quote.routes){
   const part=Math.min(days,leg.days);
   total+=part*({plain:125,mountain:150,desert:150})[leg.terrain];
   days-=part;
   if(!days)break;
  }
  return Math.ceil(units*total/5000);
 };
 expect(loaded).toBe(weighted(firstStage));
 expect(column.supply).toMatchObject({loaded,received:0,consumed:0,remaining:loaded,elapsed_days:0,route_days:0});
 expect(departing.state.cities[source].grain).toBe(startingGrain-loaded);
 const live=page.locator(`[data-march="${column.id}"] [data-supply-loaded]`);
 await expect(live).toHaveAttribute('data-supply-loaded',String(loaded));
 await expect(live).toHaveAttribute('data-supply-consumed','0');
 await expect(live).toHaveAttribute('data-supply-remaining',String(loaded));
 await page.locator('#end-turn').click();await waitIdle(page);
 await dismissEvents();
 await expect(page.locator('#run-ai')).toBeVisible();
 await page.locator('#run-ai').click();await waitIdle(page);await dismissEvents();
 await expect(page.locator('#run-ai')).not.toBeVisible();
 const next=await exported();
 expect(next.state.turn).toBe(departing.state.turn+1);
 expect([next.state.year,next.state.month,next.state.day]).toEqual([217,7,11]);
 const marched=next.state.extension.travel.marches.find(row=>row.id===column.id);
 expect(marched).toBeTruthy();
 const elapsed=Math.min(10,column.quote.days),consumed=weighted(elapsed),received=marched.supply.received;
 expect(marched.supply).toMatchObject({loaded,consumed,remaining:loaded+received-consumed,elapsed_days:elapsed,route_days:elapsed,shortage_days:0,lost:0});
 expect(next.state.officers[officerText].health).toBe(initial.state.officers[officerText].health);
 expect(next.state.officers[officerText].loyalty).toBe(initial.state.officers[officerText].loyalty);
 expect(received).toBe(marched.supply.refills.reduce((sum,row)=>sum+row.grain,0));
 // The origin pays its own garrison and resident bill on day 11.
 const balance=await page.evaluate(async city=>{
  const payload=await (await fetch('/api/state')).json();
  return (payload.view||payload).catalog.city_grain_balance[city];
 },source);
 const localBill=Math.floor((balance.upkeep+balance.civilian)/3);
 expect(next.state.extension.domestic.factions.shu.civil).toBeNull();
 expect(next.state.extension.domestic.factions.shu.military).toBeNull();
 expect(next.state.cities[source].grain).toBe(departing.state.cities[source].grain-localBill);
 expect(next.state.cities[source].owner).toBe('shu');
 await expect(live).toHaveAttribute('data-supply-loaded',String(loaded));
 await expect(live).toHaveAttribute('data-supply-consumed',String(consumed));
 await expect(live).toHaveAttribute('data-supply-remaining',String(loaded+received-consumed));
 await expect(live).toHaveAttribute('data-supply-route-days',String(elapsed));
 await expect(live).toHaveAttribute('data-supply-shortage','0');
 await live.scrollIntoViewIfNeeded();
 await page.screenshot({path:testInfo.outputPath('daily-march-grain.png'),fullPage:true});
 expect(errors.get(page)).toEqual([]);
});

test('city size labels and the report adapt to available space while retaining map controls',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland217-07');
 const labels=page.locator('#map-labels'),names=page.locator('[data-city-label]');
 await expect(labels).toHaveAttribute('data-label-mode','major');
 const majorCount=await names.count();
 const activeCityCount=await page.locator('#world-map .city-hit[data-city]').count();
 for(const [mode,count] of [['giant',4],['large',10],['all',activeCityCount],['none',0],['major',majorCount]]){
  await labels.click();await expect(labels).toHaveAttribute('data-label-mode',mode);await expect(names).toHaveCount(count);
  if(mode==='all'){
   for(const city of ['shuofang','wuyuan','yunzhong'])
    await expect(page.locator(`[data-city-label="${city}"]`)).toHaveCount(1);
   await expect(page.locator('[data-city-label=liucheng]')).toHaveText('柳城');
   const atlas=page.locator('#world-map');
   const original=await atlas.getAttribute('viewBox');
   const small=atlas.locator('.city-tablet[font-size] .map-city-name').first();
   await expect(small).toHaveCSS('font-size','11.52px');
   await atlas.evaluate(svg=>svg.setAttribute('viewBox','716 135 348 238'));
   await atlas.screenshot({path:testInfo.outputPath('hebei-labels.png')});
   await atlas.evaluate((svg,box)=>svg.setAttribute('viewBox',box),original);
  }
 }
 await labels.click();await labels.click();
 await page.locator('#scenario').selectOption('mainland225-07');
 await expect(labels).toHaveAttribute('data-label-mode','large');await expect(names).toHaveCount(12);
 await page.locator('#scenario').selectOption('mainland217-07');await expect(names).toHaveCount(10);
 await page.locator('#map-zoom-in').click();
 const zoom=await page.locator('#world-map').getAttribute('data-zoom');
 const city=await page.locator('#city-jump').inputValue();
 // Check placement in the renderer without forcing a full layout on each
 // poll. Keep the geometry and placement assertions on the settled viewport.
 const waitForReport=async docked=>{
  const ready=await page.waitForFunction(expected=>{
   const report=document.querySelector('.journal');
   return report&&document.querySelector('.topbar').contains(report)===expected;
  },docked,{timeout:30_000});
  await ready.dispose();
  const result=await geometry();
  expect(result.docked).toBe(docked);
  return result;
 };
 const geometry=()=>page.evaluate(()=>{
  const rect=selector=>{const r=document.querySelector(selector).getBoundingClientRect();return{x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height};};
  return{docked:document.querySelector('.topbar').contains(document.querySelector('.journal')),reports:document.querySelectorAll('#journal').length,restarts:document.querySelectorAll('#restart').length,header:rect('.topbar'),heading:rect('.topbar-heading'),nav:rect('.topbar nav'),report:rect('.journal'),stage:rect('#stage'),main:rect('main'),
   left:rect('.court-scroll'),side:rect('.setup-content'),settings:rect('.setup-fields'),actions:rect('#inspector>.actions'),
   scrollWidth:document.documentElement.scrollWidth,width:innerWidth};
 });
 for(const viewport of [{width:1920,height:1080},{width:1440,height:900},{width:1280,height:800}]){
  await page.setViewportSize(viewport);
  const g=await waitForReport(true);
  expect(g.reports).toBe(1);expect(g.restarts).toBe(1);
  // The opening map shares a row with both panels. Only the actual SVG must preserve scale.
  expect(g.left.right).toBeLessThanOrEqual(g.stage.x);
  expect(g.stage.right).toBeLessThanOrEqual(g.side.x);
  expect(g.stage.bottom).toBeLessThanOrEqual(g.settings.y);
  expect(g.side.bottom).toBeLessThanOrEqual(g.actions.y);
  expect(Math.abs(g.settings.bottom-g.main.bottom)).toBeLessThan(2);
  expect(g.stage.width).toBeGreaterThan(Math.max(g.side.width,g.left.width));
  const scales=await page.locator('#world-map').evaluate(svg=>{
   const {a,b,c,d}=svg.getScreenCTM();return [Math.hypot(a,b),Math.hypot(c,d)];
  });
  expect(scales[0]).toBeGreaterThan(0);expect(scales[0]).toBeCloseTo(scales[1],4);
  expect(g.side.width).toBeLessThan(viewport.width*.4);
  await expect(page.locator('#world-map')).toHaveAttribute('data-zoom',zoom);
  await expect(page.locator('#city-jump')).toHaveValue(city);
 }
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await expect(labels).toHaveAttribute('title','都市名：大都市');
 await page.locator('#utility-menu summary').click();
 await waitForReport(true);
 await page.screenshot({path:testInfo.outputPath('wide-report-map.png'),fullPage:true});
 for(const viewport of [{width:1280,height:850},{width:1024,height:768},{width:1000,height:768},{width:390,height:844},{width:844,height:390}]){
  await page.setViewportSize(viewport);
  const g=await waitForReport(false);
  await expect(page.locator('.game-layout>.journal')).toHaveCount(1);
  expect(g.reports).toBe(1);expect(g.restarts).toBe(1);expect(g.scrollWidth).toBeLessThanOrEqual(g.width);
  await expect(page.locator('.journal')).toBeHidden();
  if(viewport.width<=1000)expect(g.side.y).toBeGreaterThanOrEqual(g.stage.bottom);
  await expect(page.locator('#world-map')).toHaveAttribute('data-zoom',zoom);
  await expect(labels).toHaveAttribute('data-label-mode','large');
 }
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:testInfo.outputPath('compact-report-map.png'),fullPage:true});
 await page.setViewportSize({width:1440,height:900});
 await expect(page.locator('.topbar>.journal')).toHaveCount(1);
 await expect(page.locator('#world-map')).toHaveAttribute('data-zoom',zoom);
 await labels.click();await expect(labels).toHaveAttribute('data-label-mode','all');
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('zh-Hant');
 await expect(labels).toHaveAttribute('title','城名：全部');
 await page.locator('#utility-menu summary').click();
 // The live report is shown after leaving the chooser. Check its actual docked position.
 await page.locator('#begin').click();
 await expect(page.locator('#end-turn')).toBeAttached({timeout:90000});
 await expect(page.locator('.topbar>.journal')).toBeVisible();
 const report=await page.locator('.journal').boundingBox(),header=await page.locator('.topbar').boundingBox();
 const heading=await page.locator('.topbar-heading').boundingBox(),nav=await page.locator('.topbar nav').boundingBox();
 expect(heading.x+heading.width).toBeLessThanOrEqual(report.x);
 expect(report.x+report.width).toBeLessThanOrEqual(nav.x);
 expect(report.y+report.height).toBeLessThanOrEqual(header.y+header.height);
 await page.setViewportSize({width:390,height:844});
 await expect(page.locator('.game-layout>.journal')).toBeVisible();
 const compact=await page.locator('.journal').boundingBox(),side=await page.locator('#inspector').boundingBox();
 expect(compact.y).toBeGreaterThanOrEqual(side.y+side.height);
 expect(errors.get(page)).toEqual([]);
});

async function historyScreenshot(page,testInfo,name,{fullPage=true}={}){
 const directory=process.env.TK2_HISTORY_SCREENSHOTS;
 if(directory)await mkdir(directory,{recursive:true});
 const path=directory?join(directory,`${testInfo.project.name}-${name}.png`):testInfo.outputPath(`${name}.png`);
 await page.screenshot({path,fullPage});
}

async function dismissHistoryOpening(page){
 const events=page.locator('#event-dialog');
 if(await events.locator('[data-event-history-back]').isVisible()){
  await events.locator('[data-event-history-back]').click();
  await events.locator('[data-event-history-close]').click();
  await expect(events).toBeHidden();
  return;
 }
 await expect(events).toBeVisible();
 const skip=events.locator('[data-event-skip]');
 await (await skip.count()?skip:events.locator('[data-event-next]')).click();
 await expect(events).not.toBeVisible();
}

test('Jingzhou historical openings show Zhangling and playable Jingnan prefects',async({page},testInfo)=>{
 await opening(page);
 await expect(page).toHaveTitle('三國·大陸戰役');
 const marker=id=>page.locator(`#world-map .city-hit[data-city="${id}"]`);
 for(const scenario of ['mainland191-10','mainland200-01']){
  await page.locator('#scenario').selectOption(scenario);
  await expect(marker('yiyang')).toHaveAttribute('data-owner','liu_biao');
  await expect(marker('yiyang')).toHaveAttribute('aria-label',/章陵/);
  await expect(page.locator('#city-jump option[value=yiyang]')).toContainText('章陵');
  await expect(marker('yidu')).toHaveCount(0);
  await expect(page.locator('#city-jump option[value=yidu]')).toHaveCount(0);
  expect(await marker('yiyang').locator('.castle-fill').getAttribute('fill')).toBe(
   await marker('xiangyang').locator('.castle-fill').getAttribute('fill'));
  // Real preview lookup through the city selector also chooses Liu Biao.
  await page.locator('#city-jump').selectOption('yiyang');
  await expect(page.locator('.city-information[data-inspected-city=yiyang]')).toBeVisible();
  await expect(page.locator('#dialog-title')).toContainText('章陵');
  await expect(page.locator('.city-information-owner')).toContainText('劉表');
  await expect(page.locator('input[name=faction][value=liu_biao]')).toBeChecked();
  await closeDialog(page);
  if(scenario==='mainland191-10')await historyScreenshot(page,testInfo,'191-unfounded-linjiang-preview');
 }

 await page.locator('#scenario').selectOption('mainland208-10');
 const prefects=[['changsha','han_xuan','韓玄',3,['黃忠','魏延']],['wuling','jin_xuan','金旋',2,['鞏志']],
  ['guiyang','zhao_fan','趙範',3,['陳應','鮑隆']],['lingling','liu_du','劉度',3,['劉賢','邢道榮']]];
 const fills=[];
 for(const[city,side,name,count,officers]of prefects){
  await expect(page.locator(`input[name=faction][value=${side}]`)).toHaveCount(1);
  await expect(page.locator(`input[name=faction][value=${side}]`).locator('..')).toContainText(name);
  await expect(marker(city)).toHaveAttribute('data-owner',side);
  await expect(marker(city)).toHaveAttribute('aria-label',new RegExp(name));
  const fill=await marker(city).locator('.castle-fill').getAttribute('fill');
  expect(fill).not.toBe('#ffffff');fills.push(fill);
  await page.locator('#city-jump').selectOption(city);
  const detail=page.locator(`.city-information[data-inspected-city="${city}"]`);
  await expect(detail).toHaveAttribute('data-information-mode','preview');
  await expect(detail.locator('.roster-table tbody tr')).toHaveCount(count);
  await expect(detail.locator('.city-information-owner')).toContainText(name);
  for(const officer of officers)await expect(detail.locator('.roster-table tbody tr').filter({hasText:officer})).toHaveCount(1);
  await closeDialog(page);
 }
 expect(new Set(fills).size).toBe(4);
 await expect(marker('yidu')).toHaveAttribute('data-owner','wei');
 await expect(marker('yidu')).toHaveAttribute('aria-label',/臨江/);
 await expect(page.locator('#city-jump option[value=yidu]')).toContainText('臨江');
 expect(await marker('yidu').locator('.castle-fill').getAttribute('fill')).toBe('#0078f8');
 await page.locator('input[name=faction][value=han_xuan]').check();
 await historyScreenshot(page,testInfo,'red-cliffs-prefects-preview');
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);
 await assertEventScene(page,page.locator('#event-dialog'),'campaign-start');
 await historyScreenshot(page,testInfo,'red-cliffs-opening-scene',{fullPage:false});
 await dismissHistoryOpening(page);
 await expect(page.locator('#city-jump')).toHaveValue('changsha');
 await expect(page.locator('#inspector .owner')).toContainText('韓玄');
 await expect(page.locator('#inspector [data-city-roster-officer]')).toHaveCount(3);
 // Keyboard activation exercises the map's accessible city button on both
 // viewports, without forced clicks through the compact map toolbar.
 await marker('changsha').focus();await page.keyboard.press('Enter');
 const information=page.locator('.city-information[data-inspected-city=changsha]');
 await expect(information).toHaveAttribute('data-information-mode','live');
 await expect(information).toBeVisible();
 const ruler=information.locator('.roster-table tbody tr').filter({hasText:'韓玄'});
 await expect(ruler).toHaveCount(1);await expect(ruler.locator('[data-stat="loyalty"]')).toHaveText('--');
 await expect(information.locator('.roster-table tbody tr').filter({hasText:'黃忠'})).toHaveCount(1);
 await expect(information.locator('.roster-table tbody tr').filter({hasText:'魏延'})).toHaveCount(1);
 await page.locator('#dialog-language').selectOption('ja');
 await expect(page.locator('html')).toHaveAttribute('lang','ja');
 await expect(ruler.locator('[data-stat="loyalty"]')).toHaveText('--');
 await expect(page.locator('#dialog-title')).toContainText('長沙');
 await historyScreenshot(page,testInfo,'han-xuan-live-information-ja');
 await ruler.locator('[data-stat="loyalty"]').scrollIntoViewIfNeeded();
 await expect(ruler.locator('[data-stat="loyalty"]')).toBeInViewport();
 await historyScreenshot(page,testInfo,'han-xuan-loyalty-ja');
 await closeDialog(page);
 expect(errors.get(page)).toEqual([]);
});

test('Jingzhou dated names and withdrawn cities match previews and live campaigns',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland212-12');
 await expect(page.locator('#city-jump option[value=yidu]')).toContainText('宜都');
 await expect(page.locator('#world-map .city-hit[data-city=yidu]')).toHaveAttribute('aria-label',/宜都/);
 await expect(page.locator('#city-jump option[value=yiyang]')).toContainText('章陵');
 for(const scenario of ['mainland249-01','mainland263-05']){
  await page.locator('#scenario').selectOption(scenario);
  await expect(page.locator('#world-map .city-hit[data-city=yiyang]')).toHaveCount(0);
  await expect(page.locator('#world-map [data-city-label=yiyang]')).toHaveCount(0);
  await expect(page.locator('#city-jump option[value=yiyang]')).toHaveCount(0);
  await expect(page.locator('#city-jump option[value=yidu]')).toContainText('宜都');
 }
 await historyScreenshot(page,testInfo,'263-withdrawn-yiyang-preview');
 await page.locator('#scenario').selectOption('mainland249-01');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('#world-map .city-hit[data-city=yiyang]')).toHaveCount(0);
 await expect(page.locator('#city-jump option[value=yiyang]')).toHaveCount(0);
 await page.locator('#main-menu').click();
 await expect(page.locator('#scenario')).toHaveValue('mainland249-01');
 await expect(page.locator('#world-map .city-hit[data-city=yiyang]')).toHaveCount(0);
 await page.locator('#utility-menu summary').click();
 await page.locator('#language').selectOption('ja');
 await expect(page.locator('html')).toHaveAttribute('lang','ja');
 await page.locator('#utility-menu summary').click();
 await expect(page.locator('#city-jump option[value=yidu]')).toContainText('宜都');
 await historyScreenshot(page,testInfo,'249-live-return-to-menu-ja');
 expect(errors.get(page)).toEqual([]);
});

test('four DLC openings share two translated categories and preserve the separately dated Shu campaign',async({page},testInfo)=>{
 await opening(page);
 const scenarios=page.locator('#scenario'),groups=scenarios.locator('optgroup');
 await expect(groups).toHaveCount(2);
 expect(await groups.evaluateAll(nodes=>nodes.map(node=>node.label))).toEqual(['史實','假想']);
 const marker=id=>page.locator(`#world-map .city-hit[data-city="${id}"]`);
 // Retiming the custom Shu campaign must preserve the independently selected
 // July 211 Tongguan opening and its separate lazy catalog identity.
 await expect(scenarios.locator('option[value="mainland212-12"]')).toContainText('入蜀爭奪戰');
 await expect(scenarios.locator('option[value="mainland211-07-tongguan"]')).toContainText('潼關之戰');
 await scenarios.selectOption('mainland212-12');
 await expect(scenarios.locator('option:checked')).toContainText('入蜀爭奪戰');
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0212-12-01');
 await expect(marker('fengyi')).toHaveAttribute('data-owner','wei');
 await expect(scenarios.locator('optgroup[label="假想"] option[value="mainland209-06"]')).toHaveCount(1);
 for(const[id,title,date,city,owner]of[
  ['mainland198-03','呂布討伐戰','0198-03-01','xiapi','lubu'],
  ['mainland215-08','合淝之戰','0215-08-01','hanzhong','wei'],
  ['mainland211-07-tongguan','潼關之戰','0211-07-01','tianshui','ma_teng'],
  ['mainland202-06','河北爭亂','0202-06-01','wei','yuan_shang'],
 ]){
  await scenarios.selectOption(id);
  await expect(scenarios.locator('option:checked')).toContainText(title);
  await expect(scenarios.locator(`optgroup[label="史實"] option[value="${id}"]`)).toHaveCount(1);
  await expect(page.locator('#map-date')).toHaveAttribute('datetime',date);
  await expect(marker(city)).toHaveAttribute('data-owner',owner);
  await expect(page.locator(`input[name=faction][value="${owner}"]`)).toHaveCount(1);
  if(id==='mainland211-07-tongguan'){
   await expect(marker('fengyi')).toHaveAttribute('data-owner','ma_teng');
   await expect(marker('fufeng')).toHaveAttribute('data-owner','ma_teng');
   await expect(marker('jingzhao')).toHaveAttribute('data-owner','wei');
  }
  if(id==='mainland202-06')for(const[city,owner]of[['beihai','yuan_tan'],['yan','yuan_xi'],['taiyuan','gao_gan']]){
   await expect(marker(city)).toHaveAttribute('data-owner',owner);
   await expect(page.locator(`input[name=faction][value="${owner}"]`)).toHaveCount(1);
  }
  await historyScreenshot(page,testInfo,`${id}-opening-tc`);
 }
 const faction=page.locator('input[name=faction][value="yuan_shang"]');
 await faction.check();
 await page.locator('#utility-menu summary').click();
 await page.locator('#language').selectOption('ja');
 await expect(page.locator('html')).toHaveAttribute('lang','ja');
 expect(await groups.evaluateAll(nodes=>nodes.map(node=>node.label))).toEqual(['史実','仮想']);
 await expect(scenarios).toHaveValue('mainland202-06');
 await expect(faction).toBeChecked();
 await expect(page.locator('#setup-summary')).toContainText('開始時の所属を表示中です。');
 await expect(scenarios.locator('option[value="mainland198-03"]')).toContainText('呂布討伐戦');
 await expect(scenarios.locator('option[value="mainland202-06"]')).toContainText('河北争乱');
 await expect(scenarios.locator('option[value="mainland215-08"]')).toContainText('合肥の戦い');
 await expect(scenarios.locator('option[value="mainland211-07-tongguan"]')).toContainText('潼関の戦い');
 await page.locator('#utility-menu summary').click();
 await historyScreenshot(page,testInfo,'dlc-two-categories-hebei-ja');
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0202-06-01');
 await expect(page.locator('#city-jump')).toHaveValue('wei');
 await expect(page.locator('#inspector .owner')).toContainText('袁尚');
 const exportSave=async()=>{
  const download=page.waitForEvent('download');await page.locator('#save').click();
  return readFile(await(await download).path(),'utf8');
 };
 const baseline=await exportSave(),saved=expandedDownload(baseline);
 expect(saved.scenario).toBe('mainland202-06');
 expect(saved.state.player).toBe('yuan_shang');
 expect(saved.state.year).toBe(202);expect(saved.state.month).toBe(6);expect(saved.state.day).toBe(1);
 expect(saved.state.cities.wei.owner).toBe('yuan_shang');
 await page.locator('#main-menu').click();
 await expect(scenarios).toHaveValue('mainland202-06');
 await scenarios.selectOption('mainland211-07-tongguan');
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0211-07-01');
 await page.locator('#load').click();await page.locator('#load-local').click();
 await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0202-06-01');
 await expect(page.locator('#inspector .owner')).toContainText('袁尚');
 expect(await exportSave()).toBe(baseline);
 await page.locator('#main-menu').click();
 await expect(scenarios).toHaveValue('mainland202-06');
 await page.locator('#utility-menu summary').click();
 await page.locator('#language').selectOption('zh-Hant');
 await expect(page.locator('html')).toHaveAttribute('lang','zh-Hant');
 expect(await groups.evaluateAll(nodes=>nodes.map(node=>node.label))).toEqual(['史實','假想']);
 await expect(scenarios).toHaveValue('mainland202-06');await expect(faction).toBeChecked();
 await page.locator('#utility-menu summary').click();
 await historyScreenshot(page,testInfo,'dlc-hebei-save-reloaded-tc');
 // Starting the date-suffixed variant exercises the shipped lazy catalog
 // manifest and Worker, beyond the immutable setup preview checked above.
 await scenarios.selectOption('mainland211-07-tongguan');
 await page.locator('input[name=faction][value="ma_teng"]').check();
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0211-07-01');
 await expect(page.locator('#city-jump')).toHaveValue('wuwei');
 await expect(page.locator('#inspector .owner')).toContainText('馬超');
 await openAllocation(page);
 await expect(page.locator('#allocation-officer option')).not.toHaveCount(0);
 await expect(page.locator('#allocation-officer')).toContainText('馬超');
 await historyScreenshot(page,testInfo,'dlc-tongguan-playable-officers-tc');
 await closeDialog(page);
 const variant=expandedDownload(await exportSave());
 expect(variant.scenario).toBe('mainland211-07-tongguan');
 expect(variant.state.player).toBe('ma_teng');
 expect(variant.state.year).toBe(211);expect(variant.state.month).toBe(7);expect(variant.state.day).toBe(1);
 expect(variant.state.cities.fengyi.owner).toBe('ma_teng');
 expect(errors.get(page)).toEqual([]);
});

test('Han Sui and the December 212 Shu opening remain playable with reviewed frontier ownership',async({page},testInfo)=>{
 // Browser plugin not available: use the repository's pinned Playwright client.
 // Scenario menu -> faction/color preview -> real Worker campaign -> exported
 // opening state; all campaign changes below use visible controls only.
 await opening(page);await expect(page).toHaveTitle('三國·大陸戰役');
 const scenarios=page.locator('#scenario'),marker=id=>page.locator(`#world-map .city-hit[data-city="${id}"]`);
 const factionFill=async(city,faction)=>{
  await expect(marker(city)).toHaveAttribute('data-owner',faction);
  const icon=page.locator(`.faction-choice:has(input[value="${faction}"]) svg.faction-city-icon`);
  await expect(icon).toBeVisible();
  await expect(icon).toHaveAttribute('aria-hidden','true');
  for(const part of ['castle-border','castle-fill']){
   const inMap=marker(city).locator(`use.${part}`),inList=icon.locator(`use.${part}`);
   await expect(inList).toHaveAttribute('href',await inMap.getAttribute('href'));
   await expect(inList).toHaveAttribute('fill',await inMap.getAttribute('fill'));
   const dimensions=element=>element.evaluate(node=>{const {width,height}=node.getBBox();return {width,height};});
   const rendered=await dimensions(inList);
   expect(rendered).toEqual(await dimensions(inMap));
   expect(rendered.width).toBeGreaterThan(0);
   expect(rendered.height).toBeGreaterThan(0);
  }
  const fill=await marker(city).locator('.castle-fill').getAttribute('fill');
  expect(fill).not.toBe('#ffffff');
  return fill;
 };
 const exportSave=async()=>{
  const download=page.waitForEvent('download');await page.locator('#save').click();
  return expandedDownload(await readFile(await(await download).path(),'utf8'));
 };
 await scenarios.selectOption('mainland211-07-tongguan');
 const han=page.locator('input[name=faction][value=han_sui]');
 await expect(han).toHaveCount(1);await han.check();
 await expect(han.locator('..')).toContainText('韓遂');
 const hanFill=await factionFill('jincheng','han_sui');
 expect(hanFill).not.toBe(await marker('tianshui').locator('.castle-fill').getAttribute('fill'));
 expect(hanFill).not.toBe(await marker('jingzhao').locator('.castle-fill').getAttribute('fill'));
 for(const city of ['wudu','yinping']){
  await expect(marker(city)).toHaveAttribute('data-owner','neutral');
  await expect(marker(city).locator('.castle-fill')).toHaveAttribute('fill','#ffffff');
 }
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await expect(page.locator('html')).toHaveAttribute('lang','ja');
 await expect(scenarios.locator('option:checked')).toContainText('潼関の戦い');
 await expect(han).toBeChecked();await expect(han.locator('..')).toContainText('韓遂');
 await page.locator('#utility-menu summary').click();
 await historyScreenshot(page,testInfo,'tongguan-han-sui-frontier-preview-ja');
 await page.locator('#begin').click();await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0211-07-01');
 await expect(page.locator('#inspector .owner')).toContainText('韓遂');
 await expect(page.locator('#inspector [data-city-roster-officer]').filter({hasText:'韓遂'})).toHaveCount(1);
 const tongguan=await exportSave();
 expect(tongguan.scenario).toBe('mainland211-07-tongguan');expect(tongguan.state.player).toBe('han_sui');
 expect(tongguan.state.cities.jincheng.owner).toBe('han_sui');
 for(const city of ['wudu','yinping'])expect(tongguan.state.cities[city].owner).toBe('neutral');
 await page.locator('#main-menu').click();await expect(page.locator('#begin')).toBeEnabled();
 await expect(scenarios.locator('option[value="mainland211-07"]')).toHaveCount(0);
 await scenarios.selectOption('mainland212-12');await page.locator('input[name=faction][value=shu]').check();
 await expect(scenarios.locator('option:checked')).toContainText('入蜀争奪戦');
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0212-12-01');
 for(const city of ['jiameng','fuxian'])await expect(marker(city)).toHaveAttribute('data-owner','shu');
 await expect(marker('danyang')).toHaveAttribute('data-owner','wu');
 await expect(marker('danyang')).toHaveAttribute('aria-label',/建業/);
 const yiFill=await factionFill('shujun','liu_zhang');
 expect(yiFill).not.toBe(await factionFill('fuxian','shu'));
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('zh-Hant');
 await expect(page.locator('html')).toHaveAttribute('lang','zh-Hant');
 await expect(scenarios.locator('option:checked')).toContainText('入蜀爭奪戰');
 await expect(page.locator('input[name=faction][value=shu]')).toBeChecked();
 await page.locator('#utility-menu summary').click();
 await page.locator('#begin').click();await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0212-12-01');
 await expect(marker('shujun').locator('.castle-fill')).toHaveAttribute('fill',yiFill);
 await historyScreenshot(page,testInfo,'shu-december-212-live-tc');
 const shu=await exportSave();expect(shu.scenario).toBe('mainland212-12');expect(shu.state.player).toBe('shu');
 expect([shu.state.year,shu.state.month,shu.state.day]).toEqual([212,12,1]);
 for(const city of ['jiameng','fuxian'])expect(shu.state.cities[city].owner).toBe('shu');
 expect(shu.state.cities.danyang.owner).toBe('wu');

 // Reuse this browser and Worker for the earlier dated frontier corrections;
 // neither an obsolete rebel faction nor a captured capital can persist.
 await page.locator('#main-menu').click();await expect(page.locator('#begin')).toBeEnabled();
 await scenarios.selectOption('mainland188-06');
 expect(await factionFill('shujun','liu_yan')).toBe(yiFill);
 await expect(page.locator('input[name=faction][value=ou_xing]')).toHaveCount(0);
 const sun=page.locator('input[name=faction][value=sun_jian]');
 await expect(sun).toHaveCount(1);await sun.check();
 await expect(marker('changsha')).toHaveAttribute('data-owner','sun_jian');
 await page.locator('#city-jump').selectOption('changsha');
 const changsha=page.locator('.city-information[data-inspected-city=changsha]');
 await expect(changsha).toHaveAttribute('data-information-mode','preview');
 await expect(changsha.locator('.roster-table tbody tr')).toHaveCount(7);
 for(const name of ['孫堅','程普','黃蓋','韓當','朱治','吳景','孫河'])await expect(changsha.locator('.roster-table tbody tr').filter({hasText:name})).toHaveCount(1);
 await closeDialog(page);await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0188-06-01');
 await expect(page.locator('#inspector .owner')).toContainText('孫堅');
 await expect(page.locator('#inspector [data-city-roster-officer]')).toHaveCount(7);
 const sunOpening=await exportSave();expect(sunOpening.state.player).toBe('sun_jian');
 expect(sunOpening.state.cities.changsha.owner).toBe('sun_jian');
 expect(sunOpening.state.cities.changsha.roster.officer_ids.map(id=>sunOpening.state.officers[id].person_id).sort()).toEqual(
  ["san14-candidate-0551", "san14-candidate-0703", "san14-candidate-0247", "san14-candidate-0176", "san14-candidate-0390", "san14-candidate-0289", "san14-candidate-0543"].sort());
 expect(Object.values(sunOpening.state.officers).some(officer=>officer.person_id==='san14-candidate-0065')).toBe(false);
 await historyScreenshot(page,testInfo,'188-sun-jian-live-tc');

 await page.locator('#main-menu').click();await expect(page.locator('#begin')).toBeEnabled();
 await scenarios.selectOption('mainland194-06');await page.locator('input[name=faction][value=wei]').check();
 expect(await factionFill('shujun','liu_zhang')).toBe(yiFill);
 await expect(marker('jiyin')).toHaveAttribute('data-owner','wei');
 await expect(marker('jiyin')).toHaveAttribute('aria-label',/^濟陰，曹操$/);
 // Zhang Miao's allied army is independently selectable, rather than an
 // ordinary Lü Bu garrison. Cao Cao still opens in the Juancheng proxy.
 await expect(marker('chenliu')).toHaveAttribute('data-owner','zhang_miao');
 const zhangMiao=page.locator('input[name=faction][value=zhang_miao]');
 await expect(zhangMiao).toHaveCount(1);await zhangMiao.check();
 await expect(page.locator('#setup-summary')).toContainText('張邈');
 await expect(page.locator('#setup-summary [data-portrait-person]')).toHaveAttribute('data-portrait-person','san14-candidate-0653');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('#map-date')).toHaveAttribute('datetime','0194-06-01');
 await expect(page.locator('#city-jump')).toHaveValue('jiyin');
 await expect(page.locator('#inspector .owner')).toContainText('曹操');
 const yanOpening=await exportSave();expect(yanOpening.state.player).toBe('wei');
 expect(yanOpening.state.cities.jiyin.owner).toBe('wei');expect(yanOpening.state.cities.chenliu.owner).toBe('zhang_miao');
 expect(yanOpening.state.extension.leaders.zhang_miao).toBe(652);
 expect(yanOpening.state.officers[652].person_id).toBe('san14-candidate-0653');
 expect(yanOpening.state.officers[652].faction_id).toBe('zhang_miao');
 expect(yanOpening.state.officers[652].loyalty).toBe(100);
 expect(yanOpening.state.cities.chenliu.roster.officer_ids).toContain(652);
 await historyScreenshot(page,testInfo,'194-yan-frontier-live-tc');
 expect(errors.get(page)).toEqual([]);
});

test('dated Xiaopei Qiao names and city scales appear in real scenario information',async({page},testInfo)=>{
 await opening(page);
 for(const[scenario,mapName,scale,jiName]of[
  ['mainland217-07','沛','普通城','廣陽'],
  ['mainland219-07','譙','普通城','廣陽'],
  ['mainland221-07','譙','大城','燕'],
 ]){
  await page.locator('#scenario').selectOption(scenario);
  await expect(page.locator('#city-jump option[value=qiao]')).toContainText(mapName+' ·');
  for(const [id,label] of [['yan',jiName],['lu','魯']]){
   await expect(page.locator('#city-jump option[value='+id+']')).toContainText(label+' ·');
   await expect(page.locator('.city-hit[data-city='+id+']')).toHaveAttribute('aria-label',new RegExp('^'+label+'，'));
  }
  await page.locator('#city-jump').selectOption('qiao');
  const info=page.locator('.city-information[data-inspected-city=qiao]');
  await expect(info).toBeVisible();
  await expect(page.locator('#dialog-title')).toContainText(mapName);
  if(scenario==='mainland217-07')await expect(info.locator('[data-city-alias]')).toContainText('小沛');
  await expect(info.locator('p.small').filter({hasText:/地形/})).toContainText(scale);
  await closeDialog(page);
 }
 await page.locator('#city-jump').selectOption('dongjun');
 const puyang=page.locator('.city-information[data-inspected-city=dongjun]');
 await expect(puyang).toBeVisible();
 await expect(page.locator('#dialog-title')).toContainText('東 ·');
 await expect(puyang.locator('[data-city-alias]')).toContainText('濮陽');
 await expect(puyang.locator('p.small').filter({hasText:/地形/})).toContainText('普通城');
 await page.locator('#dialog-language').selectOption('ja');
 await expect(puyang.locator('p.small').filter({hasText:/地形/})).toContainText('通常都市');
 await historyScreenshot(page,testInfo,'qiao-dated-scale-puyang-normal-ja');
 await closeDialog(page);
 expect(errors.get(page)).toEqual([]);
});

test('Jiangxia Changsha offers distinct inland water and land routes through real WASM and saved commands',async({page},testInfo)=>{
 await opening(page);
 // The upstream reach crosses Nanjun. Wu now controls it in July 221.
 await page.locator('#scenario').selectOption('mainland221-07');
 await expect(page.locator('#world-map [data-river-route]')).not.toHaveCount(0);
 await expectSurveyRoad(page,'22107','jiangxia','changsha');
 await page.locator('input[name=faction][value=wu]').check();
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await page.locator('#city-jump').selectOption('jiangxia');
 await expect.poll(()=>page.evaluate(()=>MarchCore.status.engine)).toBe('wasm');
 const exportSave=async()=>{
  const download=page.waitForEvent('download');await page.locator('#save').click();
  return readFile(await(await download).path(),'utf8');
 };
 const initial=expandedDownload(await exportSave());
 await clickCityCommand(page,'transfer');
 await expect(page.locator('#transfer-city')).toBeVisible();
 await page.locator('#transfer-city').selectOption('changsha');
 const select=page.locator('#route-mode'),river=select.locator('option[data-route-kind=river]');
 await expect(river).toHaveCount(1);
 await expect(select.locator('option[data-route-kind=land]')).toHaveCount(1);
 await expect(select.locator('option[value=minimum_grain]')).toHaveCount(1);
 await expect(select.locator('option')).toHaveCount(3);
 const mode=await river.getAttribute('value');
 await select.selectOption(mode);
 await expect(page.locator('#transfer-estimate .river-flow-info')).toBeVisible();
 await expect(page.locator('#transfer-estimate .river-flow-info')).toContainText('逆流',{useInnerText:true});
 await expect(page.locator('#transfer-estimate .river-flow-info')).toContainText('20',{useInnerText:true});
 await expect(page.locator('#transfer-estimate .river-flow-info')).toContainText('22.5',{useInnerText:true});
 await expect(page.locator('#transfer-estimate .route-risks')).toHaveCount(0);
 const officer=page.locator('input[name=transfer-officer]:enabled').first();
 const ident=await officer.getAttribute('value');await officer.check();
 await page.locator('#dialog-language').selectOption('ja');
 await expect(select).toHaveValue(mode);
 await expect(page.locator('#transfer-estimate .river-flow-info')).toContainText('上り',{useInnerText:true});
 await expect(river).toContainText('内陸水路');
 await historyScreenshot(page,testInfo,'river-upstream-select-ja');
 await page.locator('#confirm-transfer').click();
 await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 const departing=await exportSave(),saved=expandedDownload(departing);
 const column=saved.state.extension.travel.marches.find(row=>row.source==='jiangxia'&&row.target==='changsha');
 expect(column).toBeTruthy();expect(column.officers.map(String)).toEqual([ident]);
 expect(column.quote.modes).toEqual(['river']);expect(column.risks).toEqual([]);
 expect(column.quote.routes[0].flow).toBe('upstream');
 expect(column.quote.routes[0].hazard).toBeNull();
 const riverSegments=column.quote.routes[0].river_segments;
 expect(riverSegments[0].speed_km_per_day).toBe(20);expect(riverSegments.length).toBeGreaterThan(1);
 expect(riverSegments.slice(1).every(row=>row.speed_key==='xiang'&&row.speed_km_per_day===22.5)).toBe(true);
 expect(new Set(riverSegments.map(row=>row.reach_id)).size).toBe(riverSegments.length);
 expect(saved.state.rng).toEqual(initial.state.rng);
 expect(saved.state.officers[ident].troops).toBe(initial.state.officers[ident].troops);
 await page.reload();await enterScenarioMenu(page);
 await page.locator('#load').click();await page.locator('#load-local').click();
 await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 expect(await exportSave()).toBe(departing);
 await expect(page.locator('#world-map [data-river-route]')).not.toHaveCount(0);
 await historyScreenshot(page,testInfo,'river-march-save-reloaded');
 await page.locator('#city-jump').selectOption('jiangxia');
 for(let step=0;step<3;step++)await page.locator('#map-zoom-in').click();
 const directory=process.env.TK2_HISTORY_SCREENSHOTS;
 if(directory)await mkdir(directory,{recursive:true});
 await page.locator('#world-map').screenshot({path:directory?
  join(directory,`${testInfo.project.name}-river-land-route-map.png`):testInfo.outputPath('river-land-route-map.png')});
 expect(errors.get(page)).toEqual([]);
});

test('map march preview shows the downstream route and a usable detour against a one-way restriction',async({page},testInfo)=>{
 await opening(page);
 const menu=page.locator('#utility-menu'),scenario=page.locator('#scenario'),cityJump=page.locator('#city-jump');
 await menu.locator('summary').click();await page.locator('#language').selectOption('ja');await menu.locator('summary').click();
 const start=async(id,faction,city)=>{
  await scenario.selectOption(id);
  await page.locator(`input[name=faction][value="${faction}"]`).check();
  await page.locator('#begin').click();
  await expect(page.locator('#end-turn')).toBeEnabled({timeout:90_000});
  await waitIdle(page);await tacticalDismiss(page);
  await cityJump.selectOption(city);
 };
 const preview=page.locator('#map-march-preview'),dialog=page.locator('#dialog'),continueDeparture=page.locator('#continue-map-departure');
 const overlay=page.locator('#world-map #map-march-routes');
 const segments=kind=>overlay.locator(`[data-march-map-kind="${kind}"]`);
 const yellowRiverId='jincheng:shuofang:river';
 const assertDownriverArrows=async kind=>{
  const river=segments(kind).filter({has:page.locator('[data-march-one-way]')});
  await expect(river).toHaveAttribute('data-route-id',yellowRiverId);
  const arrows=river.locator('path[data-march-one-way]');
  await expect(arrows.first()).toHaveAttribute('data-from','jincheng');
  const directions=await arrows.evaluateAll((nodes,id)=>{
   const reaches=Array.from(document.querySelectorAll(`#world-map path[data-river-route="${id}"]`));
   // Compare the arrow tangent against the nearest point on the mapped river,
   // so swapping its SVG coordinates fails even if its labels stay correct.
   const samples=reaches.flatMap(reach=>{
    const length=reach.getTotalLength();
    return Array.from({length:65},(_,index)=>{
     const position=index*length/64;
     return {point:reach.getPointAtLength(position),before:reach.getPointAtLength(Math.max(0,position-1)),
      after:reach.getPointAtLength(Math.min(length,position+1))};
    });
   });
   return nodes.map(arrow=>{
    const length=arrow.getTotalLength(),from=arrow.getPointAtLength(0),to=arrow.getPointAtLength(length),middle=arrow.getPointAtLength(length/2);
    const distance=sample=>Math.hypot(sample.point.x-middle.x,sample.point.y-middle.y);
    const nearest=samples.reduce((best,sample)=>!best||distance(sample)<distance(best)?sample:best,null);
    const markerId=arrow.getAttribute('marker-end')?.match(/^url\(#(.+)\)$/)?.[1];
    const point=middle.matrixTransform(arrow.getScreenCTM());
    // Pointer events pass through the arrow to the map, unless an opaque
    // control or the preview pane is painted in front of the route.
    const uncovered=!!document.elementFromPoint(point.x,point.y)?.closest('#world-map');
    return {from:arrow.dataset.from,to:arrow.dataset.to,orientation:document.getElementById(markerId)?.getAttribute('orient'),
     downstream:nearest&&(to.x-from.x)*(nearest.after.x-nearest.before.x)+(to.y-from.y)*(nearest.after.y-nearest.before.y)>0,uncovered};
   });
  },yellowRiverId);
  expect(directions.length).toBeGreaterThan(0);
  for(const direction of directions)expect(direction).toMatchObject({from:'jincheng',to:'shuofang',orientation:'auto',downstream:true});
  expect(directions.some(direction=>direction.uncovered)).toBe(true);
 };
 await start('mainland188-06','han_sui','jincheng');
 await clickCityCommand(page,'depart');
 await cityJump.selectOption('shuofang');
 await expect(preview.locator('[data-march-reason="foreign_territory"]')).toContainText(/隴西.*南安.*沒有通行權，無法借道/);
 await expect(preview.locator('[data-march-option]')).toHaveCount(0);
 await expect(page.locator('#continue-map-departure:enabled')).toHaveCount(0);
 // The player can still attack the faction that controls this stretch.
 await cityJump.selectOption('longxi');
 await expect(preview.locator('[data-march-status="available"]')).toBeVisible();
 await continueDeparture.click();
 await expect(page.locator('#departure-target')).toHaveValue('longxi');
 await expect(segments('available')).toHaveCount(0);
 await closeDialog(page);
 await page.locator('#main-menu').click();
 await start('mainland225-07','wei','jincheng');
 const forwardSave=await tacticalSave(page);
 await clickCityCommand(page,'depart');
 await cityJump.selectOption('shuofang');
 await expect(preview).toBeVisible();await expect(dialog).toBeHidden();
 await expect(page.locator('#world-map .march-preview-target')).toHaveAttribute('data-city','shuofang');
 await expect(preview.locator('[data-march-status="available"]')).toBeVisible();
 const downstream=preview.locator('[data-march-option]').filter({hasText:/水路/});
 // This later opening labels the same Shuofang site by its county seat.
 await expect(downstream).toContainText(/金城.*朔方/);
 await expect(downstream).toContainText(/21\s*日/);
 await expect(downstream.locator('.map-march-path')).toBeInViewport({ratio:0.98});
 const availableLine=segments('available').locator('.map-march-line').first();
 await expect(availableLine).toBeVisible();
 await expect(segments('detour')).toHaveCount(0);
 await expect(preview.locator('[data-march-key="available"]').first()).toBeVisible();
 const availableStroke=await availableLine.evaluate(line=>getComputedStyle(line).stroke);
 expect(availableStroke).not.toBe('none');
 await assertDownriverArrows('available');
 expect(await tacticalSave(page)).toEqual(forwardSave,'Inspecting the downstream route does not change the save or RNG');
 await historyScreenshot(page,testInfo,'march-preview-yellow-river-downstream',{fullPage:false});
 // In 225 Jincheng has a clear downstream route but no officer stationed.
 await expect(continueDeparture).toBeDisabled();
 await expect(preview).toContainText('出陣できる部隊がいません');

 await page.locator('#main-menu').click();
 await start('mainland235-01','wei','shuofang');
 const reverseSave=await tacticalSave(page);
 await tacticalControl(page,'city-command-tab-army');
 await expect(page.locator('#depart')).toHaveAccessibleName('行軍経路を確認');
 await page.locator('#depart').click();
 await page.locator('#world-map .city-hit[data-city=jincheng]').press('Enter');
 await expect(preview).toBeVisible();await expect(dialog).toBeHidden();
 await expect(page.locator('#world-map .march-preview-target')).toHaveAttribute('data-city','jincheng');
 await expect(preview.locator('[data-march-reason="one_way"]')).toContainText(/一方通行.*金城.*朔方/);
 const detour=preview.locator('[data-march-detour="transfer"]');
 await expect(detour).toContainText(/朔方.*安定.*金城/);
 await expect(detour).toContainText(/65\s*日/);
 await expect(page.locator('#continue-map-departure:enabled')).toHaveCount(0);
 await expect(detour.locator('.map-march-path')).toBeInViewport({ratio:0.98});
 await expect(segments('available')).toHaveCount(0);
 const detourSegments=segments('detour');
 await expect(detourSegments).toHaveCount(2);
 expect(await detourSegments.evaluateAll(rows=>rows.map(row=>[row.dataset.from,row.dataset.to]))).toEqual([
  ['shuofang','anding'],['anding','jincheng'],
 ]);
 const detourLine=detourSegments.locator('.map-march-line').first();
 await expect(detourLine).toBeVisible();
 await expect(preview.locator('[data-march-key="detour"]').first()).toBeVisible();
 const detourStroke=await detourLine.evaluate(line=>getComputedStyle(line).stroke);
 expect(detourStroke).not.toBe('none');
 expect(detourStroke).not.toBe(availableStroke);
 await assertDownriverArrows('restricted');
 await historyScreenshot(page,testInfo,'march-preview-yellow-river-detour',{fullPage:false});
 expect(await tacticalSave(page)).toEqual(reverseSave,'Inspecting a blocked route and detour does not change the save or RNG');
 await cityJump.selectOption('shuofang');
 await expect(preview.locator('[data-march-status="same_city"]')).toBeVisible();
 await expect(overlay.locator('[data-march-map-kind]')).toHaveCount(0);
 await page.locator('#cancel-map-action').click();
 await expect(preview).toBeHidden();
 await expect(cityJump).toHaveValue('shuofang');
 expect(errors.get(page)).toEqual([]);
});

test('scenario totals and DLC labels stay bilingual while island history remains neutral',async({page},testInfo)=>{
 await opening(page);
 const select=page.locator('#scenario'),counter=page.locator('#scenario-count');
 const showTotals=async()=>{
  const options=page.locator('details.setup-options');
  if(!await options.evaluate(el=>el.open))await options.locator(':scope > summary').click();
  await expect(counter).toBeVisible();
 };
 await showTotals();
 await expect(select.locator('option')).toHaveCount(30);
 await expect(select.locator('optgroup')).toHaveCount(2);
 await expect(counter).toHaveAttribute('data-scenario-count','30');
 await expect(counter).toContainText(/史實\s*24/,{useInnerText:true});
 await expect(counter).toContainText(/假想\s*6/,{useInnerText:true});
 await expect(select.locator('option[data-scenario-dlc]')).toHaveCount(7);
 const dlcIds=['mainland198-03','mainland202-06','mainland211-07-tongguan','mainland215-08'];
 for(const id of dlcIds){
  await expect(select.locator(`option[value="${id}"][data-scenario-dlc]`)).toContainText('DLC');
  await expect(select.locator(`optgroup[label="史實"] option[value="${id}"]`)).toHaveCount(1);
 }
 await expect(page.locator('#scenario-version-warning')).toHaveCount(0);
 await select.selectOption('mainland202-06');
 await page.locator('#utility-menu summary').click();
 await page.locator('#language').selectOption('ja');
 await expect(select).toHaveValue('mainland202-06');
 await showTotals();
 await expect(counter).toContainText(/史実\s*24/,{useInnerText:true});
 await expect(counter).toContainText(/仮想\s*6/,{useInnerText:true});
 await expect(select.locator('optgroup')).toHaveCount(2);
 await expect(select.locator('option[data-scenario-dlc]')).toHaveCount(7);
 for(const id of dlcIds)await expect(select.locator(`option[value="${id}"][data-scenario-dlc]`)).toContainText('DLC');
 if(!await page.locator('#language').isVisible())await page.locator('#utility-menu summary').click();
 await page.locator('#language').selectOption('zh-Hant');
 await page.locator('#utility-menu summary').click();
 await select.selectOption('mainland217-07');
 for(const id of ['zhuya','yizhou']){
  const marker=page.locator(`#world-map .city-hit[data-city="${id}"]`);
  await expect(marker).toHaveAttribute('data-owner','neutral');
  await expect(marker).toHaveAttribute('aria-label',/島嶼.*中立/);
  await page.locator('#city-jump').selectOption(id);
  const info=page.locator(`.city-information[data-inspected-city="${id}"]`);
  await expect(info).toBeVisible();
  await expect(info.locator('.city-information-owner')).toContainText(/島嶼.*中立/,{useInnerText:true});
  await expect(info.locator('.city-information-owner')).not.toContainText('漢郡',{useInnerText:true});
  const island=info.locator(`[data-island-status="${id}"]`);
  await expect(island).toContainText('中立',{useInnerText:true});
  await expect(island).toContainText(/遠征|渡海/,{useInnerText:true});
  for(const date of id==='zhuya'?['239年','242年7月']:['230年1月','231年2月'])
   await expect(island).toContainText(date,{useInnerText:true});
  const history=info.locator('.city-history');
  await history.locator(':scope > summary').click();
  await expect(history.locator('a[href^="https://"]')).not.toHaveCount(0);
  await expect(history).toContainText(id==='zhuya'?/孫權|孫吳|聶友|陸凱/:/孫權|孫吳|衛溫/,{useInnerText:true});
  await expect(history).toContainText(/中立|持續|常設|統治|管轄/,{useInnerText:true});
  await historyScreenshot(page,testInfo,`${id}-historical-neutral-tc`);
  await page.locator('#dialog-language').selectOption('ja');
  await expect(info.locator('.city-information-owner')).toContainText('中立',{useInnerText:true});
  await expect(info.locator('.city-information-owner')).not.toContainText('漢郡',{useInnerText:true});
  await expect(island).toContainText('中立',{useInnerText:true});
  await expect(island).toContainText(/遠征|渡海/,{useInnerText:true});
  for(const date of id==='zhuya'?['239年','242年7月']:['230年1月','231年2月'])
   await expect(island).toContainText(date,{useInnerText:true});
  await historyScreenshot(page,testInfo,`${id}-historical-neutral-ja`);
  await page.locator('#dialog-language').selectOption('zh-Hant');
  await closeDialog(page);
 }
 expect(errors.get(page)).toEqual([]);
});

test('a stale local API menu warns without restarting or changing its campaign',async({page,context},testInfo)=>{
 const api=[];
 await page.exposeFunction('__recordScenarioApi',row=>api.push(row));
 // Entry scripts carry a content hash query; match their pathname so this
 // old-API fixture still wraps the actual shipped client.
 await context.route(url=>url.pathname.endsWith('/app.js'),async route=>{
  const response=await route.fetch();
  const prefix=`'use strict';\n(() => {
   const original=window.fetch.bind(window);
   const excluded=new Set(['mainland198-03','mainland202-06','mainland211-07-tongguan','mainland215-08','mainland279-11']);
   window.fetch=async function(input,settings={}){
    const result=await original(input,settings);
    const path=typeof input==='string'?input:new URL(input.url,location.href).pathname;
    if(path.startsWith('/api/'))await window.__recordScenarioApi({path,method:settings.method||'GET'});
    if(path!=='/api/state')return result;
    const value=await result.clone().json(),catalog=value.static_catalog||value.catalog;
    if(Array.isArray(value.shared_scenarios))value.shared_scenarios=value.shared_scenarios.filter(row=>!excluded.has(row.id));
    if(Array.isArray(catalog?.scenarios))catalog.scenarios=catalog.scenarios.filter(row=>!excluded.has(row.id));
    return new Response(JSON.stringify(value),{status:result.status,headers:result.headers});
   };
  })();\n`;
  await route.fulfill({response,body:prefix+await response.text()});
 });
 await opening(page);
 const readState=()=>page.evaluate(async()=>{
  const response=await fetch('/api/state');
  const value=await response.json();
  const state=value.view||value;
  return {game:state.game,revision:state.revision};
 });
 const before=await readState();
 const select=page.locator('#scenario'),warning=page.locator('#scenario-version-warning');
 await expect(select.locator('option')).toHaveCount(25);
 await expect(select.locator('optgroup')).toHaveCount(2);
 await expect(page.locator('#scenario-count')).toHaveAttribute('data-scenario-count','25');
 await expect(warning).toBeVisible();
 await expect(warning).toContainText('目前服務仍載入舊版25篇劇本',{useInnerText:true});
 await expect(warning).toContainText('本頁版本應有30篇',{useInnerText:true});
 await expect(warning).toContainText('請先儲存進度',{useInnerText:true});
 const link=warning.locator('a[data-update-game]');
 await expect(link).toHaveAttribute('href','https://kai987.github.io/Three-Kingdoms2-King-mainland/');
 await historyScreenshot(page,testInfo,'stale-25-api-warning-tc');
 await page.locator('#utility-menu summary').click();
 await page.locator('#language').selectOption('ja');
 await expect(warning).toBeVisible();
 await expect(warning).toContainText(/ローカル|旧版|古い/,{useInnerText:true});
 await expect(select.locator('option')).toHaveCount(25);
 await expect(select.locator('optgroup')).toHaveCount(2);
 await expect(link).toHaveAttribute('href','https://kai987.github.io/Three-Kingdoms2-King-mainland/');
 await page.locator('#utility-menu summary').click();
 await historyScreenshot(page,testInfo,'stale-25-api-warning-ja');
 expect(await readState()).toEqual(before);
 expect(before.game).toBeNull();
 expect(api.filter(row=>row.method!=='GET')).toEqual([]);
 expect(api.some(row=>['/api/command','/api/load'].includes(row.path))).toBe(false);
 await expect(page.locator('#begin')).toBeEnabled();
 expect(errors.get(page)).toEqual([]);
});

async function expectPortraitVariant(page,image,personId,thumbnail=false){
 const [side,native]=await page.evaluate(id=>[window.CourtRulers[id],window.OfficerPaintings[id]],personId);
 if(side)expect(side).toBe(1080);
 const relative=(side?'assets/court/rulers/':'assets/officers/')+personId+'.webp';
 const path=(await deliveredArt(page,relative)).pathname;
 const size=[side||native,side||native];
 expect(size[0]).toBeGreaterThanOrEqual(160);
 expect(await image.evaluate(node=>node.hasAttribute('data-face-crop'))).toBe(thumbnail);
 await image.scrollIntoViewIfNeeded();
 await expect.poll(()=>image.evaluate(node=>node.complete&&node.currentSrc
  ?[new URL(node.currentSrc).pathname,node.naturalWidth,node.naturalHeight]:null))
  .toEqual([path,...size]);
}

// Resolve each selected catalog independently in one Python process per batch.
// Only the compact expected values return to Node. Browser previews, new games
// and downloaded saves still come from the shipped Worker through the UI.
function openingReferences(scenarios){
 const raw=execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import json,sys
from pathlib import Path
sys.path.insert(0, 'source')
from remake.campaign import Catalog
from remake.grain_units import stocks

def reference(scenario):
    name = scenario.removeprefix('mainland') + '.json'
    path = Path('game/data/campaigns') / name
    if not path.exists():
        path = Path('game/data/supplements') / name
    catalog = Catalog(path, playable=True)
    if catalog.data['id'] != scenario:
        raise ValueError(scenario)
    from remake import historical_women
    sys.path.insert(0, 'tools/officer-placement')
    from audit_campaign_stats import apply_household_dates, expected_free_people
    catalog = historical_women.apply(catalog)
    data = catalog.data
    resources, troops = catalog.opening_garrisons
    supplies = {city: stocks(values) for city, values in resources.items()}
    starts = {r['person_id']:r for r in data['initial_officers']}
    free = expected_free_people(catalog)
    waiting = apply_household_dates(catalog, starts, free)
    for r in data['initial_officers']:
        if r['person_id'] not in starts:
            supplies[r['city']]['reserves'] += troops[r['person_id']]
    additional = {p['person_id']:dict(profile=dict(virtue=p['profile']['virtue']),initialization=dict(health=80))
                  for p in data['people'] if p['person_id'] in historical_women.IDS}
    return dict(path=path.as_posix(), owners=data['initial_owners'], initial_officers=list(starts.values()),
                free=sorted(free), waiting=sorted(waiting), additional=additional, troops=troops, resources=supplies)

print(json.dumps({scenario:reference(scenario) for scenario in sys.argv[1:]}))
`,...scenarios],{cwd:new URL('../',import.meta.url),encoding:'utf8',maxBuffer:16*1024*1024});
 const references=JSON.parse(raw);
 assert.deepEqual(Object.keys(references),scenarios);
 return references;
}

async function verifyOpeningBatch(page,testInfo,batchId){
 test.setTimeout(600_000);
 const people=JSON.parse(await readFile(new URL('../game/config/campaigns/people.json',import.meta.url),'utf8')).people;
 // The published campaign files remain the pre-Youzhou save baseline.
 // Check ownership and the ruler against the dated scenario inputs independently of the Worker.
 const youzhou=JSON.parse(await readFile(new URL('../game/config/campaigns/youzhou-openings.json',import.meta.url),'utf8')).scenarios['mainland184-02'];
 people['historical-han-ling']={initialization:{health:80},profile:{virtue:48}};
 // Verify the retained source scores independently from the decisions applied
 // in previews and live saves. No runtime-derived expectations.
 const reviewed=new Map();
 for(const [group,file] of [['A','map-547/review.tsv'],['B','map-547-b/values.tsv']]){
  const source=await readFile(new URL('../docs/verification/'+file,import.meta.url),'utf8');
  for(const line of source.split(/\r?\n/)){
   const [key,id,,original,,decision]=line.split('\t');
   if(!key.startsWith(group))continue;
   const charisma=row=>Number(row.trim().split(/\s+/)[4]);
   if(charisma(original)===charisma(decision))continue;
   assert.equal(people[id].profile.virtue,charisma(original),id);
   assert.ok(!reviewed.has(id)&&Number.isInteger(charisma(decision)),id);
   reviewed.set(id,charisma(decision));
  }
 }
 assert.equal(reviewed.size,13);
 const known=[['san14-candidate-0952',78,99],['san14-candidate-0521',82,96],
  ['san14-candidate-0656',99,44],['san14-candidate-0147',97,94]];
 for(const[pid,health,virtue]of known){
  expect(people[pid].initialization.health).toBe(health);
  expect(people[pid].profile.virtue).toBe(virtue);
 }
 const relations=JSON.parse(await readFile(new URL('../game/config/references/officer-relations-v1.json',import.meta.url),'utf8'));
 const loyalty=(person,owner,ruler,catalog,pid)=>{
  if(ruler)return 100;if(!owner)return 0;
  const baseline=Number.isInteger(person.initialization.source_loyalty?.value)&&person.initialization.source_loyalty.faction_ids.includes(owner)?person.initialization.source_loyalty.value:80;
  const leader=catalog.people.find(row=>row.runtime_id===catalog.faction_rulers[owner])?.person_id;
  const active=row=>row.ruler_id===leader&&row.person_id===pid&&(row.start_year??0)<=catalog.start_year&&(row.end_year??9999)>=catalog.start_year;
  const floors=relations.exceptions.some(active)?[]:relations.records.filter(active).map(row=>row.floor);
  return Math.max(baseline,...floors);
 };
 await opening(page);
 const availableScenarios=await page.locator('#scenario option').evaluateAll(rows=>rows.map(row=>row.value));
 expect(availableScenarios).toHaveLength(30);
 const scenarios=browserScopes.selectOpeningScenarioIds(availableScenarios,browserScope,batchId);
 await testInfo.attach('opening-scenario-scope',{body:Buffer.from(JSON.stringify({full:browserScope.full,scenario_ids:scenarios},null,2)),contentType:'application/json'});
 const references=openingReferences(scenarios);
 let checkedServing=0,checkedFree=0,expectedServing=0,expectedFree=0;
 for(const scenario of scenarios){
  const catalog=JSON.parse(await readFile(new URL('../'+references[scenario].path,import.meta.url),'utf8'));
  expect(catalog.id).toBe(scenario);
  if(scenario==='mainland184-02'){
   Object.assign(catalog.initial_owners,youzhou.initial_owners);
   delete catalog.faction_rulers.liu_yan;
   catalog.faction_rulers.shu=catalog.people.find(row=>row.person_id===youzhou.ruler).runtime_id;
  }
  const earlyHan=scenario==='mainland184-02'||scenario==='mainland188-06';
  if(earlyHan){
   catalog.people.push({person_id:'historical-han-ling',runtime_id:1196});
   catalog.faction_rulers.han=1196;
  }
  // Administrative seats are split at load time, after the authored city list.
  if(catalog.start_year>=234&&catalog.main_scenario?.group!=='if')catalog.active_cities.push('piling');
  if(catalog.start_year>=264&&catalog.main_scenario?.group!=='if')catalog.active_cities.push('xiangcheng');
  const openingReference=references[scenario];
  const byCity=Map.groupBy(openingReference.initial_officers,officer=>officer.city);
  const servingPeople=openingReference.initial_officers.map(row=>row.person_id).sort();
  Object.assign(people,openingReference.additional);
  const freePeople=[...openingReference.free,...openingReference.waiting].sort();
  expectedServing+=servingPeople.length;expectedFree+=freePeople.length;
  await page.locator('#scenario').selectOption(scenario);
  // Changing a chapter stages its map across two animation frames. The old
  // jump list remains in the DOM (inert) until the preview is committed.
  const committed=await page.waitForFunction(()=>!document.querySelector('#chapter-loading'),null,{timeout:30_000});
  await committed.dispose();
  await expect(page.locator('#chapter-loading')).toHaveCount(0);
  await expect(page.locator('#scenario')).toHaveValue(scenario);
  const cities=await page.locator('#city-jump option').evaluateAll(rows=>rows.map(row=>row.value));
  assert.deepEqual([...cities].sort(),[...catalog.active_cities].sort(),scenario+' preview coverage');
  // Read-only previews are served by the shipped Worker. They neither create a
  // campaign nor consume RNG; new campaigns below use only visible controls.
  const previews=JSON.parse(await page.evaluate(async({scenario,cities})=>{
   const values=[];
   for(const city of cities){
    const response=await fetch('/api/city-preview?'+new URLSearchParams({scenario,city}));
    if(!response.ok)throw new Error(`Opening preview failed: ${scenario}/${city}`);
    values.push((await response.json()).city);
   }
   return JSON.stringify(values);
  },{scenario,cities}));
  for(const city of previews)for(const officer of city.officers){
   const person=people[officer.person_id];
   assert.equal(officer.health,person.initialization.health,`${scenario}/${officer.person_id} preview health`);
   assert.equal(officer.loyalty,loyalty(person,city.owner,officer.is_ruler,catalog,officer.person_id),`${scenario}/${officer.person_id} preview loyalty`);
   assert.equal(officer.virtue,reviewed.get(officer.person_id)??person.profile.virtue,`${scenario}/${officer.person_id} preview virtue`);
  }
  const addedRuler={
   'mainland188-06':['song_jian','historical-song-jian','longxi'],
   'mainland225-07':['nanman','san14-candidate-0845','jianning'],
   'mainland263-05':['lu_xing','historical-lu-xing','jiaozhi'],
   'mainland238-01':['gongsun','san14-candidate-0262','liaodong']
  }[scenario];
  // Read all translations on the same committed preview. Keep the exact
  // per-faction selector and Playwright's retrying check for changing text.
  const names=catalog.factions.filter(row=>!row.available_from&&/[势勢]力/.test(row.name))
   .map(row=>({selector:`.faction-choice:has(input[value="${row.id}"]) .faction-choice-name`,captain:row.captain}));
  if(names.length){
   const labels=page.locator(names.map(row=>row.selector).join(', '));
   await expect(labels).toHaveCount(names.length);
   const translated=await labels.evaluateAll((nodes,rows)=>nodes.map(node=>{
    const index=rows.findIndex(row=>node.matches(row.selector));
    if(index<0)throw Error('Unexpected faction label');
    return {index,text:GameI18n.t(rows[index].captain)};
   }),names);
   // Each selector must map to exactly one label, regardless of visual order.
   assert.deepEqual(translated.map(row=>row.index).sort((a,b)=>a-b),names.map((_,i)=>i),scenario);
   await expect(labels).toHaveText(translated.map(row=>row.text));
  }
  const representative=previews.find(city=>city.id===addedRuler?.[2])||previews.find(city=>city.officers.length);
  expect(representative).toBeTruthy();
  await page.locator('#city-jump').selectOption(representative.id);
  const info=page.locator(`.city-information[data-inspected-city="${representative.id}"]`);
  await expect(info).toHaveAttribute('data-information-mode','preview');
  const first=representative.officers[0],row=info.locator('.roster-table tbody tr').first();
  await expect(row.locator('[data-stat="loyalty"]')).toHaveText(first.is_ruler?'--':String(first.loyalty));
  await expect(row.locator('[data-stat="health"]')).toHaveText(String(first.health));
  await closeDialog(page);
  if(addedRuler){
   const[side,personId]=addedRuler;
   await page.locator(`input[name=faction][value="${side}"]`).check();
   const portrait=page.locator('#setup-summary [data-portrait-person]');
   await expect(portrait).toHaveAttribute('data-portrait-person',personId);
   await expect(portrait).toHaveAttribute('data-portrait-name',catalog.factions.find(row=>row.id===side).captain);
   await expect(portrait.locator('img')).toHaveAttribute('src',new RegExp('/court/rulers/'+personId+'[.]webp$'));
   await expectPortraitVariant(page,portrait.locator('img'),personId);
   await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
   await expect(portrait).toHaveAttribute('data-portrait-person',personId);
   const rulerName={song_jian:'宋建',nanman:'孟獲',lu_xing:'呂興',gongsun:'公孫淵'}[side];
   await expect(page.locator('#setup-summary .setup-summary-copy')).toContainText(rulerName);
   await page.locator('#utility-menu summary').click();
   await page.locator('#setup-summary').scrollIntoViewIfNeeded();
   await historyScreenshot(page,testInfo,`${scenario}-ruler-and-faction`);
   await page.locator('#utility-menu summary').click();
   await page.locator('#language').selectOption('zh-Hant');await page.locator('#utility-menu summary').click();
  }
  await page.locator('#begin').click();
  await waitForEnabled(page,'#allocate',90_000);
  await waitIdle(page);await dismissHistoryOpening(page);
  const download=page.waitForEvent('download');await page.locator('#save').click();
  const saved=expandedDownload(await readFile(await(await download).path(),'utf8'));
  expect(saved.scenario).toBe(scenario);
  if(addedRuler)expect(saved.state.player).toBe(addedRuler[0]);
  if(earlyHan)expect(saved.state.extension.leaders.han).toBe(1196);
  if(scenario==='mainland184-02')expect(saved.state.extension.leaders.shu).toBe(catalog.faction_rulers.shu);
  expect([saved.state.year,saved.state.month,saved.state.day]).toEqual([catalog.start_year,catalog.start_month,1]);
  await expect(page.locator('#map-date')).toHaveAttribute('datetime',`${String(catalog.start_year).padStart(4,'0')}-${String(catalog.start_month).padStart(2,'0')}-01`);
  expect(Object.keys(saved.state.cities).sort()).toEqual([...catalog.active_cities].sort());
  const mapOwners=await page.locator('#world-map .city-hit').evaluateAll(nodes=>Object.fromEntries(nodes.map(node=>[node.dataset.city,node.dataset.owner])));
  // The menu shows the garrison before the first ten-day settlement.
  // Weather evacuation precedes camp exposure. Check both debits against
  // the fixed opening seed, leaving unrelated populations unchanged.
  const impacts=new Map(saved.state.extension.events.items
   .filter(e=>e.turn===saved.state.turn&&e.kind==='city_disaster')
   .map(e=>[e.city_ids[0],e.details]));
  const {recovery:displaced,epidemics,regional}=saved.state.extension.road_disasters;
  expect(Object.keys(epidemics)).toEqual(scenario==='mainland225-07'?['wujun']:[]);
  if(scenario==='mainland225-07'){
   expect(regional.history.at(-1).hits.wujun).toEqual({typhoon:2});
   // Level 2 storm after preparedness, 133 per 10,000. Only residents left in town face camp exposure.
   const opening=previews.find(city=>city.id==='wujun').city_development.population;
   const weather=Math.floor(opening*133/10000),basis=opening-weather;
   expect([opening,weather,basis]).toEqual([92300,1227,91073]);
   expect(displaced.wujun).toMatchObject({displaced:weather,waiting:weather,flight:{weather}});
   expect(epidemics.wujun).toMatchObject({cause:'camp',start:1,basis,level:2,duration:8,
    rate:320,last:90,lost:90,ticks:[[100,basis,125]]});
  }
  let initialSoldiers=0;
  for(const city of previews){
   const loss=impacts.get(city.id);
   const live=saved.state.cities[city.id],resources=openingReference.resources[city.id];
   const authored=byCity.get(city.id)??[];
   const officers=live.roster.officer_ids.map(id=>saved.state.officers[id]);
   // Plain downloaded rows need strict value comparisons, not a Playwright
   // trace step per field. Keep the scenario and city in each failure.
   const label=`${scenario}/${city.id}`;
   assert.equal(live.owner,openingReference.owners[city.id],`${label} owner`);
   assert.equal(city.owner,live.owner,`${label} preview owner`);
   for(const key of ['gold','grain','reserves']){
    const warehouse=saved.state.extension.public_granary.safety[city.id]?.last;
    const lost=key==='grain'&&warehouse?.turn===saved.state.turn?warehouse.loss.grain??0:loss?.[key]??0;
    const before=live[key]+lost;
    assert.equal(before,city[key],`${label} initial ${key}`);
    assert.equal(before,resources[key],`${label} opening reference ${key}`);
   }
   const citySoldiers=live.reserves+officers.reduce((sum,officer)=>sum+officer.troops,0);
   initialSoldiers+=citySoldiers;
   assert.deepEqual(officers.map(officer=>officer.person_id).sort(),
    authored.map(officer=>officer.person_id).sort(),`${label} initial officers`);
   for(const officer of officers){
    assert.equal(officer.troops,openingReference.troops[officer.person_id],`${label}/${officer.person_id} opening strength`);
   }
   assert.deepEqual(Object.fromEntries(officers.map(officer=>[officer.person_id,officer.troops])),
    Object.fromEntries(city.officers.map(officer=>[officer.person_id,officer.troops])),`${label} preview strength`);
   const development=saved.state.extension.city_development.cities[city.id];
   const opening=city.city_development;
   const rate=loss?.rate??0;
   const {land,industry,population,governance}=development;
   assert.deepEqual({land,industry,population,governance},{
    land:opening.land-Math.floor(opening.land*rate/100),
    industry:saved.state.extension.city_revenue?0:opening.industry-(loss?.disaster==='flood'?Math.floor(opening.industry*rate/100):0),
    population:opening.population-(displaced[city.id]?.displaced??0)-(epidemics[city.id]?.last??0),
    governance:opening.governance
   },`${label} first settlement`);
   assert.equal(mapOwners[city.id],live.owner,`${label} visible map ownership`);
  }
  expect(saved.state.soldiers).toEqual({initial:initialSoldiers,recruited:0,lost:0});
  expect(Object.keys(saved.state.extension.women_debut).map(i=>saved.state.officers[i].person_id).sort()).toEqual(openingReference.waiting);
  const liveOfficers=Object.values(saved.state.officers);
  expect(liveOfficers.filter(officer=>officer.faction_id).map(officer=>officer.person_id).sort()).toEqual(servingPeople);
  expect(liveOfficers.filter(officer=>!officer.faction_id).map(officer=>officer.person_id).sort()).toEqual(freePeople);
  const leaders=new Set(Object.values(saved.state.extension.leaders).map(String));
  for(const[ident,officer]of Object.entries(saved.state.officers)){
   const person=people[officer.person_id];
   assert.ok(person,`${scenario}/${officer.person_id} historical identity`);
   assert.equal(officer.health,person.initialization.health,`${scenario}/${officer.person_id} live health`);
   assert.ok(officer.profile.health_max>=officer.health,`${scenario}/${officer.person_id} live health cap`);
   assert.equal(officer.loyalty,loyalty(person,officer.faction_id,leaders.has(ident),catalog,officer.person_id),`${scenario}/${officer.person_id} live loyalty`);
   assert.equal(officer.profile.virtue,reviewed.get(officer.person_id)??person.profile.virtue,`${scenario}/${officer.person_id} live virtue`);
   if(officer.faction_id)checkedServing++;else checkedFree++;
  }
  for(const city of previews)for(const officer of city.officers){
   const live=saved.state.officers[officer.id];
   assert.equal(live.health,officer.health,`${scenario}/${officer.person_id} preview-live health`);
   assert.equal(live.loyalty,officer.loyalty,`${scenario}/${officer.person_id} preview-live loyalty`);
  }
  if(scenario==='mainland238-01'){
   // Check the new retainers' painted portraits in the actual detail dialog.
   const roster=saved.state.cities.liaodong.roster.officer_ids;
   expect(roster).toHaveLength(12);
   expect(Object.values(saved.state.officers).filter(row=>row.faction_id==='gongsun')).toHaveLength(15);
   for(const pid of ['historical-wang-jian-liaodong','historical-gongsun-xiu','historical-bi-sheng']){
    const [officerId,officer]=Object.entries(saved.state.officers).find(([,row])=>row.person_id===pid);
    expect(officer.faction_id).toBe('gongsun');expect(roster).toContain(Number(officerId));
   }
   const [wangId,wang]=Object.entries(saved.state.officers).find(([,row])=>row.person_id==='historical-wang-jian-liaodong');
   expect([wang.health,wang.profile.martial_strength,wang.profile.intellect,wang.profile.virtue,wang.loyalty]).toEqual([42,24,75,60,80]);
   const details=page.locator('#city-roster-'+wangId);
   if(!await details.isVisible())await page.locator('details:has(#city-roster-'+wangId+') > summary').click();
   await details.click();await expect(page.locator('#dialog-title')).toContainText('王建');
   const portrait=page.locator('#dialog [data-portrait-person="historical-wang-jian-liaodong"] img');
   await expect(portrait).toBeVisible();
   await expectPortraitVariant(page,portrait,'historical-wang-jian-liaodong');
   await historyScreenshot(page,testInfo,'238-new-retainer-original-wang-jian-tc');
   await page.locator('#dialog-language').selectOption('ja');
   await expect(portrait).toBeVisible();await historyScreenshot(page,testInfo,'238-new-retainer-original-wang-jian-ja');
   await closeDialog(page);
   const current=await tacticalSave(page);
   expect(current).toEqual(saved);
  }
  await page.locator('#main-menu').click();
  await expect(page.locator('#begin')).toBeEnabled();
 }
 // Historical affiliation reviews legitimately change memberships; each live
 // Worker opening must retain the complete authored roster without omissions.
 expect(checkedServing).toBe(expectedServing);expect(checkedFree).toBe(expectedFree);
 await historyScreenshot(page,testInfo,`${batchId}-initial-stat-openings`);
 expect(errors.get(page)).toEqual([]);
}

test('first batch of real Worker openings keeps preview and live initial stats aligned',async({page},testInfo)=>{
 await verifyOpeningBatch(page,testInfo,'opening-catalog-first');
});

test('second batch of real Worker openings keeps preview and live initial stats aligned',async({page},testInfo)=>{
 await verifyOpeningBatch(page,testInfo,'opening-catalog-second');
});

test('officer encyclopedia distinguishes initial body, remake cap and contextual loyalty in both languages',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=shu]').check();
 await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 await page.locator('#utility-menu summary').click();await page.locator('#library').click();
 await expect(page.locator('#dialog')).toContainText('魅力',{useInnerText:true});
 for(const[pid,health,sourceLoyalty,virtue]of[
  ['san14-candidate-0952',78,'--',99],['san14-candidate-0521',82,'--',96],
  ['san14-candidate-0656',99,'98',44],['san14-candidate-0147',97,'99',94]]){
  await page.locator('#library-search').fill(pid);
  await expect(page.locator('.person-detail')).toHaveCount(1);
  await expectPortraitVariant(page,page.locator('#library-results .portrait-library img'),pid,true);
  await page.locator('.person-detail').click();
  await expectPortraitVariant(page,page.locator('#dialog .portrait-detail img'),pid);
  const summary=page.locator(`.person-initial-stats[data-initial-stat-source="${pid}"]:visible`);
  await expect(summary.locator('[data-initial-health]')).toHaveText(String(health));
  await expect(summary.locator('[data-source-loyalty]')).toHaveText(sourceLoyalty);
  await expect(page.locator('.person-profile-summary [data-rating="charisma"] dd')).toHaveText(String(virtue));
  await expect(summary).toContainText('不代表原版最大體力',{useInnerText:true});
  await expect(summary).toContainText('同勢力移動及讀檔不會重置',{useInnerText:true});
  const biography=page.locator(`#dialog [data-officer-biography="${pid}"]`);
  if(pid==='san14-candidate-0952'){
   await expect(summary.locator('[data-current-loyalty]')).toHaveText('--');
   await expect(biography.locator('[data-biography-kind=historical]')).toContainText('史料記載',{useInnerText:true});
   await expect(biography.locator('[data-biography-text] [data-locale-only="zh-Hant"]:visible')).toBeVisible();
   await expect(biography.locator('[data-biography-source]').first()).toHaveAttribute('href',/^https:\/\//);
  }
  await page.locator('#dialog-language').selectOption('ja');
  await expect(summary.locator('[data-initial-health]')).toHaveText(String(health));
  await expect(summary.locator('[data-source-loyalty]')).toHaveText(sourceLoyalty);
  await expect(summary).toContainText('原作の最大体力を表す値ではありません',{useInnerText:true});
  await expect(summary).toContainText('同勢力内の移動とロード',{useInnerText:true});
  if(pid==='san14-candidate-0952'){
   await expect(summary.locator('[data-current-loyalty]')).toHaveText('--');
   await expect(biography.locator('[data-biography-kind=historical]')).toContainText('史料に記載',{useInnerText:true});
   await expect(biography.locator('[data-biography-text] [data-locale-only="ja"]:visible')).toBeVisible();
   await historyScreenshot(page,testInfo,'liubei-original-body-loyalty-ja');
  }
  await page.locator('#dialog-language').selectOption('zh-Hant');
  await page.locator('#back-library').click();
  await expect(page.locator('#library-search')).toHaveValue(pid);
  await expect(page.locator('#library-results .person-detail')).toBeFocused();
 }
 await closeDialog(page);
 if(!await page.locator('#rules').isVisible())await page.locator('#utility-menu summary').click();
 await page.locator('#rules').click();
 const rules=page.locator('.rules-body');
 await expect(rules).toContainText('德採SAN14魅力',{useInnerText:true});
 await expect(rules).not.toContainText('德行記錄',{useInnerText:true});
 await historyScreenshot(page,testInfo,'rules-current-stat-policy-tc');
 await page.locator('#dialog-language').selectOption('ja');
 await expect(rules).toContainText('徳はSAN14の魅力に対応',{useInnerText:true});
 await expect(rules).not.toContainText(/德行記錄|徳行の記録/,{useInnerText:true});
 await historyScreenshot(page,testInfo,'rules-current-stat-policy-ja');
 await closeDialog(page);
 expect(errors.get(page)).toEqual([]);
});

test('successful recruitment preserves source initial body and applies dynamic personnel loyalty',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland184-02');
 await page.locator('input[name=faction][value=han]').check();
 await page.locator('.setup-options > summary').click();
 await page.locator('.seed-settings > summary').click();
 await page.locator('#seed').fill('2026');await page.locator('#begin').click();
 await waitForEnabled(page,'#allocate',90_000);
 await waitIdle(page);await dismissHistoryOpening(page);
 const exportSave=async()=>{
  const download=page.waitForEvent('download');await page.locator('#save').click();
  return expandedDownload(await readFile(await(await download).path(),'utf8'));
 };
 const original=await exportSave(),target='463';
 expect(original.state.officers[target]).toMatchObject({person_id:'san14-candidate-0464',health:66,loyalty:0,faction_id:null});
 expect(original.state.officers[target].profile.health_max).toBe(80);
 await page.locator('#city-jump').selectOption('wei');
 await clickCityCommand(page,'recruit-officer');
 if(!await page.locator('#recruit-person').isVisible()){
  await page.locator('#world-map .city-hit[data-city=wei]').focus();await page.keyboard.press('Enter');
 }
 await expect(page.locator('#recruit-person')).toBeVisible();
 await page.locator('#recruit-actor').selectOption('931');
 await page.locator('#recruit-person').selectOption(target);
 await expect(page.locator('#recruit-person-summary')).toContainText('66',{useInnerText:true});
 await page.locator('#confirm-officer').click();await waitIdle(page);
 const events=page.locator('#event-dialog');
 if(await events.isVisible()){
  const skip=events.locator('[data-event-skip]');
  await (await skip.count()?skip:events.locator('[data-event-next]')).click();
  await expect(events).not.toBeVisible();
 }
 const recruited=await exportSave();
 expect(recruited.state.officers[target]).toMatchObject({health:66,loyalty:74,faction_id:'han'});
 expect(recruited.state.cities.wei.roster.officer_ids.map(String)).toContain(target);
 expect(recruited.state.officers[target].profile.health_max).toBe(80);
 await page.locator('#utility-menu summary').click();await page.locator('#library').click();
 await page.locator('#library-search').fill('san14-candidate-0464');
 await page.locator('.person-detail').click();
 const info=page.locator('.person-initial-stats:visible');
 await expect(info.locator('[data-initial-health]')).toHaveText('66');
 await expect(info.locator('[data-health-maximum]')).toHaveText('80');
 await expect(info.locator('[data-current-health]')).toHaveText('66');
 await expect(info.locator('[data-current-loyalty]')).toHaveText('74');
 await historyScreenshot(page,testInfo,'shenpei-recruited-body66-cap80-tc');
 await page.locator('#dialog-language').selectOption('ja');
 await expect(info.locator('[data-current-health]')).toHaveText('66');
 await expect(info.locator('[data-current-loyalty]')).toHaveText('74');
 await historyScreenshot(page,testInfo,'shenpei-recruited-body66-cap80-ja');
 await closeDialog(page);
 expect(errors.get(page)).toEqual([]);
});

test('treasury drafts, governor rewards, treasure sale and search use real saved state and illustrated events',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=shu]').check();
 await page.locator('#begin').click();
 await expect(page.locator('#city-treasury')).toBeEnabled({timeout:90_000});
 await waitIdle(page);await dismissHistoryOpening(page);
 const save=()=>tacticalSave(page);
 const currentTreasury=()=>page.evaluate(async()=>{
  const response=await fetch('/api/state'),value=await response.json();return (value.view||value).catalog.treasury;
 });
 const open=async city=>{
  await page.locator('#city-jump').selectOption(city);await clickCityCommand(page,'city-treasury');
  await expect(page.locator(`[data-treasury-dialog][data-treasury-city="${city}"]`)).toBeVisible();
 };
 const events=async name=>{
  await closeDialog(page);
  const event=page.locator('#event-dialog');await expect(event).toBeVisible();
  await expect(event.locator('#event-title')).not.toBeEmpty();
  if(name==='reward'){
   for(let step=0;step<10&&!/賞賜武將|武将への褒美/.test(await event.locator('#event-title').innerText());step++){
    await event.locator('[data-event-next]').click();await expect(event).toBeVisible();
   }
   await expect(event.locator('#event-title')).toContainText(/賞賜武將|武将への褒美/);
  }
  const kind=await event.locator('[data-event-kind]').getAttribute('data-event-kind');
  expect({reward:['officer_rewarded'],sale:['treasure_sold'],search:['treasure_found','treasure_search_failed']}[name]).toContain(kind);
  await assertEventScene(page,event,kind.replaceAll('_','-'));
  await historyScreenshot(page,testInfo,`treasury-${name}-event`);
  if(name==='reward'){
   await event.locator('.event-scene').scrollIntoViewIfNeeded();
   await expect(event.locator('.event-scene')).toBeInViewport();
   await historyScreenshot(page,testInfo,'treasury-reward-event-viewport',{fullPage:false});
  }
  const skip=event.locator('[data-event-skip]');await (await skip.count()?skip:event.locator('[data-event-next]')).click();
  await expect(event).not.toBeVisible();
 };
 const home='shujun';await page.locator('#city-jump').selectOption(home);
 const initial=await save();
 expect(initial.state.extension.treasury.cities[home].treasure).toBe(6);
 await clickCityCommand(page,'city-treasury');
 await expect(page.locator('#dialog [data-city-treasure]')).toHaveText('6');
 await expect(page.locator('#dialog-title')).toBeInViewport();
 const dimensions=await page.locator('#dialog').evaluate(node=>({scrollTop:node.scrollTop,scrollHeight:node.scrollHeight,clientHeight:node.clientHeight,scrollWidth:node.scrollWidth,clientWidth:node.clientWidth,top:node.getBoundingClientRect().top,bottom:node.getBoundingClientRect().bottom,viewport:window.innerHeight}));
 expect(dimensions.scrollTop).toBe(0);expect(dimensions.top).toBeGreaterThanOrEqual(0);expect(dimensions.bottom).toBeLessThanOrEqual(dimensions.viewport+1);
 expect(dimensions.scrollHeight).toBeGreaterThan(dimensions.clientHeight);expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth+1);
 await historyScreenshot(page,testInfo,'treasury-opening-viewport',{fullPage:false});
 const target=await page.locator('#treasury-reward-officer').inputValue();
 expect(target).not.toBe('');
 expect(Object.values(initial.state.extension.leaders).map(String)).not.toContain(target);
 const selectedLabel=page.locator('#treasury-reward-officer option:checked');
 await expect(selectedLabel).toContainText(/兵.*武.*知.*德.*忠.*體/);
 await page.locator('#treasury-reward-amount').fill('999999');
 await expect(page.locator('#treasury-reward-amount')).toHaveValue('100');
 await page.locator('#treasury-reward-kind').selectOption('treasure');
 await page.locator('#treasury-reward-amount').fill('999999');
 await expect(page.locator('#treasury-reward-amount')).toHaveValue('1');
 await page.locator('#treasury-reward-max').click();
 await expect(page.locator('#treasury-reward-amount')).toHaveValue('1');
 await page.locator('#treasury-policy-enabled').check();
 await page.locator('#treasury-policy-budget').fill('201');
 await page.locator('#treasury-policy-prefer').selectOption('treasure');
 await page.locator('#dialog-language').selectOption('ja');
 await expect(page.locator('#dialog-title')).toContainText('宝と褒美');
 await expect(page.locator('#treasury-reward-amount')).toHaveValue('1');
 await expect(page.locator('#treasury-policy-budget')).toHaveValue('201');
 await expect(page.locator('#treasury-policy-enabled')).toBeChecked();
 expect(await save()).toEqual(initial,'Inventory inspection, max buttons and language/policy drafts must not change state or RNG');
 await historyScreenshot(page,testInfo,'treasury-drafts-ja');
 // A faction may reward its own governor. Assignment is separate from the
 // reward and must leave the city's and officer's action available.
 await page.locator('#treasury-governor').selectOption(target);
 await page.locator('#treasury-set-governor').click();await waitIdle(page);
 await expect(page.locator('[data-treasury-dialog]')).toBeVisible();
 await expect(page.locator('#treasury-policy-budget')).toHaveValue('201');
 const appointed=await save();
 expect(appointed.state.extension.treasury.cities[home]).toMatchObject({governor:Number(target),governor_mode:'manual',treasure:6});
 expect(appointed.state.cities[home].action_used).toBe(false);
 expect(appointed.state.rng).toEqual(initial.state.rng);
 await page.locator('#treasury-reward-officer').selectOption(target);
 const gain=Number(await page.locator('#treasury-reward-preview').getAttribute('data-gain'));
 const loyalty=Number(await page.locator('#treasury-reward-preview').getAttribute('data-loyalty'));
 expect(gain).toBeGreaterThan(0);expect(loyalty).toBeLessThanOrEqual(100);
 await page.locator('#treasury-reward').click();await waitIdle(page);
 await expect(page.locator('[data-treasury-dialog]')).toBeVisible();
 await expect(page.locator('#dialog [data-city-treasure]')).toHaveText('5');
 const rewarded=await save();
 expect(rewarded.state.extension.command_books.factions.shu.used).toBe(appointed.state.extension.command_books.factions.shu.used+1);
 if(loyalty<100)await expect(page.locator('#treasury-reward')).toBeEnabled();
 expect(rewarded.state.officers[target].loyalty).toBe(loyalty);
 expect(rewarded.state.officers[target].loyalty).toBe(initial.state.officers[target].loyalty+gain);
 expect(rewarded.state.officers[target].health).toBe(initial.state.officers[target].health);
 expect(rewarded.state.cities[home].gold).toBe(initial.state.cities[home].gold);
 expect(rewarded.state.cities[home].action_used).toBe(true);
 expect(rewarded.state.extension.officer_actions[target]).toBe(rewarded.state.turn);
 expect(rewarded.state.rng).toEqual(initial.state.rng,'A reward uses no RNG draw');
 await expect(page.locator('#treasury-policy-budget')).toHaveValue('201');
 await page.locator('#treasury-save-policy').click();await waitIdle(page);
 const policy=await save();
 expect(policy.state.extension.treasury.factions.shu).toMatchObject({enabled:true,target_loyalty:90,gold_budget:201,prefer:'treasure'});
 await historyScreenshot(page,testInfo,'treasury-self-governor-reward-ja');
 await events('reward');
 const beforeSale=await save(),saleRows=await currentTreasury();
 const saleCity=Object.keys(saleRows.cities).find(id=>id!==home&&beforeSale.state.cities[id].owner==='shu'&&saleRows.cities[id].can_sell);
 expect(saleCity).toBeTruthy();await open(saleCity);
 const maximum=await page.locator('#treasury-sell-amount').getAttribute('max');
 await page.locator('#treasury-sell-amount').fill('999999');
 await expect(page.locator('#treasury-sell-amount')).toHaveValue(maximum);
 await page.locator('#treasury-sell-max').click();
 await expect(page.locator('#treasury-sell-amount')).toHaveValue(maximum);
 await page.locator('#treasury-sell').click();await waitIdle(page);
 const sold=await save(),amount=Number(maximum);
 expect(sold.state.extension.treasury.cities[saleCity].treasure).toBe(beforeSale.state.extension.treasury.cities[saleCity].treasure-amount);
 expect(sold.state.cities[saleCity].gold).toBe(beforeSale.state.cities[saleCity].gold+amount*100);
 expect(sold.state.rng).toEqual(beforeSale.state.rng);
 await expect(page.locator('#treasury-sell')).toBeDisabled();await events('sale');
 const beforeSearch=await save(),searchRows=await currentTreasury();
 const searchCity=Object.keys(searchRows.cities).find(id=>beforeSearch.state.cities[id].owner==='shu'&&searchRows.cities[id].can_search);
 expect(searchCity).toBeTruthy();await open(searchCity);
 await expect(page.locator('#treasury-search-preview')).toContainText(/成功率/);
 await page.locator('#treasury-search').click();await waitIdle(page);
 const searched=await save(),found=searched.state.extension.treasury.cities[searchCity].treasure-beforeSearch.state.extension.treasury.cities[searchCity].treasure;
 expect([0,1]).toContain(found);
 expect(searched.state.cities[searchCity].gold).toBe(beforeSearch.state.cities[searchCity].gold-20);
 expect(searched.state.rng.draws).toBe(beforeSearch.state.rng.draws+1);
 expect(searched.state.extension.command_books.factions.shu.used).toBe(beforeSearch.state.extension.command_books.factions.shu.used+1);
 await expect(page.locator('#treasury-search')).toBeEnabled();await events('search');
 expect(errors.get(page)).toEqual([]);
});

test('manual treasure transport preserves cargo, rations and saved travel while automatic support is disabled',async({page},testInfo)=>{
 await opening(page);await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=shu]').check();await page.locator('#begin').click();
 await expect(page.locator('#city-logistics')).toBeEnabled({timeout:90_000});await waitIdle(page);await dismissHistoryOpening(page);
 const state=()=>tacticalSave(page);
 const source='shujun',target='bajun';await page.locator('#city-jump').selectOption(source);
 const before=await state();expect(before.state.extension.treasury.cities[source].treasure).toBe(6);expect(before.state.extension.treasury.cities[target].treasure).toBe(4);
 expect(before.state.extension.logistics.cities[source].policy.enabled).toBe(false);
 await page.locator('#map-topics [data-topic=grain]').click();
 const sourceLabel=page.locator('#map-names [data-city-label='+source+']');
 await expect(sourceLabel).toContainText(before.state.cities[source].grain.toLocaleString('en-US'));
 await clickCityCommand(page,'city-logistics');await expect(page.locator('[data-treasure-transport]')).toBeVisible();
 await expect(page.locator('#logistics-enabled')).not.toBeChecked();
 await page.locator('#treasure-transport-target').selectOption(target);
 const expectedTransport=await page.evaluate(async([source,target])=>{const response=await fetch('/api/state');if(!response.ok)throw new Error('Treasure transport quote unavailable');const body=await response.json(),view=body.view||body;return view.catalog.logistics.cities[source].treasure_transport.targets.find(row=>row.target===target);},[source,target]);
 expect(expectedTransport.can_dispatch).toBe(true);expect(expectedTransport.days).toBeGreaterThan(0);
 await page.locator('#treasure-transport-amount').fill('999999');await expect(page.locator('#treasure-transport-amount')).toHaveValue('6');
 await page.locator('#treasure-transport-max').click();await expect(page.locator('#treasure-transport-amount')).toHaveValue('6');
 await page.locator('#dialog-language').selectOption('ja');await expect(page.locator('#treasure-transport-amount')).toHaveValue('6');
 expect(await state()).toEqual(before,'A manual shipment preview and language change cannot move treasure or consume RNG');
 await expect(page.locator('#dispatch-treasure')).toBeEnabled();await page.locator('#dispatch-treasure').click();await waitIdle(page);
 const departing=await state(),convoy=departing.state.extension.logistics.convoys.find(row=>row.source===source&&row.target===target);
 expect(convoy).toMatchObject({owner:'shu',status:'outbound',officers:[595],cargo:{gold:0,grain:0,reserves:0,treasure:6},delivery_done:false});
 const quote=convoy.journeys[0].quote;
 expect(quote.days).toBe(expectedTransport.days);expect(quote.modes).toEqual(expectedTransport.modes);
 // With seasonal forecasts the convoy loads the outward and return meals plus 10% safety.
 const firstLeg=quote.routes[0];
 expect(quote.path.slice(0,2)).toEqual(['shujun','guanghan']);
 expect(before.state.cities.guanghan.owner).toBe('shu');
 expect(firstLeg).toMatchObject({mode:'land',terrain:'plain',days:2});
 const units=convoy.officers.reduce((sum,id)=>sum+before.state.officers[id].troops+100,0);
 // July 217, seed 2026: the published routes weigh 21.90 and 40.50 standard days.
 expect(quote.days).toBe(18);
 const outward=Math.ceil(units*2190000/(50*100000));
 const returning=Math.ceil(units*4050000/(50*100000));
 const rations=Math.ceil((outward+returning)*110/100);
 expect(rations).toBe(expectedTransport.cost_grain);
 expect(convoy.journeys[0].supply).toMatchObject({loaded:rations,consumed:0,remaining:rations});
 expect(departing.state.cities[source].grain).toBe(before.state.cities[source].grain-rations);
 expect(departing.state.extension.treasury.cities[source].treasure).toBe(0);
 expect(departing.state.extension.treasury.cities[target].treasure).toBe(4,'Cargo is not delivered instantly');
 expect(departing.state.rng).toEqual(before.state.rng,'This safe land dispatch has no weather RNG draw');
 expect(departing.state.extension.logistics.cities[source].policy.enabled).toBe(false);
 await historyScreenshot(page,testInfo,'treasure-convoy-departure-ja');
 await closeDialog(page);
 const event=page.locator('#event-dialog');await expect(event).toBeVisible();await assertOriginalEventArt(page,event,'transport_departed');
 await expect(event.locator('#event-description')).toContainText(/宝6|寶6/,{useInnerText:true});
 const skip=event.locator('[data-event-skip]');await (await skip.count()?skip:event.locator('[data-event-next]')).click();await expect(event).not.toBeVisible();
 await expect(sourceLabel).toContainText(departing.state.cities[source].grain.toLocaleString('en-US'));
 await expect(page.locator('#grain-routes [data-haul] .haul-head').first()).toBeVisible();
 await page.locator('#topic-index').click();
 await page.locator('[data-grain-panel=teams]').click();
 await expect(page.locator('[data-haul-row]')).toContainText(/宝 6|寶 6/);
 await page.locator('[data-grain-traffic=grain]').click();
 await expect(page.locator('#grain-routes [data-haul]')).toHaveCount(0);
 await page.locator('[data-grain-traffic=all]').click();
 await expect(page.locator('#grain-routes [data-haul]')).toHaveCount(1);
 await historyScreenshot(page,testInfo,'grain-transport',{fullPage:false});
 await expect(page.locator('#map-topic-list [data-locate='+target+']')).toHaveCount(1);
 await page.locator('#map-topic-list [data-dismiss]').click();
 expect(await state()).toEqual(departing);
 const download=page.waitForEvent('download');await page.locator('#save').click();const raw=await readFile(await(await download).path(),'utf8');
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();await page.locator('#load-local').click();
 await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 await expect(page.locator('#map-topics [data-topic=realm]')).toHaveAttribute('aria-pressed','true');
 const restored=page.waitForEvent('download');await page.locator('#save').click();expect(await readFile(await(await restored).path(),'utf8')).toBe(raw);
 await page.locator('#city-jump').selectOption(source);await clickCityCommand(page,'city-logistics');
 await expect(page.locator('#dialog')).toContainText(/宝\s*6|寶\s*6/,{useInnerText:true});
 await historyScreenshot(page,testInfo,'treasure-convoy-restored-ja');await closeDialog(page);
 expect(errors.get(page)).toEqual([]);
});

test('facility visits, trade, study, equipment, prevention and town development share bounded real actions and saves',async({page},testInfo)=>{
 await opening(page);await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=shu]').check();await page.locator('#begin').click();
 await expect(page.locator('#city-facilities')).toBeEnabled({timeout:90_000});await waitIdle(page);await dismissHistoryOpening(page);
 const agDetail=e=>page.locator('#dialog [data-city-agriculture]:visible').locator(e);
 await page.locator('#city-information').click();
 await agDetail('summary').click();
 await expect(agDetail('[data-agriculture-area]')).toHaveText(/^[0-9,.]+ \/ [0-9,.]+ km²$/);
 await expect(agDetail('[data-agriculture-net]')).toHaveText(/^[+−-]?[0-9]+$/);
 await closeDialog(page);
 await page.locator('#city-command-tab-town').scrollIntoViewIfNeeded();
 await page.locator('#city-command-tab-town').click();
 await historyScreenshot(page,testInfo,'original-command-groups',{fullPage:false});
 // Check the opening quotes against a fresh state once. Each paid action
 // must then supply a newer view to the player. Re-querying the full state
 // to choose every action would hide stale quotes in the actual UI.
 let lastRevision=null;
 const read=async()=>{
  const save=await tacticalSave(page);
  const snapshot=await page.evaluate(async first=>{
   const quotes=v=>Object.fromEntries(Object.entries(v.catalog.facilities.cities).filter(([,row])=>row.owner==='shu'&&row.can_act));
   const current={revision:view.revision,cities:quotes(view)};
   if(first){
    const shown=await fetch('/api/state');
    if(!shown.ok)throw new Error('Read-only facility view failed');
    const value=await shown.json(),full=value.view||value;
    current.check={revision:full.revision,cities:quotes(full)};
   }
   return JSON.stringify(current);
  },lastRevision===null);
  const {revision,cities,check}=JSON.parse(snapshot);
  if(lastRevision===null)expect({revision,cities}).toEqual(check);
  else expect(revision).toBeGreaterThan(lastRevision);
  lastRevision=revision;
  return {save,facilities:{cities}};
 };
 const chooseCity=(snapshot,predicate)=>Object.entries(snapshot.facilities.cities).find(([id,row])=>row.owner==='shu'&&row.can_act&&predicate(row,snapshot.save.state.cities[id]));
 const open=async id=>{await page.locator('#city-jump').selectOption(id);await clickCityCommand(page,'city-facilities');await expect(page.locator(`[data-facilities-dialog][data-facilities-city="${id}"]`)).toBeVisible();};
 const events=async(label,kind)=>{
  await closeDialog(page);const modal=page.locator('#event-dialog');await expect(modal).toBeVisible();
  await expect(modal.locator('#event-title')).not.toBeEmpty();
  if(['grain_traded','equipment_bought'].includes(kind))await assertOriginalEventArt(page,modal,kind);
  else await assertEventScene(page,modal,kind.replaceAll('_','-'));
  const latest=await tacticalSave(page);expect(latest.state.extension.events.items.some(row=>row.kind===kind)).toBe(true);
  await historyScreenshot(page,testInfo,`facility-${label}-event`,{fullPage:false});
  const skip=modal.locator('[data-event-skip]');await (await skip.count()?skip:modal.locator('[data-event-next]')).click();await expect(modal).not.toBeVisible();
 };
 let before=await read();const clinic=chooseCity(before,row=>row.town===1&&row.patients.some(p=>p.can_treat))||chooseCity(before,row=>row.patients.some(p=>p.can_treat));
 expect(clinic).toBeTruthy();const basic=chooseCity(before,row=>row.town===1);expect(basic).toBeTruthy();await open(basic[0]);
 for(const service of ['school','armory']){
  const tab=page.locator('#facility-tab-'+service);await expect(tab).toBeDisabled();await expect(tab).toHaveAttribute('aria-describedby','facility-unavailable-'+service);await expect(page.locator('#facility-unavailable-'+service)).toContainText(/本城尚未設置|この都市には未設置/);
 }
 await assertFacilityFooter(page,'facility-treat');await page.locator('.facility-footer [data-cancel]').focus();await page.keyboard.press('Enter');await expect(page.locator('#dialog')).not.toBeVisible();await expect(page.locator('#city-facilities')).toBeFocused();
 expect(await tacticalSave(page)).toEqual(before.save,'Disabled tabs and cancelling cannot spend resources or draw RNG');await open(clinic[0]);
 await expect(page.locator('#dialog-title')).toBeInViewport();
 const dimensions=await page.locator('#dialog').evaluate(node=>({top:node.getBoundingClientRect().top,bottom:node.getBoundingClientRect().bottom,viewport:innerHeight,scrollTop:node.scrollTop,scrollWidth:node.scrollWidth,clientWidth:node.clientWidth}));
 expect(dimensions.top).toBeGreaterThanOrEqual(0);expect(dimensions.bottom).toBeLessThanOrEqual(dimensions.viewport+1);expect(dimensions.scrollTop).toBe(0);expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth+1);
 await expect(page.locator('.facility-service-tabs [role=tab]')).toHaveCount(4);await expect(page.locator('#facility-develop')).toHaveCount(0);await expect(page.locator('#facility-prevent')).toHaveCount(0);
 await assertFacilityFooter(page,'facility-treat');await page.locator('.facility-footer [data-cancel]').focus();await page.keyboard.press('Tab');await expect(page.locator('#facility-treat')).toBeFocused();await page.keyboard.press('Shift+Tab');await expect(page.locator('.facility-footer [data-cancel]')).toBeFocused();
 await historyScreenshot(page,testInfo,'facilities-opening-viewport',{fullPage:false});
 const patient=await page.locator('#facility-patient').inputValue(),actor=await page.locator('#facility-actor').inputValue(),clinicQuote=clinic[1].patients.find(row=>String(row.id)===patient);
 expect(clinicQuote.can_treat).toBe(true);await expect(page.locator('#facility-patient option:checked')).toContainText(/兵.*武.*知.*德.*忠.*體/);
 await page.locator('#facility-civic-entry').click();await page.locator('#facility-civic-policy').click();await page.locator('.facility-policy > summary').click();await page.locator('#facility-policy-gold_budget').fill('321');
 await page.locator('#facility-policy-grain_floor').fill('5000');await page.locator('#facility-policy-grain_target').fill('1');
 await expect(page.locator('#facility-policy-grain_target')).toHaveValue('5000');
 await page.locator('#dialog-language').selectOption('ja');await expect(page.locator('#dialog-title')).toContainText('町と都市');
 await expect(page.locator('#facility-policy-gold_budget')).toHaveValue('321');await expect(page.locator('.facility-policy')).toHaveAttribute('open','');
 expect(await tacticalSave(page)).toEqual(before.save,'Facility inspection, policy drafts and language must not spend or draw RNG');
 await page.locator('#facility-tab-hospital').click();await assertFacilityFooter(page,'facility-treat');await page.locator('#facility-treat').focus();await page.keyboard.press('Enter');await waitIdle(page);let after=await tacticalSave(page);
 expect(after.state.cities[clinic[0]].gold).toBe(before.save.state.cities[clinic[0]].gold-clinicQuote.gold);
 expect(after.state.officers[patient].health).toBeGreaterThanOrEqual(clinicQuote.after_min);expect(after.state.officers[patient].health).toBeLessThanOrEqual(clinicQuote.after_max);
 expect(after.state.rng.draws).toBe(before.save.state.rng.draws+1);
 expect(after.state.cities[clinic[0]].action_used).toBe(true);expect(after.state.extension.officer_actions[actor]).toBe(after.state.turn);
 expect(after.state.extension.command_books.factions.shu.used).toBe(before.save.state.extension.command_books.factions.shu.used+1);await page.locator('#facility-civic-entry').click();await page.locator('#facility-civic-prevention').click();await expect(page.locator('.facility-footer [data-command-book-cost]')).toHaveAttribute('data-command-book-cost','1');await page.locator('#facility-civic-policy').click();await expect(page.locator('#facility-policy-gold_budget')).toHaveValue('321');
 await page.locator('#facility-save-policy').click();await waitIdle(page);const configured=await tacticalSave(page);
 expect(configured.state.extension.facilities.factions.shu).toMatchObject({enabled:false,gold_budget:321,grain_floor:5000,grain_target:5000});
 expect(configured.state.rng).toEqual(after.state.rng);await events('clinic-ja','officer_treated');
 before=await read();const market=chooseCity(before,row=>row.town===1&&row.trade.buy.max_batches>1&&row.eligible_actors.length>1)||chooseCity(before,row=>row.trade.buy.max_batches>1&&row.eligible_actors.length>1);expect(market).toBeTruthy();await open(market[0]);
 await page.locator('#facility-tab-market').click();
 const marketInventory=page.locator('#facility-market-inventory');
 const {stock:openingStock,capacity}=market[1].market;
 await expect(marketInventory).toContainText(`${openingStock} / ${capacity}`);
 await expect(page.locator('#facility-market-constraints')).toContainText(/購入上限/);
 await page.locator('#facility-trade-batches').fill('999999999');
 await expect(page.locator('#facility-trade-batches')).toHaveValue(String(market[1].trade.buy.max_batches));await page.locator('#facility-trade-max').click();
 const batches=Math.min(2,market[1].trade.buy.max_batches);await page.locator('#facility-trade-batches').fill(String(batches));
 const marketActor=await page.locator('#facility-actor').inputValue(),visitorChoice=await page.locator('#facility-actor option').evaluateAll((options,current)=>options.map(option=>({value:option.value,name:option.textContent.split(' · ')[0]})).find(option=>option.value!==current),marketActor);
 expect(visitorChoice).toBeTruthy();const visitorPerson=before.save.state.officers[visitorChoice.value].person_id;
 await page.locator('#facility-actor').selectOption(visitorChoice.value);await expect(page.locator('#facility-actor')).toBeFocused();await expect(page.locator('.facility-visitor strong')).toHaveText(visitorChoice.name);await expect(page.locator('.facility-visitor [data-portrait-person]')).toHaveAttribute('data-portrait-person',visitorPerson);await expect(page.locator('#facility-trade-batches')).toHaveValue(String(batches));expect(await tacticalSave(page)).toEqual(before.save,'Changing the market actor refreshes the visitor without spending or altering RNG');
 await page.locator('#dialog-language').selectOption('zh-Hant');
 await expect(page.locator('#facility-trade-batches')).toHaveValue(String(batches));expect(await tacticalSave(page)).toEqual(before.save);
 await assertFacilityFooter(page,'facility-trade');await page.locator('#facility-trade').click();await waitIdle(page);after=await tacticalSave(page);
 expect(after.state.cities[market[0]].gold).toBe(before.save.state.cities[market[0]].gold-batches*market[1].trade.buy.rate);
 const tradedGrain=batches*market[1].trade.buy.batch_grain;
 expect(after.state.cities[market[0]].grain).toBe(before.save.state.cities[market[0]].grain+tradedGrain);
 expect(after.state.extension.grain_market[market[0]].stock).toBe(openingStock-tradedGrain);
 await expect(marketInventory).toContainText(`${openingStock-tradedGrain} / ${capacity}`);
 expect(after.state.rng).toEqual(before.save.state.rng);
 expect(after.state.extension.command_books.factions.shu.used).toBe(before.save.state.extension.command_books.factions.shu.used+1);await events('market-tc','grain_traded');
 before=await read();const school=chooseCity(before,row=>row.services.includes('school')&&row.students.some(s=>s.can_study));expect(school).toBeTruthy();await open(school[0]);await page.locator('#facility-tab-school').click();
 const student=await page.locator('#facility-student').inputValue(),studyQuote=school[1].students.find(row=>String(row.id)===student);expect(studyQuote.can_study).toBe(true);
 await expect(page.locator('#facility-study-preview')).toContainText(String(studyQuote.gold));await assertFacilityFooter(page,'facility-study');await page.locator('#facility-study').click();await waitIdle(page);after=await tacticalSave(page);
 const learned=after.state.officers[student].profile.intellect;
 expect(learned).toBeGreaterThanOrEqual(studyQuote.after_min);expect(learned).toBeLessThanOrEqual(studyQuote.after_max);
 expect(after.state.cities[school[0]].gold).toBe(before.save.state.cities[school[0]].gold-studyQuote.gold);expect(after.state.rng.draws).toBe(before.save.state.rng.draws+1);
 expect(after.state.extension.facilities.study[student]).toBe((before.save.state.extension.facilities.study[student]||0)+learned-studyQuote.before);
 expect(after.state.extension.command_books.factions.shu.used).toBe(before.save.state.extension.command_books.factions.shu.used+1);await events('school-tc','officer_studied');
 before=await read();const armory=chooseCity(before,row=>row.services.includes('armory')&&row.stock.weapon.some(item=>item.can_buy&&item.eligible_targets.length));expect(armory).toBeTruthy();await open(armory[0]);await page.locator('#facility-tab-armory').click();
 await page.locator('#facility-tab-armory').focus();
 for(const [service,action]of [['hospital','facility-treat'],['school','facility-study'],['market','facility-trade'],['armory','facility-equipment-buy']]){
  await page.keyboard.press('ArrowRight');await expect(page.locator('#facility-tab-'+service)).toBeFocused();await expect(page.locator('#facility-tab-'+service)).toHaveAttribute('aria-selected','true');await assertFacilityFooter(page,action);
 }
 await page.keyboard.press('End');await expect(page.locator('#facility-tab-market')).toBeFocused();await page.keyboard.press('Home');await expect(page.locator('#facility-tab-armory')).toBeFocused();
 expect(await tacticalSave(page)).toEqual(before.save,'Four-tab keyboard navigation only updates the selected service');
 const item=armory[1].stock.weapon.find(item=>item.can_buy&&item.eligible_targets.length),recipient=String(item.eligible_targets[0]);
 await page.locator('#facility-equipment-officer').selectOption(recipient);await page.locator('#facility-equipment-item').selectOption(String(item.id));
 await expect(page.locator('#facility-equipment-buy')).toBeEnabled();await assertFacilityFooter(page,'facility-equipment-buy');await page.locator('#facility-equipment-buy').click();await waitIdle(page);after=await tacticalSave(page);
 expect(after.state.officers[recipient].weapon_id).toBe(item.id);expect(after.state.cities[armory[0]].gold).toBe(before.save.state.cities[armory[0]].gold-item.price);expect(after.state.rng).toEqual(before.save.state.rng);
 expect(after.state.extension.command_books.factions.shu.used).toBe(before.save.state.extension.command_books.factions.shu.used+1);await events('equipment-tc','equipment_bought');
 before=await read();const prevention=chooseCity(before,row=>Object.values(row.prevention_quotes).some(q=>q.can_prevent));expect(prevention).toBeTruthy();await open(prevention[0]);await page.locator('#facility-civic-entry').click();await page.locator('#facility-civic-prevention').click();
 const engineer=await page.locator('#facility-actor').inputValue(),preventionQuote=prevention[1].prevention_quotes[engineer];expect(preventionQuote.can_prevent).toBe(true);
 await expect(page.locator('#facility-prevention-preview')).toContainText(String(preventionQuote.gold_min));await page.locator('#dialog-language').selectOption('ja');expect(await tacticalSave(page)).toEqual(before.save);
 await page.locator('#facility-prevent').click();await waitIdle(page);after=await tacticalSave(page);
 const protectedCity=after.state.extension.facilities.cities[prevention[0]],expense=before.save.state.cities[prevention[0]].gold-after.state.cities[prevention[0]].gold;
 expect(expense).toBeGreaterThanOrEqual(preventionQuote.gold_min);expect(expense).toBeLessThanOrEqual(preventionQuote.gold_max);
 expect(protectedCity.preparedness).toBeGreaterThanOrEqual(preventionQuote.preparedness_min);expect(protectedCity.preparedness).toBeLessThanOrEqual(preventionQuote.preparedness_max);
 expect(protectedCity.damage).toBeGreaterThanOrEqual(preventionQuote.damage_min);expect(protectedCity.damage).toBeLessThanOrEqual(preventionQuote.damage_max);expect(after.state.rng.draws).toBe(before.save.state.rng.draws+2);
 expect(after.state.extension.command_books.factions.shu.used).toBe(before.save.state.extension.command_books.factions.shu.used+1);await events('prevention-ja','prevention_improved');
 before=await read();const town=chooseCity(before,row=>row.develop.can_develop);expect(town).toBeTruthy();await open(town[0]);await page.locator('#facility-civic-entry').click();
 await expect(page.locator('#facility-total')).toContainText(String(town[1].develop.gold));await expect(page.locator('#facility-total')).toContainText(String(town[1].develop.grain));await expect(page.locator('.facility-footer')).toContainText('命令書');
 await expect(page.locator('[data-town-agriculture]')).toContainText(/月間の通常収穫[0-9]+ → [0-9]+糧/);
 await historyScreenshot(page,testInfo,'town-upgrade-quote',{fullPage:false});
 await page.locator('#facility-develop').click();await waitIdle(page);after=await tacticalSave(page);
 expect(after.state.extension.grain_market[town[0]]).toEqual(before.save.state.extension.grain_market[town[0]]);
 expect(after.state.extension.facilities.cities[town[0]].town).toBe(town[1].develop.to_town);expect(after.state.cities[town[0]].gold).toBe(before.save.state.cities[town[0]].gold-town[1].develop.gold);
 expect(after.state.cities[town[0]].grain).toBe(before.save.state.cities[town[0]].grain-town[1].develop.grain);expect(after.state.rng).toEqual(before.save.state.rng);
 expect(after.state.extension.command_books.factions.shu.used).toBe(before.save.state.extension.command_books.factions.shu.used+1);await expect(page.locator('#facility-tab-school')).toBeEnabled();await expect(page.locator('#facility-tab-armory')).toBeEnabled();await events('development-ja','town_developed');
 const download=page.waitForEvent('download');await page.locator('#save').click();const raw=await readFile(await(await download).path(),'utf8');
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();await page.locator('#load-local').click();await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 const restored=page.waitForEvent('download');await page.locator('#save').click();expect(await readFile(await(await restored).path(),'utf8')).toBe(raw);
 const loaded=await tacticalSave(page);expect(loaded.state.officers[student].profile.intellect).toBe(learned);expect(loaded.state.officers[recipient].weapon_id).toBe(item.id);
 expect(errors.get(page)).toEqual([]);
});

test('a natural August drought shows bilingual illustrated losses and preserves the actual soldier ledger',async({page},testInfo)=>{
 await opening(page);await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=wei]').check();
 // This save exercises the monthly August drought before Disaster 1.12 moved it to the ten-day clock.
 await loadLegacyCampaign(page);
 await expect(page.locator('#city-facilities')).toBeEnabled({timeout:90_000});await waitIdle(page);
 await expect(page.locator('#event-dialog')).toBeHidden();
 const read=async()=>decodeSnapshot(await page.evaluate(async()=>{const a=await fetch('/api/save'),b=await fetch('/api/state');if(!a.ok||!b.ok)throw new Error('Read-only disaster state failed');const result=await b.json(),view=result.view||result;return {save:await a.text(),income:view.catalog.city_income};}));
 const original=await read();expect(original.save.state.month).toBe(7);expect(original.save.state.player).toBe('wei');
 const catalog=JSON.parse(await readFile(new URL('../game/data/campaigns/217-07.json',import.meta.url),'utf8'));
 const dismiss=async()=>{const modal=page.locator('#event-dialog');if(await modal.isVisible()){const skip=modal.locator('[data-event-skip]');await (await skip.count()?skip:modal.locator('[data-event-next]')).click();await expect(modal).not.toBeVisible();}};
 // Advancing the calendar only needs the actual saved phase. Rebuild the
 // income view at the August checkpoint where production is compared.
 let currentSave=original.save,steps=0;
 for(;steps<60;steps++){
  if(currentSave.state.month>=8)break;
  await dismiss();const phase=currentSave.state.phase;
  if(phase==='city')await page.locator('#end-turn').click();
  else if(phase==='ai')await page.locator('#run-ai').click();
  else if(phase==='arrivals')await page.locator('#process-arrivals').click();
  else if(phase==='battle'){
   if(currentSave.state.battle?.extended?.reinforcements?.supporting)await page.locator('#battle-decline-support').click();
   else if(currentSave.state.battle?.extended?.placement?.confirmed<currentSave.state.battle?.extended?.placement?.order?.length)await page.locator('#battle-place-confirm').click();
   else{await page.locator('#retreat').click();await expect(page.locator('#confirm-retreat')).toBeVisible();await page.locator('#confirm-retreat').click();}
  }else if(phase==='result')await page.locator('#settle').click();
  else throw new Error('The natural drought campaign unexpectedly finished before August: '+phase);
  await waitIdle(page);currentSave=await tacticalSave(page);
 }
 const current=await read();expect(current.save).toEqual(currentSave);
 expect(steps).toBeLessThan(60);expect(current.save.state.year).toBe(217);expect(current.save.state.month).toBe(8);expect(current.save.state.day).toBe(1);
 const all=current.save.state.extension.events.items.filter(event=>event.kind==='city_disaster'&&event.year===217&&event.month===8),own=all.filter(event=>event.factions.includes('wei'));
 expect(own.length).toBeGreaterThan(0);expect(own.every(event=>event.details.disaster==='drought')).toBe(true);
 const unique=own.map(event=>event.city_ids[0]);expect(new Set(unique).size).toBe(unique.length);
 for(const event of own){
  const details=event.details,city=event.city_ids[0],actual=current.save.state.extension.facilities.cities[city];
  expect(details.gold).toBe(0);expect(details.grain).toBeGreaterThanOrEqual(0);expect(details.reserves).toBeGreaterThanOrEqual(0);
  expect(actual.preparedness).toBe(details.preparedness_after);expect(actual.damage).toBe(details.damage_after);expect(actual.damage).toBeGreaterThan(0);
  // Physical land loss now changes production before the existing facility
  // damage factor. Check both integer stages instead of assuming intact land.
  const development=current.save.state.extension.city_development.cities[city],baseline=development.baseline;
  const tax=value=>value<=50?50:value<=70?60:value<=80?70:value<=90?80:value<100?90:100;
  const industry=(row)=>Math.floor(row.population/100)*(60+Math.floor(row.industry/3))*tax(row.governance);
  const landUnits=(land)=>15*Math.min(land,300)+12*Math.min(Math.max(land-300,0),300)+10*Math.max(land-600,0);
  const cap=[0,50_000,90_000,150_000][actual.town];
  const landReference=20*(60+baseline.land);
  const agriculture=2*(Math.min(development.population,cap)/100_000)**0.7*(1+(actual.town+2)/100)*
   Math.max(0,landReference+landUnits(development.land)-landUnits(baseline.land))/landReference*
   tax(development.governance)/tax(baseline.governance);
  expect(development.land).toBeLessThan(baseline.land);
  for(const resource of ['gold','grain','reserves']){
   const multiplier=resource==='grain'?2:1;
   const base=catalog.city_income[city][resource]*(resource==='grain'?original.save.state.extension.grain_scale:1);
   const adjusted=resource==='grain'?Math.floor(base*agriculture):resource==='reserves'?
    Math.floor(base*development.population/baseline.population):Math.floor(base*industry(development)/industry(baseline));
   expect(current.income[city][resource], `${city} ${resource}, opening ${base}, damage ${actual.damage}, population ${baseline.population} → ${development.population}`).toBe(multiplier*Math.floor(adjusted*(100-actual.damage)/100));
  }
 }
 const live=current.save.state,currentSoldiers=Object.values(live.cities).reduce((sum,c)=>sum+c.reserves,0)+Object.values(live.officers).reduce((sum,o)=>sum+o.troops,0)+(live.extension.logistics?.convoys||[]).reduce((sum,c)=>sum+c.cargo.reserves,0);
 expect(currentSoldiers+live.soldiers.lost).toBe(live.soldiers.initial+live.soldiers.recruited);
 expect(live.soldiers.lost).toBeGreaterThanOrEqual(all.reduce((sum,event)=>sum+event.details.reserves,0));
 expect(live.extension.facilities.last_disaster_month).toBe(217*12+8-1);
 const modal=page.locator('#event-dialog');await expect(modal).toBeVisible();
 for(let count=0;count<50&&!/城池災情|都市の災害/.test(await modal.locator('#event-title').innerText());count++){
  await modal.locator('[data-event-next]').click();await expect(modal).toBeVisible();
 }
 await expect(modal.locator('#event-title')).toContainText(/城池災情|都市の災害/);await assertEventScene(page,modal,'drought');
 await expect(modal.locator('#event-description')).toContainText('旱災',{useInnerText:true});
 await expect(modal.locator('#event-description > p')).toHaveCount(own.length);
 await historyScreenshot(page,testInfo,'natural-drought-tc',{fullPage:false});
 await modal.locator('[data-language-picker]').selectOption('ja');await expect(modal.locator('#event-title')).toContainText('都市の災害');await expect(modal.locator('#event-description')).toContainText('干ばつ',{useInnerText:true});
 expect(await tacticalSave(page)).toEqual(current.save,'Reading and translating a real disaster receipt never reapplies losses or draws RNG');
 await historyScreenshot(page,testInfo,'natural-drought-ja',{fullPage:false});
 const skip=modal.locator('[data-event-skip]');await (await skip.count()?skip:modal.locator('[data-event-next]')).click();await expect(modal).not.toBeVisible();
 const download=page.waitForEvent('download');await page.locator('#save').click();const raw=await readFile(await(await download).path(),'utf8');
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();await page.locator('#load-local').click();await waitIdle(page);await expect(page.locator('#dialog')).not.toBeVisible();
 const restored=page.waitForEvent('download');await page.locator('#save').click();expect(await readFile(await(await restored).path(),'utf8')).toBe(raw);
 expect(await tacticalSave(page)).toEqual(current.save,'Loading an August save cannot settle the same monthly drought twice');
 expect(errors.get(page)).toEqual([]);
});

test('actual equipment appears in city intelligence and person details with server weight previews, exclusive initial gear and saved replacements',async({page},testInfo)=>{
 await opening(page);await page.locator('#scenario').selectOption('mainland217-07');await page.locator('input[name=faction][value=shu]').check();
 const openingCity=city=>page.evaluate(async city=>{const response=await fetch('/api/city-preview?'+new URLSearchParams({scenario:'mainland217-07',city}));if(!response.ok)throw new Error('Initial equipment preview failed');return (await response.json()).city;},city);
 const officerButton=(info,id)=>info.getByRole('button').and(info.locator(`[data-city-information-officer="${id}"]`));
 const inspectOfficer=async(info,{id,personId,troops},mode)=>{
  const button=officerButton(info,id);
  if(testInfo.project.name==='touch-chromium')await button.tap();else await button.click();
  const profile=page.locator(`#dialog [data-officer-profile="${id}"][data-officer-profile-mode="${mode}"]`);
  await expect(profile).toBeVisible();
  const portrait=profile.locator(`[data-portrait-person="${personId}"] img`);
  await expectPortraitVariant(page,portrait,personId);
  const biography=page.locator(`#dialog [data-officer-biography="${personId}"]`);
  await expect(biography.locator('[data-biography-kind]:not([data-biography-kind=loading],[data-biography-kind=unavailable])')).toBeVisible();
  if(personId==='san14-candidate-0952')await expect(biography.locator('[data-biography-kind=historical]')).toBeVisible();
  await expect(page.locator('#dialog [data-officer-profile-troops]:visible')).toHaveText(String(troops));
  return page.locator(`#dialog [data-officer-equipment="${id}"]:visible`);
 };
 const backToCity=async(info,id)=>{
  await page.locator('#back-city-roster').click();
  await expect(info).toBeVisible();
  await expect(officerButton(info,id)).toBeFocused();
 };
 const preview=await openingCity('shujun');
 const previewLiu=preview.officers.find(person=>person.person_id==='san14-candidate-0952');expect(previewLiu).toBeTruthy();expect(previewLiu.equipment.scope).toBe('initial');
 expect(previewLiu.equipment.weapon.name_tc).toContain('雙股劍');
 await page.locator('#city-jump').selectOption('shujun');const previewInfo=page.locator('.city-information[data-inspected-city=shujun]');await expect(previewInfo).toBeVisible();
 const previewGear=previewInfo.locator(`[data-officer-equipment="${previewLiu.id}"]:visible`);await expect(previewGear).toHaveAttribute('data-equipment-scope','initial');await expect(previewGear).toContainText(previewLiu.equipment.weapon.name_tc);await expect(previewGear).toContainText(previewLiu.equipment.armor.name_tc);
 const openingOfficer={id:previewLiu.id,personId:previewLiu.person_id,troops:previewLiu.troops};
 const openingGear=await inspectOfficer(previewInfo,openingOfficer,'preview');
 await expect(openingGear).toHaveAttribute('data-equipment-scope','initial');
 await expect(openingGear).toContainText(previewLiu.equipment.weapon.name_tc);
 await historyScreenshot(page,testInfo,'opening-city-officer-detail',{fullPage:false});
 await backToCity(previewInfo,openingOfficer.id);
 await closeDialog(page);
 await page.locator('#begin').click();await expect(page.locator('#city-facilities')).toBeEnabled({timeout:90_000});await waitIdle(page);await dismissHistoryOpening(page);
 // Keep complete save comparisons, but avoid serializing the entire city
 // and officer graph as individual browser-protocol objects on every read.
 const read=async(id=null)=>{
  const save=await tacticalSave(page);
  const data=await page.evaluate(async id=>{
   const response=await fetch('/api/state');
   if(!response.ok)throw new Error('Equipment read-only state failed');
   const value=await response.json(),{equipment,library,facilities}=(value.view||value).catalog;
   if(id!==null)return JSON.stringify({equipment:{officers:{[id]:equipment.officers[id]}}});
   return JSON.stringify({equipment,library:library.map(({id,person_id})=>({id,person_id})),
    facilities:{cities:Object.fromEntries(Object.entries(facilities.cities).filter(([,row])=>row.owner==='shu'))}});
  },id);
  return {save,view:{catalog:JSON.parse(data)}};
 };
 const signed=value=>value>0?'+'+value:String(value),initial=await read();const liu=initial.view.catalog.library.find(person=>person.person_id==='san14-candidate-0952');expect(liu).toBeTruthy();
 const current=initial.view.catalog.equipment.officers[String(liu.id)];expect(current.scope).toBe('current');expect(current.weapon.name_tc).toContain('雙股劍');expect(initial.save.state.officers[liu.id].weapon_id).toBe(current.weapon.id);
 const home=Object.values(initial.save.state.cities).find(city=>city.roster.officer_ids.includes(liu.id));expect(home).toBeTruthy();
 const inspect=async city=>{const marker=page.locator(`#world-map .city-hit[data-city="${city}"]`);await marker.focus();await page.keyboard.press('Enter');const info=page.locator(`.city-information[data-inspected-city="${city}"]`);await expect(info).toBeVisible();return info;};
 const info=await inspect(home.id),cityGear=info.locator(`[data-officer-equipment="${liu.id}"]:visible`);await expect(cityGear).toHaveAttribute('data-equipment-scope','current');await expect(cityGear).toContainText(current.weapon.name_tc);await expect(cityGear.locator('[data-equipment-effects]')).toHaveCount(0);const weaponTip=cityGear.locator('button[data-equipment-slot=weapon]');expect(await weaponTip.innerText()).toBe(current.weapon.name_tc);if(testInfo.project.name==='touch-chromium')await weaponTip.tap();else await weaponTip.hover();const tip=page.locator('#game-equipment-tooltip');await expect(tip).toBeVisible();await expect(tip).toHaveJSProperty('popover','manual');await expect(tip.locator('[data-equipment-stat=attack_bonus]')).toContainText(`單挑攻擊${signed(current.attack_bonus)}`);await expect(tip.locator('[data-equipment-stat=defense_bonus]')).toContainText(`防禦${signed(current.defense_bonus)}`);const bounds=await tip.evaluate(node=>{const r=node.getBoundingClientRect();return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:innerWidth,height:innerHeight,open:node.matches(':popover-open')};});expect(bounds.open).toBe(true);expect(bounds.left).toBeGreaterThanOrEqual(0);expect(bounds.right).toBeLessThanOrEqual(bounds.width);expect(bounds.top).toBeGreaterThanOrEqual(0);expect(bounds.bottom).toBeLessThanOrEqual(bounds.height);await historyScreenshot(page,testInfo,'equipment-tooltip-city',{fullPage:false});await page.keyboard.press('Escape');await expect(tip).toBeHidden();await expect(page.locator('#dialog')).toBeVisible();await closeDialog(page);
 const person=async id=>{if(!await page.locator('#library').isVisible())await page.locator('#utility-menu summary').click();await page.locator('#library').click();await page.locator('#library-search').fill(id);await expect(page.locator('.person-detail')).toHaveCount(1);await page.locator('.person-detail').click();};
 await person('san14-candidate-0952');const detailed=page.locator(`#dialog [data-officer-equipment="${liu.id}"]:visible`);await expect(detailed).toContainText(current.weapon.name_tc);await expect(detailed).toContainText(current.armor.name_tc);await expect(detailed.locator('[data-equipment-details]')).not.toHaveAttribute('open','');await expect(detailed.locator('[data-equipment-weight]')).toBeHidden();await detailed.locator('[data-equipment-details] > summary').click();await expect(detailed.locator('[data-equipment-details]')).toHaveAttribute('open','');await expect(detailed.locator('[data-equipment-weight]')).toContainText(String(current.total_weight));await expect(detailed.locator('[data-equipment-retreat]')).toContainText(String(current.retreat_health_max));await expect(detailed.locator('[data-equipment-retreat]')).toContainText(`${current.retreat_chance}%`);
 await expect(detailed).toContainText('不改寫基礎武、知、德');await page.locator('#dialog-language').selectOption('ja');await expect(detailed).toContainText(current.weapon.name_ja);await expect(detailed).toContainText('現在の装備');if(await detailed.locator('[data-equipment-details]').getAttribute('open')===null)await detailed.locator('[data-equipment-details] > summary').click();await expect(detailed.locator('[data-equipment-weight]')).toBeVisible();await expect(detailed).toContainText('命中補正');await historyScreenshot(page,testInfo,'actual-equipment-detail-ja',{fullPage:false});await page.locator('#dialog-language').selectOption('zh-Hant');await closeDialog(page);
 expect(await tacticalSave(page)).toEqual(initial.save,'Equipment inspection and translation never alter base stats, holdings or RNG');
 const candidates=[];
 for(const[city,row]of Object.entries(initial.view.catalog.facilities.cities))if(row.owner==='shu'&&row.can_act&&row.services.includes('armory')){
  for(const item of row.stock.weapon||[])if(item.can_buy)for(const ident of item.eligible_targets||[]){const quote=item.preview_by_officer?.[String(ident)];if(quote?.eligible===true&&initial.view.catalog.equipment.officers[String(ident)]?.weapon.id!==item.id)candidates.push({city,item,ident,quote,preferred:String(ident)===String(liu.id)});}
 }
 candidates.sort((a,b)=>Number(b.preferred)-Number(a.preferred)||a.item.price-b.item.price);const selection=candidates[0];expect(selection).toBeTruthy();
 await page.locator('#city-jump').selectOption(selection.city);await clickCityCommand(page,'city-facilities');await page.locator('#facility-tab-armory').click();await page.locator('#facility-equipment-officer').selectOption(String(selection.ident));await page.locator('#facility-equipment-item').selectOption(String(selection.item.id));
 expect((await page.locator('#facility-equipment-item option').allTextContents()).join(' ')).not.toMatch(/強度|重量|強さ|重さ/);await expect(page.locator('#facility-equipment-preview')).toContainText('資金');const oldIcon=page.locator(`#dialog [data-officer-equipment="${selection.ident}"] img[data-equipment-slot=weapon]`),oldSource=await oldIcon.getAttribute('src');const offerIcon=page.locator('[data-facility-selected-equipment] img');await expect(offerIcon).toHaveAttribute('data-equipment-key',`weapon:${selection.item.id}`);await expect.poll(()=>offerIcon.evaluate(node=>node.complete&&node.naturalWidth===128&&node.naturalHeight===128)).toBe(true);const comparison=page.locator(`[data-equipment-comparison="${selection.ident}"]`);await expect(comparison).toBeVisible();await expect(comparison).toHaveAttribute('data-equipment-eligible','true');await expect(comparison.locator('[data-equipment-compare=attack_bonus]')).toContainText(`${signed(selection.quote.before.attack_bonus)} → ${signed(selection.quote.after.attack_bonus)}`);
 await expect(comparison.locator('[data-equipment-comparison-details]')).not.toHaveAttribute('open','');await expect(comparison.locator('[data-equipment-compare=initiative_base]')).toBeHidden();await comparison.locator('[data-equipment-comparison-details] > summary').click();await expect(comparison.locator('[data-equipment-comparison-details]')).toHaveAttribute('open','');await expect(comparison.locator('[data-equipment-compare=initiative_base]')).toBeVisible();
 await expect(comparison.locator('[data-equipment-compare=total_weight]')).toContainText(`${selection.quote.before.total_weight} → ${selection.quote.after.total_weight}`);await expect(comparison.locator('[data-equipment-compare=initiative_base]')).toContainText(`${selection.quote.before.initiative_base} → ${selection.quote.after.initiative_base}`);await expect(comparison.locator('[data-equipment-compare=retreat_chance]')).toContainText(`${selection.quote.before.retreat_chance} → ${selection.quote.after.retreat_chance}%`);
 await page.locator('[data-equipment-guide] > summary').click();const guide=page.locator('[data-equipment-guide]');await expect(guide.locator('[data-special-equipment]')).toHaveCount(initial.view.catalog.equipment.special.length);await expect(guide).toContainText('取得條件');
 await page.locator('#dialog-language').selectOption('ja');await expect(guide).toHaveAttribute('open','');await expect(guide).toContainText('入手条件');await expect(page.locator('#facility-equipment-officer')).toHaveValue(String(selection.ident));await expect(page.locator('#facility-equipment-item')).toHaveValue(String(selection.item.id));await expect(page.locator('[data-equipment-comparison]')).toContainText('一騎討ちの攻撃');await historyScreenshot(page,testInfo,'equipment-shop-weight-comparison-ja',{fullPage:false});
 expect(await tacticalSave(page)).toEqual(initial.save,'Shop quotes, unlock conditions and language remain read-only');await page.locator('#facility-equipment-buy').click();await waitIdle(page);let after=await read(selection.ident);
 expect(after.save.state.officers[selection.ident].weapon_id).toBe(selection.item.id);expect(after.save.state.officers[selection.ident].profile).toEqual(initial.save.state.officers[selection.ident].profile);expect(after.save.state.cities[selection.city].gold).toBe(initial.save.state.cities[selection.city].gold-selection.item.price);expect(after.save.state.rng).toEqual(initial.save.state.rng);
 expect(after.view.catalog.equipment.officers[String(selection.ident)].attack_bonus).toBe(selection.quote.after.attack_bonus);await expect(page.locator('#facility-equipment-buy')).toBeDisabled();await closeDialog(page);
 const events=page.locator('#event-dialog');await expect(events).toBeVisible();await assertOriginalEventArt(page,events,'equipment_bought');const skip=events.locator('[data-event-skip]');await(await skip.count()?skip:events.locator('[data-event-next]')).click();await expect(events).not.toBeVisible();
 const updated=await inspect(selection.city);await page.locator('#dialog-language').selectOption('zh-Hant');const changed=updated.locator(`[data-officer-equipment="${selection.ident}"]:visible`);await expect(changed).toContainText(selection.item.name_tc);const newIcon=changed.locator('img[data-equipment-slot=weapon]');await expect(newIcon).toHaveAttribute('data-equipment-key',`weapon:${selection.item.id}`);await expect(newIcon).toHaveAttribute('data-original-ui-provenance','remake-equipment-icon');expect(await newIcon.getAttribute('src')).not.toBe(oldSource);await expect.poll(()=>newIcon.evaluate(node=>node.complete&&node.naturalWidth===128)).toBe(true);await changed.locator('button[data-equipment-slot=weapon]').click();await expect(page.locator('#game-equipment-tooltip')).toContainText(`單挑攻擊${signed(selection.quote.after.attack_bonus)}`);await page.keyboard.press('Escape');await historyScreenshot(page,testInfo,'equipment-after-purchase',{fullPage:false});await closeDialog(page);
 const changedOfficer=after.save.state.officers[selection.ident];
 const liveInfo=await inspect(selection.city);
 const liveGear=await inspectOfficer(liveInfo,{id:selection.ident,personId:changedOfficer.person_id,troops:changedOfficer.troops},'live');
 await expect(liveGear).toHaveAttribute('data-equipment-scope','current');
 await expect(liveGear).toContainText(selection.item.name_tc);
 await historyScreenshot(page,testInfo,'live-city-officer-detail',{fullPage:false});
 await backToCity(liveInfo,selection.ident);
 await closeDialog(page);

 // Inspect the same city from the chooser while its live officer already has
 // a different weapon. The opening profile must remain scoped to the preview.
 await page.locator('#main-menu').click();
 await expect(page.locator('#scenario')).toHaveValue('mainland217-07');
 const originalOfficer=(await openingCity(selection.city)).officers.find(row=>row.person_id===changedOfficer.person_id);
 expect(originalOfficer).toBeTruthy();
 expect(originalOfficer.equipment.weapon.id).not.toBe(selection.item.id);
 await page.locator('#city-jump').selectOption(selection.city);
 const chooserInfo=page.locator(`.city-information[data-inspected-city="${selection.city}"][data-information-mode="preview"]`);
 const chooserGear=await inspectOfficer(chooserInfo,{id:originalOfficer.id,personId:originalOfficer.person_id,troops:originalOfficer.troops},'preview');
 await expect(chooserGear).toHaveAttribute('data-equipment-scope','initial');
 await expect(chooserGear).toContainText(originalOfficer.equipment.weapon.name_tc);
 await backToCity(chooserInfo,originalOfficer.id);
 await closeDialog(page);
 await page.locator('#cancel-setup').click();
 expect(await tacticalSave(page)).toEqual(after.save,'Opening and live officer details never rewrite a running campaign');

 const download=page.waitForEvent('download');await page.locator('#save').click();const raw=await readFile(await(await download).path(),'utf8');await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();await page.locator('#load-local').click();await waitIdle(page);const restored=await read(selection.ident);expect(restored.save).toEqual(expandedDownload(raw));expect(restored.view.catalog.equipment.officers[String(selection.ident)].weapon.id).toBe(selection.item.id);
 expect(restored.view.catalog.equipment.officers[String(selection.ident)].attack_bonus).toBe(selection.quote.after.attack_bonus);expect(errors.get(page)).toEqual([]);
});

test('castle contact opens a siege page for attack and retaliation without replaying saved damage',async({page},testInfo)=>{
 await useNativeAtlas(page);
 // Explicit legal contact fixture imported through the visible loader. The
 // real Worker owns formation, group orders, movement, casualties and saves.
 const fixture=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B',new URL('./browser_siege_fixture.py',import.meta.url).pathname],{encoding:'utf8',maxBuffer:4*1024*1024}));
 const raw=JSON.stringify(fixture.save),touch=testInfo.project.name==='touch-chromium';await opening(page);
 const imported=async(value)=>{await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name:'controlled-castle-contact.json',mimeType:'application/json',buffer:Buffer.from(value)});await waitIdle(page);await expect(page.locator('#dialog')).toBeHidden();};
 const scene=page.locator('[data-battle-scene]'),canvas=page.locator('[data-battle-canvas]'),proof=[];
 for(const language of ['zh-Hant','ja']){
  if(language==='ja'){const menu=page.locator('#utility-menu');await menu.locator('summary').click();await page.locator('#language').selectOption('ja');await menu.locator('summary').click();}
  await imported(raw);await expect(scene).toHaveAttribute('data-battle-scene-mode','tactical');
  const before=await tacticalRead(page);expect(before.save).toEqual(fixture.save);const b=before.save.state.battle;
  await tacticalCell(page,b.extended.tactical.positions[fixture.actor],touch);await tacticalCell(page,fixture.cell,touch);await tacticalControl(page,'attack');await waitIdle(page);
  await expect(scene).toHaveAttribute('data-battle-scene-mode','siege-formation');await expect(scene).toHaveAttribute('data-battle-siege-fort',String(fixture.fort));
  await expect(scene).toHaveAttribute('data-siege-asset-source','original-native-capture');await expect(canvas).toHaveJSProperty('width',1024);await expect(canvas).toHaveJSProperty('height',960);
  const pending=await tacticalSave(page),initial=pending.state.battle.extended.siege;
  expect(pending.state.rng).toEqual(before.save.state.rng);for(const side of ['attackers','defenders'])expect(pending.state.battle[side]).toEqual(b[side]);
  expect(pending.state.battle.extended.tactical.points.attackers).toBe(b.extended.tactical.points.attackers-2);expect(pending.state.battle.extended.tactical.points.defenders).toBe(b.extended.tactical.points.defenders);
  await expect(page.locator('[data-siege-formation]')).toHaveCount(4);await page.locator('[data-siege-formation="3"]').click();expect(await tacticalSave(page)).toEqual(pending,'Formation preview is not a paid game command');
  await historyScreenshot(page,testInfo,'original-siege-formations-'+language);await tacticalControl(page,'siege-form');await waitIdle(page);
  const formed=await tacticalSave(page);expect(formed.state.battle.extended.siege.formations.attackers).toBe(3);expect(formed.state.battle.extended.siege.stage).toBe('orders');expect(formed.state.rng).toEqual(pending.state.rng);
  await page.locator('.siege-group-orders > summary').click();
  for(const kind of ['infantry','archer','cavalry','general'])await expect(page.locator('#siege-order-'+kind)).toBeVisible();
  await page.locator('#siege-order-general').selectOption('wait');await page.locator('#siege-order-archer').selectOption('wait');expect(await tacticalSave(page)).toEqual(formed);
  let progressed=(await tacticalSoldierRound(page)).save;expect(progressed.state.battle.extended.siege.round).toBe(2);
  expect(progressed.state.battle.extended.siege.units.map(u=>[u.id,u.x,u.y])).not.toEqual(formed.state.battle.extended.siege.units.map(u=>[u.id,u.x,u.y]));
  expect(progressed.state.battle.extended.tactical.points).toEqual(pending.state.battle.extended.tactical.points);await historyScreenshot(page,testInfo,'original-siege-orders-'+language);
  const mid=JSON.stringify(progressed);await imported(mid);expect(await tacticalSave(page)).toEqual(progressed,'Loading restores the exact pending piece positions, orders and RNG');
  const roundBeforeAuto=progressed.state.battle.extended.siege.round;await tacticalControl(page,'siege-run');await expect.poll(async()=>{const saved=await tacticalSave(page);return saved.state.battle.extended.siege?.round??999;}).toBeGreaterThan(roundBeforeAuto);await tacticalControl(page,'siege-run');await waitIdle(page);
  await expect(page.locator('#siege-run')).toHaveText(language==='ja'?'交戦を進める':'開始交戰');const paused=await tacticalSave(page);await page.waitForTimeout(700);expect(await tacticalSave(page)).toEqual(paused,'Pausing stops the automatic command loop');
  const shortcut=page.locator('.siege-group-orders');if(await shortcut.getAttribute('open')===null)await shortcut.locator('summary').click();
  await page.locator('#siege-order-infantry').selectOption('retreat');progressed=(await tacticalSoldierRound(page)).save;
  const infantries=progressed.state.battle.extended.siege.units.filter(piece=>piece.side==='attackers'&&piece.kind==='infantry');
  expect(infantries.length).toBeGreaterThan(0);for(const piece of infantries)expect(progressed.state.battle.extended.siege.piece_orders.attackers[piece.id]).toBe('retreat','The group shortcut submits the real order for each infantry squad after pausing');
  for(let step=0;step<16&&progressed.state.battle.extended.siege&&progressed.state.rng.draws===pending.state.rng.draws;step++){
   progressed=(await tacticalSoldierRound(page)).save;
  }
  expect(progressed.state.rng.draws).toBeGreaterThan(pending.state.rng.draws);expect(progressed.state.battle.extended.tactical.points).toEqual(pending.state.battle.extended.tactical.points);
  if(progressed.state.battle.extended.siege){
   await historyScreenshot(page,testInfo,'original-siege-contact-'+language);await tacticalControl(page,'siege-withdraw');await waitIdle(page);
  }
  const completed=await tacticalSave(page);expect(completed.state.battle.extended.siege).toBeUndefined();
  await imported(JSON.stringify(completed));expect(await tacticalSave(page)).toEqual(completed);await expect(page.locator('[data-battle-skip]')).toBeHidden();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);proof.push({language,initial,formed:formed.state.battle.extended.siege,progressed:progressed.state.battle.extended.siege,points:completed.state.battle.extended.tactical.points,before_rng:pending.state.rng,after_rng:completed.state.rng});
 }
 await testInfo.attach('siege-authoritative-proof',{body:Buffer.from(JSON.stringify(proof,null,2)),contentType:'application/json'});expect(errors.get(page)).toEqual([]);
});

test('city-specific battlefield keeps both armies visible and supports real battle controls',async({page},testInfo)=>{
 // Mobile layout, locale changes and the full soldier encounter can take over four minutes in CI.
 test.setTimeout(300_000);
 // Natural 208 campaign, shipped Worker and public commands only. Independent
 // controlled-input acceptance also exercises Wuling and Chengdu locally.
 const read=()=>tacticalSave(page);
 const dismiss=async()=>{
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  for(let count=0;count<20&&await page.locator('#event-dialog').isVisible();count++){
   const modal=page.locator('#event-dialog'),skip=modal.locator('[data-event-skip]');
   await(await skip.count()?skip:modal.locator('[data-event-next]')).click();
  }
  await expect(page.locator('#event-dialog')).toBeHidden();
 };
 const command=async id=>{
  const button=page.locator('#'+id);
  if(!await button.isVisible()&&await page.locator('#inspector-toggle').isVisible())await page.locator('#inspector-toggle').click();
  await button.click();
 };
 const language=async value=>{
  const menu=page.locator('#utility-menu');if(await menu.getAttribute('open')===null)await menu.locator('summary').click();
  await page.locator('#language').selectOption(value);await menu.locator('summary').click();
 };
 const fields=[];page.on('response',response=>{if(/\/assets\/battlefields\/(?:index\.json|original-15\.png)$/.test(new URL(response.url()).pathname))fields.push({url:response.url(),status:response.status()});});
 await tacticalOpening(page);
 const scene=page.locator('[data-battle-scene]'),canvas=page.locator('[data-battle-canvas]'),roster=page.locator('.battle-army-menu');
 await expect(scene).toHaveAttribute('data-battle-scene-mode','tactical');await expect(scene).toHaveAttribute('data-battlefield-id','original-15');
 await expect(scene).toHaveAttribute('data-battlefield-source','same_label_association');await expect(canvas).toHaveJSProperty('width',1984);await expect(canvas).toHaveJSProperty('height',1536);
 await expect(page.locator('[data-battlefield-label]')).toHaveAttribute('title',/ROM/);
 expect((await read()).state.battle.target).toBe('danyang');expect(await page.evaluate(()=>GameBrowserEngine.ready)).toBe(true);
 expect(fields.some(row=>row.url.includes('/Three-Kingdoms2-King-mainland/assets/battlefields/original-15.png')&&row.status===200)).toBe(true);
 await expect(page.locator('[data-unit-list]')).toHaveCount(2);
 const geometry=await page.evaluate(()=>{
  const rect=node=>{const r=node.getBoundingClientRect();return{x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height};};
  return{roster:rect(document.querySelector('.battle-army-menu')),map:rect(document.querySelector('[data-battle-canvas]')),lists:[...document.querySelectorAll('[data-unit-list]')].map(n=>({...rect(n),content:n.scrollHeight})),overflow:document.documentElement.scrollWidth>innerWidth,wide:document.querySelector('.battle-layout').clientWidth>660};
 });
 expect(geometry.overflow).toBe(false);
 if(geometry.wide)expect(geometry.roster.right).toBeLessThanOrEqual(geometry.map.x+1);
 else expect(geometry.map.bottom).toBeLessThanOrEqual(geometry.roster.y+1);
 for(const list of geometry.lists){
  expect(list.y).toBeGreaterThanOrEqual(geometry.roster.y);expect(list.bottom).toBeLessThanOrEqual(geometry.roster.bottom+1);expect(list.height).toBeGreaterThan(80);expect(list.content).toBeGreaterThan(list.height);
 }
 const firstList=page.locator('[data-unit-list=friendly]'),otherList=page.locator('[data-unit-list=hostile]');
 const unchanged=await read(),actor=firstList.locator('[data-actor]:enabled').last();await actor.scrollIntoViewIfNeeded();
 const actorId=await actor.getAttribute('data-actor'),position=await page.evaluate(()=>({page:scrollY,list:document.querySelector('[data-unit-list=friendly]').scrollTop}));await actor.click();
 await expect(page.locator(`[data-actor="${actorId}"]`)).toHaveAttribute('aria-pressed','true');await expect(page.locator(`[data-actor="${actorId}"]`)).toHaveCSS('background-color','rgb(0, 0, 0)');
 expect(await page.evaluate(()=>({page:scrollY,list:document.querySelector('[data-unit-list=friendly]').scrollTop}))).toEqual(position);
 await expect(page.locator(`[data-actor="${actorId}"]`)).toBeFocused();
 const target=otherList.locator('[data-target]:enabled').last(),targetId=await target.getAttribute('data-target');await target.click();await expect(page.locator(`[data-target="${targetId}"]`)).toHaveAttribute('aria-pressed','true');
 if(!geometry.wide){await roster.locator('summary').click();await expect(roster).not.toHaveAttribute('open','');await roster.locator('summary').click();await expect(roster).toHaveAttribute('open','');}
 expect(await read()).toEqual(unchanged,'Roster controls never consume a game action or draw RNG');
 await canvas.scrollIntoViewIfNeeded();await historyScreenshot(page,testInfo,'battle-full-map-and-roster');
 await language('ja');await expect(scene).toHaveAttribute('data-l10n-native','ja');await expect(page.locator('[data-unit-list=friendly]')).toContainText('武');await historyScreenshot(page,testInfo,'battle-japanese');await language('zh-Hant');expect(await read()).toEqual(unchanged);
 const contact=await tacticalApproach(page,{touch:testInfo.project.name==='touch-chromium',preferred:actorId});await expect(page.locator('#attack')).toBeEnabled();
 const beforeContact=await read();await command('attack');await waitIdle(page);const pending=await read();
 await expect(scene).toHaveAttribute('data-battle-scene-mode',pending.state.battle.extended.siege.mode==='field'?'field-formation':'siege-formation');await expect(canvas).toHaveJSProperty('width',1024);await expect(canvas).toHaveJSProperty('height',960);
 expect(pending.state.rng).toEqual(beforeContact.state.rng);expect(pending.state.battle.attackers).toEqual(beforeContact.state.battle.attackers);expect(pending.state.battle.defenders).toEqual(beforeContact.state.battle.defenders);
 const {save:committed,view:updated}=await tacticalSoldierExchange(page,{testInfo,label:'battle-native-soldier-contact'});
 expect(committed.state.battle.extended.tactical.points).toEqual(pending.state.battle.extended.tactical.points,'The complete soldier encounter uses only the original attack payment');
 await expect(canvas).toHaveJSProperty('width',1984);await expect(canvas).toHaveJSProperty('height',1536);const survivor=updated.game.battle.attackers.find(unit=>String(unit.id)===String(contact.actor));if(survivor?.troops>0)await expect(page.locator(`[data-actor="${contact.actor}"]`)).toBeEnabled();
 const snapshot=committed,download=page.waitForEvent('download');await page.locator('#save').click();const raw=await readFile(await(await download).path(),'utf8');expect(expandedDownload(raw)).toEqual(snapshot);
 await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name:'battle-acceptance.json',mimeType:'application/json',buffer:Buffer.from(raw)});await waitIdle(page);await expect(page.locator('#dialog')).toBeHidden();expect(await read()).toEqual(snapshot);
 await expect(canvas).toHaveJSProperty('width',1984);await expect(page.locator('[data-battle-skip]')).toBeHidden();
 await testInfo.attach('battle-layout-and-assets',{body:Buffer.from(JSON.stringify({geometry,fields},null,2)),contentType:'application/json'});
 expect(errors.get(page)).toEqual([]);
});

test('authoritative tactical movement, shared points and contact attacks persist with a missing battlefield image',async({page},testInfo)=>{
 // The earlier touch run took ~243s. Keep the CI budget for runner variance
 // and retain the existing 30s action/expect limits.
 test.setTimeout(300_000);
 const touch=testInfo.project.name==='touch-chromium',initial=await tacticalOpening(page),b=initial.view.game.battle,board=initial.view.catalog.battle_tactical;
 expect(board.schema).toBe('tk2-battle-tactical-view-v1');expect(b.extended.tactical.schema).toBe('tk2-battle-tactical-v1');expect(board.grid).toEqual({columns:31,rows:19,tile_size:16});
 const own=b.attacker===initial.view.game.player?'attackers':'defenders',foe=own==='attackers'?'defenders':'attackers';
 const chosen=b[own].filter(unit=>board.actors[unit.id]?.reachable.length>0).sort((a,b)=>b.martial-a.martial||b.troops-a.troops)[0],id=chosen.id,scene=page.locator('[data-battle-scene]'),canvas=page.locator('[data-battle-canvas]');
 await expect(page.locator('#attack')).toBeDisabled();
 // Surrounded-unit inspection is retained by the explicitly boxed current
 // fixture in arrival-deployment. Native initial arrays need not box a unit.
 await tacticalCell(page,b.extended.tactical.positions[id],touch);await expect(page.locator(`[data-actor="${id}"]`)).toHaveAttribute('aria-pressed','true');await expect(scene).toHaveAttribute('data-battle-selected-actor',String(id));
 const selected={save:await tacticalSave(page),view:initial.view},row=selected.view.catalog.battle_tactical.actors[id];expect(row.reachable.length).toBeGreaterThan(0);expect(row.attack_targets).toEqual([]);await expect(scene).toHaveAttribute('data-battle-reachable-count',String(row.reachable.length));
 const occupied=new Set(Object.values(b.extended.tactical.positions).map(p=>p.x+','+p.y)),reachable=new Set(row.reachable.map(p=>p.x+','+p.y));let invalid;
 for(let y=0;y<19&&!invalid;y++)for(let x=0;x<31;x++)if(!occupied.has(x+','+y)&&!reachable.has(x+','+y)){invalid={x,y};break;}
 expect(invalid).toBeTruthy();await tacticalCell(page,invalid,touch);await expect(page.locator('#battle-move')).toBeDisabled();expect(await tacticalSave(page)).toEqual(selected.save,'Unreachable destination inspection cannot submit a move or draw RNG');
 const origin=b.extended.tactical.positions[id],first=[...row.reachable].sort((a,b)=>a.cost-b.cost||a.y-b.y||a.x-b.x).find(p=>Math.abs(p.x-origin.x)+Math.abs(p.y-origin.y)>=4&&p.cost<board.points[own]-4);expect(first).toBeTruthy();await tacticalCell(page,first,touch);await expect(page.locator('#battle-move-preview')).toHaveAttribute('data-battle-move-cost',String(first.cost));await expect(page.locator('#battle-move')).toBeEnabled();
 for(const button of await page.locator('[data-battle-nav],#battle-move').all()){const rect=await button.boundingBox();expect(rect.height).toBeGreaterThanOrEqual(44);expect(rect.width).toBeGreaterThanOrEqual(44);}
 const right=page.locator('[data-battle-nav=right]');if(touch)await right.tap();else await right.click();await expect(page.locator('#battle-move-preview')).toHaveAttribute('data-battle-move-x',String(Math.min(30,first.x+1)));expect(await tacticalSave(page)).toEqual(selected.save,'Directional adjustment previews only');
 await tacticalControl(page,'battle-cancel-move');await expect(page.locator('#battle-move')).toBeDisabled();expect(await tacticalSave(page)).toEqual(selected.save,'Cancelling the destination never spends points');
 if(!touch){
  await page.locator(`[data-actor="${id}"]`).click();
  for(const key of ['ArrowRight','ArrowDown','ArrowLeft','ArrowUp'])await page.keyboard.press(key);
  await expect(scene).toHaveAttribute('data-battle-destination',origin.x+','+origin.y);
  await page.keyboard.press('Escape');await expect(page.locator('#battle-move')).toBeDisabled();expect(await tacticalSave(page)).toEqual(selected.save,'Roster-focused four-key movement previews and Escape do not consume state');
 }
 const menu=page.locator('#utility-menu');await menu.locator('summary').click();await page.locator('#language').selectOption('ja');await menu.locator('summary').click();await expect(page.locator('.battle-ap')).toContainText('共有機動力');expect(await tacticalSave(page)).toEqual(selected.save,'Language and selection preserve all state/RNG');
 await tacticalCell(page,first,touch);await historyScreenshot(page,testInfo,'tactical-reachable-preview-ja');
 await page.evaluate(()=>{window.__tacticalMotion=[];window.__tacticalMotionObserver=new MutationObserver(()=>{const node=document.querySelector('[data-battle-scene]');if(node?.dataset.battleSceneMode==='movement'&&window.__tacticalMotion.length<120){const point={actor:node.dataset.battleMoveActor,x:Number(node.dataset.battleMoveX),y:Number(node.dataset.battleMoveY),step:Number(node.dataset.battleMoveStep)},last=window.__tacticalMotion.at(-1);if(!last||Object.keys(point).some(key=>point[key]!==last[key]))window.__tacticalMotion.push(point);}});window.__tacticalMotionObserver.observe(document.querySelector('#stage'),{childList:true,subtree:true,attributes:true,attributeFilter:['data-battle-scene-mode','data-battle-move-actor','data-battle-move-step','data-battle-move-x','data-battle-move-y']});});
 if(touch)await tacticalControl(page,'battle-move');else{await page.locator(`[data-actor="${id}"]`).focus();await page.keyboard.press('Enter');}
 await expect.poll(()=>page.evaluate(({id,origin,first})=>window.__tacticalMotion.some(p=>p.actor===String(id)&&(p.x!==origin.x*16+8||p.y!==origin.y*16+8)&&(p.x!==first.x*16+8||p.y!==first.y*16+8)),{id,origin,first})).toBe(true);
 const firstMotion=await page.evaluate(()=>{window.__tacticalMotionObserver.disconnect();return window.__tacticalMotion;});await tacticalSettle(page);
 const moved=await tacticalRead(page,'battle');expect(moved.save.state.battle.extended.tactical.positions[id]).toEqual({x:first.x,y:first.y});expect(moved.save.state.battle.extended.tactical.points[own]).toBe(selected.save.state.battle.extended.tactical.points[own]-first.cost);expect(moved.save.state.rng).toEqual(selected.save.state.rng);await expect(page.locator(`[data-actor="${id}"]`)).toBeEnabled();
 const another=[...moved.view.catalog.battle_tactical.actors[id].reachable].sort((a,b)=>a.cost-b.cost||a.y-b.y||a.x-b.x).find(p=>p.cost<moved.view.catalog.battle_tactical.points[own]-2);expect(another).toBeTruthy();
 await tacticalCell(page,another,touch);await tacticalControl(page,'battle-move');await tacticalSettle(page);const twice={save:await tacticalSave(page)};
 expect(twice.save.state.battle.extended.tactical.positions[id]).toEqual({x:another.x,y:another.y});expect(twice.save.state.battle.extended.tactical.points[own]).toBe(moved.save.state.battle.extended.tactical.points[own]-another.cost);expect(twice.save.state.rng).toEqual(moved.save.state.rng);
 const beforeEnemy=twice.save.state.battle.extended.tactical.positions;await tacticalControl(page,'battle-wait');await tacticalSettle(page,{returnToMacro:true});const enemyTurn={save:await tacticalSave(page)};
 expect(enemyTurn.save.state.battle.round).toBe(twice.save.state.battle.round+1);expect(b[foe].some(unit=>JSON.stringify(enemyTurn.save.state.battle.extended.tactical.positions[unit.id])!==JSON.stringify(beforeEnemy[unit.id]))).toBe(true,'The enemy actually moves on its whole-side turn');
 let contact=await tacticalApproach(page,{touch,preferred:id});
 await expect(page.locator('#attack')).toBeEnabled();const beforeAttack=contact.state,actorId=contact.actor;await historyScreenshot(page,testInfo,'tactical-contact-ja');
 await tacticalControl(page,'attack');await waitIdle(page);const pendingAttack=await tacticalSave(page);
 await expect(scene).toHaveAttribute('data-battle-scene-mode',pendingAttack.state.battle.extended.siege.mode==='field'?'field-formation':'siege-formation');
 expect(pendingAttack.state.rng).toEqual(beforeAttack.save.state.rng);expect(pendingAttack.state.battle[foe]).toEqual(beforeAttack.save.state.battle[foe]);expect(pendingAttack.state.battle[own]).toEqual(beforeAttack.save.state.battle[own]);
 // Reciprocal infantry/archer/cavalry damage has its explicit controlled
 // current-engine assertion in browser_soldier_ui. This natural300-vs1000
 // march must also accept a lawful one-sided ranged defeat.
 const committed=await tacticalSoldierExchange(page,{anySide:true,testInfo,label:'tactical-soldier-retaliation-ja'});
 expect(committed.save.state.battle.extended.tactical.points[own]).toBe(beforeAttack.save.state.battle.extended.tactical.points[own]-beforeAttack.view.catalog.battle_tactical.attack_cost);
 const totalTroops=save=>[own,foe].reduce((sum,side)=>sum+save.state.battle[side].reduce((n,u)=>n+u.troops,0),0);
 expect(totalTroops(committed.save)).toBeLessThan(totalTroops(beforeAttack.save),'The real contact causes committed casualties without assuming equal-strength armies');
 const survivor=committed.save.state.battle[own].find(unit=>String(unit.id)===String(actorId)),alive=survivor.troops>0&&committed.save.state.battle.extended.support[actorId].health>0;
 await expect(page.locator(`[data-actor="${actorId}"]`))[alive?'toBeEnabled':'toBeDisabled']();
 const inspectActorId=alive?actorId:committed.save.state.battle[own].find(unit=>unit.troops>0&&committed.save.state.battle.extended.support[unit.id].health>0).id;
 let attackCount=1;const more=committed.view.catalog.battle_tactical.actors[actorId];if(more.attack_targets.length&&committed.save.state.battle.extended.tactical.points[own]>2){
  await page.locator(`[data-actor="${actorId}"]`).click();await page.locator(`[data-target="${more.attack_targets[0]}"]`).click();await tacticalControl(page,'attack');await waitIdle(page);
  expect((await tacticalSave(page)).state.battle.extended.siege).toBeTruthy();await tacticalControl(page,'siege-withdraw');await tacticalSettle(page,{returnToMacro:true});attackCount++;
 }else if(!more.attack_targets.length)await expect(page.locator('#attack')).toBeDisabled();
 const saved={save:await tacticalSave(page)},download=page.waitForEvent('download');await page.locator('#save').click();const raw=await readFile(await(await download).path(),'utf8');expect(expandedDownload(raw)).toEqual(saved.save);
 await page.route('**/assets/battlefields/original-15.png*',route=>route.fulfill({status:200,contentType:'image/png',body:Buffer.from('deliberately undecodable test image')}));
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name:'tactical-grid-acceptance.json',mimeType:'application/json',buffer:Buffer.from(raw)});await waitIdle(page);await expect(page.locator('#dialog')).toBeHidden();
 const restored={save:await tacticalSave(page)};expect(restored.save).toEqual(saved.save,'Raw save reload retains every coordinate, AP balance, commander and RNG value');await expect(scene).toHaveAttribute('data-battlefield-id','original-15');await expect(canvas).toHaveJSProperty('width',1984);await expect(canvas).toHaveJSProperty('height',1536);await expect(page.locator('[data-battle-caption]')).toContainText('座標と移動のルールは変わりません');
 const position=restored.save.state.battle.extended.tactical.positions[inspectActorId];await tacticalCell(page,position,touch);await expect(page.locator(`[data-actor="${inspectActorId}"]`)).toHaveAttribute('aria-pressed','true');expect(await tacticalSave(page)).toEqual(saved.save,'The neutral-grid fallback keeps exact click coordinates');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);await historyScreenshot(page,testInfo,'tactical-image-failure-same-grid');
 const identity=await page.evaluate(async()=>{const build=await(await fetch(new URL('runtime/build.json',location.href))).json();return{worker:GameBrowserEngine.version,commit:build.commit,content_sha256:build.content_sha256,url:location.href};});
 for(const[label,value]of [['initial',initial.save],['first-move',moved.save],['two-moves',twice.save],['enemy-turn',enemyTurn.save],['restored',restored.save]]){const file=testInfo.outputPath('tactical-'+label+'.json');await writeFile(file,JSON.stringify(value));await testInfo.attach('tactical-'+label,{path:file,contentType:'application/json'});}
 const proof=testInfo.outputPath('tactical-identity-and-actions.json');await writeFile(proof,JSON.stringify({identity,contact_armies:{actor_troops:beforeAttack.save.state.battle[own].find(unit=>String(unit.id)===String(actorId)).troops,target_troops:beforeAttack.save.state.battle[foe].find(unit=>String(unit.id)===String(contact.target)).troops},actor:id,attack_actor:actorId,attack_count:attackCount,inspected_survivor:inspectActorId,movement_frames:firstMotion,first_move:first,second_move:another,contact_trace:contact.trace,points_before:initial.save.state.battle.extended.tactical.points,points_after:saved.save.state.battle.extended.tactical.points,positions_after:saved.save.state.battle.extended.tactical.positions},null,2));await testInfo.attach('tactical-identity-and-actions',{path:proof,contentType:'application/json'});
 expect(errors.get(page)).toEqual([]);
});

test('faction command books can all be spent in one city and survive save reload',async({page},testInfo)=>{
 // These cases exercise a 26-book campaign end to end, including a real save reload.
 test.setTimeout(360_000);
 await opening(page);await page.locator('#scenario').selectOption('mainland217-07');await page.locator('input[name=faction][value=shu]').check();
 await page.locator('#begin').click();await waitIdle(page);await dismissHistoryOpening(page);
 const dismiss=async()=>{await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));const modal=page.locator('#event-dialog');if(await modal.isVisible()){const skip=modal.locator('[data-event-skip]');await(await skip.count()?skip:modal.locator('[data-event-next]')).click();await expect(modal).toBeHidden();}};
 const read=()=>tacticalSave(page);
 const budget=save=>save.state.extension.command_books.factions.shu;
 const counter=page.locator('#inspector [data-command-books]');
 await page.locator('#city-jump').selectOption('shujun');
 const initial=await read(),total=budget(initial).total;
 expect(budget(initial).city_count).toBe(27);expect(total).toBe(26);expect(budget(initial).used).toBe(0);
 await expect(counter).toHaveAttribute('data-command-books-remaining',String(total));await expect(counter).toHaveAttribute('data-command-books-total',String(total));
 await clickCityCommand(page,'recruit');await expect(page.locator('#dialog [data-command-book-cost]')).toHaveAttribute('data-command-book-cost','1');
 await page.locator('#dialog-language').selectOption('ja');await expect(page.locator('#dialog [data-command-books]')).toContainText('命令書',{useInnerText:true});
 await expect(page.locator('#dialog [data-command-books]')).toContainText('今回消費 1枚',{useInnerText:true});await expect(counter).toContainText('残り',{useInnerText:true});
 await closeDialog(page);expect(await read()).toEqual(initial,'Cancellation and language changes cannot spend books or RNG');
 for(let index=0;index<total;index++){
  await clickCityCommand(page,'recruit');await page.locator('#confirm-recruit').click();await waitIdle(page);await expect(page.locator('#allocation-officer')).toBeVisible();await closeDialog(page);await waitIdle(page);
  const {turn,rng,city,books:row}=await page.evaluate(()=>({turn:view.game.turn,rng:view.game.rng,
   city:view.game.cities.shujun,books:view.game.extension.command_books.factions.shu}));
  expect(turn).toBe(initial.state.turn);expect(row.used).toBe(index+1);expect(row.total).toBe(total);
  expect(row.orders).toHaveLength(index+1);expect(row.orders.every(order=>order.city==='shujun'&&order.kind==='recruit'&&order.cost===1)).toBe(true);
  expect(city.reserves).toBe(initial.state.cities.shujun.reserves+(index+1)*100);
  expect(city.gold).toBe(initial.state.cities.shujun.gold-(index+1)*20);expect(city.grain).toBe(initial.state.cities.shujun.grain-(index+1)*300);
  expect(rng).toEqual(initial.state.rng);await expect(counter).toHaveAttribute('data-command-books-remaining',String(total-index-1));
  if(index+1<total)await expect(page.locator('#recruit')).toBeEnabled();
 }
 await expect(page.locator('#recruit')).toBeDisabled();await expect(page.locator('#allocate')).toBeDisabled();await expect(counter).toContainText('使い切りました',{useInnerText:true});
 const spent=await read(),other=Object.values(spent.state.cities).find(city=>city.owner==='shu'&&city.id!=='shujun');expect(other).toBeTruthy();
 await page.locator('#city-jump').selectOption(other.id);await page.locator('#city-command-tab-army').click();await expect(counter).toHaveAttribute('data-command-books-remaining','0');await expect(page.locator('#recruit')).toBeDisabled();
 await clickCityCommand(page,'city-civic');await page.locator('#facility-civic-policy').click();await expect(page.locator('#facility-save-policy')).toBeEnabled();await expect(page.locator('.facility-footer [data-command-book-cost]')).toHaveAttribute('data-command-book-cost','0');
 const beforePolicy=await read();await page.locator('#facility-save-policy').click();await waitIdle(page);const policy=await read();
 expect(budget(policy)).toEqual(budget(beforePolicy));expect(policy.state.rng).toEqual(beforePolicy.state.rng);await closeDialog(page);
 const download=page.waitForEvent('download');await page.locator('#save').click();const raw=await readFile(await(await download).path(),'utf8');
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name:'spent-command-books.json',mimeType:'application/json',buffer:Buffer.from(raw)});await waitIdle(page);await expect(page.locator('#dialog')).toBeHidden();
 expect(await read()).toEqual(expandedDownload(raw),'Reload never grants the already-spent command books a second time');await expect(counter).toHaveAttribute('data-command-books-remaining','0');
 const noOverflow=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth);expect(noOverflow).toBe(true);await historyScreenshot(page,testInfo,'command-books-one-city-exhausted');
 await page.locator('#end-turn').click();await waitIdle(page);await dismiss();await page.locator('#run-ai').click();await waitIdle(page);await dismiss();
 // Wu may attack Lingling on arrival. Resolve the ordinary deployment,
 // withdrawal and settlement screens before reading the city counter.
 let next=await read();
 for(let i=0;i<32&&next.state.phase!=='city';i++){
  const {phase,battle}=next.state;
  expect(next.state.turn).toBe(initial.state.turn+1);
  expect(budget(next).used).toBe(0);
  if(phase==='battle')await withdrawTacticalPhase(page,battle);
  else{
   expect(['arrivals','result']).toContain(phase);
   await tacticalControl(page,phase==='arrivals'?'process-arrivals':'settle');
   await waitIdle(page);await dismiss();
  }
  next=await read();
 }
 expect(next.state.phase).toBe('city');
 expect(next.state.turn).toBe(initial.state.turn+1);expect(budget(next).used).toBe(0);expect(budget(next).orders).toEqual([]);
 await expect(counter).toHaveAttribute('data-command-books-remaining',String(budget(next).total));await historyScreenshot(page,testInfo,'command-books-next-turn');
 const identity=await page.evaluate(async()=>{const response=await fetch(new URL('runtime/build.json',location.href));const build=await response.json();return{worker:GameBrowserEngine.version,commit:build.commit,content_sha256:build.content_sha256,url:location.href};});
 for(const [label,save]of [['initial',initial],['next-turn',next]]){const file=testInfo.outputPath('command-books-'+label+'-save.json');await writeFile(file,JSON.stringify(save));await testInfo.attach('command-books-'+label+'-save',{path:file,contentType:'application/json'});}
 const spentFile=testInfo.outputPath('command-books-spent-raw-save.json');await writeFile(spentFile,raw);await testInfo.attach('command-books-spent-raw-save',{path:spentFile,contentType:'application/json'});
 const proof=testInfo.outputPath('command-books-identity-and-ledgers.json');await writeFile(proof,JSON.stringify({identity,initial:budget(initial),spent:budget(expandedDownload(raw)),next:budget(next),rng_before:initial.state.rng,rng_after_spending:spent.state.rng},null,2));await testInfo.attach('command-books-identity-and-ledgers',{path:proof,contentType:'application/json'});
 expect(errors.get(page)).toEqual([]);
});

test('command-book confirmations and one paid city allocation flow preserve cancellation and save recovery',async({page},testInfo)=>{
 // These cases exercise a 26-book campaign end to end, including a real save reload.
 test.setTimeout(360_000);
 await opening(page);await page.locator('#scenario').selectOption('mainland217-07');await page.locator('input[name=faction][value=shu]').check();await page.locator('#begin').click();await waitIdle(page);await tacticalDismiss(page);await page.locator('#city-jump').selectOption('shujun');
 const read=()=>tacticalSave(page);
 const budget=save=>save.state.extension.command_books.factions.shu,active=save=>budget(save).allocation?.active??null;
 const modal=page.locator('#order-confirm-dialog'),initial=await read(),allocations=[];
 const closeFlow=async()=>{
  await closeDialog(page);
  await expect.poll(()=>page.evaluate(()=>view.game.extension.command_books.factions.shu.allocation?.active??null)).toBeNull();
  await waitIdle(page);
 };
 const accept=async(kind)=>{await expect(modal).toBeVisible();await expect(modal).toHaveAttribute('data-command-book-kind',kind);await expect(modal).toHaveAttribute('data-command-book-cost','1');await modal.locator('#order-confirm-accept').click();await waitIdle(page);await expect(modal).toBeHidden();};
 await clickCityCommand(page,'recruit');await page.locator('#confirm-recruit').click();await expect(modal).toBeVisible();await expect(modal.locator('#order-confirm-message')).toContainText('成都');
 expect(await read()).toEqual(initial,'A payment prompt cannot spend resources, books or RNG before approval');
 await page.locator('#order-confirm-language').selectOption('ja');await expect(modal.locator('#order-confirm-message')).toContainText('命令書1枚',{useInnerText:true});await historyScreenshot(page,testInfo,'command-book-confirmation-ja');
 for(const button of await modal.locator('button').all()){const rect=await button.boundingBox();expect(rect.width).toBeGreaterThanOrEqual(44);expect(rect.height).toBeGreaterThanOrEqual(44);}
 await page.keyboard.press('Escape');await expect(modal).toBeHidden();await expect(page.locator('#confirm-recruit')).toBeVisible();expect(await read()).toEqual(initial,'Escape returns to the original form without committing its command');
 await page.locator('#confirm-recruit').click();await accept('recruit');await expect(page.locator('#allocation-officer')).toBeVisible();
 let current=await read();expect(budget(current).used).toBe(1);expect(active(current)).toBeTruthy();expect(budget(current).orders[0].kind).toBe('recruit');expect(current.state.cities.shujun.reserves).toBe(initial.state.cities.shujun.reserves+100);
 await expect(page.locator('#dialog [data-command-book-cost]')).toHaveAttribute('data-command-book-cost','0');
 const ids=(await page.locator('#allocation-officer option').evaluateAll(nodes=>nodes.map(node=>node.value))).slice(0,3);expect(ids).toHaveLength(3);
 const distribute=async(ident,source)=>{
  const before=await read(),troops=before.state.officers[ident].troops,next=troops+1;
  expect(next).toBeLessThanOrEqual(10000);expect(before.state.cities.shujun.reserves).toBeGreaterThan(0);
  await page.locator('#allocation-officer').selectOption(ident);await page.locator('#allocation-troops').fill(String(next));await page.locator('#confirm-allocation').click();await waitIdle(page);await expect(page.locator('#allocation-officer')).toBeVisible();await expect(modal).toBeHidden();
  const after=await read();expect(after.state.officers[ident].troops).toBe(next);expect(after.state.cities.shujun.reserves).toBe(before.state.cities.shujun.reserves-1);expect(budget(after).used).toBe(budget(before).used);expect(active(after)).toEqual(active(before));expect(after.state.rng).toEqual(before.state.rng);expect(after.state.cities.shujun.reserves+after.state.cities.shujun.roster.officer_ids.reduce((sum,id)=>sum+after.state.officers[id].troops,0)).toBe(before.state.cities.shujun.reserves+before.state.cities.shujun.roster.officer_ids.reduce((sum,id)=>sum+before.state.officers[id].troops,0));allocations.push({source,officer:ident,troops_before:troops,troops_after:next,books_used:budget(after).used,flow:active(after).id,reserves:after.state.cities.shujun.reserves});return after;
 };
 for(const ident of ids)current=await distribute(ident,'recruit-continuation');expect(budget(current).used).toBe(1);await closeFlow();
 // A new unpaid draft can be browsed and discarded without even closing a
 // server flow. The current selection and every officer input stay local.
 const revision=()=>page.evaluate(async()=>{const response=await fetch('/api/state',{tk2ViewCache:viewCache.token()});if(!response.ok)throw Error('Revision inspection failed');const body=await response.json();return(body.view||body).revision;});
 await openAllocation(page);const untouched=await read(),unpaidRevision=await revision(),discarded=await page.locator('#allocation-officer').inputValue();
 await expect(page.locator('#confirm-allocation')).toBeDisabled();await page.locator('#allocation-troops').fill(String(untouched.state.officers[discarded].troops+1));await page.locator('#allocation-next').click();
 expect(await read()).toEqual(untouched);expect(await revision()).toBe(unpaidRevision);await expect(modal).toBeHidden();await closeDialog(page);await waitIdle(page);
 expect(await read()).toEqual(untouched);expect(await revision()).toBe(unpaidRevision,'Closing an unpaid draft sends no allocation_close command');
 await openAllocation(page);await page.locator('#allocation-officer').selectOption(discarded);await expect(page.locator('#allocation-troops')).toHaveValue(String(untouched.state.officers[discarded].troops));
 const beforeNew=await read(),beforeRevision=await revision(),batch=[];
 for(const ident of ids){
  const next=beforeNew.state.officers[ident].troops+1;expect(next).toBeLessThanOrEqual(10000);
  await page.locator('#allocation-officer').selectOption(ident);await page.locator('#allocation-troops').fill(String(next));await page.locator('#allocation-next').click();
  expect(await read()).toEqual(beforeNew,'Next stores only a draft; troops, reserves, books and RNG remain untouched');await expect(modal).toBeHidden();batch.push({officer:ident,troops:next});
 }
 expect(await revision()).toBe(beforeRevision,'Multiple Next/select actions never issue a state-changing request');
 await expect(page.locator('#allocation-draft-status')).toContainText('3',{useInnerText:true});await expect(page.locator('#allocation-draft-status')).not.toContainText('<span');
 for(const item of batch){await page.locator('#allocation-officer').selectOption(item.officer);await expect(page.locator('#allocation-troops')).toHaveValue(String(item.troops));}
 await page.locator('#confirm-allocation').click();await expect(modal).toBeVisible();await expect(modal.locator('#order-confirm-message')).toContainText('3');
 expect(await read()).toEqual(beforeNew);await modal.locator('#order-confirm-cancel').click();expect(await read()).toEqual(beforeNew);expect(await revision()).toBe(beforeRevision);
 for(const item of batch){await page.locator('#allocation-officer').selectOption(item.officer);await expect(page.locator('#allocation-troops')).toHaveValue(String(item.troops));}
 await page.locator('#confirm-allocation').click();await accept('allocate');await expect(page.locator('#allocation-officer')).toBeVisible();current=await read();
 expect(budget(current).used).toBe(2);expect(current.state.cities.shujun.reserves).toBe(beforeNew.state.cities.shujun.reserves-3);expect(current.state.rng).toEqual(beforeNew.state.rng);
 for(const item of batch)expect(current.state.officers[item.officer].troops).toBe(item.troops);
 expect(await revision()).toBe(beforeRevision+1,'The entire three-officer batch is one atomic command');await expect(page.locator('#confirm-allocation')).toBeDisabled();
 allocations.push({source:'three-local-drafts-final-atomic-confirmation',batch,revision_before:beforeRevision,revision_after:await revision(),books_before:budget(beforeNew).used,books_after:budget(current).used,reserves_before:beforeNew.state.cities.shujun.reserves,reserves_after:current.state.cities.shujun.reserves,unpaid_navigation_checksum:beforeNew.checksum,next_preserved_save_and_revision:true,cancel_confirmation_preserved_all_drafts:true,closing_unpaid_draft_preserved_save_and_revision:true});
 for(const ident of ids)current=await distribute(ident,'standalone-continuation');expect(budget(current).used).toBe(2);await historyScreenshot(page,testInfo,'allocation-three-officers-one-book');await closeFlow();
 const ledger=budget(await read()),remaining=ledger.remaining??(ledger.total-ledger.used);
 for(let i=0;i<remaining;i++){
  await clickCityCommand(page,'recruit');await page.locator('#confirm-recruit').click();await accept('recruit');await expect(page.locator('#allocation-officer')).toBeVisible();
  if(i+1<remaining)await closeFlow();
 }
 current=await read();expect(budget(current).used).toBe(budget(current).total);expect(active(current)).toBeTruthy();
 for(const ident of ids)current=await distribute(ident,'last-book-continuation');
 await historyScreenshot(page,testInfo,'allocation-last-book-paid-flow');
 const raw=await page.evaluate(async()=>{const response=await fetch('/api/save');if(!response.ok)throw Error('Raw save export failed');return response.text();});expect(expandedDownload(raw)).toEqual(current);
 await page.reload();await enterScenarioMenu(page);await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name:'paid-city-allocation.json',mimeType:'application/json',buffer:Buffer.from(raw)});await waitIdle(page);await expect(page.locator('#dialog')).toBeHidden();await page.locator('#city-jump').selectOption('shujun');
 expect(await read()).toEqual(expandedDownload(raw));await expect(page.locator('#continue-allocation')).toBeEnabled();await page.locator('#continue-allocation').click();await expect(page.locator('#dialog [data-command-book-cost]')).toHaveAttribute('data-command-book-cost','0');await distribute(ids[0],'loaded-continuation');await closeFlow();
 await expect(page.locator('#allocate')).toBeDisabled();await expect(page.locator('#recruit')).toBeDisabled();await expect(page.locator('#continue-allocation')).toHaveCount(0);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);expect(errors.get(page)).toEqual([]);
 const file=testInfo.outputPath('paid-allocation-raw-save.json');await writeFile(file,raw);await testInfo.attach('paid-allocation-raw-save',{path:file,contentType:'application/json'});
 const evidence=testInfo.outputPath('paid-allocation-three-officer-ledgers.json');await writeFile(evidence,JSON.stringify(allocations,null,2));await testInfo.attach('paid-allocation-three-officer-ledgers',{path:evidence,contentType:'application/json'});
});

test('succession updates live faction names and ruler portraits while historical previews and saves stay intact',async({page},testInfo)=>{
 const fixture=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B',new URL('./browser_ruler_fixture.py',import.meta.url).pathname],{encoding:'utf8',maxBuffer:4*1024*1024}));
 await opening(page);
 const load=async(raw,name)=>{await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name,mimeType:'application/json',buffer:Buffer.from(raw)});await waitIdle(page);await expect(page.locator('#dialog')).toBeHidden();};
 const inspect=async selector=>{const control=page.locator(selector);if(!await control.isVisible()&&await page.locator('#inspector-toggle').isVisible())await page.locator('#inspector-toggle').click();await expect(control).toBeVisible();return control;};
 const currentLabel=name=>page.evaluate(value=>GameI18n.t(value),name);
 const language=async locale=>{const menu=page.locator('#utility-menu');if(await menu.getAttribute('open')===null)await menu.locator('summary').click();await page.locator('#language').selectOption(locale);await menu.locator('summary').click();};
 await load(JSON.stringify(fixture.save),'controlled-current-succession.json');await tacticalDismiss(page);
 const choice=await inspect('#successor-officer');await choice.selectOption(String(fixture.selected.id));await page.locator('#choose-successor').click();await waitIdle(page);
 const after=await tacticalSave(page);expect(after.state.extension.leaders[fixture.owner]).toBe(fixture.selected.id);expect(after.state.extension.pending_succession[fixture.owner]).toBeUndefined();expect(after.state.rng).toEqual(fixture.save.state.rng);expect(after.state.cities).toEqual(fixture.save.state.cities);expect(after.scenario).toBe(fixture.save.scenario);expect(after.catalog_sha256).toBe(fixture.save.catalog_sha256);
 await expect(page.locator('#event-dialog')).toBeVisible();await expect(page.locator('#event-description')).toContainText(await currentLabel(fixture.selected.name));await tacticalDismiss(page);
 await page.locator('#city-jump').selectOption(fixture.city);
 const identity=page.locator(`[data-current-faction="${fixture.owner}"]`),portrait=identity.locator(`[data-portrait-person="${fixture.selected.person_id}"]`);
 const castle=page.locator(`#world-map [data-city="${fixture.city}"]`);
 const verifyLive=async()=>{
  const label=await currentLabel(fixture.selected.name);await expect(identity.locator('[data-current-faction-label]')).toContainText(label);await expect(portrait).toBeVisible();await expect(portrait).toHaveAttribute('data-portrait-name',fixture.selected.name);await expect.poll(()=>portrait.locator('img').evaluate(node=>node.complete&&node.naturalWidth>0)).toBe(true);
  await expect(page.locator(`#city-jump option[value="${fixture.city}"]`)).toContainText(label);
  await expect(castle).toHaveAttribute('aria-label',new RegExp(label));
  await expect(castle.locator('.castle-fill')).toHaveAttribute('fill','#f8b800');
  const ledger=page.locator('.faction-ledger');if(await ledger.getAttribute('open')===null)await ledger.locator('summary').click();await expect(ledger.locator(`[data-faction-resources="${fixture.owner}"] th`)).toContainText(label);
  await(await inspect('#city-information')).click();await expect(page.locator('.city-information-owner')).toContainText(label);await closeDialog(page);
  expect(await tacticalSave(page)).toEqual(after,'Names, portraits, map ownership, city information and bilingual viewing do not modify the save or RNG');
  return label;
 };
 for(const locale of ['zh-Hant','ja']){
  await language(locale);await inspect('[data-current-faction-label]');await verifyLive();await historyScreenshot(page,testInfo,'successor-owner-'+locale);
  const face=await portrait.boundingBox(),text=await identity.locator('[data-current-faction-label]').boundingBox();expect(Math.abs(face.x+face.width/2-text.x-text.width/2)).toBeLessThanOrEqual(2);expect(Math.abs(face.y+face.height-text.y-text.height)).toBeLessThanOrEqual(2);
  await page.locator('#main-menu').click();await page.locator('#scenario').selectOption(fixture.save.scenario);await page.locator(`input[name=faction][value="${fixture.owner}"]`).check();
  const historical=page.locator('#setup-summary');await expect(historical.locator(`[data-portrait-person="${fixture.previous.person_id}"]`)).toBeVisible();await expect(historical).toContainText(await currentLabel(fixture.previous.name));await expect(historical.locator(`[data-portrait-person="${fixture.selected.person_id}"]`)).toHaveCount(0);expect(await tacticalSave(page)).toEqual(after,'A historical preview never rewrites the running ruler or faction');
  await page.locator('#cancel-setup').click();await inspect('[data-current-faction-label]');await verifyLive();
 }
 const raw=await page.evaluate(async()=>{const response=await fetch('/api/save');if(!response.ok)throw Error('Successor raw save failed');return response.text();});expect(expandedDownload(raw)).toEqual(after);
 await page.reload();await enterScenarioMenu(page);await load(raw,'actual-successor-roundtrip.json');await page.locator('#city-jump').selectOption(fixture.city);await inspect('[data-current-faction-label]');await verifyLive();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);expect(errors.get(page)).toEqual([]);
 const file=testInfo.outputPath('actual-successor-raw-save.json');await writeFile(file,raw);await testInfo.attach('actual-successor-raw-save',{path:file,contentType:'application/json'});
});

test('allied columns share ten attack slots and show the captor, loot and return city',async({page},testInfo)=>{
 const fixture=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B',new URL('./browser_coalition_fixture.py',import.meta.url).pathname],{encoding:'utf8',maxBuffer:4*1024*1024}));
 await opening(page);
 const dialog=page.locator('#dialog'),jump=page.locator('#city-jump');
 const load=async(name,save)=>{
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name,mimeType:'application/json',buffer:Buffer.from(JSON.stringify(save))});
  await waitIdle(page);await expect(dialog).toBeHidden();
 };
 await load('ally-en-route.json',fixture.opening);
 const disputed=page.locator('[data-disputed="'+fixture.target+'"]');
 const territory=page.locator('[data-territory="'+fixture.target+'"]');
 await expect(territory).toHaveAttribute('data-faction',fixture.opening.state.cities[fixture.target].owner);
 // The ally's column alone is absent from the player's march ledger.
 await expect(disputed).toHaveCount(0);
 const army=page.locator('#map-topics [data-topic=army]'),realm=page.locator('#map-topics [data-topic=realm]');
 const ready=async()=>{await army.click();await expect(page.locator('#stage')).toHaveAttribute('data-army','ready');};
 const arrows=page.locator('#army-routes [data-column-kind=attack]');
 await ready();await expect(arrows).toHaveCount(0);await realm.click();
 await jump.selectOption(fixture.source);await clickCityCommand(page,'depart');
 await jump.selectOption(fixture.target);
 await expect(page.locator('#map-march-preview [data-allied-attack]')).toContainText(/5\s*\/\s*10/);
 await page.locator('#continue-map-departure').click();
 await expect(dialog.locator('#departure-count')).toContainText(/0\s*\/\s*5/);
 for(const ident of fixture.first)await dialog.locator('input[name=depart-officer][value="'+ident+'"]').check();
 await expect(dialog.locator('#departure-count')).toContainText(/5\s*\/\s*5/);
 await expect(dialog.locator('input[name=depart-officer]:enabled:not(:checked)')).toHaveCount(0);
 await dialog.locator('#review-departure').click();await expect(dialog.locator('[data-allied-attack]')).toBeVisible();
 await dialog.locator('#confirm-departure').click();await waitIdle(page);await expect(dialog).toBeHidden();await tacticalDismiss(page);
 const sent=(await tacticalSave(page)).state.extension.travel.marches.filter(row=>row.target===fixture.target&&row.kind==='attack');
 expect(sent.map(row=>[row.owner,row.officers.length])).toEqual([['shu',5],['wu',5]]);

 await expect(disputed).toBeVisible();
 await expect(page.locator('[data-contested="'+fixture.target+'"]')).toBeVisible();
 await page.locator('#topic-index').click();
 await page.locator('#map-topic-list button[data-only=conflict]').click();
 await expect(page.locator('#map-topic-list [data-locate]:visible')).toHaveCount(1);
 await page.locator('#map-topic-list [data-locate="'+fixture.target+'"]').click();
 await expect(jump).toHaveValue(fixture.target);
 await expect(disputed).toBeVisible();
 await page.screenshot({path:testInfo.outputPath('contested-city.png'),animations:'disabled'});

 await ready();
 await expect(arrows.locator('.column-arrow').first()).toBeVisible();
 await expect(page.locator('[data-army-city="'+fixture.target+'"]')).toHaveAttribute('data-risk','attack');
 await page.screenshot({path:testInfo.outputPath('attack.png'),animations:'disabled',scale:'css'});
 await page.locator('#topic-index').click();
 const ledger=page.locator('#map-topic-list');
 await ledger.locator('[data-army-filter=march]').click();
 await expect(ledger.locator('[data-locate]')).toHaveCount(1);
 const strength=fixture.first.reduce((n,id)=>n+fixture.opening.state.officers[id].troops,0);
 await expect(ledger.locator('[data-locate] b')).toHaveText(strength.toLocaleString('en-US'));
 await ledger.locator('[data-locate]').click();await realm.click();
 await load('coalition-placement.json',fixture.placement);
 await expect(page.locator('[data-placement-total="5"]')).toBeVisible();
 await expect(page.locator('[data-placement-roster] [data-battle-unit-faction="shu"]')).toHaveCount(5);
 await expect(page.locator('[data-placement-roster] [data-battle-unit-faction="wu"]')).toHaveCount(5);
 await tacticalControl(page,'battle-place-confirm');await waitIdle(page);
 await expect(page.locator('[data-placement-progress="1"]')).toBeVisible();

 await load('coalition-camp.json',fixture.capture);
 const troop=page.locator('[data-actor="'+fixture.actor+'"]');
 if(!await troop.isVisible())await page.locator('.battle-army-menu summary').click();
 await expect(page.locator('[data-unit-list=friendly] [data-actor]:disabled [data-battle-unit-faction="shu"]')).toHaveCount(5);
 await troop.click();
 const start=fixture.capture.state.battle.extended.tactical.positions[fixture.actor],arrow=fixture.camp[0]>start.x?'right':fixture.camp[0]<start.x?'left':fixture.camp[1]>start.y?'down':'up';
 const move=page.locator('[data-battle-nav="'+arrow+'"]');
 if(!await move.isVisible()&&await page.locator('#inspector-toggle').isVisible())await page.locator('#inspector-toggle').click();
 await move.click();await expect(page.locator('#battle-move')).toBeEnabled();
 await tacticalControl(page,'battle-move');await tacticalSettle(page);
 await expect(page.locator('[data-coalition-captor="wu"]')).toBeVisible();
 await tacticalControl(page,'settle');await waitIdle(page);
 const after=(await tacticalSave(page)).state;
 expect(after.cities[fixture.target].owner).toBe('wu');
 await expect(territory).toHaveAttribute('data-faction','wu');
 await expect(disputed).toHaveCount(0);
 // The last surviving defender joins Wu and receives the post-battle troop allocation.
 expect(fixture.capture.state.cities[fixture.target].roster.officer_ids).toContain(188);
 expect(after.cities[fixture.target].roster.officer_ids).toEqual([...fixture.first,188]);
 expect(after.officers[188]).toMatchObject({faction_id:'wu',troops:4558});
 const result=after.extension.events.items.filter(row=>row.kind==='battle_result').at(-1).details.coalition;
 expect(result).toMatchObject({captor:'wu',ally:'shu',returns:['jiangxia']});
 expect(result.shares[1].gold).toBe(Math.floor(result.shares.reduce((sum,stock)=>sum+stock.gold,0)*result.troops[1]/(result.troops[0]+result.troops[1])));
 const news=page.locator('#event-dialog');await expect(news).toBeVisible();
 for(let i=0;i<8&&!/分得金|受け取りました/.test(await news.innerText());i++)await news.locator('[data-event-next]').click();
 await expect(news).toContainText(/分得金|受け取りました/);
 await expect(news).toContainText(/江夏/);
 await news.locator('.event-facts').scrollIntoViewIfNeeded();
 await historyScreenshot(page,testInfo,'joint-assault-settlement');
 await tacticalDismiss(page);await ready();
 await expect(arrows).toHaveCount(0);
 await expect(page.locator('[data-army-city="'+fixture.target+'"]')).not.toHaveAttribute('data-risk','attack');
 expect(errors.get(page)).toEqual([]);
});

test('an at-large heir in a friendly city requires recruitment consent',async({page},testInfo)=>{
 const fixture=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B',new URL('./browser_ruler_fixture.py',import.meta.url).pathname,'--at-large'],{encoding:'utf8',maxBuffer:4*1024*1024}));
 await opening(page);
 const dialog=page.locator('#dialog'),offer=dialog.locator('[data-recruit-succession]');
 const load=async save=>{
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'at-large-successor.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(save))});
  await waitIdle(page);
 };
 const translated=value=>page.evaluate(text=>GameI18n.t(text),value);
 await load(fixture.before);
 const runAi=page.locator('#run-ai');
 if(!await runAi.isVisible()&&await page.locator('#inspector-toggle').isVisible())await page.locator('#inspector-toggle').click();
 await runAi.click();await waitIdle(page);
 const deathNotice=page.locator('#event-dialog');
 await expect(deathNotice).toBeVisible();
 await expect(offer).toHaveCount(0);
 await tacticalDismiss(page);await expect(offer).toBeVisible();
 await expect(offer).toContainText(await translated(fixture.previous_name),{useInnerText:true});
 await expect(offer).toContainText(await translated(fixture.officer_name),{useInnerText:true});
 await expect(offer).toContainText(await page.evaluate(id=>GameI18n.t(cityName(id)),fixture.city),{useInnerText:true});
 await expect(dialog.locator('#dialog-title')).toHaveText('徵召繼承人',{useInnerText:true});
 expect(await tacticalSave(page)).toEqual(fixture.save);

 await dialog.locator('#decline-recruit-successor').click();await waitIdle(page);await expect(dialog).toBeHidden();
 const declined=await tacticalSave(page);
 expect(declined.state.officers[fixture.officer].faction_id).toBeNull();
 expect(declined.state.extension.free_locations[fixture.officer]).toBe(fixture.city);
 expect(declined.state.extension.pending_succession.wu.candidates).not.toContain(fixture.officer);

 await load(fixture.save);
 await expect(offer).toBeVisible();
 await dialog.locator('#dialog-language').selectOption('ja');
 await expect(dialog.locator('#dialog-title')).toHaveText('後継者の登用',{useInnerText:true});
 await expect(offer).toContainText('在野',{useInnerText:true});
 await historyScreenshot(page,testInfo,'at-large-heir-recruitment');
 await page.keyboard.press('Escape');await expect(dialog).toBeHidden();
 expect(await tacticalSave(page)).toEqual(fixture.save,'Dismissing the dialog leaves recruitment undecided');
 const reopen=page.locator('#open-recruit-successor');
 if(!await reopen.isVisible()&&await page.locator('#inspector-toggle').isVisible())await page.locator('#inspector-toggle').click();
 await reopen.click();await expect(offer).toBeVisible();
 await dialog.locator('#recruit-successor').click();await waitIdle(page);await expect(dialog).toBeHidden();
 const confirmed=await tacticalSave(page);
 expect(confirmed.state.extension.leaders.wu).toBe(fixture.officer);
 expect(confirmed.state.officers[fixture.officer].faction_id).toBe('wu');
 expect(confirmed.state.extension.free_locations[fixture.officer]).toBeUndefined();
 expect(confirmed.state.cities[fixture.city].roster.officer_ids).toContain(fixture.officer);
 expect(confirmed.state.extension.pending_succession.wu).toBeUndefined();
 expect(confirmed.state.extension.command_books).toEqual(fixture.save.state.extension.command_books);
 expect(errors.get(page)).toEqual([]);
});

test('march preview discloses a downstream depot shortage before moving officers',async({page},testInfo)=>{
 const save=execFileSync('python3',['-B',new URL('./browser_march_supply_fixture.py',import.meta.url).pathname],
  {maxBuffer:2*1024*1024});
 await opening(page);
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'march-preview.json',mimeType:'application/json',buffer:save});
 await expect(page.locator('#dialog')).toBeHidden();
 await waitIdle(page);
 await page.locator('#city-jump').selectOption('shujun');
 const before=await tacticalSave(page);
 expect(before.state.cities.guanghan.grain).toBe(0);
 const destination=page.locator('#transfer-city'),estimate=page.locator('#transfer-estimate');
 const depot=page.locator('#transfer-refill-forecast [data-march-refill-stop="guanghan"]');
 const detour=page.locator('#transfer-supply-detour [data-transfer-detour-days]');
 const chooseDetour=page.locator('#use-transfer-detour');
 const openTransfer=async()=>{
  await clickCityCommand(page,'transfer');
  await destination.selectOption('nanjun');
  await page.locator('input[name=transfer-officer][value="370"]').check();
  await expect(detour).toBeVisible();
 };
 await openTransfer();
 await expect(depot).toBeVisible();
 await expect(depot).toHaveAttribute('data-current-grain','0');
 const requirement=Number(await depot.getAttribute('data-required-grain'));
 expect(requirement).toBeGreaterThan(0);
 await expect(depot).toHaveAttribute('data-grain-shortfall',String(requirement));
 await page.locator('#dialog-language').selectOption('zh-Hant');
 await expect(detour).toContainText('可補給的繞行路線',{useInnerText:true});
 await page.locator('#dialog-language').selectOption('ja');
 await expect(depot).toContainText('補給待ち',{useInnerText:true});
 await expect(detour).toContainText('補給できる迂回路',{useInnerText:true});
 await expect(estimate).toContainText(/55\s*日/);
 await expect(detour).toHaveAttribute('data-transfer-detour-days','69');
 await expect(detour).toContainText(/69\s*日/);
 await expect(page.locator('#confirm-transfer')).toBeEnabled();

 const map=page.locator('#transfer-supply-detour [data-transfer-supply-map]');
 const viaGuanghan=map.locator('[data-march-map-kind="supply-shortage"][data-route-id="guanghan:shujun:land"] .map-march-line').first();
 const viaQianwei=map.locator('[data-march-map-kind="supply-detour"][data-route-id="shujun:qianwei:river"] .map-march-line').first();
 await expect(map.locator('svg[data-transfer-supply-svg]')).toBeVisible();
 await expect(viaGuanghan).toBeVisible();
 await expect(viaQianwei).toBeVisible();
 const stroke=path=>path.evaluate(node=>getComputedStyle(node).stroke);
 const primaryColor=await stroke(viaGuanghan),bypassColor=await stroke(viaQianwei);
 expect([primaryColor,bypassColor]).not.toContain('none');
 expect(primaryColor).not.toBe(bypassColor);
 await expect(map.locator('[data-march-shared]')).not.toHaveCount(0);
 await map.screenshot({path:testInfo.outputPath('transfer-supply-detour.png')});

 await chooseDetour.click();
 await expect(chooseDetour).toHaveAttribute('aria-pressed','true');
 await expect(estimate).toContainText(/69\s*日/);

 // A direct route clears the recommendation and any explicit detour choice.
 await destination.selectOption('qianwei');
 await expect(detour).toHaveCount(0);
 await expect(map).toHaveCount(0);
 await expect(estimate).toContainText(/7\s*日/);
 await expect(estimate.locator('.passage-days')).toContainText('水陸の乗換 +2日',{useInnerText:true});
 await destination.selectOption('nanjun');
 await expect(detour).toBeVisible();
 await expect(chooseDetour).toHaveAttribute('aria-pressed','false');
 await expect(estimate).toContainText(/55\s*日/);
 await closeDialog(page);
 expect(await tacticalSave(page)).toEqual(before);

 // The recommendation is explicit and the selected quote is the saved journey.
 await openTransfer();
 await expect(estimate).toContainText(/55\s*日/);
 await chooseDetour.click();
 await expect(chooseDetour).toHaveAttribute('aria-pressed','true');
 await expect(estimate).toContainText(/69\s*日/);
 await page.locator('#confirm-transfer').click();
 await waitIdle(page);
 await expect(page.locator('#dialog')).toBeHidden();
 const after=await tacticalSave(page);
 const march=after.state.extension.travel.marches.find(row=>row.source==='shujun'&&row.target==='nanjun');
 expect(march).toMatchObject({officers:[370],quote:{days:69,path:['shujun','qianwei','jiangyang','bajun','fuling','badong','nanjun']}});
 // The first leg has one land-access day, one embarkation day, two transfers and two downstream days.
 const firstLegRationDays=2*1.25+3*1.10+2*1.05;
 expect(march.supply.loaded).toBe(Math.ceil((before.state.officers[370].troops+100)*firstLegRationDays/50));
 expect(after.state.cities.shujun.grain).toBe(before.state.cities.shujun.grain-march.supply.loaded);
 expect(after.state.cities.guanghan.grain).toBe(0);
 const inTransit=page.locator(`[data-march="${march.id}"] button[data-march-officer="370"]`);
 const toggle=page.locator('#inspector-toggle');
 if(!await inTransit.isVisible()&&await toggle.isVisible())await toggle.click();
 if(testInfo.project.name==='touch-chromium')await inTransit.tap();else await inTransit.click();
 await expect(page.locator('#dialog [data-officer-profile="370"][data-officer-profile-mode="live"]')).toBeVisible();
 await expect(page.locator('#dialog [data-officer-profile-troops]')).toHaveText(String(after.state.officers[370].troops));
 await page.locator('#dialog [data-cancel]').click();
 await expect(page.locator('#dialog')).toBeHidden();
 await expect(inTransit).toBeVisible();
 expect(await tacticalSave(page)).toEqual(after);
 expect(errors.get(page)).toEqual([]);
});

test('published event backdrops decode from the verified web build',async({page})=>{
 await page.goto('./',{waitUntil:'domcontentloaded'});
 const updates=(browserScope.plan.changed_files??[])
  .filter(path=>/^game\/assets\/event-scenes\/[a-z0-9-]+\.webp$/.test(path))
  .map(path=>path.slice('game/'.length));
 const result=await page.evaluate(async({all,updates})=>{
  const response=await fetch('./runtime/build.json');
  if(!response.ok)throw Error('Missing release manifest');
  let {files}=await response.json(),base=location.href;
  if(files['runtime/art.json']){
   const data=await (await fetch('./runtime/art.json')).arrayBuffer();
   const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),n=>n.toString(16).padStart(2,'0')).join('');
   if(digest!==files['runtime/art.json'].sha256)throw Error('Invalid artwork inventory');
   const art=JSON.parse(new TextDecoder().decode(data)),stamp=art.groups['event-scenes'];
   if(art.origin!=='https://tk2-art-cdn-v1.kai987.workers.dev'||!/^[a-f0-9]{64}$/.test(stamp))throw Error('Invalid scene origin');
   files=art.files;base=art.origin+'/v1/'+stamp+'/';
  }
  const paths=all||!updates.length?Object.keys(files).filter(path=>path.startsWith('assets/event-scenes/')):updates;
  const sizes=[];
  for(let start=0;start<paths.length;start+=8){
   sizes.push(...await Promise.all(paths.slice(start,start+8).map(async path=>{
    if(!Object.hasOwn(files,path))throw Error('Event backdrop absent from manifest '+path);
    const image=new Image();image.crossOrigin="anonymous";image.src=new URL(path,base).href;
    await image.decode();
    return [path,image.naturalWidth,image.naturalHeight];
   })));
  }
  return sizes;
 },{all:browserScope.full,updates});
 const fullInventory=browserScope.full||!updates.length;
 expect(result).toHaveLength(fullInventory?260:updates.length);
 if(fullInventory){
  expect(result.filter(([path])=>path.includes('/historical-arc-'))).toHaveLength(67);
  const scenes=['historical-arc-xiyu','historical-arc-pallava','historical-arc-southcourt',
   'historical-arc-zhuo','historical-arc-zoujing','historical-arc-guangyang','historical-arc-zhoumu',
   'historical-arc-southescort','historical-arc-southrevolt','historical-arc-ganlu','historical-arc-longzhong','earthquake','road-interrupted','road-restored','city-harvest','historical-runan-uprising','historical-runan-liu-pi-joins',
   'historical-runan-first-mission','historical-runan-cao-ren','historical-runan-second-mission',
   'historical-runan-gong-du-joins','historical-runan-cai-yang-defeated',
   'historical-runan-cao-expedition','historical-runan-liu-biao-refuge','historical-xiang-river-boundary'];
  expect(result.map(([path])=>path)).toEqual(expect.arrayContaining(scenes.map(name=>'assets/event-scenes/'+name+'.webp')));
 }
 for(const [path,width,height] of result)expect([width,height],path).toEqual([2172,724]);
});

test('Dong Zhuo relocation opens in February 190 with its own bilingual historical scene',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland191-10');
 await expect(page.locator('#chapter-loading')).toHaveCount(0);
 // Dong Bai appears before service age. Her 2,085 troops stay in the reserve pool.
 for(const [city,reserves,active] of [['henan',300+2085,28576-2085],['jingzhao',1800,31936]]){
  await page.locator('#city-jump').selectOption(city);
  const detail=page.locator(`[data-inspected-city="${city}"]`);
  await expect(detail.locator('.resources dd').nth(2)).toHaveText(String(reserves));
  await expect(detail.locator('.city-information-strength')).toContainText(String(active));
  await closeDialog(page);
 }
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=dong_zhuo]').check();
 await page.locator('#city-jump').selectOption('henan');
 await expect(page.locator('[data-inspected-city=henan] [data-city-development=henan]:visible')).toContainText('203100');
 await closeDialog(page);
 await page.locator('#begin').click();
 await waitIdle(page);
 await dismissHistoryOpening(page);
 // Isolate the relocation settlement from delegated spending and transports.
 await vacateDomesticOffices(page);

 const kind='historical_dong_zhuo_relocation';
 const receipts=save=>save.state.extension.events.items.filter(event=>event.kind===kind);
 let saved=await tacticalSave(page);
 expect([saved.state.year,saved.state.month]).toEqual([190,1]);
 expect(receipts(saved)).toHaveLength(0);
 expect(saved.state.extension.city_development.cities.henan.population).toBe(203100);
 let beforeRelocation=saved;
 const controls={city:'end-turn',ai:'run-ai',arrivals:'process-arrivals',result:'settle'};
 for(let step=0;step<30&&saved.state.month===1;step++){
  beforeRelocation=saved;
  await tacticalDismiss(page);
  const phase=saved.state.phase;
  if(phase==='battle'){
   const placement=saved.state.battle?.extended?.placement;
   if(saved.state.battle?.extended?.reinforcements?.supporting)await tacticalControl(page,'battle-decline-support');
   else if(placement&&placement.confirmed<placement.order.length)await tacticalControl(page,'battle-place-confirm');
   else{
    await tacticalControl(page,'retreat');
    await expect(page.locator('#confirm-retreat')).toBeVisible();
    await page.locator('#confirm-retreat').click();
   }
  }else{
   expect(controls[phase],`Unexpected campaign phase ${phase}`).toBeTruthy();
   await tacticalControl(page,controls[phase]);
  }
  await waitIdle(page);
  saved=await tacticalSave(page);
 }
 expect([saved.state.year,saved.state.month,saved.state.day]).toEqual([190,2,1]);
 expect(receipts(saved)).toHaveLength(1);
 expect(receipts(saved)[0]).toMatchObject({
  kind,year:190,month:2,day:1,factions:['dong_zhuo'],
  person_ids:['san14-candidate-0736'],city_ids:['henan','jingzhao']
 });
 const effects=receipts(saved)[0].details;
 expect(effects).toMatchObject({town_after:1,damage_after:50});
 const beforeDevelopment=beforeRelocation.state.extension.city_development.cities;
 const development=saved.state.extension.city_development.cities;
 expect(effects.moved.population).toBe(Math.floor(beforeDevelopment.henan.population*72/10000)*100);
 expect(effects.lost.population).toBe(Math.floor(beforeDevelopment.henan.population*25/10000)*100);
 expect(development.henan.population).toBe(beforeDevelopment.henan.population-effects.moved.population-effects.lost.population);
 // The ten-day flood settlement precedes the dated relocation. Only
 // the original 98,100 residents are exposed before the 146,200 arrivals.
 const {regional,recovery,epidemics}=saved.state.extension.road_disasters;
 expect(beforeRelocation.state.extension.road_disasters.recovery.jingzhao).toBeUndefined();
 expect(regional.history.at(-1).hits.jingzhao).toEqual({flood:1});
 const floodEvacuees=Math.floor(beforeDevelopment.jingzhao.population*37/10000);
 expect(floodEvacuees).toBe(362);
 expect(recovery.jingzhao).toMatchObject({turn:saved.state.turn,displaced:floodEvacuees,waiting:floodEvacuees,
  flight:{last:saved.state.turn,weather:floodEvacuees}});
 expect(epidemics.jingzhao).toBeUndefined();
 expect(development.jingzhao.population).toBe(beforeDevelopment.jingzhao.population-recovery.jingzhao.displaced+effects.moved.population);
 expect(saved.state.extension.facilities.cities.henan).toMatchObject({town:effects.town_after,damage:effects.damage_after});
 // The relocation does not damage the destination. This seed also
 // settles a separate water disaster in Jingzhao on the same date.
 const prior=saved.state.extension.events.items.filter(e=>e.kind==='city_disaster'&&
  e.turn===saved.state.turn&&e.city_ids.includes('jingzhao'));
 expect(prior).toHaveLength(1);
 const impact=prior[0].details,facility=beforeRelocation.state.extension.facilities.cities.jingzhao;
 expect(impact).toMatchObject({damage_before:facility.damage,preparedness_before:facility.preparedness,
  damage_after:2,preparedness_after:39});
 expect(saved.state.extension.facilities.cities.jingzhao).toEqual({
  ...facility,damage:impact.damage_after,preparedness:impact.preparedness_after
 });
 const beforeTreasury=beforeRelocation.state.extension.treasury,treasury=saved.state.extension.treasury;
 const previousTreasure=beforeTreasury.cities.jingzhao.treasure;
 // The current flood and opening stock leave this much space for captured grain.
 expect(effects.loot).toEqual({gold:50000,grain:94_148,treasure:100-previousTreasure});
 expect(treasury.cities.jingzhao.treasure).toBe(100);
 expect(treasury.cities.henan.treasure).toBe(beforeTreasury.cities.henan.treasure);
 expect(treasury.ledger.found).toBeGreaterThanOrEqual(beforeTreasury.ledger.found+effects.loot.treasure);
 const wages=await page.evaluate(async()=>{
  const body=await (await fetch('/api/state')).json();
  const data=(body.view||body).catalog;
  return {payroll:data.payroll,staff:data.civil_staff?.rules};
 });
 const paid=(city,field)=>field==='reserves'?0:saved.state.cities[city].roster.officer_ids.reduce((total,id)=>{
  const o=saved.state.officers[id],owner=saved.state.cities[city].owner;
  if(!o.alive||o.faction_id!==owner||id===saved.state.extension.leaders[owner])return total;
  const due=String(id).startsWith('clerk-')?
   (field==='gold'?wages.staff?.monthly_salary??5:wages.staff?.monthly_salary_grain??10):
   wages.payroll.officer_wages[Math.floor(o.experience/wages.payroll.experience_per_band)][field];
  return total+(saved.state.extension.payroll?.shortfalls?.[id]?.[field+'_paid']??due);
 },0);
 for(const field of ['gold','grain','reserves']){
  const stock=saved.state.cities.henan[field]+paid('henan',field)+effects.moved[field]+effects.lost[field];
  expect(effects.moved[field]).toBe(field==='grain'?0:Math.floor(stock*72/10000)*100);
  expect(effects.lost[field]).toBe(Math.floor(stock*25/10000)*100);
  expect(saved.state.cities.henan[field]).toBeLessThan(beforeRelocation.state.cities.henan[field]);
  expect(saved.state.cities.jingzhao[field]+paid('jingzhao',field)+impact[field]).toBeGreaterThanOrEqual(beforeRelocation.state.cities.jingzhao[field]+effects.moved[field]+(effects.loot[field]??0));
 }
 expect(effects.moved.reserves).toBeGreaterThan(0);
 expect(effects.moved).not.toHaveProperty('troops');

 const event=page.locator('#event-dialog'),shown=event.locator('[data-event-kind]');
 for(let step=0;step<30;step++){
  await expect(shown).toBeVisible();
  if(await shown.getAttribute('data-event-kind')===kind)break;
  await event.locator('[data-event-next]').click();
 }
 await expect(shown).toHaveAttribute('data-event-kind',kind);
 await event.locator('[data-language-picker]').selectOption('zh-Hant');
 await expect(event.locator('#event-title')).toHaveText('董卓遷都長安');
 await expect(event.locator('.event-date')).toContainText('190年2月上旬');
 await expect(event.locator('#event-description')).toContainText('焚燒宮室');
 await expect(event.locator('.event-history-sources a')).toHaveCount(3);
 await expect(event.locator('.event-history-sources a[href$="卷72#董卓"]')).toHaveCount(1);
 const settlement=event.locator('[data-event-relocation-effects]');
 await expect(settlement.locator('[data-relocation-moved]')).toContainText('轉入長安');
 await expect(settlement.locator('[data-relocation-lost]')).toContainText('洛陽損失');
 await expect(settlement.locator('[data-relocation-moved]')).toContainText(`預備兵 ${effects.moved.reserves} 人`);
 await expect(settlement.locator('[data-relocation-lost]')).toContainText(`預備兵 ${effects.lost.reserves} 人`);
 for(const field of ['gold','grain','population']){
  await expect(settlement.locator('[data-relocation-moved]')).toContainText(String(effects.moved[field]));
  await expect(settlement.locator('[data-relocation-lost]')).toContainText(String(effects.lost[field]));
 }
 await expect(settlement.locator('[data-relocation-loot]')).toContainText(String(effects.loot.gold));
 await expect(settlement.locator('[data-relocation-loot]')).toContainText(`糧 ${effects.loot.grain}`);
 await expect(settlement.locator('[data-relocation-loot]')).toContainText(String(effects.loot.treasure));
 await expect(settlement.locator('[data-relocation-facilities]')).toContainText('50');
 await assertEventScene(page,event,'historical-dong-zhuo-relocation');
 await historyScreenshot(page,testInfo,'dong-zhuo-relocation-tc',{fullPage:false});
 const scrollArea=event.locator('.event-overlay');
 const readingPosition=await scrollArea.evaluate(el=>{el.scrollTop=el.scrollHeight;return el.scrollTop;});
 expect(readingPosition).toBeGreaterThan(0);
 await event.locator('[data-scene-open]').click();
 await expect(scrollArea).toBeHidden();
 await event.locator('[data-scene-return]').click();
 expect(await scrollArea.evaluate(el=>el.scrollTop)).toBe(readingPosition);
 await expect(event.locator('.event-footer')).toBeInViewport({ratio:1});
 await event.locator('[data-language-picker]').selectOption('ja');
 await expect(event.locator('#event-title')).toHaveText('董卓、長安へ遷都');
 await expect(settlement.locator('[data-relocation-moved]')).toContainText(`予備兵 ${effects.moved.reserves} 人`);
 await expect(event.locator('#event-description')).toContainText('宮殿・宗廟の焼失を三月');
 await expect(settlement.locator('[data-relocation-moved]')).toContainText(String(effects.moved.population));
 await expect(settlement.locator('[data-relocation-loot]')).toContainText(String(effects.loot.gold));
 await expect(settlement.locator('[data-relocation-loot]')).toContainText(`糧 ${effects.loot.grain}`);
 expect(await tacticalSave(page)).toEqual(saved);
 await historyScreenshot(page,testInfo,'dong-zhuo-relocation-ja',{fullPage:false});
 await tacticalDismiss(page);
 await page.locator('#utility-menu summary').click();
 await page.locator('#event-history').click();
 const history=event.locator('[data-event-history-list]');
 await expect(history).toBeVisible();
 const ids=await history.locator('[data-event-history-entry]').evaluateAll(rows=>rows.map(row=>Number(row.dataset.eventHistoryEntry)));
 expect(ids).toEqual([...ids].sort((a,b)=>b-a));
 const filter=history.locator('[data-event-history-filter]');
 await filter.selectOption('historical');
 const entry=history.locator('[data-event-history-entry="'+receipts(saved)[0].id+'"]');
 await expect(entry).toBeVisible();
 await entry.click();
 await expect(event.locator('[data-event-kind]')).toHaveAttribute('data-event-kind',kind);
 await event.locator('[data-event-history-back]').click();
 await expect(filter).toHaveValue('historical');
 await event.locator('[data-event-history-close]').click();
 await expect(event).toBeHidden();
 expect(await tacticalSave(page)).toEqual(saved);
 expect(errors.get(page)).toEqual([]);
});

test('Liu Bei can make three visits and recruit Zhuge Liang after restoring a save',async({page},testInfo)=>{
 await opening(page);
 for(const [scenario,art] of [['184-02','zhang-jiao'],['184-02','changshe'],['184-02','guangzong'],['196-06','spring-town'],['207-09','winter-beacon'],['208-10','river-dusk'],['208-10','red-fleet'],['200-01','baima'],['208-10','changban'],['215-08','xiaoyao'],['219-07','white-robes'],['221-07','yiling'],['227-02','eight-formations'],['234-02','wooden-ox'],['249-01','ganlu'],['207-09','longzhong']]){
  await page.locator('#scenario').selectOption('mainland'+scenario);
  const card=page.locator(`.scenario-scene[data-art="${art}"]`);
  const preview=card.locator('img');
  const dimensions=locator=>locator.evaluate(async img=>{await img.decode();return [img.naturalWidth,img.naturalHeight];});
  expect(await dimensions(preview)).toEqual([1672,941]);
  await expect(page.locator('#scenario-cover img')).toHaveAttribute('src',new RegExp('/history/'+scenario+'[.]webp$'));
  await card.click();
  expect(await dimensions(page.locator(`.scenario-art-full[src$="/4k/${art}.webp"]`))).toEqual([3840,2160]);
  await page.locator('#dialog [data-cancel]').click();
 }
 await page.locator('#difficulty').selectOption('easy');
 await page.locator('input[name=faction][value=shu]').check();
 await page.locator('#begin').click();
 await waitIdle(page);

 const event=page.locator('#event-dialog');
 const waitForStory=async kind=>{
  const story=event.locator(`[data-event-kind="${kind}"]`);
  for(let i=0;i<12;i++){
   await expect(event).toBeVisible();
   if(await story.isVisible())return;
   await event.locator('[data-event-next]').click();
  }
  await expect(story).toBeVisible();
 };
 const visit=page.locator('#visit-zhuge-liang');
 const showVisit=async(completed)=>{
  await page.locator('#city-jump').selectOption('yiyang');
  await tacticalControl(page,'city-command-tab-city');
  await expect(visit).toBeVisible();
  await expect(page.locator('[data-three-visits-progress]')).toHaveAttribute('data-three-visits-progress',String(completed));
 };
 const zhuge=save=>Object.values(save.state.officers).find(officer=>officer.person_id==='san14-candidate-0440');
 const liveProgress=async(turns)=>{
  const save=await tacticalSave(page);
  expect(save.state.extension.three_visits).toEqual(turns.map(turn=>({turn,city:'yiyang'})));
  return save;
 };
 const finishPeriod=async(turn)=>{
  const controls={city:'end-turn',ai:'run-ai',arrivals:'process-arrivals'};
  let strategySteps=0;
  for(let step=0;step<16;step++){
   const {state}=await tacticalSave(page);
   if(state.phase==='city'&&state.turn===turn)return;
   if(state.phase==='battle'){
    expect(state.battle.extended.reinforcements?.supporting,'Only optional allied battles should interrupt the visits').toBeTruthy();
    await tacticalControl(page,'battle-decline-support');
   }else{
    if(strategySteps===4)break;
    expect(controls[state.phase],'Cannot advance this test from phase '+state.phase).toBeTruthy();
    await tacticalControl(page,controls[state.phase]);
    strategySteps++;
   }
   await waitIdle(page);
   await tacticalDismiss(page);
  }
  throw Error('Campaign did not advance to turn '+turn);
 };

 const openingStory=event.locator('[data-event-kind]');
 await expect(openingStory).toBeVisible();
 if(await openingStory.getAttribute('data-event-kind')==='campaign_start')await event.locator('[data-event-next]').click();
 await waitForStory('historical_three_visits');
 await expect(event.locator('#event-title')).toContainText(/徐庶.*諸葛亮/);
 const backgrounds=[await assertEventScene(page,event,'longzhong-road')];
 await historyScreenshot(page,testInfo,'three-visits-recommendation',{fullPage:false});
 const startTurn=(await tacticalSave(page)).state.turn;
 await event.locator('[data-event-visit]').click();
 await waitForStory('historical_three_visits_first');
 backgrounds.push(await assertEventScene(page,event,'longzhong-first'));
 await expect(event.locator('#event-description')).toContainText(/諸葛亮外出未歸|諸葛亮は外出していた/);
 expect(zhuge(await liveProgress([startTurn]))?.faction_id).not.toBe('shu');
 await historyScreenshot(page,testInfo,'three-visits-first',{fullPage:false});
 await tacticalDismiss(page);
 await showVisit(1);
 await expect(visit).toBeDisabled();

 const download=page.waitForEvent('download');
 await page.locator('#save').click();
 const raw=await readFile(await(await download).path(),'utf8');
 await page.reload();
 await enterScenarioMenu(page);
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'three-visits-first.json',mimeType:'application/json',buffer:Buffer.from(raw)});
 await waitIdle(page);
 await expect(page.locator('#dialog')).toBeHidden();
 expect(await liveProgress([startTurn])).toEqual(expandedDownload(raw));
 await showVisit(1);
 await expect(visit).toBeDisabled();

 // Restore the next two turns' controlled diplomatic precondition. The live
 // 207 opening is hostile; the visit assertions use this truce branch.
 const restoredStory=await tacticalSave(page);
 expect(restoredStory.state.extension.diplomacy.relations['shu|wei']).toBe(0);
 const truceSave=execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import json, sys
sys.path.insert(0, 'source')
from remake import diplomacy
from remake.session import CampaignSession
session = CampaignSession(['game/data/campaigns/207-09.json'])
session.load_save(json.load(sys.stdin), 0)
game = session.game
diplomacy._change_relation(game.state, 'shu', 'wei', 50)
game.validate(game.state)
print(json.dumps(game.export_save(compact=True), ensure_ascii=False))
`],{input:JSON.stringify(restoredStory)});
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'three-visits-truce.json',mimeType:'application/json',buffer:truceSave});
 await waitIdle(page);
 await page.locator('#utility-menu summary').click();
 await page.locator('#faction-diplomacy').click();
 const diplomacy=page.locator('#dialog [data-diplomacy-dialog]');
 await diplomacy.locator('#diplomacy-target').selectOption('wei');
 await diplomacy.locator('#diplomacy-action').selectOption('alliance');
 await diplomacy.locator('#diplomacy-duration').fill('3');
 await page.locator('#diplomacy-submit').click();
 await waitIdle(page);
 expect((await tacticalSave(page)).state.extension.diplomacy.treaties['shu|wei']).toBe(startTurn+3);
 await closeDialog(page);
 await tacticalDismiss(page);

 await finishPeriod(startTurn+1);
 await showVisit(1);
 await expect(visit).toBeEnabled();
 await visit.click();
 await waitForStory('historical_three_visits_second');
 backgrounds.push(await assertEventScene(page,event,'longzhong-second'));
 await expect(event.locator('#event-description')).toContainText(/未見到諸葛亮|諸葛亮に会えず|諸葛亮には会えな/);
 expect(zhuge(await liveProgress([startTurn,startTurn+1]))?.faction_id).not.toBe('shu');
 await historyScreenshot(page,testInfo,'three-visits-second',{fullPage:false});
 await tacticalDismiss(page);
 await showVisit(2);
 await expect(visit).toBeDisabled();

 await finishPeriod(startTurn+2);
 await showVisit(2);
 await expect(visit).toBeEnabled();
 await visit.click();
 await waitForStory('historical_longzhong');
 backgrounds.push(await assertEventScene(page,event,'longzhong-study'));
 expect(new Set(backgrounds).size).toBe(4);
 await expect(event.locator('#event-title')).toContainText(/孔明出山|孔明仕官/);
 const final=await liveProgress([startTurn,startTurn+1,startTurn+2]),recruited=zhuge(final);
 expect(recruited?.faction_id).toBe('shu');
 expect(final.state.cities.yiyang.roster.officer_ids).toContain(recruited.runtime_id);
 const placements=Object.values(final.state.cities).flatMap(city=>city.roster.officer_ids);
 expect(placements.filter(id=>id===recruited.runtime_id)).toHaveLength(1);
 await historyScreenshot(page,testInfo,'three-visits-longzhong',{fullPage:false});
 await tacticalDismiss(page);
 await expect(page.locator('#visit-zhuge-liang:enabled')).toHaveCount(0);
 expect(await tacticalSave(page)).toEqual(final);
 await tacticalControl(page,'history-decide');
 await expect(page.locator('.history-choice h3')).toContainText(/隆中[對対]/);
 await page.locator('#dialog [data-cancel]').click();
 expect(await tacticalSave(page)).toEqual(final);
 await tacticalControl(page,'history-decide');
 const branch=testInfo.project.name==='touch-chromium'?'diverge':'record';
 await page.locator(`#dialog [data-path="${branch}"]`).click();
 await waitForStory('historical_arc_longzhong');
 await assertEventScene(page,event,'historical-arc-longzhong');
 await expect(event.locator('#event-description')).toContainText('秦川');
 await tacticalDismiss(page);
 const plan=await tacticalSave(page);
 expect(plan.state.extension.historical_campaigns.historical_arc_longzhong).toBe(startTurn+2);
 const records=plan.state.extension.events.items.filter(row=>row.kind==='historical_arc_longzhong');
 expect(records).toHaveLength(1);
 expect(records[0].details.branch).toBe(branch);
 expect(plan.state.cities.yiyang.roster.officer_ids).toEqual(final.state.cities.yiyang.roster.officer_ids);
 await expect(page.locator('#history-decide')).toHaveCount(0);
 expect(errors.get(page)).toEqual([]);
});

test('dialogue exchanges and dated family loyalty remain bilingual without replaying or changing saved state',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitIdle(page);
 const read=()=>tacticalSave(page);
 const original=await read(),event=page.locator('#event-dialog');
 // Wei receives its own weather bulletin before the ruler's opening speech.
 await expect(event.locator('[data-event-kind="regional_disaster"]')).toBeVisible();
 await event.locator('[data-event-next]').click();
 await expect(event.locator('[data-event-kind="campaign_start"]')).toBeVisible();
 await expect(event.locator('[data-dialogue-exchange] .dialogue-turn')).toHaveCount(2);
 await expect(event.locator('[data-dialogue-person="san14-candidate-0521"]')).toBeVisible();
 await expect(event.locator('.event-facts')).not.toBeEmpty();
 const art=event.locator('.event-scene'),copy=event.locator('.event-overlay'),bar=event.locator('.event-footer');
 // The new caption slides into place after advancing from the weather report.
 await copy.evaluate(node=>Promise.all(node.getAnimations().map(animation=>animation.finished)));
 const imageBounds=await art.boundingBox(),reading=await copy.boundingBox();
 if(page.viewportSize().height>520)expect(imageBounds.width).toBeGreaterThan(page.viewportSize().width*.9);
 if(page.viewportSize().height>520&&page.viewportSize().width>760){
  expect(Math.abs(imageBounds.width-3*imageBounds.height)).toBeLessThan(1);
  expect((await event.boundingBox()).width-imageBounds.width).toBeLessThanOrEqual(6);
 }
 // Stacked on tall displays and side-by-side on landscape phones.
 const stage=await event.locator('.event-art').boundingBox();
 expect(reading.y+reading.height).toBeLessThanOrEqual(stage.y+stage.height+1);
 expect(reading.x+1>=imageBounds.x+imageBounds.width||reading.y+1>=imageBounds.y+imageBounds.height).toBeTruthy();
 expect(await art.evaluate(n=>getComputedStyle(n).objectFit)).toBe('contain');
 await expect(bar).toBeInViewport({ratio:1});
 await art.evaluate(image=>image.decode());
 await historyScreenshot(page,testInfo,'dialogue-opening-tc',{fullPage:false});
 const beforeTitle=await event.locator('#event-title').innerText();
 await copy.evaluate(el=>el.scrollTop=el.scrollHeight);
 const offset=await copy.evaluate(el=>el.scrollTop);
 await event.locator('[data-scene-open]').click();
 await expect(copy).toBeHidden();await expect(art).toBeVisible();
 await event.locator('[data-scene-size]').click();
 await expect(event.locator('[data-scene-mode=actual]')).toBeVisible();
 await page.keyboard.press('Escape');
 await expect(copy).toBeVisible();await expect(event.locator('[data-scene-open]')).toBeFocused();
 expect(await copy.evaluate(el=>el.scrollTop)).toBe(offset);
 expect(await event.locator('#event-title').innerText()).toBe(beforeTitle);
 await copy.evaluate(el=>el.scrollTop=0);
 await art.click({position:{x:48,y:30}});await event.locator('[data-scene-return]').click();
 await expect(bar).toBeInViewport({ratio:1});
 await event.locator('[data-language-picker]').selectOption('ja');
 await expect(event.locator('[data-dialogue-exchange]')).toHaveAttribute('data-l10n-native','ja');
 await expect(event.locator('.dialogue-words').last()).toContainText('諸将');
 expect(await read()).toEqual(original);
 await historyScreenshot(page,testInfo,'dialogue-opening-ja',{fullPage:false});
 await event.locator('[data-language-picker]').selectOption('zh-Hant');await tacticalDismiss(page);
 const [id,officer]=Object.entries(original.state.officers).find(([,row])=>row.person_id==='san14-candidate-0526');
 expect(officer.loyalty).toBeGreaterThanOrEqual(95);
 const city=Object.values(original.state.cities).find(row=>row.roster.officer_ids.includes(Number(id))).id;
 await page.locator('#city-jump').selectOption(city);
 if(await page.locator('#dialog').isVisible())await closeDialog(page);
 const details=page.locator('#city-roster-'+id);
 if(!await details.isVisible())await page.locator('details:has(#city-roster-'+id+') > summary').click();
 await details.click();
 const basis=page.locator(`#dialog [data-officer-relation="${id}"]:not([hidden])`);
 await expect(basis).toContainText('任用忠誠基準95');await expect(basis.locator('a')).not.toHaveCount(0);
 await page.locator('#dialog-language').selectOption('ja');await expect(basis).toContainText('任用時の忠誠基準95');
 await historyScreenshot(page,testInfo,'family-loyalty-basis-ja',{fullPage:false});
 expect(await read()).toEqual(original);
 await closeDialog(page);await openAllocation(page);
 await page.locator('#allocation-officer').selectOption(id);
 const current=await read(),maximum=Number(await page.locator('#allocation-troops').getAttribute('max'));
 const amount=Math.min(maximum,officer.troops+1);expect(amount).toBeGreaterThan(officer.troops);
 await page.locator('#allocation-troops').fill(String(amount));await page.locator('#confirm-allocation').click();await waitIdle(page);
 await expect(page.locator('#dialog')).toBeVisible();
 await closeDialog(page);
 await expect(page.locator('#journal [data-command-feedback="allocate"] .dialogue-turn')).toHaveCount(2);
 const after=await read();expect(after.state.officers[id].troops).toBe(amount);expect(after.state.rng).toEqual(current.state.rng);
 await historyScreenshot(page,testInfo,'dialogue-command-feedback',{fullPage:false});
 const preview=page.locator('#journal [data-dialogue-open]');
 const bounds=await preview.evaluate(node=>({height:node.getBoundingClientRect().height,available:document.querySelector('#journal').clientHeight}));
 expect(bounds.height).toBeLessThanOrEqual(bounds.available);
 await preview.click();await expect(page.locator('#dialog [data-locale-only="ja"] .dialogue-turn')).toHaveCount(2);
 await expect(page.locator('#dialog [data-locale-only="ja"] .dialogue-words').last()).toContainText('編制');
 await page.locator('#dialog-language').selectOption('zh-Hant');await expect(page.locator('#dialog-title')).toHaveText('軍情對白',{useInnerText:true});
 await expect(page.locator('#dialog [data-locale-only="zh-Hant"] .dialogue-words').last()).toContainText('編兵');
 await historyScreenshot(page,testInfo,'dialogue-command-expanded',{fullPage:false});
 expect(await read()).toEqual(after);await closeDialog(page);
 expect(errors.get(page)).toEqual([]);
});

test.describe('first-session assistance',()=>{
 test.use({locale:'ja-JP'});
 test('initial language, compact previews and optional three-turn guidance preserve real commands',async({page},testInfo)=>{
  await opening(page);await expect(page.locator('html')).toHaveAttribute('lang','ja');
  const boot=await page.evaluate(async()=>{const r=await fetch(new URL('runtime/engine-manifest.json',location.href));return (await r.json()).previews;});
  // The catalog adds opening ownership and garrison data to this bundle.
  expect(boot.encoding).toBe('gzip');expect(boot.bytes).toBeLessThan(3*1024*1024+32*1024);
  await expect(page.locator('#scenario')).toHaveValue('mainland184-02');await page.locator('input[name=faction][value=han]').check();await page.locator('#begin').click();await waitIdle(page);await tacticalDismiss(page);
  const raw=()=>tacticalSave(page);
  const before=await raw();await expect(page.locator('#tutorial-start')).toBeVisible();
  const invitation=page.locator('#tutorial-start');
  const assertInvitationTarget=async()=>{
   await invitation.scrollIntoViewIfNeeded();await expect(invitation).toBeInViewport();
   const hit=await invitation.evaluate(node=>{const r=node.getBoundingClientRect(),target=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {reachable:target===node||node.contains(target),width:r.width,height:r.height};});
   expect(hit.reachable,'The guide midpoint must receive its own pointer event, including below sticky controls').toBe(true);expect(hit.width).toBeGreaterThanOrEqual(44);expect(hit.height).toBeGreaterThanOrEqual(44);
  };
  if(testInfo.project.name==='touch-chromium'){
   for(const width of [1001,1000,390]){
    await page.setViewportSize({width,height:844});
    await expect.poll(()=>invitation.evaluate(node=>!!node.closest('.mobile-inspector-bar'))).toBe(width<=1000);
    await assertInvitationTarget();
   }
   await page.locator('#inspector-toggle').click();await expect(page.locator('#inspector-toggle')).toHaveAttribute('aria-expanded','false');
   await assertInvitationTarget();
  }else await assertInvitationTarget();
  expect(await raw()).toEqual(before,'Moving the invitation across the compact boundary is presentation-only');
  await page.screenshot({path:testInfo.outputPath('guide-invitation.png'),fullPage:false});
  await invitation.click();await expect(page.locator('#tutorial-title')).toHaveText('最初の3旬・操作ガイド');
  if(testInfo.project.name==='touch-chromium')await expect(page.locator('#inspector-toggle')).toHaveAttribute('aria-expanded','true');
  await page.locator('#city-jump').selectOption('henan');await expect(page.locator('#game-tutorial')).toContainText('兵の編制を確定する');expect(await raw()).toEqual(before);
  await page.locator('#tutorial-focus').click();expect(['allocate','city-command-tab-army']).toContain(await page.evaluate(()=>document.activeElement?.id));expect(await raw()).toEqual(before);
  await openAllocation(page);const input=page.locator('#allocation-troops'),oldAmount=Number(await input.inputValue()),maximum=Number(await input.getAttribute('max')),amount=String(oldAmount<maximum?oldAmount+1:Math.max(0,oldAmount-1));await input.fill(amount);await page.locator('#confirm-allocation').click();await waitIdle(page);await expect(page.locator('#allocation-troops')).toHaveValue(amount);await closeDialog(page);await waitIdle(page);
  await expect(page.locator('#game-tutorial')).toContainText('勢力の内政担当を確認する');
  await page.locator('#tutorial-focus').click();await page.locator('#faction-domestic').click();
  const officers=await page.locator('#office-civil option').evaluateAll(rows=>rows.map(row=>row.value).filter(value=>/^(?:[0-9]+|clerk-[0-9]+)$/.test(value)));expect(officers.length).toBeGreaterThan(1);
  await expect(page.locator('#office-civil')).toHaveValue('auto');await expect(page.locator('#office-military')).toHaveValue('auto');
  await page.locator('#save-domestic').click();await waitIdle(page);if(await page.locator('#dialog').isVisible())await closeDialog(page);await tacticalDismiss(page);
  await expect(page.locator('#game-tutorial')).toContainText('行軍の見積りを確認する');const quotedBefore=await raw();
  await clickCityCommand(page,'depart');const destination=await page.locator('#world-map .city-hit.action-target').first().getAttribute('data-city');await page.locator('#city-jump').selectOption(destination);
  await page.locator('#continue-map-departure').click();
  await page.locator('input[name=depart-officer]:enabled').first().check();await page.locator('#review-departure').click();await expect(page.locator('#departure-estimate')).not.toBeEmpty();await expect(page.locator('#game-tutorial')).toContainText('最初の3旬を進める');expect(await raw()).toEqual(quotedBefore);await closeDialog(page);
  await page.locator('#tutorial-end').click();await expect(page.locator('#game-tutorial')).toHaveCount(0);expect(await raw()).toEqual(quotedBefore);
  await page.locator('#utility-menu summary').click();await page.locator('#tutorial').click();await expect(page.locator('#game-tutorial')).toBeVisible();expect(await raw()).toEqual(quotedBefore);
  const menu=page.locator('#utility-menu');if(await menu.getAttribute('open')===null)await menu.locator('summary').click();await page.locator('#language').selectOption('zh-Hant');await menu.locator('summary').click();await expect(page.locator('#tutorial-title')).toHaveText('最初三旬操作指引');expect(await raw()).toEqual(quotedBefore);
  await page.screenshot({path:testInfo.outputPath('three-turn-guide.png'),fullPage:false});
  await page.reload();await enterScenarioMenu(page);await expect(page.locator('html')).toHaveAttribute('lang','zh-Hant');await expect(page.locator('#game-tutorial')).toHaveCount(0);
  expect(errors.get(page)).toEqual([]);
 });
});

test('original development commands keep pure quotes, real costs and portable saves while sorties quote separate battle grain',async({page},testInfo)=>{
 await opening(page);await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=shu]').check();await page.locator('#begin').click();
 await expect(page.locator('#end-turn')).toBeEnabled();await waitIdle(page);await dismissHistoryOpening(page);
 await page.locator('#city-jump').selectOption('shujun');
 await tacticalControl(page,'city-command-tab-city');await page.locator('#city-development').click();
 await expect(page.locator('#development-governor-bonus')).toContainText('+21%');
 await closeDialog(page);
 await clickCityCommand(page,'city-treasury');
 await page.locator('#treasury-governor').selectOption('439');
 await page.locator('#treasury-set-governor').click();await waitIdle(page);
 await expect(page.locator('[data-treasury-dialog]')).toBeVisible();
 await closeDialog(page);await tacticalDismiss(page);
 await tacticalControl(page,'city-command-tab-city');await page.locator('#city-development').click();
 const initial=await tacticalRead(page,'development');
 const id=await page.locator('[data-development-dialog] [data-city-development]').getAttribute('data-city-development');
 expect(initial.view.catalog.city_development.cities[id].population).toBeGreaterThan(0);
 await expect(page.locator('[data-development-dialog] .development-stats dd').nth(2)).toHaveText(String(initial.view.catalog.city_development.cities[id].population));
 await expect(page.locator('#development-quote')).toContainText(/18.?26/);
 await expect(page.locator('#development-governor-bonus')).toHaveText('太守加成 +21%');
 await page.locator('#dialog-language').selectOption('ja');await expect(page.locator('#dialog-title')).toContainText('都市の開発');
 await expect(page.locator('#development-governor-bonus')).toHaveText('太守補正 +21%');
 expect(await tacticalSave(page)).toEqual(initial.save,'Language and quote inspection do not change saved data or RNG');
 await closeDialog(page);expect(await tacticalSave(page)).toEqual(initial.save,'Cancelling a development spends nothing');
 // The active city-revenue rules replace direct industry development with production and sales.
 expect(initial.save.state.extension.city_revenue).toBeTruthy();
 for(const [kind,field] of [['develop_land','land'],['develop_population','population']]){
  await page.locator('#city-development').click();
  await expect(page.locator('#development-kind option[value=develop_industry]')).toHaveCount(0);
  await page.locator('#development-kind').selectOption(kind);
  const before=await tacticalRead(page,'development'),actor=await page.locator('#development-actor').inputValue(),offer=before.view.catalog.city_development.cities[id].actor_quotes[actor][kind];
  const gainRange=offer.gain_min===offer.gain_max?String(offer.gain_min):`${offer.gain_min}–${offer.gain_max}`;
  await expect(page.locator('#development-gain')).toHaveText(`補正後の上昇量 ${gainRange}${field==='population'?'人':''}`);
  if(field==='population')await page.locator('#dialog').screenshot({path:testInfo.outputPath('governor-population-preview.png')});
  await page.locator('#development-confirm').click();await waitIdle(page);
  await expect(page.locator('[data-development-dialog]')).toBeVisible();
  const after=await tacticalSave(page),old=before.save.state,next=after.state;
  expect(next.cities[id].gold).toBeLessThanOrEqual(old.cities[id].gold-offer.gold_min);
  expect(next.cities[id].gold).toBeGreaterThanOrEqual(old.cities[id].gold-offer.gold_max);
  const growth=next.extension.city_development.cities[id][field]-old.extension.city_development.cities[id][field];
  expect(growth).toBeGreaterThanOrEqual(offer.gain_min);expect(growth).toBeLessThanOrEqual(offer.gain_max);
  expect(next.rng.draws-old.rng.draws).toBe(2);
  await closeDialog(page);await tacticalDismiss(page);
 }
 await page.locator('#city-information').click();await expect(page.locator('#dialog [data-city-development]:visible')).toBeVisible();await closeDialog(page);
 // Save/load through ordinary controls retains the independent city ledger.
 const saved=await tacticalSave(page);await page.locator('#load').click();await page.locator('#save-file').setInputFiles({name:'development-save.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(saved))});
 await waitIdle(page);expect((await tacticalSave(page)).state.extension.city_development).toEqual(saved.state.extension.city_development);
 await tacticalDismiss(page);
 const departureCity=await page.locator('#city-jump').inputValue();
 await tacticalControl(page,'city-command-tab-army');await page.locator('#depart').click();
 await page.locator('#world-map .city-hit.action-target').first().press('Enter');
 await page.locator('#continue-map-departure').click();
 await page.locator('input[name=depart-officer]:enabled').first().check();await page.locator('#review-departure').click();
 const budget=page.locator('#departure-battle-grain');
 // The routing worker fills the value and max in the same quote callback.
 // Wait for that quote before recording the light-load limit.
 await expect(budget).toHaveAttribute('max',/^[1-9]\d*$/);
 const maximum=Number(await budget.getAttribute('max'));
 expect(Number(await budget.inputValue())).toBeGreaterThan(0);await expect(page.locator('#departure-battle-budget')).toContainText(/戦闘用|戰鬥備糧/,{useInnerText:true});
 // A full load slows the column. The revised march ration comes out of the same city stock.
 await budget.fill('999999999');
 await expect.poll(async()=>Number(await budget.getAttribute('max'))).toBeLessThan(maximum);
 const fullLoad=Number(await budget.getAttribute('max'));
 expect(fullLoad).toBeGreaterThan(0);
 await expect(budget).toHaveValue(String(fullLoad));
 await expect(page.locator('#departure-battle-budget')).toContainText(`積載 ${saved.state.cities[departureCity].grain}`);
 await budget.fill('-1');await expect(budget).toHaveValue('0');
 await expect(budget).toHaveAttribute('max',String(maximum));
 await page.locator('#departure-battle-grain-max').click();await expect(budget).toHaveValue(String(fullLoad));
 await historyScreenshot(page,testInfo,'separate-battle-grain-budget',{fullPage:false});
 await closeDialog(page);expect(await tacticalSave(page)).toEqual(saved,'An edited but cancelled grain draft spends nothing');
 expect(errors.get(page)).toEqual([]);
 await historyScreenshot(page,testInfo,'development-ledger-and-city-controls',{fullPage:false});
});

test('road relief starts in full mode and settles a real aid delivery and return',async({page},testInfo)=>{
 const touch=testInfo.project.name==='touch-chromium';
 await opening(page);
 await expect(page.locator('#setup-experiments')).toHaveCount(0);
 const fixture=execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import json, sys
sys.path[:0]=['source','tests']
from test_remake_transport_safety import start
game, target=start('convoy',weather=23,version=3053)
print(json.dumps(game.export_save(compact=True),ensure_ascii=False))
`],{cwd:new URL('../',import.meta.url),maxBuffer:32*1024*1024,timeout:30_000});
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'road-relief.tk2.json',mimeType:'application/json',buffer:fixture});
 await waitIdle(page);await tacticalDismiss(page);
 const entry=page.locator('#open-road-safety');
 const panel=page.locator('[data-road-safety]');
 const activate=async target=>{
  await target.scrollIntoViewIfNeeded();
  if(touch)await target.tap();else await target.click();
 };
 await activate(entry);await expect(panel).toBeVisible();
 await page.locator('#dialog-language').selectOption(touch?'ja':'zh-Hant');
 await expect(page.locator('#dialog-title')).toHaveText(touch?'補給路の安全 V3.0.5.3':'糧道安全 V3.0.5.3',{useInnerText:true});
 await expect(panel.locator('[data-road-offer]').first()).toContainText(
  touch?'道路の中間地点で合流':'在道路中點會合',{useInnerText:true});
 const before=await tacticalSave(page);
 await activate(panel.locator('[data-road-relief]').first());
 await expect(panel.locator('[data-road-mission]')).toContainText(touch?'合流地点へ移動中':'前往會合點',{useInnerText:true});
 const sent=await tacticalSave(page);
 expect(sent.state.extension.route_safety_rules_version).toBe(3053);
 const duty=sent.state.extension.route_safety.missions['1'];
 expect(duty.created).toBe((sent.state.turn-1)*10);
 expect(duty.received).toBe(0);
 const donorBefore=before.state.cities[duty.source].grain;
 expect(sent.state.cities[duty.source].grain).toBeLessThan(donorBefore);
 await historyScreenshot(page,testInfo,'road-relief-dispatched');
 await activate(page.locator('#dialog [data-cancel]'));
 await tacticalDismiss(page);
 const controls={city:'end-turn',ai:'run-ai',arrivals:'process-arrivals',result:'settle'};
 let strategySteps=0;
 for(let step=0;step<72&&strategySteps<12;step++){
  const {state}=await tacticalSave(page);
  if(state.extension.route_safety.history.some(task=>task.id===duty.id))break;
  if(state.phase==='battle'){
   await withdrawTacticalPhase(page,state.battle);
  }else{
   expect(controls[state.phase], 'Unexpected campaign phase ' + state.phase).toBeTruthy();
   await tacticalControl(page,controls[state.phase]);
   if(state.phase!=='result')strategySteps++;
   await waitIdle(page);await tacticalDismiss(page);
  }
 }
 await activate(entry);
 await expect(panel.locator('[data-road-received]')).toHaveText(/^[1-9]\d*$/);
 await expect(panel.locator('[data-road-mission]')).toContainText(touch?'救援隊を受入済み':'援糧隊已接收',{useInnerText:true});
 await expect(panel.locator('[data-escort-status="escort_cooling"]')).toBeVisible();
 const final=await tacticalSave(page);
 const receipt=final.state.extension.route_safety.history[0].returned;
 expect(receipt.city).toBe(duty.source);
 expect(receipt.physical_tick).toBeLessThan(receipt.tick);
 expect(receipt.officers).toEqual([580]);
 expect(final.state.extension.logistics.receipts['580']).toBeGreaterThan(final.state.turn);
 await historyScreenshot(page,testInfo,'road-relief-returned');
 expect(errors.get(page)).toEqual([]);
});

test('wharf facilities default to current routing and dispatch a real river relay in both languages',async({page},testInfo)=>{
 await opening(page);
 await expect(page.locator('[data-map-wharf]')).toHaveCount(0);
 await page.locator('#scenario').selectOption('mainland227-02');
 await page.locator('input[name=faction][value=shu]').check();
 await expect(page.locator('#seed')).toHaveValue('2026');
 await page.locator('#begin').click();
 await waitIdle(page);await dismissHistoryOpening(page);
 await expect(page.locator('[data-map-wharf]')).toHaveCount(6,{timeout:90_000});
 const original=await tacticalSave(page);
 assertCurrentRules(original);
 // Keyboard interaction uses the same map marker on desktop and touch layouts.
 await page.locator('[data-map-wharf="wharf-fuling"]').press('Enter');
 const panel=page.locator('#dialog [data-infrastructure]');
 await expect(panel).toBeVisible();
 await expect(panel).toContainText('實存糧／倉容');
 await page.locator('#wharf-route').selectOption('0');
 await page.locator('#wharf-amount').fill('1000');
 await page.locator('#wharf-second').fill('1500');
 await panel.locator('button[type=submit]').click();
 await expect(panel.locator('[data-wharf-dispatch]')).toBeEnabled();
 await expect(panel.locator('[data-wharf-preview-mode="river"]')).not.toHaveCount(0);
 await expect(panel.locator('[data-wharf-preview-mode="land"]')).toHaveCount(2);
 const wharfInk=await panel.locator('.wharf-route-preview').evaluate(svg=>{
  const lane=svg.querySelector('[data-wharf-preview-mode="river"]');
  const ends=[lane.getPointAtLength(0),lane.getPointAtLength(lane.getTotalLength())];
  const bounds=svg.getBBox(),box=svg.viewBox.baseVal;
  // A through service can borrow stretches drawn by other services in
  // either direction. Check every surveyed edge, including the shared ones.
  const edges=path=>{
   const d=path.getAttribute('d');
   if(!/^M[-.0-9]+ [-.0-9]+(?:L[-.0-9]+ [-.0-9]+)+$/.test(d))throw Error('Unexpected GIS river path '+d.slice(0,80));
   const points=d.slice(1).split('L'),out=[];
   for(let i=1;i<points.length;i++){
    const a=points[i-1],b=points[i];
    if(a!==b)out.push(a<b?a+'>'+b:b+'>'+a);
   }
   return out;
  };
  const visible=new Map();
  for(const path of document.querySelectorAll('#world-map .river-lane')){
   for(const edge of edges(path))visible.set(edge,(visible.get(edge)||0)+1);
  }
  const preview=edges(lane);
  return {onMap:preview.length>0,missing:preview.filter(e=>!visible.has(e)),duplicates:preview.filter(e=>visible.get(e)>1),
   inside:bounds.x>box.x&&bounds.y>box.y&&bounds.x+bounds.width<box.x+box.width&&bounds.y+bounds.height<box.y+box.height,
   ports:[...svg.querySelectorAll('circle')].filter(p=>ends.some(q=>Math.hypot(q.x-p.cx.baseVal.value,q.y-p.cy.baseVal.value)<.01)).length};
 });
 expect(wharfInk).toEqual({onMap:true,missing:[],duplicates:[],inside:true,ports:2});
 await page.locator('#dialog').screenshot({path:testInfo.outputPath('wharf-zh-Hant.png')});
 await page.locator('#dialog-language').selectOption('ja');
 await expect(panel).toContainText('最終受取見込み');
 await expect(panel.locator('[data-wharf-comparison]')).toContainText('当初期限まで');
 await expect(panel.locator('[data-wharf-comparison]')).toContainText('直送を推奨');
 const before=await tacticalSave(page);
 expect(before).toEqual(original);
 expect(await page.locator('#dialog').evaluate(el=>el.scrollWidth<=el.clientWidth+3)).toBe(true);
 await page.locator('#dialog').screenshot({path:testInfo.outputPath('wharf-ja.png')});
 await panel.locator('[data-wharf-dispatch]').click();
 await expect(panel.locator('[data-wharf-job="1"]')).toBeVisible({timeout:90_000});
 const sent=await tacticalSave(page);
 const row=sent.state.extension.transport_infrastructure.jobs['1'];
 expect(row.balances.cargo).toBe(2500);
 expect(row.balances.bank0).toBe(0);
 expect(row.balances.delivery).toBe(0);
 expect(sent.state.cities.fuling.grain).toBe(before.state.cities.fuling.grain-row.balances.input);
 expect(sent.state.extension.command_books.factions.shu.used).toBe(before.state.extension.command_books.factions.shu.used+1);
 expect(sent.state.rng).toEqual(before.state.rng);
 await closeDialog(page);
 await page.locator('#main-menu').click();
 await expect(page.locator('#setup-experiments')).toHaveCount(0);
 await expect(page.locator('#inspector')).not.toContainText(/実験ルール|實驗規則/);
 await page.locator('#cancel-setup').click();
 expect(await tacticalSave(page)).toEqual(sent);
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.14 and Map 2.4 track residents and confirm epidemic orders',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_historical_disasters import campaign
for version, turn in ((15,13),(16,19),(17,22)):
    case=campaign('217-07',version=version)
    case.at(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const [buffer,expanded,severe]=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),timeout:90000,maxBuffer:6*1024*1024
 }).toString().trim().split('\n').map(line=>Buffer.from(line));
 await opening(page);
 await page.locator('#scenario').selectOption('mainland217-07');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitIdle(page);
 if(await page.locator('#event-dialog').isVisible())await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'epidemic.json',mimeType:'application/json',buffer});
 await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
 const before=await tacticalSave(page),index=page.locator('#topic-index'),list=page.locator('#map-topic-list');
 const row=list.locator('[data-locate=wei]');
 await page.locator('#map-topics [data-topic=people]').click();
 await expect(page.locator('#people-marks [data-people-city=wei] [data-epidemic]')).toHaveAttribute('data-epidemic','3');
 await index.click();
 await list.locator('[data-people-filter=epidemic]').click();
 await expect(list.locator('[data-locate]')).toHaveCount(7);
 await list.locator('#people-owner').selectOption('wei');
 await expect(row.locator('b')).toHaveText(before.state.extension.city_development.cities.wei.population.toLocaleString('en-US'));
 await list.locator('[data-people-metric=density]').click();
 await expect(row.locator('b')).toHaveText(/^[0-9,.]+ 人\/km²$/);
 await expect(row.locator('.people-meter')).toBeVisible();
 await expect(page.locator('#people-marks .people-column')).toHaveCount(7);
 await expect(row).toContainText('潛伏');
 await expect(row).toContainText('11 / 12');
 expect(await list.evaluate(el=>el.scrollWidth<=el.clientWidth&&el.getBoundingClientRect().bottom<=innerHeight)).toBe(true);
 await historyScreenshot(page,testInfo,'people-view',{fullPage:false});
 await row.click();await expect(list).toBeHidden();
 await expect(page.locator('#world-map')).toHaveAttribute('data-zoom','3');
 await expect(page.locator('#people-marks [data-people-city]')).toHaveCount(7);
 await expect(page.locator('#people-key')).toContainText('密度');
 await historyScreenshot(page,testInfo,'people-map',{fullPage:false});
 await page.removeLocatorHandler(page.locator('#order-confirm-dialog[open]'));
 const care=list.locator('[data-people-action=care][data-city-key=wei]');
 await index.click();await care.click();
 await expect(page.locator('#order-confirm-message')).toContainText('60');
 await page.locator('#order-confirm-cancel').click();
 expect(await tacticalSave(page)).toEqual(before);
 await index.click();await care.click();
 await page.locator('#order-confirm-accept').click();await waitIdle(page);
 const after=await tacticalSave(page);
 expect(after.state.cities.wei.gold).toBe(before.state.cities.wei.gold-60);
 expect(after.state.extension.command_books.factions.wei.used).toBe(before.state.extension.command_books.factions.wei.used+1);
 expect(after.state.extension.road_disasters.epidemics.wei.care).toBe(before.state.turn+3);
 await index.click();await expect(row).toContainText('救治 3旬');await expect(care).toHaveCount(0);
 await page.keyboard.press('Escape');
 // Compare the V15 save above with the third regional wave in V16.
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'regional.json',mimeType:'application/json',buffer:expanded});
 await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
 const regional=await tacticalSave(page);
 expect(regional.state.extension.road_disasters.version).toBe(16);
 await page.locator('#map-topics [data-topic=people]').click();
 await index.click();
 await list.locator('[data-people-filter=epidemic]').click();
 await expect(list.locator('[data-locate]')).toHaveCount(34);
 await expect(row).toContainText(/高峰.*125,800 人 × 2\.2%/);
 await expect(list.locator('[data-locate=henan]')).toContainText(/擴散.*× 1%/);
 await expect(list.locator('[data-locate=hefei]')).toContainText(/潛伏.*× 0\.2%/);
 await expect(list.locator('[data-locate=jingzhao]')).toContainText('建安大疫');
 await expect(list.locator('[data-locate=xiangyang]')).toContainText('建安大疫');
 expect(await list.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await historyScreenshot(page,testInfo,'jianan-regions',{fullPage:false});
 await page.keyboard.press('Escape');
 if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
 await page.locator('#map-layers').click();
 const reports=page.locator('#map-disasters');
 await reports.locator('[data-report=hefei]').click();
 const wave=reports.locator('[data-chronicle=jianan]');
 await expect(wave).toContainText('218年1月');
 await expect(wave).toContainText('3 / 3');
 expect(await tacticalSave(page)).toEqual(regional);
 await page.keyboard.press('Escape');
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'severe.json',mimeType:'application/json',buffer:severe});
 await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
 const loaded=await tacticalSave(page);
 expect(loaded.state.extension.road_disasters.version).toBe(17);
 await page.locator('#map-topics [data-topic=people]').click();
 await index.click();
 await list.locator('[data-people-filter=epidemic]').click();
 await expect(row).toContainText(/Lv\.4 高峰.*18 旬.*3\.30733%/);
 await expect(row).toContainText('無干預全程疫損 32,700 · 防疫挽救 0');
 await expect(row).toContainText('產糧 −40% · 商收 −30% · 士氣 −20 · 訓練度 57');
 expect(await list.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 expect(await tacticalSave(page)).toEqual(loaded);
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.13 shows displaced households in transit and after reception',async({page},testInfo)=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_historical_disasters import campaign
case=campaign('208-10','wei',version=14)
case.open(2,14,'wei')
for turn in (2,3):
    case.at(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 await opening(page);
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitIdle(page);
 if(await page.locator('#event-dialog').isVisible())await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 const modal=page.locator('#map-disasters');
 for(const [i,data] of saves.entries()){
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'migration.json',mimeType:'application/json',buffer:Buffer.from(data)});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(14);
  const snapshot=await tacticalSave(page);
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
  await page.locator('#map-layers').click();
  if(i===0){
   await modal.locator('[data-report=hepu]').click();
   await expect(modal.locator('[data-refugee-target=cangwu]')).toContainText('200');
   await expect(modal).toContainText('天災撤離');
   await historyScreenshot(page,testInfo,'refugees-in-transit',{fullPage:false});
  }else{
   await expect(modal.locator('[data-migration]').filter({hasText:'200'}).first()).toBeVisible();
   expect(snapshot.state.extension.road_disasters.recovery.hepu.moved.cangwu).toBe(200);
  }
  await page.keyboard.press('Escape');await expect(modal).toBeHidden();
  await page.locator('#map-topics [data-topic=people]').click();
  const flow=page.locator('#people-flows [data-from=hepu][data-to=cangwu]');
  await expect(flow).toHaveAttribute('data-flow',i===0?'transit':'arrived');
  await page.locator('#topic-index').click();
  const list=page.locator('#map-topic-list');
  await list.locator('[data-people-filter=flow]').click();
  for(const id of ['hepu','cangwu'])await expect(list.locator('[data-locate='+id+'] [data-flow]').first()).toContainText('200');
  await page.keyboard.press('Escape');
  expect(await tacticalSave(page)).toEqual(snapshot);
 }
 expect(errors.get(page)).toEqual([]);
});

test('Disaster 1.12 links a typhoon to next-month flooding and shows Chibi attrition',async({page})=>{
 const script=`import json,sys
sys.path.insert(0,'tests')
from test_remake_historical_disasters import campaign
case=campaign('208-10','wei',version=13)
case.open(2,13,'wei')
for turn in (4,7):
    case.at(turn)
    print(json.dumps(case.session.export_save(compact=True),ensure_ascii=False,separators=(',',':')))`;
 const saves=execFileSync(process.env.PYTHON||'python3',['-B','-c',script],{
  cwd:new URL('../',import.meta.url),encoding:'utf8',timeout:60000,maxBuffer:4*1024*1024
 }).trim().split('\n');
 await opening(page);
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitIdle(page);
 if(await page.locator('#event-dialog').isVisible())await dismissHistoryOpening(page);
 assertCurrentRules(await tacticalSave(page));
 const modal=page.locator('#map-disasters');
 async function loadTurn(i){
  await page.locator('#load').click();
  await page.locator('#save-file').setInputFiles({name:'weather.json',mimeType:'application/json',buffer:Buffer.from(saves[i])});
  await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
  expect((await tacticalSave(page)).state.extension.road_disasters.version).toBe(13);
  if(await page.locator('#map-road-key').isHidden())await page.locator('#map-roads').click();
 }
 await loadTurn(0);
 await expect(page.locator('[data-footprint=yizhou] [data-impact=flood]')).toBeVisible();
 await expect(page.locator('[data-footprint=yizhou] [data-impact=typhoon]')).toHaveCount(0);
 const snapshot=await tacticalSave(page);
 for(const [locale,cause,carry] of [['zh-Hant','颱風','上月災損'],['ja','台風','前月の被害']]){
  if(locale==='ja'){
   await page.locator('#utility-menu summary').click();
   await page.locator('#language').selectOption(locale);
  }
  await page.locator('#map-layers').click();
  await modal.locator('[data-report=yizhou]').click();
  await expect(modal.locator('[data-weather-cause=typhoon]')).toContainText(cause);
  await expect(modal.locator('[data-crop-total="13"]')).toContainText(carry+' 5%');
  await expect(modal.locator('[data-weather=flood]')).toContainText('8%');
  await expect(modal.locator('[data-weather-report] img')).toHaveAttribute('src',/flood[.]webp$/);
  await modal.locator('[data-locate]').click();
  expect(await tacticalSave(page)).toEqual(snapshot);
 }
 await loadTurn(1);
 await page.locator('#map-layers').click();
 await modal.locator('[data-report=nanjun]').click();
 await expect(modal.locator('[data-chronicle=chibi]')).toContainText('25%');
 await modal.locator('[data-locate]').click();
 expect(errors.get(page)).toEqual([]);
});

test('Map 2.3 grain stocks, monthly bills, reserve days and disaster losses follow the current city',async({page},testInfo)=>{
 const read=()=>page.evaluate(async()=>{
  const response=await fetch('/api/state');
  if(!response.ok)throw Error('Missing city accounts');
  const value=await response.json();
  return (value.view||value).catalog;
 });
 const num=n=>n.toLocaleString('en-US');
 const warnings=[];
 page.on('console',message=>{if(message.type()==='warning')warnings.push(message.text());});
 await opening(page);
 await expect(page).toHaveTitle('三國·大陸戰役');
 expect(new URL(page.url()).pathname).toBe('/Three-Kingdoms2-King-mainland/');
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();await waitIdle(page);
 if(await page.locator('#event-dialog').isVisible())await dismissHistoryOpening(page);
 const original=await tacticalSave(page),catalog=await read();
 const city='nanjun',base=original.state.cities[city],balance=catalog.city_grain_balance[city];
 const net=catalog.city_agriculture[city].net_grain,days=Math.floor(30*base.grain/(balance.production-net));
 const grain=page.locator('#map-topics [data-topic=grain]'),key=page.locator('#grain-key');
 const index=page.locator('#topic-index'),list=page.locator('#map-topic-list');
 const metric=id=>list.locator('[data-grain-metric='+id+']'),filter=id=>list.locator('[data-grain-filter='+id+']');
 const locator=id=>list.locator('[data-locate='+id+']'),row=locator(city);
 const map=page.locator('#world-map');
 await page.locator('#city-jump').selectOption(city);
 await page.locator('#region').click();
 const viewBox=await map.getAttribute('viewBox');
 await grain.click();
 await expect(key).toBeVisible();
 await expect(map.locator('[data-grain-city=nanjun]')).toHaveCount(1);
 await index.click();await expect(row.locator('b')).toHaveText(num(base.grain));
 await expect(row).toContainText(num(catalog.facilities.cities[city].granary.capacity));
 await list.locator('#grain-owner').selectOption('wei');
 await expect(locator('jiangxia')).toHaveCount(0);
 await metric('production').click();await expect(row.locator('b')).toHaveText(num(balance.production));
 await metric('days').click();await expect(row.locator('b')).toHaveText(num(days));
 await filter('low').click();await expect(row).toHaveCount(days<90?1:0);
 await filter('loss').click();await metric('net').click();
 expect(net).toBeLessThan(0);await expect(row.locator('b')).toHaveText(num(net));
 expect(await list.evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBe(true);
 await historyScreenshot(page,testInfo,'grain-budget',{fullPage:false});
 await page.keyboard.press('Escape');await expect(list).toBeHidden();
 await expect(map).toHaveAttribute('viewBox',viewBox);
 await expect(map.locator('[data-city-label=nanjun]')).toContainText(num(net));
 expect(await tacticalSave(page)).toEqual(original);
 await page.locator('#map-fullscreen').click();
 await expect(key).toBeInViewport({ratio:1});
 const collisions=await map.evaluate(svg=>{
  const docks=Array.from(svg.querySelectorAll('[data-map-wharf]'),n=>n.getBoundingClientRect());
  return [...svg.querySelectorAll('[data-city-label]')].filter(n=>{
   const a=n.getBoundingClientRect();
   return docks.some(b=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top);
  }).map(n=>n.dataset.cityLabel);
 });
 expect(collisions).toEqual([]);
 await historyScreenshot(page,testInfo,'grain-map',{fullPage:false});
 await index.click();await metric('stock').click();await filter('all').click();await row.click();
 await expect(page.locator('#city-jump')).toHaveValue(city);
 await page.locator('#map-tray [data-map-panel=exit]').click();
 expect(await tacticalSave(page)).toEqual(original);
 // Buy one batch through the real facility command. The selected topic must
 // follow that revision even though the clock and camera have not advanced.
 const market=Object.keys(catalog.facilities.cities).find(id=>{
  const f=catalog.facilities.cities[id];
  return f.owner==='wei'&&f.can_act&&f.trade.buy.max_batches>0;
 });
 expect(market).toBeTruthy();
 await page.locator('#city-jump').selectOption(market);
 await clickCityCommand(page,'city-facilities');await page.locator('#facility-tab-market').click();
 await page.locator('#facility-trade-batches').fill('1');
 await page.locator('#facility-trade').click();await waitIdle(page);
 const changed=await tacticalSave(page);
 expect(changed.state.turn).toBe(original.state.turn);
 const stock=changed.state.cities[market].grain;
 expect(stock).toBe(original.state.cities[market].grain+catalog.facilities.cities[market].trade.buy.batch_grain);
 await closeDialog(page);await dismissHistoryOpening(page);
 await index.click();await expect(locator(market).locator('b')).toHaveText(num(stock));
 await list.locator('[data-dismiss]').click();
 const save=execFileSync(process.env.PYTHON||'python3',['-B','-c',`import json,sys
sys.path.insert(0,'tests')
from test_remake_historical_disasters import campaign
case=campaign('208-10',version=13)
case.open(2,13,'wei')
case.at(4)
print(json.dumps(case.session.export_save(compact=True)))`],{
  cwd:new URL('../',import.meta.url),timeout:60000,maxBuffer:4*1024*1024
 });
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'grain.json',mimeType:'application/json',buffer:save});
 await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
 await expect(page.locator('#stage')).toHaveAttribute('data-topic','realm');
 await expect(key).toBeHidden();
 await page.locator('#utility-menu summary').click();await page.locator('#language').selectOption('ja');
 await grain.click();await index.click();
 await expect(list.locator('h2')).toHaveText('食糧と輸送');
 await expect(list.locator('#grain-owner')).toHaveValue('');
 await filter('crop').click();await expect(locator('yizhou')).toContainText('減収 13%（前月分 5%）');
 await expect(map.locator('[data-grain-city=yizhou] .grain-scar')).toHaveCount(1);
 await locator('yizhou').click();await expect(page.locator('#city-jump')).toHaveValue('yizhou');
 await expect(page.locator('nextjs-portal,vite-error-overlay')).toHaveCount(0);
 expect(errors.get(page)).toEqual([]);
 console.log('Map 2.3',testInfo.project.name,{net,days,market,stock,warnings});
});

test('World campaign toggles districts, includes foreign routes and restores the expanded save',async({page},testInfo)=>{
 await opening(page);
 await page.locator('#scenario').selectOption('mainland208-10');
 const seats=page.locator('#world-map .city-hit'),toggle=page.locator('#full-world');
 await expect(toggle).not.toBeChecked();
 await expect(seats).toHaveCount(142);
 await page.locator('input[name=faction][value=wei]').check();
 await toggle.check();
 await expect(seats).toHaveCount(219);
 const search=page.locator('#faction-search');
 await search.fill('no_such_realm');
 await expect(page.locator('#begin')).toBeDisabled();
 await search.fill('扶余');
 await expect(page.locator('input[value=realm_buyeo]')).toBeChecked();
 const ruler=page.locator('#setup-summary [data-portrait-person="world-buyeo-chief"] img');
 await ruler.scrollIntoViewIfNeeded();
 await expect(ruler).toHaveCSS('object-fit','cover');
 await expect.poll(()=>ruler.evaluate(image=>image.complete&&image.naturalWidth===1080&&image.naturalHeight===1080)).toBe(true);
 expect(new URL(await ruler.getAttribute('src'),page.url()).pathname).toMatch(/\/assets\/court\/rulers\/world-buyeo-chief\.webp$/);
 await search.fill('鮮卑');
 await expect(page.locator('#begin')).toBeEnabled();
 await expect(page.locator('.faction-choice:visible')).toHaveCount(2);
 await expect(page.locator('input[name=faction][value=realm_zhangbei]')).toBeVisible();
 await page.locator('input[name=faction][value=realm_danhan]').check();
 await expect(page.locator('[data-city="east_xianbei"].city-hit')).toHaveAttribute('data-owner','realm_danhan');
 await search.fill('');
 await page.locator('input[name=faction][value=wei]').check();
 // Square GIS art encodes settlement tiers. The town scale is uniform across all sites.
 const {sizes,scales}=await seats.evaluateAll(nodes=>{
  const widths={},scales=new Set();
  const camera=nodes[0].ownerSVGElement.getScreenCTM().a;
  for(const node of nodes){
   const box=node.querySelector('.city-outline'),tier=node.querySelector('.map-fort')?.dataset.tier;
   const k=GameMapRegistration.iconScale(tier);
   if(Math.abs(box.closest('.fort-pivot').parentNode.getScreenCTM().a/camera-k)>.0001)throw Error('fort scale '+node.dataset.city);
   const wall=node.querySelector('.fort-walls');
   if(wall){
    const pivot=box.closest('.fort-pivot');
    const fit=Number(getComputedStyle(pivot).getPropertyValue('--wall-fit'));
    const rendered=wall.getScreenCTM().a/pivot.getScreenCTM().a;
    if(!(fit>0&&fit<=1&&Math.abs(rendered-fit)<.0001))throw Error('wall fit '+node.dataset.city);
    scales.add(k*fit);
   }
   if(tier)(widths[tier]??=new Set()).add((box.getBoundingClientRect().width/k).toFixed(2));
  }
  const sizes=Object.fromEntries(Object.entries(widths).map(([k,v])=>[k,[...v].map(Number)]));
  return {sizes,scales:[...scales]};
 });
 expect(scales).toEqual([.375]);
 for(const widths of Object.values(sizes))expect(Math.max(...widths)-Math.min(...widths)).toBeLessThan(.02);
 expect(sizes.giant[0]).toBeGreaterThan(sizes.large[0]);expect(sizes.large[0]).toBeGreaterThan(sizes.normal[0]);
 await expect(page.locator('#map-projection')).toBeHidden();
 await expectSurveyRoad(page,'20810','dunhuang','xiyu');
 await expectSurveyRoad(page,'20810','saro','gaya');
 await expectSurveyRoad(page,'20810','merv','sogd');
 for(const id of ['arsacid','kangju','dayuan','khwarazm','sogd']){
  const seat=id==='arsacid'?'merv':id;
  const tier=seat==='merv'?'large':'normal';
  await expect(page.locator('.city-hit[data-city="'+seat+'"] .fort-walls')).toHaveAttribute('href','#town-'+id+'-'+tier);
 }
 await expect(page.locator('input[value=realm_sasan]')).toHaveCount(0);
 for(const [a,b] of [['mathura','ujjain'],['ujjain','paithan'],['paithan','vijayapuri'],['vijayapuri','madurai']])
  await expectSurveyRoad(page,'20810',a,b);
 await expect(page.locator('[data-city="saro"].city-hit')).toHaveAttribute('data-owner','realm_saro');
 await expect(page.locator('[data-coastal-route="gaya-tsushima"]')).toHaveCount(1);
 await page.locator('#map-districts').click();
 await expect(page.locator('path[data-district]')).toHaveCount(219);
 await expect(page.locator('path[data-district="zhouhu"]')).toHaveCount(1);
 await expect(page.locator('path[data-district="xinggu"]')).toHaveAttribute('d',/C/);
 await expect(page.locator('path[data-district-hit="xinggu"]')).toHaveAttribute('d',/^M[^C]+Z$/);
 await page.locator('#city-jump').selectOption('shule');
 await expect(page.locator('#district-name')).toContainText('疏勒');
 await page.screenshot({path:testInfo.outputPath('shule.png')});
 await page.locator('#map-districts').click();
 await toggle.uncheck();
 await expect(seats).toHaveCount(142);
 await toggle.check();
 await expect(page.locator('input[name=faction][value=wei]')).toBeChecked();
 await page.locator('#begin').click();await waitIdle(page);
 if(await page.locator('#event-dialog').isVisible())await dismissHistoryOpening(page);
 await expect(seats).toHaveCount(219);
 const saved=await tacticalSave(page);
 expect(saved.state.cities.yamatai.owner).toBe('realm_yamatai');
 expect(saved.state.cities.zhangbei.owner).toBe('realm_zhangbei');
 expect(saved.state.cities.balkh.owner).toBe('realm_taxila');
 expect(saved.state.cities.ujjain.owner).toBe('realm_ujjain');
 expect(saved.state.cities.merv.owner).toBe('realm_arsacid');
 expect(saved.state.cities.sogd.owner).toBe('realm_sogd');
 expect(saved.state.cities.paithan.owner).toBe('realm_paithan');
 expect(saved.state.cities.vijayapuri.owner).toBe('realm_paithan');
 expect(saved.state.cities.anuradhapura.owner).toBe('realm_anuradhapura');
 expect(saved.state.cities.east_xianbei.owner).toBe(saved.state.cities.danhan.owner);
 await page.locator('#map-topics [data-topic=people]').click();
 await expect(page.locator('[data-people-district=funan]')).toHaveAttribute('data-area',/^[1-9]\d*$/);
 await page.locator('#map-topics [data-topic=disaster]').click();
 await page.locator('#city-jump').selectOption('donglai');
 await page.locator('#region').click();
 for(let i=0;i<3;i++)await page.locator('#map-zoom-in').click();
 await expect(page.locator('#map-zoom')).toHaveText('586%');
 await page.screenshot({path:testInfo.outputPath('coast.png')});
 await page.locator('#city-jump').selectOption('funan');
 await page.locator('#load').click();
 await page.locator('#save-file').setInputFiles({name:'world.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(saved))});
 await expect(page.locator('#dialog')).toBeHidden();await waitIdle(page);
 await expect(seats).toHaveCount(219);
 expect((await tacticalSave(page)).catalog_sha256).toBe(saved.catalog_sha256);
 await tacticalDismiss(page);
 await page.locator('#main-menu').click();
 await expect(toggle).toBeChecked();
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=shi_xie]').check();
 await page.locator('#begin').click();await waitIdle(page);await tacticalDismiss(page);
 await page.locator('#city-jump').selectOption('rinan');
 await clickCityCommand(page,'depart');
 await page.locator('.city-hit.action-target[data-city="linyi"]').press('Enter');
 await page.locator('#continue-map-departure').click();
 await expect(page.locator('#departure-target')).toHaveValue('linyi');
 await page.locator('input[name=depart-officer]:enabled').first().check();
 await page.locator('#review-departure').click();
 await page.locator('#confirm-departure').click();await waitIdle(page);
 const underway=(await tacticalSave(page)).state.extension.travel.marches;
 expect(underway.filter(row=>row.source==='rinan'&&row.target==='linyi')).toHaveLength(1);
 await tacticalDismiss(page);
 await page.locator('#main-menu').click();
 await page.locator('#begin-observation').click();
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','playing');
 await expect(page.locator('#observer-enter')).toBeDisabled();
 await tacticalDismiss(page);await tacticalControl(page,'observer-toggle');
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','paused');
 await waitIdle(page);
 const paused=await tacticalSave(page);
 await page.locator('#observer-faction').selectOption('realm_danhan');
 await page.locator('#observer-enter').click();await waitIdle(page);
 await expect(page.locator('#observer-return')).toBeVisible();
 expect((await tacticalSave(page)).state.player).toBe('realm_danhan');
 await page.locator('#city-jump').selectOption('east_xianbei');
 await expect(page.locator('#observer-return')).toBeVisible();
 await page.locator('#city-jump').selectOption('danhan');
 await expect(page.locator('#observer-return')).toBeVisible();
 await openAllocation(page);
 const returning=(paused.state.extension.battle_reinforcement_returns||[]).filter(r=>r.owner==='realm_danhan');
 const options=await page.locator('#allocation-officer option').evaluateAll(rows=>rows.map(o=>o.value));
 for(const row of returning)for(const id of row.officers)expect(options).not.toContain(String(id));
 const officer=await page.locator('#allocation-officer').inputValue();
 const amount=Number(await page.locator('#allocation-troops').inputValue())+1;
 await setTroops(page,amount);await closeDialog(page);await waitIdle(page);
 const paid=await tacticalSave(page);
 expect(paid.state.officers[officer].troops).toBe(amount);
 await page.locator('#observer-return').click();await waitIdle(page);
 await expect(page.locator('#observer-status')).toHaveAttribute('data-observer-state','paused');
 const returned=await tacticalSave(page);
 expect(returned.state.turn).toBe(paused.state.turn);
 expect(returned.state.player).toBe('observer');
 expect(returned.state.extension.command_books).toEqual(paid.state.extension.command_books);
 await page.locator('#observer-step').click();await waitIdle(page);
 expect((await tacticalSave(page)).state.turn).toBe(paused.state.turn+1);
 expect(errors.get(page)).toEqual([]);
});
