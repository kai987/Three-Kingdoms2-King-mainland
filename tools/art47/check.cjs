'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const base=process.argv[2]||pathToFileURL('build/art31/local/covers40/oil47/index.html').href;
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  for(const width of [390,1440]){
   await page.setViewportSize({width,height:width===390?844:900});
   await page.goto(base+'#record-163');
   assert.equal(await page.locator('article').count(),34);
   assert.equal(await page.locator('article[id^="royal-"]').count(),19);
   assert.equal(await page.locator('.detail').count(),15);
   const top=await page.locator('#record-163').evaluate(el=>el.getBoundingClientRect().top);
   assert(top>=0&&top<10,'deep link '+top);
   await page.evaluate(()=>window.ready);
   await page.evaluate(()=>Promise.all([...document.querySelectorAll('figure img')].map(i=>i.decode())));
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   const pic=page.locator('dialog img');
   for(const id of ['royal-4','royal-7','royal-1173']){
    await page.goto(base+'#'+id);
    await page.locator('#'+id+' figure a').last().click();
    for(const folder of ['after','before']){
     assert.equal(await pic.getAttribute('src'),folder+'/'+id+'.webp');
     assert.equal(await pic.evaluate(i=>i.classList.contains('mirror')),id==='royal-1173');
     await page.locator('#toggle').click();
    }
    await page.keyboard.press('Escape');
   }
   for(const id of ['record-020','record-154','record-143','record-163','record-062','record-179','ganlu']){
    await page.goto(base+'#'+id);
    await page.locator('#'+id+' .detail a').last().click();
    assert.equal(await pic.getAttribute('src'),'detail/'+id+'.webp');
    assert.equal(await pic.evaluate(i=>i.classList.contains('mirror')),false);
    await page.locator('#toggle').click();
    assert.equal(await pic.getAttribute('src'),'prior/'+id+'.webp');
    await page.keyboard.press('Escape');
   }
   await page.goto(base+'#record-155');
   await page.locator('#record-155 .detail a').first().click();
   for(const file of ['first-fit.webp','detail/record-155.webp','prior/record-155.webp']){
    assert.equal(await pic.getAttribute('src'),file);
    await pic.evaluate(i=>i.decode());
    await page.locator('#toggle').click();
   }
   await page.keyboard.press('Escape');
   await page.goto(base+'#top');
   await page.locator('article').first().locator('img').first().click();
   for(const file of ['original.webp','after/191-10.webp','before/191-10.webp']){
    assert.equal(await pic.getAttribute('src'),file);
    await pic.evaluate(i=>i.decode());
    await page.keyboard.press('ArrowRight');
   }
   await page.locator('#close').click();
   await page.evaluate(()=>window.scrollTo(0,0));
   await page.screenshot({path:'build/art47/check/gallery-'+width+'.jpg',quality:89});
  }
  const n=await page.evaluate(async()=>{
   const files=new Set([...document.querySelectorAll('a')].map(el=>el.href).filter(u=>u.endsWith('.webp')));
   for(const url of files){
    const img=new Image();img.src=url;await img.decode();
    if(url.includes('/large/')&&(img.naturalWidth!==3840||img.naturalHeight!==2160))throw Error(url);
    if(url.includes('/royal-')&&(img.naturalWidth!==1080||img.naturalHeight!==1080))throw Error(url);
   }
   return files.size;
  });
  assert.equal(n,117);
  assert.deepEqual(errors,[]);
  const info={browser:browser.version(),widths:[390,1440],paintings:15,details:15,portraits:19,images:n,errors};
  fs.writeFileSync('docs/verification/art47/gallery.json',JSON.stringify(info,null,2)+'\n');
  console.log(info);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
