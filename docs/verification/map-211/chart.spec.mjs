import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('234 coastline, fleet approaches and island bearings',async({page})=>{
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland234-02');
 await page.locator('input[name=faction][value=wu]').check();
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 const map=page.locator('#world-map');
 await expect(map.locator('.city-hit[data-city="danyang"] .banner-mark')).toHaveText(/[吳呉吴]/);
 await expect(map.locator('[data-river-reach="liao:7:10"]')).toHaveCount(1);
 await expect(map.locator('[data-river-reach="huai:old-mouth"]')).toHaveCount(1);
 await expect(map.locator('[data-river-reach="yellow:wei-jin-mouth"]')).toHaveCount(1);
 await expect(map.locator('[data-river-reach="min_fujian:4:6"]')).toHaveCount(1);
 await expect(map.locator('[data-river-reach="yi_shu:2:7"]')).toHaveCount(1);
 const preview=await page.evaluate(async()=>{
  const {revision}=await (await fetch('/api/state')).json();
  return (await fetch('/api/march-preview?source=danyang&target=liaodong&revision='+revision)).json();
 });
 const sea=preview.options.find(q=>q.mode==='sea');
 expect(sea.route_ids).toEqual(['danyang:liaodong:sea']);
 expect(sea.segments.map(p=>p.mode).filter((mode,i,a)=>mode!==a[i-1])).toEqual(['land','river','sea','river','land']);
 console.log('234-02 Danyang to Liaodong',sea.days,'days',sea.segments.length,'segments');
 // Crop the live SVG to two fixed view boxes for visual QA only.
 await page.evaluate(()=>{
  const scene=document.querySelector('#world-map');
  document.body.append(scene);
  scene.style.cssText='position:fixed;inset:0;width:100vw;height:100vh;transform:none;z-index:2147483647';
 });
 for(const [key,box] of [['north','939 53 376 235'],['islands','969 624 384 240']]){
  await map.evaluate((m,v)=>m.setAttribute('viewBox',v),box);
  await page.screenshot({path:'build/map211/'+key+'.jpg',type:'jpeg',quality:91});
 }
 expect(errors).toEqual([]);
});
