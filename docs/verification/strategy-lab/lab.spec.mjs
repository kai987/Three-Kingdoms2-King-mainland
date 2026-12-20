import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';
test('Isolated test settings, live income and new campaign speed',async({page,request})=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 const get=async path=>(await request.get(path)).json();
 const rates=()=>get('/api/test-rates');
 const launch=page.locator('#test-rates'),box=page.locator('#test-lab');
 const edit=async (key,value)=>box.locator('[name='+key+']').fill(String(value));
 const apply=async()=>{await box.locator('[type=submit]').click();await expect(box).toBeHidden();};
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:80000});
 await page.locator('#game-loading-start').click();
 expect((await get('/api/cloud-config')).enabled).toBe(false);
 const initial=await rates();
 for(const v of [false,1000,-1,0.5]){
  const r=await request.post('/api/test-rates',{data:{revision:initial.revision,rates:{...initial.rates,grain:v}}});
  expect(r.status()).toBe(400);
 }
 expect(await rates()).toEqual(initial);
 await launch.click();
 await edit('speed',200);
 await page.keyboard.press('Escape');
 expect(await rates()).toEqual(initial);
 await launch.click();
 await edit('speed',200);
 await apply();
 await page.locator('#scenario').selectOption('mainland190-01');
 await page.locator('input[name=faction][value=wei]').check();
 await page.locator('#begin').click();
 await expect(page.locator('#stage')).toHaveAttribute('data-realms','on',{timeout:30000});
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let i=0;i<20&&await modal.isVisible();i++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 const before=await get('/api/state');
 expect(before.game.extension.road_disasters.version).toBe(18);
 const key=Object.keys(before.catalog.city_income).find(k=>before.catalog.city_income[k].grain>0&&before.game.cities[k]?.owner==='wei');
 expect((await rates()).active_speed).toBe(200);
 await launch.click();
 await edit('grain',200);await edit('gold',150);await edit('outbreak',0);
 await page.screenshot({path:'build/lab/panel.jpg',scale:'css',type:'jpeg',quality:92});
 await page.setViewportSize({width:390,height:844});
 await page.screenshot({path:'build/lab/mobile.jpg',scale:'css',type:'jpeg',quality:92});
 expect(await box.evaluate(n=>n.scrollWidth<=n.clientWidth)).toBe(true);
 await apply();
 const after=await get('/api/state');
 console.log(key,before.catalog.city_income[key],after.catalog.city_income[key],await rates());
 expect(after.catalog.city_income[key].grain).toBeGreaterThan(before.catalog.city_income[key].grain);
 expect(after.game.cities[key].grain).toBe(before.game.cities[key].grain);
 expect(after.game.turn).toBe(before.game.turn);
 expect((await request.post('/api/test-rates',{data:{revision:initial.revision,rates:initial.rates}})).status()).toBe(409);
 await launch.click();await box.locator('[data-reset]').click();await apply();
 expect((await rates()).rates).toEqual(initial.rates);
 expect((await rates()).active_speed).toBe(200);
 expect((await get('/api/state')).catalog.city_income[key]).toEqual(before.catalog.city_income[key]);
 expect(errors).toEqual([]);
});
