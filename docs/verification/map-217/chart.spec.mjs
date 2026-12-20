import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('Map 2.17 switch, locate, inspect, play, return',async({page},info)=>{
 const prefix=info.project.name.startsWith('touch')?'touch-':'';
 const errors=[],wide=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.url().includes('map-wide'))wide.push([r.status(),r.url()]);});
 const map=page.locator('#world-map'),toggle=page.locator('#map-projection');
 const shot=async name=>page.screenshot({path:'build/m217/'+prefix+name+'.jpg',type:'jpeg',quality:91});
 const switchTo=async target=>{
  await toggle.click();
  await expect(map).toHaveAttribute('data-projection',target,{timeout:15000});
 };
 await page.goto('./');
 await expect(page.locator('#begin')).toBeEnabled({timeout:120000});
 await page.locator('#game-loading-start').click();
 await page.locator('#scenario').selectOption('mainland208-10');
 await page.locator('input[name=faction][value=jin_xuan]').check();
 await page.locator('#map-districts').click();
 await page.locator('#city-jump').selectOption('luzon');
 const areas=()=>map.locator('[data-district]').evaluateAll(ps=>ps.map(p=>[p.dataset.district,p.dataset.area]));
 const before=await areas();
 expect(before).toHaveLength(140);
 expect(wide).toHaveLength(0);
 if(!prefix){
  await page.route('**/assets/map-wide.webp*',route=>route.abort(),{times:1});
  await toggle.click();
  await expect(toggle).toBeEnabled();
  await expect(map).toHaveAttribute('data-projection','laea');
  expect(await areas()).toEqual(before);
 }
 await switchTo('eqc');
 expect(await areas()).toEqual(before);
 await expect(map.locator('[data-district=luzon]')).toHaveClass(/inspected/);
 const check=await map.evaluate(svg=>{
  const markers=[...svg.querySelectorAll('.city-hit[data-city]')];
  return markers.filter(el=>{
   const id=el.dataset.city,[x,y]=GameMapRegistration.position({id});
   const region=svg.querySelector('[data-district="'+id+'"]');
   return !region?.isPointInFill(new DOMPoint(x,y));
  }).map(el=>el.dataset.city);
 });
 expect(check).toEqual([]);
 await page.locator('#map-districts').click();
 const dims=await map.locator(':scope > image, #map-landscape > image').evaluateAll(imgs=>Promise.all(imgs.map(async el=>{
  const img=new Image();img.src=el.href.baseVal;await img.decode();
  return [img.naturalWidth,img.naturalHeight,el.width.baseVal.value,el.height.baseVal.value];
 })));
 expect(dims).toEqual([[5616,5400,1872,1800],[1872,1800,1872,1800]]);
 await shot('opening');
 for(const name of ['yueban','shule','java']){
  await page.locator('#map-landmark').selectOption(name);
  await expect(map).toHaveAttribute('data-zoom','3');
  const visible=await map.locator('[data-landmark='+name+'] path').evaluate(el=>{
   const p=el.getBoundingClientRect(),box=el.ownerSVGElement.getBoundingClientRect();
   return p.left>=box.left&&p.right<=box.right&&p.top>=box.top&&p.bottom<=box.bottom;
  });
  expect(visible,name).toBe(true);
 }
 await page.locator('#map-landmark').selectOption('all');
 await expect(map).toHaveAttribute('data-zoom','1');
 await switchTo('laea');
 await expect(map.locator('[data-landmark]')).toHaveCount(0);
 await page.locator('#begin').click();
 await expect(page.locator('body')).not.toHaveClass(/\bbusy\b/);
 const modal=page.locator('#event-dialog');
 for(let n=0;n<15&&await modal.isVisible();n++){
  const skip=modal.locator('[data-event-skip]');
  await (await skip.count()?skip:modal.locator('[data-event-next]')).click();
 }
 const flags=map.locator('.city-hit[data-city="wuling"] .banner-mark');
 await expect(flags).toHaveText('金');
 const count=await map.locator('[data-river-bridge]').count();
 expect(count).toBeGreaterThan(0);
 await switchTo('eqc');
 await expect(flags).toHaveText('金');
 await expect(map.locator('[data-river-bridge]')).toHaveCount(count);
 await expect(map.locator('.city-hit[data-city]')).toHaveCount(140);
 for(const lang of ['ja','zh-Hant']){
  await page.locator('#language').selectOption(lang,{force:true});
  await expect(map.locator('[data-landmark=java] text')).toHaveText(lang==='ja'?'ジャワ島':'爪哇島');
 }
 await shot('overview');
 await page.locator('#map-fullscreen').click();
 await expect(page.locator('#map-tray')).toBeVisible();
 await expect(map).toHaveAttribute('data-zoom','1');
 await expect.poll(()=>page.evaluate(()=>{
  const land=document.querySelector('[data-landmark=java] path').getBoundingClientRect();
  const bar=document.querySelector('#map-topics').getBoundingClientRect();
  return land.bottom<bar.top;
 })).toBe(true);
 await page.locator('#map-landmark').selectOption('java');
 await expect(map).toHaveAttribute('data-zoom','3');
 await page.locator('#map-tray [data-map-panel=exit]').click();
 await expect(page.locator('#map-tray')).toBeHidden();
 for(const name of ['shule','java']){
  await page.locator('#map-landmark').selectOption(name);
  await shot(name);
 }
 await page.locator('#map-landmark').selectOption('all');
 await page.locator('#map-topics [data-topic=realm]').click();
 await expect(map.locator('#realm-areas path').first()).toBeAttached();
 await shot('realms');
 await page.locator('#map-topics [data-topic=people]').click();
 await expect(map.locator('#people-marks [data-people-city]')).toHaveCount(140);
 await page.locator('#topic-index').click();
 await page.locator('[data-people-metric=density]').click();
 await page.keyboard.press('Escape');
 const densities=()=>map.locator('.people-column').evaluateAll(ns=>ns.map(n=>[n.dataset.site,n.dataset.density]));
 const wideDensity=await densities();
 expect(wideDensity.length).toBe(140);
 await switchTo('laea');
 expect(await densities()).toEqual(wideDensity);
 await expect(map.locator('#people-marks [data-people-city]')).toHaveCount(140);
 await expect(map.locator(':scope > image').first()).toHaveAttribute('href',/map-(regions|geographic-preview)/);
 expect(wide.every(([status])=>status===200||status===304)).toBe(true);
 expect(errors).toEqual([]);
 console.log('Districts',before.length,'city centres outside district',check.length,'bridges',count,'images',dims,'errors',errors);
});
