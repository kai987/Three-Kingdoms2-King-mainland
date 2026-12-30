'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1024,height:768}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(process.argv[2]).href);
  for(const [width,height] of [[1024,768],[360,720]]){
   await page.setViewportSize({width,height});
   const count=await page.evaluate(()=>{
    let checked=0;
    for(const pair of $('pair').options){
     $('pair').value=pair.value;
     for(const scene of $('scene').options)for(const seed of $('seed').options){
      $('scene').value=scene.value;
      $('seed').value=seed.value;
      render();
      const n=(seed.value?1:2)*(scene.value?1:30);
      if($('rows').children.length!==n||/NaN|undefined|Infinity/.test(document.body.textContent)||
         document.documentElement.scrollWidth>innerWidth)throw Error([innerWidth,pair.value,scene.value,seed.value].join(' '));
      checked++;
     }
    }
    $('scene').value=$('seed').value='';
    render();
    return checked;
   });
   assert.equal(count,558);
   await page.locator('#rows button').first().click();
   assert.equal(await page.locator('#rows tr').count(),1);
   console.log('width',width,'verified',count,'filter combinations and drill-down');
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
