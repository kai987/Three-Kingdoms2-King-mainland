import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('208 Jin Xuan, Huai traffic, realm contrast and resident density',async({page})=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland208-10');
 const jin=page.locator('input[name=faction][value=jin_xuan]');
 await jin.check();
 await expect(jin.locator('..').locator('.banner-mark')).toHaveText('金');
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
  await page.screenshot({path:'build/m212/'+key+'.jpg',type:'jpeg',quality:90});
  await map.evaluate((m,v)=>m.setAttribute('viewBox',v),old);
 };
 await shot('realm','520 378 375 235');
 await page.locator('#map-topics [data-topic=people]').click();
 await page.locator('#topic-index').click();
 const list=page.locator('#map-topic-list');
 await list.locator('[data-people-metric=density]').click();
 const row=list.locator('[data-locate=wuling]');
 console.log('Wuling',await row.innerText());
 await expect(row).toContainText('42,870 km²');
 await expect(row.locator('b')).toHaveText('0.695 人/km²');
 const bar=map.locator('.people-column[data-site=wuling]');
 expect(Number(await bar.getAttribute('data-density'))).toBeCloseTo(29800/42870,8);
 await expect(row.locator('.people-meter')).toBeVisible();
 await page.screenshot({path:'build/m212/density.jpg',type:'jpeg',quality:90});
 await row.click();
 await expect(map.locator('.people-column').first()).toBeVisible();
 await shot('columns','535 390 400 250');
 await page.locator('#map-topics [data-topic=realm]').click();
 await page.locator('#topic-index').click();
 await list.locator('[data-realm-toggle]').click();
 await page.keyboard.press('Escape');
 await shot('huai','745 248 404 253');
 await shot('pearl','692 625 400 250');
 await shot('yellow','0 156 385 241');
 expect(errors).toEqual([]);
});
