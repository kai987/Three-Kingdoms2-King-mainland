'use strict';
const assert=require('node:assert/strict');
const {chromium}=require('../browser-tests/node_modules/playwright');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1250,height:820}});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(pathToFileURL(require('node:path').resolve('tools/shore/index.html')).href);
  const result=await page.evaluate(()=>{
   const rows=[];
   $('place').value='睢水與淮水';
   for(const [date,owners] of Object.entries(ShoreOwners)){
    if(date==='20001'&&owners.hefei!=='wu')throw Error('Guandu owner');
    $('epoch').value=date;
    draw();
    const size=document.querySelector('#river-cut path').getAttribute('d').length;
    rows.push([date,$('key').textContent,size]);
   }
   $('epoch').value='20810';
   Object.assign(ShoreOwners[20810],{qiao:'shu',pengcheng:'neutral',xiapi:'shu',guangling:'wu',jiujiang:'wu'});
   draw();
   return rows;
  });
  assert.equal(result.length,30);
  await page.screenshot({path:'build/court58/survey.jpg',quality:92});
  await page.locator('#route').uncheck();
  assert.equal(await page.locator('#river-cut').count(),0);
  assert.equal(await page.locator('#overlay path[stroke="#ffda85"][stroke-dasharray]').count(),1);
  assert.deepEqual(errors,[]);
  console.log(result.map(r=>r.join('\t')).join('\n'));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
