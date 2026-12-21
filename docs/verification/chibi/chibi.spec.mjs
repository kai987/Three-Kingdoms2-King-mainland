import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

for(const fallback of [false,true]){
 test('The third opening scene shows Zhou Yu'+(fallback?' with a failed primary request':''),async({page},info)=>{
  const mobile=info.project.name==='touch-chromium';
  const folder=mobile?'4k':'refined';
  const prefix='assets/loading/';
  const primary=prefix+folder+'/red-fleet.webp';
  if(fallback)await page.route('**/'+primary,route=>route.abort());
  await page.goto('./');
  const slide=page.locator('#game-loading-cover .cover-painting').nth(2);
  await expect(slide).toHaveAttribute('src',new RegExp((fallback?prefix+'red-fleet.webp':primary)+'$'));
  await expect(page.locator('#game-loading-start')).toBeEnabled({timeout:180000});
  const frame=await slide.evaluate(async img=>{
   await img.decode();
   return [img.naturalWidth,img.naturalHeight];
  });
  expect(frame).toEqual(mobile&&!fallback?[3840,2160]:[1672,941]);
  await expect(slide).toHaveCSS('opacity','1',{timeout:18000});
  await expect(page.locator('.cover-slide').first()).toHaveCSS('opacity','0');
  const caption=page.locator('.loading-cover-scenario');
  await expect(caption).toHaveText('208年・赤壁，周瑜督戰',{timeout:1500});
  const visible=await slide.evaluate(img=>{
   const w=img.clientWidth,h=img.clientHeight;
   const scale=Math.max(w/img.naturalWidth,h/img.naturalHeight);
   const [x,y]=getComputedStyle(img).objectPosition.split(' ').map(v=>parseFloat(v)/100);
   // Face, topknot and the burning sail immediately to his left.
   return [[.785,.377],[.89,.261],[.70,.46]].every(([u,v])=>{
    const px=(w-scale*img.naturalWidth)*x+u*scale*img.naturalWidth,py=(h-scale*img.naturalHeight)*y+v*scale*img.naturalHeight;
    return px>0&&px<w&&py>0&&py<h&&!document.elementFromPoint(px,py)?.closest('button,.loading-cover-heading');
   });
  });
  expect(visible).toBe(true);
  await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
  await page.screenshot({path:info.outputPath('zhou-yu.png'),scale:'css'});
  await expect(page.locator('.cover-slide').last()).toHaveCSS('opacity','1');
  await expect(caption).toHaveText('184年・黃巾之亂');
  await page.locator('#game-loading-start').click();
  await expect(page.locator('#game-loading-cover')).toBeHidden();
 });
}
