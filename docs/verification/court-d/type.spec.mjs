import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('D lettering on setup, city, utility menu and facility dialog',async({page},info)=>{
 const mobile=info.project.name==='touch-chromium', errors=[];
 const el=selector=>page.locator(selector).first();
 const shot=name=>page.screenshot({path:info.outputPath(name+'.png')});
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/assets/'))errors.push(r.url())});
 await page.setViewportSize(mobile?{width:390,height:844}:{width:1672,height:941});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto('./#red-fleet');
 const session=await page.context().newCDPSession(page);
 await session.send('DOM.enable');
 await session.send('CSS.enable');
 // Check actual glyph sources, including descendants. A CSS family list alone
 // would miss fallback to local Songti or the browser UI font.
 async function inspect(selectors,ja=false){
  await page.evaluate(()=>document.fonts.ready);
  const {root:{nodeId}}=await session.send('DOM.getDocument');
  const result={};
  for(const selector of selectors){
   const target=await session.send('DOM.querySelector',{nodeId,selector});
   const {fonts}=await session.send('CSS.getPlatformFontsForNode',target);
   result[selector]=fonts.map(f=>f.postScriptName);
   expect.soft(fonts.length,selector).toBeGreaterThan(0);
   for(const f of fonts)expect.soft(f.postScriptName,selector).toMatch(ja?/^Court(Inscription(Text)?|BrushJP)-Regular$/:selector.includes('journal-text')?/^Court(Inscription(Text)?|Reading)-Regular$/:/^CourtInscription(Text)?-Regular$/);
  }
  console.log(JSON.stringify(result));
 }
 await el('#game-loading-start').waitFor({timeout:165000});
 await inspect(['#game-loading-start']);
 await el('#game-loading-start').click();
 await expect(el('input[name=faction]:checked')).toHaveValue('wu');
 const stats=['.court-seat','.court-cities',...['troops','grain','gold','reserve','officers'].map(k=>'[data-resource='+k+']')].map(s=>'#setup-summary '+s);
 await inspect(stats);
 await shot('setup');
 if(!mobile){
  await page.evaluate(()=>GameI18n.setLocale('ja'));
  await inspect(stats,true);
  await shot('japanese');
  await page.evaluate(()=>GameI18n.setLocale('zh-Hant'));
 }
 await el('#scenario').selectOption('mainland184-02');
 await el('input[name=faction][value=ding_yuan]').check();
 await el('#difficulty').selectOption('hard');
 await el('#begin').click();
 await page.waitForFunction(()=>!!document.querySelector('#end-turn')&&!document.body.classList.contains('busy'));
 for(let i=0;i<20&&await el('#event-dialog').isVisible();i++)await el('#event-dialog :is([data-event-skip],[data-event-next])').click();
 await el('#city-command-tab-town').click();
 await shot('city');
 await inspect(['.court-stats dt','.court-stats dd','.court-stats div:nth-child(2) dd','.city-brief p.small','#city-command-tab-town',
   '.resources dt','.resources dd','.command-books',...(mobile?[]:['#date','#utility-menu summary'])]);
 const plates=await page.locator('.court-stats>div:first-child>*').evaluateAll(parts=>parts.map(p=>[p.offsetTop,p.offsetHeight]));
 expect(plates).toHaveLength(2);
 expect(plates[0]).toEqual(plates[1]);
 if(!mobile){
  const summary=el('#utility-menu summary');
  const centers=await summary.evaluate(s=>{
   const b=s.getBoundingClientRect(),t=s.querySelector('span:not([hidden])').getBoundingClientRect();
   return [b.y+b.height/2,t.y+t.height/2];
  });
  expect(Math.abs(centers[0]-centers[1])).toBeLessThanOrEqual(1);
  await summary.click();
  await inspect(['#utility-menu #library','#language']);
  await summary.click();
 }
 const state=()=>page.evaluate(()=>JSON.stringify(view.game));
 const before=await state();
 const report=el('#journal-expand');
 await report.click();
 await expect(el('.journal-history')).toBeVisible();
 await expect(page.locator('.journal-history li')).toHaveCount(await page.evaluate(()=>view.game.log.length));
 await inspect(['.journal-history .journal-date','.journal-history .journal-text']);
 await shot('journal');
 await el('#dialog-language').selectOption('ja');
 await expect(el('#dialog-title')).toContainText('報告');
 await el('#dialog-language').selectOption('zh-Hant');
 await page.keyboard.press('Escape');
 await expect(report).toBeFocused();
 expect(await state()).toBe(before);
 // Populate a long read-only snapshot in this isolated test tab only.
 await page.evaluate(()=>{
  window.oldLog=view.game.log;
  view.game.log=Array.from({length:200},(_,i)=>'184年2月上旬　戰報 '+i+' <img src=x>');
 });
 await report.click();
 await expect(page.locator('.journal-history li')).toHaveCount(200);
 await expect(el('.journal-history li')).toContainText('199 <img src=x>');
 await expect(page.locator('.journal-history img')).toHaveCount(0);
 expect(await el('.journal-history').evaluate(n=>n.scrollHeight>n.clientHeight&&n.clientWidth===n.scrollWidth)).toBe(true);
 await el('#dialog [data-cancel]').click();
 await page.evaluate(()=>{view.game.log=window.oldLog;delete window.oldLog});
 expect(await state()).toBe(before);
 await el('#city-facilities').click();
 await expect(el('#dialog')).toBeVisible();
 await shot('facilities');
 await inspect(['#dialog h2','#dialog button:not([hidden])']);
 expect(errors).toEqual([]);
});
