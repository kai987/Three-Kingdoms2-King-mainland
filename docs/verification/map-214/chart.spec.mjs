import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

// Find a point inside an irregular patch that is not covered by a name or seat.
async function inside(patch){
 return patch.evaluate(p=>{
  const b=p.getBoundingClientRect();
  for(let n=2;n<11;n++)for(let i=1;i<n;i++)for(let j=1;j<n;j++){
   const x=Math.round(b.left+b.width*i/n),y=Math.round(b.top+b.height*j/n);
   if(document.elementFromPoint(x,y)===p)return {x,y};
  }
  throw Error('No exposed land in '+p.dataset.district);
 });
}

test('Opening atlas preserves chosen ruler and shares campaign geography',async({page},info)=>{
 const errors=[],touch=info.project.name.startsWith('touch');
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 const scenario=page.locator('#scenario'),button=page.locator('#map-districts'),map=page.locator('#world-map');
 const jin=page.locator('input[name=faction][value=jin_xuan]'),jump=page.locator('#city-jump');
 const patches=map.locator('[data-district]'),district=id=>map.locator('[data-district="'+id+'"]');
 const selected=map.locator('[data-district].inspected'),name=page.locator('#district-name');
 await scenario.selectOption('mainland208-10');
 await jin.check();
 await expect(button).toHaveAttribute('aria-pressed','false');
 await expect(patches).toHaveCount(0);
 await expect(page.locator('#map-topics')).toHaveCount(0);
 await button.click();
 await map.scrollIntoViewIfNeeded();
 await page.mouse.move(1,1);
 await expect(patches).toHaveCount(140);
 await expect(name).toHaveText('武陵');
 await expect(page.locator('#district-value')).toHaveText('39,784');
 await expect(page.locator('#district-shape path')).toHaveAttribute('d',await district('wuling').getAttribute('d'));
 const screenshot=async suffix=>page.screenshot({path:'build/m214/'+info.project.name+'-'+suffix+'.jpg',quality:91,scale:'css'});
 await screenshot('districts');
 const pos=await inside(district('changsha'));
 if(!touch){
  await page.mouse.move(pos.x,pos.y);
  await expect(name).toHaveText('長沙');
  await page.mouse.move(2,2);
  await expect(name).toHaveText('武陵');
  await page.mouse.click(pos.x,pos.y);
 }else await page.touchscreen.tap(pos.x,pos.y);
 await page.mouse.move(1,1);
 await expect(selected).toHaveAttribute('data-district','changsha');
 await expect(jump).toHaveValue('changsha');
 await expect(page.locator('#map-picker')).not.toBeVisible();
 await expect(page.locator('#dialog')).not.toBeVisible();
 await expect(jin).toBeChecked();
 await expect(page.locator('#district-value')).toHaveText(Number(await selected.getAttribute('data-area')).toLocaleString('en-US'));
 await map.locator('[data-city=nanhai]').press('Enter');
 await expect(selected).toHaveAttribute('data-district','nanhai');
 await jump.selectOption('wuling');
 await expect(name).toHaveText('武陵');
 await page.locator('#map-zoom-in').click();
 await expect(page.locator('#map-zoom')).toHaveText('125%');
 await map.scrollIntoViewIfNeeded();
 const box=await map.boundingBox(),x=box.x+box.width/2,y=box.y+box.height/2;
 const before=await map.getAttribute('viewBox');
 await page.mouse.move(x,y);await page.mouse.down();
 await page.mouse.move(x+48,y+14,{steps:6});await page.mouse.up();
 await page.mouse.move(1,1);
 expect(await map.getAttribute('viewBox')).not.toBe(before);
 await expect(selected).toHaveAttribute('data-district','wuling');
 await page.locator('#all-map').click();
 await page.locator('#map-fullscreen').click();
 await expect(button).toBeInViewport({ratio:1});
 await expect(page.locator('#district-bar').evaluate(e=>e.scrollWidth<=e.clientWidth+1)).resolves.toBe(true);
 await page.locator('#map-tray [data-map-panel=exit]').click();
 await page.locator('#language').selectOption('ja',{force:true});
 await expect(button).toHaveAccessibleName('地域図');
 await expect(page.locator('#district-detail')).toContainText('陸地 約');
 await page.locator('#language').selectOption('zh-Hant',{force:true});
 await expect(button).toHaveAccessibleName('區域地圖');
 await scenario.selectOption('mainland184-02');
 await expect(patches).toHaveCount(128);
 await expect(selected).toHaveCount(1);
 await scenario.selectOption('mainland208-10');
 await jin.check();
 await expect(patches).toHaveCount(140);
 await expect(jump).toHaveValue('wuling');
 await button.click();
 await expect(page.locator('#district-detail')).toBeHidden();
 await expect(map.locator('[data-city=wuling] .map-fort')).toBeVisible();
 await jump.selectOption('wuling');
 await expect(page.locator('#dialog')).toBeVisible();
 await page.keyboard.press('Escape');
 await expect(page.locator('#dialog')).toBeHidden();
 await button.click();
 await expect(jin).toBeChecked();
 const paths=await patches.evaluateAll(rows=>Object.fromEntries(rows.map(p=>[p.dataset.district,p.getAttribute('d')])));
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 await expect(button).toHaveCount(0);
 await expect(page.locator('#district-layer')).toHaveCount(0);
 await expect(map.locator('[data-territory]')).toHaveCount(140);
 const campaign=await map.locator('[data-territory]').evaluateAll(rows=>Object.fromEntries(rows.map(p=>[p.dataset.territory,p.getAttribute('d')])));
 expect(Object.keys(paths).filter(id=>campaign[id]!==paths[id])).toEqual([]);
 await page.locator('#main-menu').click();
 await button.click();
 await page.locator('#cancel-setup').click();
 await expect(button).toHaveCount(0);
 await expect(map.locator('[data-territory]')).toHaveCount(140);
 expect(errors).toEqual([]);
});
