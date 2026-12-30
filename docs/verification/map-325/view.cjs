const fs=require('node:fs'),assert=require('node:assert/strict');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const dir='build/m315/public/map325/';
fs.mkdirSync(dir,{recursive:true});
fs.copyFileSync(__dirname+'/view.html',dir+'index.html');
for(const file of fs.readdirSync('build/m325/')){
 if(/^(caption\d+|game\d+|yellow|yangtze|huai|liao|pearl)-(before|after)\.png$/.test(file))
  fs.copyFileSync('build/m325/'+file,dir+file);
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const [width,height] of [[1440,960],[390,844]]){
   const page=await browser.newPage({viewport:{width,height}});
   await page.goto('http://127.0.0.1:8956/map325/');
   const choices=page.locator('nav button');
   assert.equal(await choices.count(),7);
   for(const button of await choices.all()){
    await button.click();
    await page.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())));
    assert(await page.evaluate(()=>document.documentElement.scrollWidth===innerWidth));
    if(await page.locator('#scene').isVisible()){
     await page.locator('#after').click();
     assert.equal(await page.locator('input').inputValue(),'0');
     await page.locator('#before').click();
     assert.equal(await page.locator('input').inputValue(),'100');
    }else assert.equal(await page.locator('#type img').count(),4);
   }
   console.log(width,'seven comparisons loaded');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
