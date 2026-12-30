/* Exercise the actual game, including confirmation, compressed save and replay. */
import {chromium,expect} from '../browser-tests/node_modules/@playwright/test/index.mjs';
import {waitIdle,waitForEnabled} from '../../tests/browser_readiness.mjs';
import {readFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';

const url=process.argv[2] || 'http://127.0.0.1:18367/';
const output='build/civic';
await mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,channel:'chromium'});
async function check(touch){
 const tag=touch?'touch':'desktop';
 const viewport=touch?{width:932,height:430}:{width:1440,height:960};
 const context=await browser.newContext({acceptDownloads:true,serviceWorkers:'block',hasTouch:touch,isMobile:touch,viewport,locale:'zh-TW'});
 const page=await context.newPage(), loc=selector=>page.locator(selector);
 page.setDefaultTimeout(120000);
 const issues=[];
 await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),touch?'ja':'zh-TW');
 page.on('console',m=>{if(m.type()==='error')issues.push(m.text())});
 page.on('pageerror',e=>issues.push(e.message));
 page.on('response',r=>{if(r.status()>=400)issues.push(r.status()+' '+r.url())});
 async function enter(){
  await page.goto(url,{waitUntil:'domcontentloaded',timeout:90000});
  await waitForEnabled(page,'#begin',180000);
  await loc('#game-loading-start').click();
  await expect(loc('#game-loading-cover')).toBeHidden({timeout:20000});
 }
 async function press(id){
  if(!await loc(id).isVisible() && await loc('#inspector-toggle').isVisible())await loc('#inspector-toggle').click();
  await loc(id).click();
 }
 async function settle(){
  await waitIdle(page);
  await expect(loc('#map-date')).toContainText('234',{timeout:120000});
  const skip=loc('#event-dialog [data-event-skip]');
  for(let i=0;i<20&&await loc('#event-dialog').isVisible();i++)
   await (await skip.count()?skip:loc('#event-dialog [data-event-next]')).click();
  await expect(loc('#event-dialog')).toBeHidden();
  await waitIdle(page);
 }
 async function save(){
  const [download]=await Promise.all([page.waitForEvent('download'),press('#save')]);
  const data=await readFile(await download.path());
  assert.equal(JSON.parse(data).format,'three-kingdoms-remake-save');
  return data;
 }
 async function inspect(){
  const data=await page.evaluate(()=>view.game.extension);
  assert(data.households.social && data.operational_rules.support && data.operational_rules.winter_supply);
  assert.equal(data.civic_affairs.version,1);
  assert.equal(data.civic_affairs.counts.warnings,0);
 }
 try{
  await enter();
  await loc('#scenario').selectOption('mainland234-02');
  await loc('input[name=faction][value=wu]').check();
  const farm=loc('#farm-mode'),support=loc('#realm-support'),mode=loc('#family-mode');
  await farm.evaluate(e=>e.closest('details').open=true);
  await farm.selectOption('30');
  await expect(support).toHaveValue('off');
  await mode.selectOption('on');
  await support.selectOption('civic');
  await expect(loc('#civic-note')).toBeVisible();
  await expect(mode).toHaveValue('social');
  await expect(mode).toBeDisabled();
  await support.selectOption('winter');
  await expect(mode).toBeEnabled();
  await expect(mode).toHaveValue('on');
  await support.selectOption('civic');
  await farm.selectOption('27');
  await expect(support).toBeHidden();
  await expect(mode).toHaveValue('on');
  await farm.selectOption('30');
  await expect(mode).toHaveValue('social');
  await support.scrollIntoViewIfNeeded();
  await page.screenshot({animations:'disabled',path:output+'/'+tag+'-options.png'});
  await press('#begin');
  await settle();
  await inspect();
  const data=await save();
  await page.evaluate(()=>openCouncilAt('piling','family'));
  await loc('[data-civic-family] summary').click();
  await expect(loc('[data-civic-family]')).toContainText(touch?'訪問':'拜訪');
  await page.keyboard.press('Escape');
  // Isolated UI fixtures never mutate the campaign worker or the saved game.
  for(const kind of ['officer_unrest','court_decision']){
   await page.evaluate(kind=>{
    const e=view.game.extension.events;
    const city=Object.values(view.game.cities).find(c=>c.owner==='wu' && c.roster.officer_ids.some(i=>i!==view.game.extension.leaders.wu));
    const actor=city.roster.officer_ids.find(i=>i!==view.game.extension.leaders.wu);
    const event={kind,id:e.next_id++,year:234,month:2,day:kind==='officer_unrest'?1:21,turn:1,
     person_ids:[view.game.officers[actor].person_id],city_ids:[city.id],factions:['wu'],audience:'world',
     details:kind==='officer_unrest'?{outcome:'warning',loyalty:14,troops:350}:{op:'promote',bond:80}};
    e.items.push(event);
    gameEvents.observe(view);
   },kind);
   const scene=loc('#event-dialog img.event-scene');
   await expect(scene).toBeVisible();
   await expect(scene).toHaveAttribute('data-event-scene',kind.replace('_','-'));
   await scene.evaluate(i=>i.decode());
   await page.screenshot({animations:'disabled',path:output+'/'+tag+'-'+kind+'.png'});
   await settle();
  }
  await enter();
  await press('#load');
  await loc('#save-file').setInputFiles({name:'roundtrip.json',mimeType:'application/json',buffer:data});
  await settle();
  assert(data.equals(await save()),'Save changed on restore');
  await inspect();
  assert.deepEqual(issues,[]);
  console.log(tag, 'civic trial, opt out, dependency settings and byte-identical reload passed');
 }catch(e){
  console.log(issues.slice(0,4));
  await page.screenshot({animations:'disabled',path:output+'/'+tag+'-error.png'});
  throw e;
 }finally{await context.close()}
}
try{await check(false);await check(true)}finally{await browser.close()}
