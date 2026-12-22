'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const output='build/road-study-5ccedb40/public/canals/',source='build/m39/';
fs.mkdirSync(output+'stages',{recursive:true});
const rows=JSON.parse(fs.readFileSync(source+'stages/locations.json'));
const locations=Object.fromEntries(rows.map(r=>[r.key,r]));
const template=fs.readFileSync(__dirname+'/gallery.html','utf8');
fs.writeFileSync(output+'index.html',template.replace('/*LOCATIONS*/{}',JSON.stringify(locations)));
for(const scene of ['xin','confluence','bian','pogang','regional','overview']){
 for(const side of ['old','new']){
  const file=scene+'-'+side+'.png';
  fs.copyFileSync(source+file,output+file);
 }
}
for(const {key} of rows){
 for(const suffix of ['before','work','old','new']){
  const file='stages/'+key+'-'+suffix+'.png';
  fs.copyFileSync(source+file,output+file);
 }
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const width of [1360,390]){
   const page=await browser.newPage({viewport:{width,height:850}});
   const errors=[],loaded=new Set();
   page.on('pageerror',err=>errors.push(err.message));
   await page.goto('http://127.0.0.1:8956/canals/');
   const inspect=async()=>{
    const sources=await page.evaluate(async()=>{
     if(document.documentElement.scrollWidth>innerWidth)throw Error('overflow');
     return Promise.all(Array.from(document.images,async i=>{await i.decode();return i.src}));
    });
    for(const src of sources)loaded.add(src);
   };
   await inspect();
   await page.screenshot({path:source+'page-'+width+'.png'});
   for(const group of await page.locator('#groups button').all()){
    await group.click();
    for(const location of await page.locator('#areas button').all()){
     await location.click();
     if(await page.locator('#phase').isVisible()){
      for(const stage of await page.locator('#phase button').all()){
       await stage.click();await inspect();
      }
     }else await inspect();
    }
   }
   await page.locator('#style button').last().click();
   await page.locator('#wiper').press('ArrowRight');
   assert.equal(await page.locator('#wiper').inputValue(),'51');
   assert.deepEqual(errors,[]);
   assert.equal(loaded.size,68);
   console.log(width,loaded.size,'images decoded, no overflow, slider OK');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
