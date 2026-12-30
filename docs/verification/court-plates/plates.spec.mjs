import {test,expect} from '../../../tools/browser-tests/node_modules/@playwright/test/index.mjs';

test('scenario artwork, primary plate and campaign notes',async({page},info)=>{
 const mobile=info.project.name==='touch-chromium',errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.setViewportSize(mobile?{width:390,height:844}:{width:1672,height:941});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto('./#red-fleet');
 await page.locator('#game-loading-start').click({timeout:165000});
 await page.locator('#scenario').selectOption('mainland184-02');
 await page.mouse.move(550,15);
 const cards=page.locator('.court-chapter');
 await cards.first().scrollIntoViewIfNeeded();
 for(const lang of ['zh-Hant','ja']){
  if(lang==='ja')await page.evaluate(()=>GameI18n.setLocale('ja'));
  await page.evaluate(()=>document.fonts.ready);
  const metrics=await cards.evaluateAll(nodes=>nodes.map(card=>{
   const image=card.querySelector('img'),title=card.querySelector(':scope>span');
   if(!image)return null;
   const box=image.getBoundingClientRect(),left=card.getBoundingClientRect().left;
   return [(left-box.left)/box.width,box.right-title.getBoundingClientRect().left,
    title.scrollWidth-title.clientWidth];
  }));
  expect(metrics.length).toBeGreaterThanOrEqual(13);
  for(const dims of metrics){
   expect(dims).not.toBeNull();
   const [crop,overlap,overflow]=dims;
   expect(crop).toBeGreaterThanOrEqual(.30);
   expect(crop).toBeLessThan(.39);
   expect(overlap).toBeGreaterThan(0);
   expect.soft(overflow).toBeLessThanOrEqual(1);
  }
  await cards.first().locator('img').evaluate(img=>img.decode());
  const primary=await page.locator('#begin').evaluate(b=>[parseFloat(getComputedStyle(b).fontSize),b.scrollWidth-b.clientWidth]);
  if(!mobile&&lang==='zh-Hant'){
   // Measure the ink itself, independent of the font's line box. Exclude
   // the cloud relief and rim at both sides of the 339 x 70 reference.
   const png=await page.locator('#begin').screenshot();
   const ink=await page.evaluate(async data=>{
    const img=new Image();
    img.src='data:image/png;base64,'+data;
    await img.decode();
    const canvas=document.createElement('canvas');
    canvas.width=img.width; canvas.height=img.height;
    const ctx=canvas.getContext('2d');
    ctx.drawImage(img,0,0);
    const pixels=ctx.getImageData(0,0,img.width,img.height).data;
    const xs=[],ys=[];
    for(let y=9;y<img.height-9;y++)for(let x=65;x<img.width-65;x++){
     if(pixels[(y*img.width+x)*4]<75){xs.push(x);ys.push(y)}
    }
    return [xs,ys].map(a=>Math.max(...a)-Math.min(...a)+1);
   },png.toString('base64'));
   console.log({ink});
   expect(Math.abs(ink[0]-176)).toBeLessThanOrEqual(4);
   expect(Math.abs(ink[1]-41)).toBeLessThanOrEqual(2);
  }
  expect(primary[1]).toBeLessThanOrEqual(1);
  console.log({lang,mobile,cards:metrics.length,first:metrics[0],primary});
  await page.screenshot({path:info.outputPath(lang+'.png')});
 }
 await page.evaluate(()=>GameI18n.setLocale('zh-Hant'));
 await page.locator('#utility-menu summary').click();
 await page.locator('#rules').click();
 const notes=page.locator('.rules-body li');
 await expect(notes.first()).toContainText('開局');
 await expect(notes.nth(1)).toContainText('公開');
 await notes.first().scrollIntoViewIfNeeded();
 await page.evaluate(()=>document.fonts.ready);
 const session=await page.context().newCDPSession(page);
 await session.send('DOM.enable');
 await session.send('CSS.enable');
 const {root:{nodeId}}=await session.send('DOM.getDocument');
 const {nodeIds}=await session.send('DOM.querySelectorAll',{nodeId,selector:'.rules-body li'});
 const rows=await notes.allTextContents();
 expect(nodeIds.length).toBe(rows.length);
 for(const [i,id] of nodeIds.entries()){
  const {fonts}=await session.send('CSS.getPlatformFontsForNode',{nodeId:id});
  const han=rows[i].match(/[\u3000-\u9fff\uff01-\uff60]/gu)?.length||0;
  const reading=fonts.find(f=>f.postScriptName==='CourtReading-Regular');
  expect.soft(reading?.glyphCount,rows[i]).toBe(han);
  for(const f of fonts)expect.soft(f.postScriptName).toMatch(/^Court(Reading|Inscription(Text)?)-Regular$/);
 }
 console.log({mobile,notes:rows.length});
 await page.screenshot({path:info.outputPath('notes.png')});
 expect(errors).toEqual([]);
});
