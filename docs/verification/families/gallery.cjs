const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const fs=require('node:fs');
const path=require('node:path');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try {
  const page=await browser.newPage({viewport:{width:1180,height:900}});
  const gallery=path.join(__dirname,'gallery.html');
  await page.goto(pathToFileURL(gallery).href);
  assert.deepEqual(await page.locator('#book img').evaluateAll(images=>images.map(i=>i.naturalWidth)),Array(64).fill(224));
  await page.screenshot({path:path.join(__dirname,'gallery.png'),fullPage:true});
  await page.locator('#area').selectOption('1');
  await page.locator('[data-sex="2"]').click();
  assert.equal(await page.locator('#book img').count(),10);
  await page.locator('#book button').first().click();
  await page.locator('dialog[open]').waitFor();
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth));
  const dir='build/family/gallery';
  fs.mkdirSync(dir,{recursive:true});
  fs.copyFileSync(gallery,dir+'/index.html');
  for(let i=33;i<=96;i++)fs.copyFileSync('game/assets/frontier/kin-'+i+'.webp',dir+'/kin-'+i+'.webp');
  fs.writeFileSync(dir+'/index.html',fs.readFileSync(gallery,'utf8').replace('../../../game/assets/frontier/',''));
 } finally {await browser.close()}
})();
