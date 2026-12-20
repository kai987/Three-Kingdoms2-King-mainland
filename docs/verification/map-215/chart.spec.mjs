import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Map 2.15 registered shores, piers, campaign and opening atlas',async({page})=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland263-05');
 await page.locator('#map-districts').click();
 await page.locator('#city-jump').selectOption('linhai');
 await expect(page.locator('[data-district=linhai]')).toHaveClass(/inspected/);
 await page.locator('#map-districts').click();
 await page.locator('#scenario').selectOption('mainland208-10');
 const jin=page.locator('input[name=faction][value=jin_xuan]');
 await jin.check();
 await expect(jin.locator('..').locator('.banner-mark')).toHaveText('金');
 await page.locator('#map-districts').click();
 const opening=await page.locator('[data-district]').evaluateAll(ps=>Object.fromEntries(ps.map(p=>[p.dataset.district,p.getAttribute('d')])));
 expect(Object.keys(opening)).toHaveLength(140);
 for(const id of ['wujun','kuaiji','jianan','yizhou','luzon','jiaozhi','jiuzhen','rinan']){
  await page.locator('#city-jump').selectOption(id);
  await expect(page.locator('#district-shape path')).toHaveAttribute('d',opening[id]);
 }
 await expect(jin).toBeChecked();
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 const map=page.locator('#world-map'),flag=map.locator('.city-hit[data-city="wuling"] .banner-mark');
 await expect(flag).toHaveText('金');
 for(const lang of ['ja','zh-Hant']){
  await page.locator('#language').selectOption(lang,{force:true});
  await expect(page.locator('html')).toHaveAttribute('lang',lang);
  await expect(flag).toHaveText('金');
 }
 for(const id of ['si:10:13','yi_shu:2:7','si:7:10','hangou:7:1','huai:old-mouth']){
  await expect(map.locator('[data-river-reach="'+id+'"]')).toHaveCount(1);
 }
 const lanes=await map.locator('.coastal-lane').evaluateAll(ns=>ns.flatMap(n=>n.getAttribute('d').split(/(?=M)/)));
 expect(new Set(lanes).size).toEqual(lanes.length);
 const shot=async(key,box)=>{
  const old=await map.getAttribute('viewBox');
  await map.evaluate((m,v)=>m.setAttribute('viewBox',v),box);
  await page.screenshot({path:'build/m215/'+key+'.jpg',type:'jpeg',quality:90});
  await map.evaluate((m,v)=>m.setAttribute('viewBox',v),old);
 };
 await page.locator('#map-topics [data-topic=realm]').click();
 await page.locator('#topic-index').click();
 await page.locator('#map-topic-list').locator('[data-realm-toggle]').click();
 await page.keyboard.press('Escape');
 await expect(page.locator('#district-layer')).toHaveCount(0);
 await expect.poll(()=>page.evaluate(()=>GameMapTerrain.controller.ready)).toBe(true);
 const dimensions=await map.locator(':scope > image').first().evaluate(async image=>{
  const img=new Image();img.src=image.href.baseVal;await img.decode();
  return [img.naturalWidth,img.naturalHeight,image.width.baseVal.value,image.height.baseVal.value];
 });
 expect(dimensions).toEqual([5408,4096,1352,1024]);
 const view=await map.locator(':scope > image').first().evaluate(image=>{
  const {a,b,c,d}=image.getScreenCTM();
  return {horizontal:Math.hypot(a,b),vertical:Math.hypot(c,d),dot:a*c+b*d};
 });
 expect(view.horizontal).toBeGreaterThan(0);
 expect(view.horizontal).toBeCloseTo(view.vertical,6);
 expect(view.dot).toBeCloseTo(0,6);
 console.log('Screen pixels per map unit',view);
 await shot('zhejiang','993 402 300 188');
 await shot('fujian','933 555 319 200');
 await shot('taiwan','1034 632 305 191');
 await shot('luzon','1013 865 255 160');
 await shot('vietnam','298 817 332 208');
 expect(errors).toEqual([]);
});
