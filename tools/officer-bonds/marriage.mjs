import revealCouncilTab from '../../tests/council_navigation.cjs';
// Drive a real 208 campaign. The only interaction with the simulation is through the UI.
import {chromium,expect} from '../browser-tests/node_modules/@playwright/test/index.mjs';
import {waitIdle,waitForEnabled} from '../../tests/browser_readiness.mjs';
import assert from 'node:assert/strict';

const browser=await chromium.launch({channel:'chromium',headless:true});
async function check(touch,save='',debut=false){
 const prisoner=save==='captive';
 const page=await browser.newPage({hasTouch:touch,isMobile:touch,viewport:touch?{width:932,height:430}:{width:1280,height:860}});
 const el=s=>page.locator(s),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(25000);
 try{
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto(process.argv[2]||'http://127.0.0.1:18372/',{waitUntil:'domcontentloaded'});
  await waitForEnabled(page,'#begin',180000);
  await el('#game-loading-start').click();
  if(save){
   await page.keyboard.press('Escape');
   await el('#load').click();
   await el('#save-file').setInputFiles('build/marriage-affinity/'+save+'.json');
   await el('#save-file').waitFor({state:'hidden',timeout:50000});
  }else{
   await el('#scenario').selectOption(debut?'mainland207-09':'mainland208-10');
   await el('#chapter-loading').waitFor({state:'detached'});
   await el('#farm-mode').evaluate(e=>e.closest('details').open=true);
   await el('#family-mode').selectOption('social',{force:true});
   await el(debut?'input[name=faction][value=wei]':'input[name=faction][value=shu]').evaluate(e=>e.click());
   await el('#seed').evaluate(x=>x.closest('details').open=true);
   await expect(el('#seed')).toHaveValue('2026');
   await waitForEnabled(page,'#begin',90000);
   await el('#begin').click();
   await el('#scenario').waitFor({state:'hidden'});
  }
  async function settle(){
   await waitIdle(page);
   const skip=el('#event-dialog [data-event-skip]');
   for(let i=0;i<20&&await el('#event-dialog').isVisible();i++)
    await (await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
   await waitIdle(page);
  }
  await settle();
  await el('#city-jump').selectOption(prisoner||debut?'wei':save==='widow'?'wujun':'jiangxia',{force:true});
  if(!await el('#strategy-open').isVisible())await el('#inspector-toggle').click();
  await el('#strategy-open').click();
  await revealCouncilTab(el('#strategy [data-tab=family]'));
  await el('#strategy [data-tab=family]').click();
  if(touch)await el('#dialog-language').selectOption('ja');
  const field=n=>el('#strategy [name='+n+']');
  const status=el('[data-score]'),marry=el('[data-order=marry]');
  if(save==='ruler'||save==='widow'){
   const widow=save==='widow';
   if(!widow)await field('union').selectOption('secondary');
   await field('method').selectOption('treaty');
   await field('first').selectOption(widow?'564':'951');
   if(widow)await expect(field('first').locator('option:checked')).toContainText(/喪偶.*子女 [1-9]/);
   await field('second').selectOption(widow?'951':'564');
   await field('offer-direction').selectOption(widow?'send':'alliance');
   await field('offer-gold').fill(widow?'100':'0');
   await expect(marry).toBeEnabled();
   await marry.click();
   await expect(el('#order-confirm-message')).toContainText(widow?/對方君主側室.*1\/8.*正妻名分不變/:/我方君主納妾.*1\/8.*正妻名分不變/);
   await el('#order-confirm-accept').click();
   await settle();
   const families=el('[data-family] summary');
   await expect(families.first()).toContainText(widow?/喪偶.*子女 [1-9]/:/正妻/);
   await expect(families.last()).toContainText(/側室/);
   assert.deepEqual(errors,[]);
   console.log(widow?'Wu widow with child, send to married foreign ruler, previous family retained':'Shu ruler, secondary alliance, 1/8 confirmed, primary retained');
   return;
  }
  if(debut){
   await field('method').selectOption('treaty');
   await field('first').selectOption('508');
   await expect(field('first').locator('option:checked')).toContainText(/13歲.*未入仕/);
   await field('second').selectOption('552');
   await field('offer-direction').selectOption('send');
   await field('offer-gold').fill('360');
   await marry.click();
   await expect(el('#order-confirm-message')).toContainText('滿 15 歲方可入仕');
   await el('#order-confirm-accept').click();
   await settle();
   await expect(el('[data-family] summary').first()).toContainText(/13歲.*未入仕/);
   assert.deepEqual(errors,[]);
   console.log('desktop zh, 207-09 Wei, age 13, diplomatic marriage and relocation without appointment');
   return;
  }
  if(prisoner){
   await field('method').selectOption('recruit');
   await field('first').selectOption('520');
   await field('second').selectOption('564');
   await expect(field('offer-direction')).toHaveValue('recruit');
   await expect(field('offer-city')).toBeHidden();
   await expect(marry).toBeDisabled();
   await field('offer-gold').fill('1000');
   await expect(status).toContainText('總分 +2');
   await expect(marry).toBeEnabled();
   await marry.click();
   await expect(el('#order-confirm-message')).toContainText('收編降將');
   await el('#order-confirm-accept').click();
   await settle();
   await expect(el('[data-family] summary').first()).toContainText('收編降將');
   assert.deepEqual(errors,[]);
   console.log('desktop zh, 208-10 Wei, imported custody, personal settlement, no cession, one officer recruited');
   return;
  }
  async function offer(){
   await field('method').selectOption('treaty');
   await field('first').selectOption('951');
   await field('second').selectOption('564');
   await expect(field('offer-direction')).toHaveValue('receive');
   assert.deepEqual(await field('offer-direction').locator('option').evaluateAll(rows=>rows.map(r=>r.value)),['receive','alliance']);
   await field('offer-direction').selectOption('alliance');
   await expect(status).toContainText('100%');
   await expect(field('offer-gold')).toHaveValue('0');
   await expect(marry).toBeEnabled();
   if(touch)return;
   await field('offer-direction').selectOption('receive');
   await expect(status).toContainText('-7');
   await expect(marry).toBeDisabled();
   await field('offer-pool').check();
   await el('[data-maximize="offer-treasure"]').click();
   await expect(field('offer-treasure')).toHaveValue('2');
   await expect(field('offer-gold')).toHaveValue('0');
   await expect(field('offer-grain')).toHaveValue('0');
   await expect(status).toContainText('100%');
   await field('offer-treasure').fill('1');
   await field('offer-grain').fill('1000');
   await field('offer-gold').fill('20');
   await expect(status).toContainText(/(總分|評価) 0/);
   await expect(marry).toBeDisabled();
   await field('offer-gold').fill('40');
   await expect(status).toContainText(/(總分|評価) \+1/);
   await expect(marry).toBeEnabled();
   assert(await el('#dialog').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
   await marry.click();
   await expect(el('#order-confirm-message')).toContainText(/40.*1000.*1 (寶|宝)/);
  }
  await offer();
  if(touch){
   await marry.click();
   await expect(el('#order-confirm-message')).toContainText(/同盟.*36/);
   await el('#order-confirm-accept').click();
   await settle();
   await expect(el('[data-family] summary').first()).toContainText('同盟');
   assert.deepEqual(errors,[]);
   console.log('touch ja, 208-10 Shu, friendly diplomatic alliance, no gifts, 36 turns, no annexation option');
   return;
  }
  await el('#order-confirm-cancel').click();
  await settle();
  await expect(field('offer-gold')).toHaveValue('40');
  await expect(marry).toBeEnabled();
  await marry.click();
  await el('#order-confirm-accept').click();
  await settle();
  await expect(el('[data-family] summary').first()).toContainText(/親善|親密度/);
  assert.deepEqual(errors,[]);
  console.log(touch?'touch ja':'desktop zh', '208-10 Shu, initial -7, gold + grain + treasure, 0 blocked, +1 accepted, cancel/retry and family record passed');
 }catch(e){
  console.error((await el('dialog[open]').allInnerTexts()).join(' ').slice(-500),await el('[data-score]').allInnerTexts(),errors);
  throw e;
 }finally{await page.close()}
}
try{
 await check(false,'ruler');
 await check(false,'widow');
 await check(false);
 await check(true);
 await check(false,'captive');
 await check(false,'',true);
}finally{await browser.close()}
