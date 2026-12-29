'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage();
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(process.argv[2]).href);
  for(const width of [1024,360]){
   await page.setViewportSize({width,height:760});
   const n=await page.evaluate(()=>{
    let count=0;
    for(const pair of el('pair').options)for(const seed of el('seed').options)for(const scene of el('scene').options){
     el('pair').value=pair.value;el('seed').value=seed.value;el('scene').value=scene.value;draw();
     if(document.documentElement.scrollWidth>innerWidth||/NaN|undefined|Infinity/.test(document.body.innerText)||
        el('rows').children.length!==8)throw Error([pair.value,seed.value,scene.value].join('/'));
     count++;
    }
    return count;
   });
   assert.equal(n,558);
   console.log(width,n,'passed');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
