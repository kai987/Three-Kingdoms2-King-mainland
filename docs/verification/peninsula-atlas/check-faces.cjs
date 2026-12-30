// Run from repo root after faces.py, NODE_PATH=tools/browser-tests/node_modules.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:928,height:850}});
  await page.goto(pathToFileURL('build/verify/faces.html').href);
  const images=await page.locator('#all img').evaluateAll(nodes=>nodes.map(i=>[i.naturalWidth,i.naturalHeight,i.src]));
  assert.equal(images.length,340);
  assert.equal(new Set(images.map(row=>row[2])).size,340);
  for(const [w,h,src] of images)assert.deepEqual([w,h],[224,224],src);
  await page.screenshot({path:'build/verify/faces.jpg',quality:91});
  await page.setViewportSize({width:680,height:1080});
  for(const [label,name] of [['重繪 25 人','clerks'],['只看五官','features']]){
   await page.getByRole('button',{name:label}).click();
   const keys=await page.locator('#compare img:visible').evaluateAll(nodes=>nodes.map(n=>n.src));
   assert.equal(new Set(keys).size,25);
   assert(keys.every(key=>key.endsWith('-4.webp')));
   await page.locator('#compare').screenshot({path:'build/verify/'+name+'.jpg',quality:94});
  }
  console.log('Chromium decoded 340 distinct portrait paths at 224x224.');
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
