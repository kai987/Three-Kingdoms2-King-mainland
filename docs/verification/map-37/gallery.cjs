'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const output='build/road-study-5ccedb40/public/river37/';
fs.mkdirSync(output,{recursive:true});
fs.copyFileSync(__dirname+'/gallery.html',output+'index.html');
for(const key of ['bajun','badong','nanjun','jiangxia','chaisang','danyang','runan','jiujiang','guangling']){
 for(const v of ['old','new'])fs.copyFileSync('build/m37/'+key+'-'+v+'.png',output+key+'-'+v+'.png');
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const [width,height] of [[1440,900],[1024,768],[390,844]]){
   const page=await browser.newPage({viewport:{width,height}});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(!r.ok())errors.push(r.url())});
   await page.goto('http://127.0.0.1:8956/river37/');
   let pairs=0;
   for(const basin of await page.locator('#basin button').all()){
    await basin.click();
    for(const btn of await page.locator('#areas button').all()){
     await btn.click();
     await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
     const [a,b]=await page.evaluate(()=>[...document.images].map(im=>[im.naturalWidth,im.naturalHeight,im.clientWidth,im.clientHeight]));
     assert.deepEqual(a,b);
     assert.ok(a[0]>900);
     assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
     if(await btn.textContent()==='寿春 · 中游')await page.screenshot({path:'build/m37/gallery-'+width+'.png',fullPage:true});
     pairs++;
    }
   }
   assert.equal(pairs,9);
   await page.locator('#style button').last().click();
   const rect=await page.locator('#compare').boundingBox();
   await page.mouse.move(rect.x+rect.width*.4,rect.y+80);
   await page.mouse.down();await page.mouse.move(rect.x+rect.width*.63,rect.y+80,{steps:5});await page.mouse.up();
   assert.equal(await page.locator('#wiper').inputValue(),'63');
   await page.locator('#style button').first().click();
   assert.equal(await page.locator('#wiper').isVisible(),false);
   assert.deepEqual(errors,[]);
   console.log(width,pairs,'matched pairs loaded, slider, columns and width OK');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
