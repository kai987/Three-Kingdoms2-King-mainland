import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('197 Japanese chooser, dated banner, districts and campaign shortcuts',async({page},info)=>{
 const el=selector=>page.locator(selector);
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/assets/'))errors.push(r.url());});
 const shot=name=>page.screenshot({path:info.outputPath(name+'.jpg'),quality:90});
 await page.setViewportSize({width:2048,height:991});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','ja'));
 await page.goto('./');
 await el('#game-loading-start').waitFor({timeout:165000});
 const family=await el('#game-loading-start').evaluate(node=>getComputedStyle(node).fontFamily);
 expect(family).toContain('Hiragino Mincho ProN');
 async function mincho(selector){
  await expect(el(selector).first()).toHaveCSS('font-family',family);
 }
 await shot('title');
 await el('#game-loading-start').click();
 await el('[data-chapter="mainland197-07"]').click();
 await expect(el('#scenario')).toHaveValue('mainland197-07');
 await expect(el('.court-chapter img')).toHaveCount(await el('#scenario option').count());
 await expect(el('.court-chapter small')).toHaveCount(6);
 await expect(el('#court-era strong')).toHaveAttribute('data-seal','假想');
 await el('#court-choose').click();
 await expect(el('#faction-search')).toBeFocused();
 await el('#faction-search').fill('曹操');
 await el('input[name=faction][value=wei]').click();
 await expect(el('#setup-summary .portrait-frame')).toBeInViewport({ratio:.98});
 await expect(el('.court-banner')).toHaveAttribute('data-mark','曹');
 expect(await el('.court-banner').evaluate(node=>node.style.getPropertyValue('--standard'))).toBe('#2467ac');
 await expect(el('.court-seat [data-setup-faction-base]')).toHaveText('陳留');
 await expect(el('.court-cities b')).toHaveText('4');
 await expect(el('[data-resource=troops] b')).toHaveText('72,000');
 await expect(el('[data-resource=grain] b')).toHaveText('250,000');
 for(const selector of ['#court-back','#faction-search','#scenario','#world-map .map-city-name','.court-seat','#begin'])await mincho(selector);
 await el('#region').click();
 await el('#map-zoom-in').click();
 await el('#map-zoom-in').click();
 await expect(el('#map-zoom')).toHaveText('400%');
 await expect(el('#court-choose')).toBeInViewport({ratio:.95});
 await expect(el('#realm-areas')).toBeVisible();
 const territories=await el('#realm-areas [data-territory]').evaluateAll(nodes=>nodes.map(n=>n.dataset.territory));
 expect(territories.length).toBeGreaterThan(100);
 expect(new Set(territories).size).toBe(territories.length);
 const names=el('#map-names .map-city-name');
 expect(await names.count()).toBeLessThan(territories.length/2);
 await expect(el('#realm-marks .realm-title').first()).toBeVisible();
 await shot('scenario');
 for(const mode of ['giant','large','all','none','major']){
  await el('#map-labels').click();
  await expect(el('#map-labels')).toHaveAttribute('data-label-mode',mode);
  if(mode==='all')await expect(names).toHaveCount(territories.length);
 }
 await el('#map-districts').click();
 await expect(el('#realm-areas')).toBeHidden();
 await expect(el('#district-layer [data-district]')).toHaveCount(territories.length);
 await el('#map-districts').click();
 await expect(el('#realm-areas')).toBeVisible();
 await el('#court-choose').click();
 await page.keyboard.press('Escape');
 await expect(el('#faction-search')).toHaveValue('');
 await page.keyboard.press('Escape');
 await expect(el('#court-choose')).toBeFocused();
 await page.setViewportSize({width:1280,height:800});
 await el('[data-chapter="mainland208-10"]').click();
 await el('input[name=faction][value=wei]').click();
 await expect(el('#court-choose')).toBeInViewport({ratio:.95});
 await shot('compact');
 await el('#begin').click();
 await el('#end-turn').waitFor({state:'attached',timeout:90000});
 await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
 for(let i=0;i<20&&await el('#event-dialog').isVisible();i++){
  const skip=el('#event-dialog [data-event-skip]');
  await (await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
 }
 await expect(el('.court-orders button')).toHaveCount(6);
 await mincho('#city-command-tab-army');
 await shot('city');
 for(const shortcut of ['#court-diplomacy','#court-supply']){
  await el(shortcut).click();
  await expect(el('#dialog')).toBeVisible();
  await mincho('#dialog button');
  await page.keyboard.press('Escape');
  await expect(el('#dialog')).toBeHidden();
 }
 expect(errors).toEqual([]);
});
