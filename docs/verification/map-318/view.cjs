'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const dir='build/m315/public/map318/';
fs.mkdirSync(dir,{recursive:true});
fs.copyFileSync(__dirname+'/view.html',dir+'index.html');
const regions=[...fs.readFileSync(__dirname+'/view.html','utf8').matchAll(/^ \['(\w+)',/gm)].map(row=>row[1]);
assert.equal(regions.length,8);
for(const region of regions){
 for(const side of ['before','after']){
  const file=region+'-'+side+'.png';
  fs.copyFileSync('build/m318/'+file,dir+file);
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const width of [1360,390]){
   const page=await browser.newPage({viewport:{width,height:940}});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto('http://127.0.0.1:8956/map318/');
   assert.equal(await page.locator('nav button').count(),regions.length);
   for(const button of await page.locator('nav button').all()){
    await button.click();
    await page.evaluate(async()=>{
     await Promise.all([...document.images].map(img=>img.decode()));
     if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
     if(before.naturalWidth!==after.naturalWidth||before.naturalHeight!==after.naturalHeight)throw Error('unpaired');
    });
    const zoom=page.locator('#zoom');
    await zoom.click();
    assert.equal(await page.locator('figure.zoom').count(),0);
    await zoom.click();
    assert.equal(await page.locator('figure.zoom').count(),1);
    const range=page.getByRole('slider');
    await range.press('End');assert.equal(await range.inputValue(),'100');
    await range.press('Home');assert.equal(await range.inputValue(),'0');
    await range.dblclick();assert.equal(await range.inputValue(),'50');
   }
   await page.locator('nav button').first().click();
   await page.screenshot({path:'build/m318/gallery-'+width+'.png',fullPage:true});
   assert.deepEqual(errors,[]);
   console.log(width,regions.length,'pairs, keyboard, reset, layout, zoom verified');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
