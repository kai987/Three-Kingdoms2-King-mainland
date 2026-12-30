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
 const preview=async(source,target)=>page.evaluate(async([source,target])=>{
  const {revision}=await (await fetch('/api/state')).json();
  return (await fetch('/api/march-preview?source='+source+'&target='+target+'&revision='+revision)).json();
 },[source,target]);
 const blocked=await preview('danyang','liaodong');
 expect(blocked.options).toHaveLength(0);
 expect(blocked.restrictions.some(r=>r.reason==='foreign_territory'&&r.via.includes('guangling'))).toBe(true);
 await expect(map.locator('[data-river-reach="qian:3:6"]')).toHaveCount(1);
 for(const target of ['wujun','kuaiji','liaodong','nanhai','hepu','jiaozhi']){
  const quote=await preview('xindu',target);
  const mode=['wujun','kuaiji'].includes(target)?'river':'sea';
  const direct=quote.options.find(row=>row.mode===mode);
  expect(direct.route_ids).toEqual(['xindu:'+target+':'+mode]);
  console.log('234-02',direct.route_ids[0],direct.days,'days');
 }
 // Crop the live SVG to two fixed view boxes for visual QA only.
 await page.evaluate(()=>{
  const scene=document.querySelector('#world-map');
  document.body.append(scene);
  scene.style.cssText='position:fixed;inset:0;width:100vw;height:100vh;transform:none;z-index:2147483647';
 });
 for(const [key,box] of [['qiantang','912 360 360 225'],['north','939 53 376 235'],['islands','969 624 384 240']]){
  await map.evaluate((m,v)=>m.setAttribute('viewBox',v),box);
  await page.screenshot({path:'build/qian/'+key+'.jpg',type:'jpeg',quality:91});
 }
 expect(errors).toEqual([]);
});
