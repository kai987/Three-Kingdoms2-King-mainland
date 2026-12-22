import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

const baseline=process.env.READ_BASE==='1';
test('reference framing, toolbar balances and army commands',async({page},info)=>{
 const errors=[],el=selector=>page.locator(selector);
 const shot=name=>page.screenshot({path:info.outputPath(name+'.jpg'),quality:90});
 const size=async(width,height)=>{
  await page.setViewportSize({width,height});
  await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>requestAnimationFrame(done)))));
 };
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await size(1672,941);
 await page.goto('./');
 const start=el('#game-loading-start');
 await start.waitFor({timeout:165000});
 await expect(el('#game-loading-title')).toHaveAttribute('data-brush','ready');
 const button=await start.boundingBox();
 await shot('title');
 await start.click();
 await el('#scenario').selectOption('mainland208-10');
 await el('input[name=faction][value=wei]').check();
 const heading=await el('#court-era>span').evaluate(node=>{
  const r=document.createRange();r.selectNodeContents(node);
  const b=r.getBoundingClientRect();return b.left+b.width/2;
 });
 const portrait=await el('#setup-summary .portrait-frame').boundingBox();
 const zoom=await el('#world-map').getAttribute('data-zoom');
 const labels=await el('#map-names [data-city-label]').count();
 await expect(el('#court-choose')).toBeInViewport({ratio:.95});
 await shot('scenario');
 console.log(JSON.stringify({button,heading,portrait,zoom,labels}));
 if(!baseline){
  expect(Math.abs(button.y-304)).toBeLessThan(10);
  expect(Math.abs(button.x-78)).toBeLessThan(8);
  expect(Math.abs(button.width-402)).toBeLessThan(12);
  expect(Math.abs(heading-836)).toBeLessThan(15);
  expect(portrait.height).toBeGreaterThan(340);
  expect(zoom).toBe('2.5');
  await el('#all-map').click();
  await el('[data-chapter="mainland207-09"]').click();
  await expect(el('#world-map')).toHaveAttribute('data-zoom','1');
  await el('[data-chapter="mainland208-10"]').click();
  await el('input[name=faction][value=wei]').check();
 }
 await el('#region').click();
 await expect(el('#world-map')).toHaveAttribute('data-zoom','3');
 await el('#begin').click();
 await el('#end-turn').waitFor({state:'attached',timeout:90000});
 await page.waitForFunction(()=>!document.body.classList.contains('busy')&&!document.querySelector('#begin'));
 for(let i=0;i<20&&await el('#event-dialog').isVisible();i++){
  const skip=el('#event-dialog [data-event-skip]');
  await (await skip.count()?skip:el('#event-dialog [data-event-next]')).click();
 }
 await el('#city-command-tab-army').click();
 await expect(el('#disaster-advice')).toBeVisible();
 for(const [width,height] of [[1672,941],[1920,1080],[1500,820],[1440,900],[1280,800],[1280,720],[1024,820]]){
  await size(width,height);
  await el('#inspector').evaluate(node=>node.scrollTop=0);
  const row=await page.evaluate(()=>{
   const rect=s=>document.querySelector(s).getBoundingClientRect();
   const gold=rect('#inspector .resources'),book=rect('#inspector .command-books');
   const header=rect('.topbar'),report=rect('.journal'),orders=rect('.court-orders');
   return {width:innerWidth,height:innerHeight,orders:orders.height,
    clearance:rect('#city-command-footer').top-rect('#recruit').bottom,
    overflow:document.documentElement.scrollWidth-innerWidth,
    anchored:gold.top>=header.top&&book.bottom<=header.bottom&&gold.right<=book.left+.1&&book.right<=report.left};
  });
  console.log(JSON.stringify(row));
  if(width===1672)await shot('city');
  if(!baseline){
   expect.soft(row.clearance,width+'x'+height).toBeGreaterThanOrEqual(0);
   expect.soft(row.overflow).toBeLessThanOrEqual(1);
   if(width>=1500)expect.soft(row.anchored).toBe(true);
   if(width===1672)expect.soft(row.orders).toBeGreaterThan(240);
  }
 }
 expect(errors).toEqual([]);
});

test('Chibi link loads the plates, selects Wu and keeps ruler identity',async({page},info)=>{
 test.skip(baseline,'The old build has no Chibi deep link');
 const loaded=new Set(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{
  const path=new URL(r.url()).pathname;
  if(path.includes('/assets/court/')){
   if(r.ok())loaded.add(path.split('/').pop());else errors.push(path);
  }
 });
 await page.setViewportSize({width:1672,height:941});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto('./#red-fleet');
 const start=page.locator('#game-loading-start');
 await start.waitFor({timeout:165000});
 await expect(page.locator('.cover-painting').first()).toHaveJSProperty('naturalWidth',1672);
 await expect(page.locator('.loading-cover-scenario')).toContainText('周瑜');
 await page.screenshot({path:info.outputPath('chibi.jpg'),quality:92});
 await start.click();
 await expect(page.locator('#scenario')).toHaveValue('mainland208-10');
 await expect(page.locator('input[name=faction]:checked')).toHaveValue('wu');
 const portrait=page.locator('#setup-summary .portrait-frame');
 const art=()=>portrait.evaluate(n=>getComputedStyle(n,'::before').backgroundImage);
 expect(await art()).not.toContain('cao.webp');
 await page.locator('input[name=faction][value=wei]').check();
 await expect.poll(art).toContain('cao.webp');
 await expect.poll(()=>[...loaded].sort()).toEqual(['cao.webp','frame.svg','red-cliffs.webp','resources.webp']);
 await page.locator('input[name=faction][value=shu]').check();
 expect(await art()).not.toContain('cao.webp');
 expect(errors).toEqual([]);
});
