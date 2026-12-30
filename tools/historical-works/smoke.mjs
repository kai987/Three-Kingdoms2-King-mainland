import revealCouncilTab from '../../tests/council_navigation.cjs';
/* Exercise the actual game, including confirmation, compressed save and replay. */
import {chromium,expect} from '../browser-tests/node_modules/@playwright/test/index.mjs';
import {waitIdle,waitForEnabled} from '../../tests/browser_readiness.mjs';
import {readFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';

const url=process.argv[2] || 'http://127.0.0.1:18366/';
const output='build/works2';
await mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true,channel:'chromium'});
async function check(touch){
 const tag=touch?'touch':'desktop';
 const viewport=touch?{width:932,height:430}:{width:1440,height:960};
 const context=await browser.newContext({acceptDownloads:true,serviceWorkers:'block',hasTouch:touch,isMobile:touch,viewport,locale:'zh-TW'});
 const page=await context.newPage(), loc=selector=>page.locator(selector);
 page.setDefaultTimeout(45000);
 const issues=[];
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
  await expect(loc('#map-date')).toContainText('234',{timeout:30000});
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
 const plan=loc('#strategy [data-project=dujiang]');
 async function inspect(){
  await loc('#city-jump').selectOption('shujun');
  await press('#strategy-open');
  await revealCouncilTab(loc('#strategy [data-tab=construction]'));
  await loc('#strategy [data-tab=construction]').click();
  await expect(plan).toContainText('1,200');
  await expect(plan).toContainText('9旬');
  await expect(plan).toContainText('水災風險 −25%');
  await expect(plan.locator('[data-water-care]')).toContainText('每年歲修');
  const huai=loc('#strategy [data-project=huainan]');
  await expect(huai).toContainText('可墾上限 +15%');
  await expect(huai.locator('[data-water-care]')).toContainText('耕地單產 +6%');
  await plan.locator('img').evaluate(i=>i.decode());
  await plan.scrollIntoViewIfNeeded();
  assert(await loc('#dialog').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
 }
 try{
  await enter();
  if(touch)await loc('#language').selectOption('ja',{force:true});
  const cards=loc('.court-chapter img');
  await expect(cards).toHaveCount(30);
  await cards.evaluateAll(list=>Promise.all(list.map(i=>i.decode())));
  const shu=loc('[data-chapter="mainland263-05"]');
  await shu.click();
  await expect(shu).toHaveAttribute('aria-pressed','true');
  await waitForEnabled(page,'#begin',90000);
  await shu.scrollIntoViewIfNeeded();
  const metrics=await cards.evaluateAll(list=>list.map(i=>{
   const style=getComputedStyle(i);
   return [i.naturalWidth,style.maskImage,style.filter,i.parentElement.getAttribute('aria-pressed'),
           getComputedStyle(i.nextElementSibling).fontWeight];
  }));
  assert(metrics.every(([width,mask,filter,selected,weight])=>width===512&&mask==='none'&&filter==='none'&&
   weight===(selected==='true'?'800':'400')),JSON.stringify(metrics));
  await loc('.court-chapters').screenshot({path:output+'/'+tag+'-chapters.png'});
  if(touch){
   await expect(shu).toContainText('蜀漢の滅亡');
   await loc('#language').selectOption('zh-Hant',{force:true});
  }
  await loc('#scenario').selectOption('mainland234-02');
  await loc('input[name=faction][value=shu]').check();
  await press('#begin');
  await settle();
  await inspect();
  const urls=await loc('#strategy [data-project] img').evaluateAll(items=>items.map(i=>i.src));
  assert.equal(new Set(urls).size,40);
  await page.evaluate(async links=>{
   for(const url of links){
    const img=new Image();
    img.src=url;
    await img.decode();
    if(img.naturalWidth!==2172||img.naturalHeight!==724)throw Error(url);
   }
  },urls);
  await expect(plan).toContainText('149');
  await page.screenshot({animations:'disabled',path:output+'/'+tag+'-quote.png'});
  await plan.locator('button').click();
  await expect(loc('#order-confirm-message')).toContainText(/都江堰.*149.*540/);
  await loc('#order-confirm-accept').click();
  await waitIdle(page);
  await expect(plan).toContainText('施工中');
  await page.keyboard.press('Escape');
  const data=await save();
  // Only the browser view is a fixture. Do not mutate the worker or the saved game.
  for(const kind of ['historical_works_dujiang','work_completed']){
   await page.evaluate(kind=>{
    const e=view.game.extension.events, done=kind==='work_completed';
    e.items.push({kind,id:e.next_id++,year:done?234:227,month:done?4:11,day:done?21:1,turn:done?9:1,person_ids:[],
     city_ids:['shujun'],factions:done?['shu']:[],audience:'world',details:done?{project:'dujiang',gain:24}:{}});
    gameEvents.observe(view);
   },kind);
   const img=loc('#event-dialog img.event-scene');
   await expect(img).toBeVisible();
   await expect(img).toHaveAttribute('data-event-scene','works-dujiang');
   await img.evaluate(i=>i.decode());
   assert(await loc('#event-dialog .event-copy').evaluate(e=>e.clientWidth>=300&&e.scrollWidth<=e.clientWidth+1));
   if(kind.startsWith('historical_works_')){
    const budget=loc('#event-dialog .works-estimate');
    await expect(budget).toBeVisible();
    await expect(budget).toContainText('149');
    assert(await budget.evaluate(e=>e.scrollHeight<=e.clientHeight+2));
   }else{
    for(const rate of ['+8%','−25%','−30%'])await expect(loc('#event-dialog .event-copy')).toContainText(rate);
   }
   await page.screenshot({animations:'disabled',path:output+'/'+tag+'-'+kind+'.png'});
   await loc('#event-dialog [data-scene-open]').click();
   await loc('#event-dialog [data-scene-return]').click();
   await settle();
  }
  await enter();
  await press('#load');
  await loc('#save-file').setInputFiles({name:'roundtrip.json',mimeType:'application/json',buffer:data});
  await settle();
  assert(data.equals(await save()),'Save changed on restore');
  await inspect();
  await expect(plan).toContainText('施工中');
  await expect(plan.locator('button')).toHaveCount(0);
  await loc('#dialog-language').selectOption('ja');
  await expect(plan).toContainText('工事中');
  await plan.scrollIntoViewIfNeeded();
  await page.screenshot({animations:'disabled',path:output+'/'+tag+'-ja.png'});
  assert.deepEqual(issues,[]);
  console.log(tag, '30 unmasked covers, 263 selected, 40 unique decoded banners, proposal and completion panoramas, 234 Chengdu, 149 gold, 540 grain, 9 shifts, confirmation, byte-identical reload, Japanese pass');
 }finally{await context.close()}
}
try{await check(false);await check(true)}finally{await browser.close()}
