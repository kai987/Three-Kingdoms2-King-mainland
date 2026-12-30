import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

const baseline=process.env.READ_BASE==='1';
test('menu trim, action states and nested controls',async({page},info)=>{
 const mobile=info.project.name==='touch-chromium',errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/assets/'))errors.push(r.url())});
 const el=s=>page.locator(s);
 const shot=name=>page.screenshot({path:info.outputPath(name+'.jpg'),quality:95});
 const plate=async(selector,asset,property='background-image')=>{
  if(!baseline)await expect.soft(el(selector)).toHaveCSS(property,new RegExp('/controls/'+asset+'[.]svg'));
 };
 const check=async(name,selector)=>{
  const rows=await el(selector).evaluateAll(nodes=>nodes.filter(n=>n.offsetWidth&&n.offsetHeight).map(n=>{
   const style=getComputedStyle(n);
   const asset=[style.borderImageSource,style.backgroundImage].join(' ').match(/controls\/([\w-]+)\.svg/);
   return {key:n.id||n.className||n.tagName,trim:asset?.[1]||'-',over:n.scrollWidth-n.clientWidth};
  }));
  const missing=rows.filter(row=>row.trim==='-'||row.over>1);
  console.log(JSON.stringify({name,mobile,count:rows.length,missing}));
  if(!baseline){
   expect.soft(rows.length,name).toBeGreaterThan(0);
   expect.soft(missing,name).toEqual([]);
  }
 };
 await page.setViewportSize(mobile?{width:390,height:844}:{width:1672,height:941});
 await page.addInitScript(locale=>localStorage.setItem('three-kingdoms-language',locale),mobile?'ja':'zh-Hant');
 await page.goto('./#red-fleet');
 await el('#game-loading-start').waitFor({timeout:165000});
 await plate('#game-loading-start','main-selected');
 await shot('cover');
 const dividers=await el('#title-actions button').evaluateAll(nodes=>nodes.map(n=>{
  const s=getComputedStyle(n,'::after');
  return [s.width,s.height,s.outlineOffset,s.backgroundColor,s.top];
 }));
 console.log(JSON.stringify({mobile,dividers}));
 if(!baseline){
  expect(dividers).toHaveLength(5);
  for(const [w,h,offset,fill,top] of dividers){
   expect(w).toBe(h);
   expect(parseFloat(offset)).toBeLessThan(0);
   expect(fill).toBe('rgb(17, 24, 18)');
   expect(Math.abs(parseFloat(h)/2+parseFloat(top))).toBeLessThanOrEqual(1);
   if(!mobile)expect(w).toBe('14px');
  }
 }
 await check('cover','#game-loading-start,#cover-switch,.loading-cover-sound');
 if(!mobile&&!baseline){
  await el('#title-settings').hover();
  await plate('#title-settings','main-selected');
 }
 await el('#title-settings').click();
 await el('#dialog').waitFor();
 await check('settings','#dialog button');
 await shot('settings');
 await page.keyboard.press('Escape');
 await el('#game-loading-start').click();
 await el('input[name=faction][value=wei]').check();
 await plate('#begin','start-selected');
 await expect(el('.court-banner')).toHaveAttribute('data-mark','曹');
 if(!baseline)expect(await el('.court-banner').evaluate(n=>getComputedStyle(n,'::after').content)).toContain('曹');
 await shot('scenario');
 await check('setup','#map-menu button,#map-dock button,#inspector>.actions button,#court-choose');
 await el('#begin').click();
 await el('#end-turn').waitFor({state:'attached',timeout:90000});
 await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
 for(let i=0;i<20&&await el('#event-dialog').isVisible();i++){
  const skip=el('#event-dialog [data-event-skip]');
  await (await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
 }
 await el('#city-command-tab-army').click();
 await el('#inspector').evaluate(n=>n.scrollTop=0);
 await check('city','.court-orders button,.city-command-panel button,#end-turn,#disaster-advice,#map-topics');
 await plate('#end-turn','turn-selected','border-image-source');
 if(!baseline)await expect.soft(el('#map-topics button[aria-pressed=true]').first()).toHaveCSS('background-image','none');
 await plate('#city-command-tab-army','action-selected','border-image-source');
 await plate('#court-diplomacy','action-normal','border-image-source');
 await plate('#recruit','shortcut-normal','border-image-source');
 await shot('city');
 await el('#court-diplomacy').click();
 await el('#dialog').waitFor();
 await check('diplomacy','#dialog button');
 await shot('diplomacy');
 expect(errors).toEqual([]);
});
