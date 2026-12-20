import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('historical layers in setup and active campaign',async({page},info)=>{
 const touch=info.project.name.startsWith('touch');
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&/map-history|map-wide|historical-jiuzhen|historical-wu-funan/.test(r.url()))errors.push(r.status()+' '+r.url());});
 const map=page.locator('#world-map'),toggle=page.locator('#map-history'),chart=page.locator('#history-map');
 const region=page.locator('#history-region'),sites=page.locator('#history-site'),readout=page.locator('#history-info');
 const shot=async id=>page.screenshot({path:'build/m218/'+(touch?'touch-':'')+id+'.jpg',type:'jpeg',quality:90,scale:'css'});
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=jin_xuan]').check();
 const original=await map.getAttribute('viewBox');
 await toggle.click();
 await expect(chart).toBeVisible();
 await expect(chart.locator('.history-points>g')).toHaveCount(212);
 await expect(chart.locator('.history-polygons>path')).toHaveCount(209);
 await page.evaluate(async()=>{
  await Promise.all([...document.querySelectorAll('#history-svg image')].map(node=>{
   const img=new Image();img.src=node.href.baseVal;return img.decode();
  }));
 });
 await shot('core');
 await sites.selectOption('linchuan');
 await expect(readout).toContainText('南城');
 await expect(readout).toContainText('116.67');
 await region.selectOption('west');
 await shot('west');
 const marker=chart.locator('g[data-place=shule] .seat');
 if(touch)await marker.tap();else await marker.click();
 await expect(readout).toContainText('疏勒');
 await region.selectOption('wa');
 const loc=()=>chart.locator('g[data-place=yamatai]').getAttribute('transform');
 const kinai=await loc();
 await page.locator('#history-theory').selectOption('Q');
 expect(await loc()).not.toEqual(kinai);
 await expect(readout).toContainText('吉野里');
 await region.selectOption('northKyushu');
 await shot('wa');
 await region.selectOption('south');
 await shot('south');
 await page.locator('#history-labels').click();
 await expect(chart.locator('g[data-place=funan] text')).toHaveText('吳哥波雷');
 await expect(chart.locator('g[data-place=halin] text')).toHaveText('哈林城');
 await shot('seats');
 await page.locator('#history-labels').click();
 await expect(chart.locator('g[data-place=funan] text')).toHaveText('扶南');
 await sites.selectOption('funan');
 await expect(readout).toContainText('吳哥波雷');
 await region.selectOption('islands');
 await sites.selectOption('sidiao');
 await expect(readout).toContainText('候選');
 await region.selectOption('all');
 expect(await chart.evaluate(e=>e.scrollWidth<=e.clientWidth&&e.scrollHeight<=e.clientHeight)).toBe(true);
 await page.keyboard.press('Escape');
 await expect(chart).toHaveCount(0);
 expect(await map.getAttribute('viewBox')).toBe(original);
 await page.locator('#map-districts').click();
 await page.locator('#city-jump').selectOption('luling');
 await toggle.click();
 await expect(readout).toContainText('西昌');
 await expect(readout).toContainText('泰和');
 await page.locator('#history-close').click();
 await expect(page.locator('#city-jump')).toHaveValue('luling');
 await expect(page.locator('input[name=faction][value=jin_xuan]')).toBeChecked();
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 await page.locator('#map-projection').click();
 await expect(map).toHaveAttribute('data-projection','eqc',{timeout:15000});
 await page.locator('#map-landmark').selectOption('java');
 await page.locator('#language').selectOption('ja',{force:true});
 await expect(toggle).toHaveText('史図');
 const view=await map.getAttribute('viewBox');
 await toggle.click();
 await region.selectOption('jiao');
 await sites.selectOption('jiuzhen');
 await expect(readout).toContainText('胥浦');
 await page.locator('#history-close').click();
 await expect(chart).toHaveCount(0);
 expect(await map.getAttribute('viewBox')).toBe(view);
 await expect(map.locator('.city-hit[data-city]')).toHaveCount(140);
 expect(errors).toEqual([]);
});

test('227 opening and both published chronicles',async({page},info)=>{
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland227-02');
 await page.locator('input[name=faction][value=wu]').check();
 await page.locator('#begin').click();
 const modal=page.locator('#event-dialog');
 await expect(modal).toBeVisible({timeout:20000});
 for(let i=0;i<16&&await modal.isVisible();i++){
  if(await modal.locator('[data-event-scene=historical-wu-funan]').count())break;
  await modal.locator('[data-event-next]').click();
 }
 const scene=modal.locator('[data-event-scene=historical-wu-funan]');
 await expect(scene).toBeVisible();
 await expect(modal).toContainText('康泰');
 const sizes=await scene.evaluate(async el=>{
  await el.decode();
  const other=new Image();
  other.src=globalThis.GamePaths?.asset('/assets/event-scenes/historical-jiuzhen-revolt.webp')||'/assets/event-scenes/historical-jiuzhen-revolt.webp';
  await other.decode();
  return [el.naturalWidth,el.naturalHeight,other.naturalWidth,other.naturalHeight];
 });
 expect(sizes).toEqual([2172,724,2172,724]);
 await page.screenshot({path:'build/m218/'+(info.project.name.startsWith('touch')?'touch-':'')+'embassy.jpg',type:'jpeg',quality:90,scale:'css'});
});
