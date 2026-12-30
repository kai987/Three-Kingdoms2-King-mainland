import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('illustrated cover, ruler plates and campaign menu materials',async({page},info)=>{
 const mobile=info.project.name==='touch-chromium';
 const el=selector=>page.locator(selector);
 const shot=name=>page.screenshot({path:info.outputPath(name+'.jpg'),quality:88});
 const loaded=new Set(),errors=[];
 page.on('pageerror',error=>errors.push(error.message));
 page.on('response',response=>{
  const url=new URL(response.url());
  if(url.pathname.includes('/assets/ui20/')&&response.ok())loaded.add(url.pathname.split('/').pop());
  if(url.pathname.includes('/assets/')&&response.status()>=400)errors.push(url.pathname);
 });
 await page.addInitScript(locale=>localStorage.setItem('three-kingdoms-language',locale),mobile?'ja':'zh-Hant');
 if(!mobile)await page.setViewportSize({width:1672,height:940});
 await page.goto('./');
 const start=el('#game-loading-start'),art=el('#game-loading-title .court-title-art');
 await start.waitFor({timeout:165000});
 await expect(el('#game-loading-title')).toHaveAttribute('data-brush','ready');
 await expect(art).toBeVisible();
 expect(await art.evaluate(img=>[img.naturalWidth,img.naturalHeight])).toEqual([2172,724]);
 const controls=el('#game-loading-start,#title-actions button');
 await expect(controls).toHaveCount(6);
 const icons=await controls.evaluateAll(nodes=>nodes.map(node=>{
  const icon=getComputedStyle(node,'::before');
  return [icon.backgroundImage,icon.backgroundPosition];
 }));
 expect(icons.every(([url])=>url.includes('ui20/menu.webp'))).toBe(true);
 expect(new Set(icons.map(([,position])=>position)).size).toBe(6);
 await shot('title');
 const sizes=mobile?[[390,844],[844,390],[390,844]]:[[1920,1080],[1280,720],[1672,940]];
 for(const [width,height] of sizes){
  await page.setViewportSize({width,height});
  await expect(el('#title-credits')).toBeInViewport({ratio:.98});
  expect(await controls.evaluateAll(nodes=>nodes.every(node=>{
   const r=node.getBoundingClientRect();
   return r.top>=0&&r.left>=0&&r.bottom<=innerHeight+1&&r.right<=innerWidth+1&&node.scrollWidth<=node.clientWidth+1;
  })),width+'x'+height).toBe(true);
 }
 if(!mobile){
  await el('#title-settings').hover();
  await expect(el('#title-settings')).toHaveCSS('background-image',/ui20\/surfaces\.webp/);
  await page.emulateMedia({forcedColors:'active'});
  await expect(art).toBeHidden();
  await expect(el('.loading-cover-name')).toHaveCSS('opacity','1');
  await page.emulateMedia({forcedColors:'none'});
 }
 await el('#cover-switch').click();
 await expect(art).toBeHidden();
 await expect(el('.loading-cover-name')).toHaveCSS('opacity','1');
 await el('#cover-switch').click();
 await expect(art).toBeVisible();
 await start.click();
 await el('#scenario').selectOption('mainland208-10');
 const portrait=el('#setup-summary .portrait-frame');
 for(const [faction,position] of [['shu','50%'],['wu','100%'],['wei','0%']]){
  await el('input[name=faction][value='+faction+']').check();
  await expect(portrait).toHaveCSS('background-image',/ui20\/court-rulers\.webp/);
  await expect(portrait).toHaveCSS('background-position-x',position);
 }
 await expect.poll(()=>[...loaded].sort()).toEqual(['court-rulers.webp','menu.webp','surfaces.webp','title.webp']);
 await shot('scenario');
 await el('#begin').click();
 await el('#end-turn').waitFor({state:'attached',timeout:90000});
 await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
 for(let i=0;i<20&&await el('#event-dialog').isVisible();i++){
  const skip=el('#event-dialog [data-event-skip]');
  await (await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
 }
 if(!await el('#city-command-tab-army').isVisible())await el('#inspector-toggle').click();
 await el('#city-command-tab-army').click();
 await expect(el('.court-orders button')).toHaveCount(6);
 await expect(el('#city-command-tab-army')).toHaveCSS('background-image',/ui20\/surfaces\.webp/);
 await shot('city');
 await el('#court-diplomacy').click();
 await expect(el('#dialog .dialog-actions')).toHaveCSS('background-image',/ui20\/surfaces\.webp/);
 await shot('diplomacy');
 await page.keyboard.press('Escape');
 await expect(el('#dialog')).toBeHidden();
 expect(errors).toEqual([]);
});

test('missing wordmark keeps the text title and start action',async({page},info)=>{
 test.skip(info.project.name!=='desktop-chromium','one desktop request failure suffices');
 let blocked=false;
 await page.route('**/assets/ui20/title.webp*',route=>{blocked=true;return route.abort()});
 await page.goto('./');
 await page.locator('#game-loading-start').waitFor({timeout:165000});
 expect(blocked).toBe(true);
 await expect(page.locator('.court-title-art')).toBeHidden();
 await expect(page.locator('.loading-cover-name')).toHaveCSS('opacity','1');
 await page.locator('#game-loading-start').click();
 await expect(page.locator('#scenario')).toBeVisible();
});
