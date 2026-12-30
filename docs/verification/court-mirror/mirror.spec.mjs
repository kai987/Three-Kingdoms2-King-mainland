import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('mirror artwork, scalloped return and unchanged navigation',async({page},info)=>{
 const mobile=info.project.name==='touch-chromium';
 const failures=[];
 page.on('pageerror',err=>failures.push(err.message));
 page.on('response',r=>{if(r.url().includes('/assets/')&&r.status()>=400)failures.push(r.url())});
 const el=s=>page.locator(s).first();
 async function trim(s,name,pseudo=null){
  const source=await el(s).evaluate((n,p)=>getComputedStyle(n,p).borderImageSource,pseudo);
  expect(source,s).toContain('/'+name+'.svg');
 }
 await page.setViewportSize(mobile?{width:390,height:844}:{width:1672,height:941});
 await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),mobile?'ja':'zh-Hant');
 await page.goto('./#red-fleet');
 const start=el('#game-loading-start'),back=el('#court-back');
 await start.waitFor({timeout:165000});
 await trim('#game-loading-cover','outer','::after');
 await start.click();
 await back.waitFor();
 await trim('#map-menu','date');
 await trim('.court-scroll','frame');
 await trim('.setup-fields','settings');
 await trim('.setup-ruler-portrait','ruler','::after');
 await trim('.court-chapter[aria-pressed=true]','chapter-selected','::after');
 const inspect=async()=>{
  await trim('#court-back','back');
  await expect(back).toHaveCSS('background-image','none');
  await expect(back).toHaveCSS('border-image-slice','13 fill');
  const size=await back.evaluate(n=>[n.offsetWidth,n.offsetHeight,n.scrollWidth-n.clientWidth]);
  expect(size[2]).toBeLessThanOrEqual(1);
  if(!mobile)expect(size.slice(0,2)).toEqual([132,46]);
  return size;
 };
 const size=await inspect();
 await back.scrollIntoViewIfNeeded();
 await page.screenshot({path:info.outputPath('return.png')});
 if(!mobile)await back.hover();
 await back.focus();
 expect(await inspect()).toEqual(size);
 await page.keyboard.press('Enter');
 await expect(start).toBeVisible();
 await start.click();
 await back.click();
 await expect(start).toBeVisible();
 await start.click();
 for(const [trigger,close] of [['#map-canals','#canal-book header button'],['#map-history','#history-close']]){
  await el(trigger).click();
  await trim(close,'back');
  await el(close).click();
  await expect(el(close)).toBeHidden();
 }
 await el('#begin').click();
 await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
 for(let i=0;i<20&&await el('#event-dialog').isVisible();i++){
  await el('#event-dialog :is([data-event-skip],[data-event-next])').click();
 }
 await trim('#map-menu','campaign');
 await trim('#main-menu','back');
 await trim('#map-tray [data-map-panel=exit]','back');
 await trim('#inspector','city');
 await trim('#map-topics','tabs');
 await trim('#end-turn','turn-selected');
 if(!mobile){
  const command=el('#city-command-tab-army');
  const other=el('#court-diplomacy');
  await command.click();
  await trim('#city-command-tab-army','action-selected');
  await other.hover();
  await trim('#court-diplomacy','action-hover');
 }
 console.log(JSON.stringify({mobile,size,failures}));
 expect(failures).toEqual([]);
});
