// Run against a freshly built web campaign, without injecting game state.
import {chromium,expect} from '../browser-tests/node_modules/@playwright/test/index.mjs';
import {waitIdle,waitForEnabled} from '../../tests/browser_readiness.mjs';
import assert from 'node:assert/strict';

const browser=await chromium.launch({channel:'chromium',headless:true});
async function check(touch,world){
 const page=await browser.newPage({hasTouch:touch,isMobile:touch,viewport:touch?{width:932,height:430}:{width:1280,height:860}});
 const el=s=>page.locator(s),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.setDefaultTimeout(15000);
 try{
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto(process.argv[2]||'http://127.0.0.1:18372/',{waitUntil:'domcontentloaded'});
  await waitForEnabled(page,'#begin',180000);
  await el('#game-loading-start').click();
  await el('#scenario').selectOption('mainland208-10');
  await el('#chapter-loading').waitFor({state:'detached'});
  if(await el('#full-world').isChecked()!==world)await el('#full-world').evaluate(e=>e.click());
  await el('#farm-mode').evaluate(e=>e.closest('details').open=true);
  await el('#family-mode').selectOption('social',{force:true});
  await el('input[name=faction][value=wei]').evaluate(e=>e.click());
  await el('#seed').evaluate(x=>x.closest('details').open=true);
  await expect(el('#seed')).toHaveValue('2026');
  await waitForEnabled(page,'#begin',90000);
  await el('#begin').click();
  await el('#scenario').waitFor({state:'hidden'});
  async function settle(){
   await waitIdle(page);
   const skip=el('#event-dialog [data-event-skip]');
   for(let i=0;i<20&&await el('#event-dialog').isVisible();i++)
    await (await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
   await waitIdle(page);
  }
  await settle();
  await el('#utility-menu summary').click();
  await el('#faction-diplomacy').click();
  if(touch)await el('#dialog-language').selectOption('ja');
  await el('#diplomacy-target').selectOption('wu');
  await el('#diplomacy-action').selectOption('bargain');
  await el('#diplomacy-city').selectOption('wei');
  await el('#deal-partner').selectOption('wujun');
  const chart=el('.exchange-chart');
  const dot=k=>chart.locator('circle[data-land="'+k+'"]');
  const pick=async k=>touch?dot(k).tap():dot(k).click();
  const rate=el('#exchange-rate');
  assert(await chart.locator('path.give').count()>5);
  assert(await chart.locator('path.take').count()>5);
  await expect(dot('jiangxia')).toHaveAttribute('aria-disabled','true');
  await pick('jiangxia');
  await expect(el('[data-remove]')).toHaveCount(0);
  await expect(el('#diplomacy-submit')).toBeDisabled();
  const svg=chart.locator('svg'),width=()=>svg.evaluate(s=>s.viewBox.baseVal.width);
  await expect(chart.locator('.exchange-edges path').first()).toHaveAttribute('d',/M/);
  assert(await chart.locator('[data-names] text').count()>5);
  const start=await width();
  await chart.locator('[data-zoom="1.6"]').click();
  assert(await width()<start);
  await chart.locator('[data-zoom="0.625"]').click();
  assert(Math.abs(await width()-start)<.01);
  await svg.scrollIntoViewIfNeeded();
  const box=await svg.boundingBox(),x=box.x+box.width/2,y=box.y+box.height/2;
  if(touch){
   const cdp=await page.context().newCDPSession(page);
   const pinch=(type,r)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:r?[{x:x-r,y,id:0},{x:x+r,y,id:1}]:[]});
   await pinch('touchStart',25);
   await pinch('touchMove',50);
   await pinch('touchEnd',0);
   await cdp.detach();
  }else{
   await page.mouse.move(x,y);
   await page.mouse.wheel(0,-100);
   await expect.poll(width).toBeLessThan(start);
   const before=await svg.getAttribute('viewBox');
   await page.mouse.down();
   await page.mouse.move(x+35,y+15,{steps:5});
   await page.mouse.up();
   assert.notEqual(before,await svg.getAttribute('viewBox'));
  }
  await expect.poll(width).toBeLessThan(start);
  await expect(el('[data-remove]')).toHaveCount(0);
  await chart.locator('[data-scope="0"]').click();
  // Pick the interior of a polygon at a point that is not a city circle.
  await svg.scrollIntoViewIfNeeded();
  const pt=await svg.evaluate(s=>{
   const r=s.getBoundingClientRect();
   for(let x=r.left+20;x<r.right-20;x+=3)for(let y=r.top+10;y<r.bottom-10;y+=3){
    const node=document.elementFromPoint(x,y);
    if(node?.dataset.hit==='beihai')return {x,y};
   }
  });
  assert(pt);
  if(touch)await page.touchscreen.tap(pt.x,pt.y);else await page.mouse.click(pt.x,pt.y);
  await expect(el('[data-remove=beihai]')).toHaveCount(1);
  await el('[data-remove=beihai]').click();
  await el('#deal-pact').selectOption('marriage');
  await expect(el('#deal-first option')).not.toHaveCount(0);
  await el('#deal-first').selectOption('520');
  await el('#deal-second').selectOption('564');
  await expect(el('#deal-guide')).toContainText(/戰況|戦況/);
  await el('#deal-pact').selectOption('none');
  await pick('wujun');
  await el('[data-maximize=deal-give-gold]').click();
  await expect(el('#deal-give-gold')).toHaveValue(await el('#deal-give-gold').getAttribute('max'));
  await expect(el('#deal-give-treasure')).toHaveValue('0');
  await expect(el('#deal-give-grain')).toHaveValue('0');
  await expect(rate).not.toContainText('100%');
  const local=Number(await el('#deal-give-gold').inputValue());
  await el('#deal-pool').check();
  await el('[data-maximize=deal-give-gold]').click();
  assert(Number(await el('#deal-give-gold').inputValue())>local);
  await expect(el('#deal-give-grain')).toHaveValue('0');
  await expect(el('#deal-give-treasure')).toHaveValue('0');
  await expect(rate).toBeInViewport();
  await el('#deal-give-gold').fill('0');
  await el('#deal-pool').uncheck();
  await el('[data-remove=wujun]').click();
  await el('#deal-give-equipment').selectOption({index:1});
  await el('#deal-take-equipment').selectOption({index:1});
  await expect(rate).toBeInViewport();
  await el('#deal-take-equipment').selectOption('');
  await pick('wei');
  await expect(el('#deal-give-equipment')).toHaveValue('');
  await expect(rate).toContainText('100%');
  await pick('beihai');
  await expect(el('[data-remove]')).toHaveCount(2);
  await pick('chaisang');
  await expect(el('[data-picks=take] button')).toHaveCount(1);
  await expect(chart.locator('path[data-land=chaisang]')).toHaveClass(/picked/);
  await el('#deal-take-gold').fill('200');
  await el('#deal-take-officer').selectOption({index:1});
  await expect(rate).toContainText('100%');
  await expect(rate).toBeInViewport();
  await page.screenshot({path:'build/exchange/'+(touch?'touch':'desktop')+'-terms.png'});
  assert(await el('#dialog').evaluate(e=>e.scrollWidth<=e.clientWidth+1));
  await chart.scrollIntoViewIfNeeded();
  await page.screenshot({path:'build/exchange/'+(touch?'touch':'desktop')+'.png'});
  await el('#diplomacy-submit').click();
  await expect(el('#order-confirm-message')).toContainText(/200/);
  await el('#order-confirm-cancel').click();
  await expect(el('[data-remove]')).toHaveCount(3);
  await el('#diplomacy-submit').click();
  await el('#order-confirm-accept').click();
  await settle();
  if(await el('#deal-pact').count()){
   await expect(chart.locator('circle[data-land=wei]')).toHaveClass(/take/);
   await expect(chart.locator('circle[data-land=chaisang]')).toHaveClass(/give/);
  }
  assert.deepEqual(errors,[]);
  console.log(touch?'touch ja':'desktop zh','208-10 Wei, zoom, pan/pinch, polygon hit, max-only price, marital factors, multi-city swap, ruler seat, third party read-only, gold + officer, cancel and resubmit passed');
 }catch(e){
  console.error((await el('dialog[open]').allInnerTexts()).join(' ').slice(-360),errors);
  await page.screenshot({path:'build/exchange/error.png'});
  throw e;
 }finally{await page.close()}
}
try{await check(false,false);await check(true,true);}finally{await browser.close()}
