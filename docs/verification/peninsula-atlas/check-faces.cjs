// Run from repo root after faces.py, NODE_PATH=tools/browser-tests/node_modules.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:928,height:850}});
  await page.goto(pathToFileURL('build/verify/faces.html').href);
  const images=await page.locator('img').evaluateAll(nodes=>nodes.map(i=>[i.naturalWidth,i.naturalHeight,i.src]));
  assert.equal(images.length,340);
  assert.equal(new Set(images.map(row=>row[2])).size,340);
  for(const [w,h,src] of images)assert.deepEqual([w,h],[224,224],src);
  await page.screenshot({path:'build/verify/faces.jpg',quality:91});
  console.log('Chromium decoded 340 distinct portrait paths at 224x224.');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
