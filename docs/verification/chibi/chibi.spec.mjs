import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

for(const fallback of [false,true]){
 test('The third opening scene shows Zhou Yu'+(fallback?' with a failed primary request':''),async({page},info)=>{
  const uhd=info.project.name!=='desktop-chromium';
  const folder=uhd?'4k':'refined';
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
  expect(frame).toEqual(uhd&&!fallback?[3840,2160]:[1672,941]);
  await expect(slide).toHaveCSS('opacity','1',{timeout:18000});
  await expect(page.locator('.cover-slide').first()).toHaveCSS('opacity','0');
  const caption=page.locator('.loading-cover-scenario');
  await expect(caption).toHaveText('208年・赤壁，周瑜督戰',{timeout:1500});
  const hidden=await slide.evaluate(img=>{
   const style=getComputedStyle(img);
   const left=parseFloat(style.paddingLeft),top=parseFloat(style.paddingTop);
   const w=img.clientWidth-left-parseFloat(style.paddingRight);
   const h=img.clientHeight-top-parseFloat(style.paddingBottom);
   const scale=Math.max(w/img.naturalWidth,h/img.naturalHeight);
   const [x,y]=style.objectPosition.split(' ').map(v=>parseFloat(v)/100);
   const points={leftEye:[.722,.156],rightEye:[.749,.145],topknot:[.751,.030],
    flagStart:[.870,.222],flagEnd:[.964,.049],clasp:[.724,.320],swordHand:[.859,.740],
    batonHand:[.517,.482],batonTip:[.402,.551],fire:[.443,.424],drum:[.549,.788]};
   return Object.entries(points).filter(([, [u,v]])=>{
    const px=(w-scale*img.naturalWidth)*x+u*scale*img.naturalWidth;
    const py=(h-scale*img.naturalHeight)*y+v*scale*img.naturalHeight;
    return px<=0||px>=w||py<=0||py>=h||
     document.elementFromPoint(left+px,top+py)?.closest('button,.loading-cover-heading');
   }).map(([name])=>name);
  });
  expect(hidden).toEqual([]);
  await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
  await page.screenshot({path:info.outputPath('zhou-yu.png'),scale:'css'});
  await expect(page.locator('.cover-slide').last()).toHaveCSS('opacity','1');
  await expect(caption).toHaveText('184年・黃巾之亂');
  await page.locator('#game-loading-start').click();
  await expect(page.locator('#game-loading-cover')).toBeHidden();
 });
}
