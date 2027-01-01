'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs');
function pic(key,width){
 const bytes=fs.readFileSync('game/assets/'+key+'.webp');
 return '<img width='+width+' src="data:image/webp;base64,'+bytes.toString('base64')+'">';
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:900,height:456}});
  await page.setContent('<body style="margin:0;background:#130f0c"><div style="display:grid;grid-template-columns:400px 500px">'+
   pic('loading/history/record-183',400)+pic('event-scenes/works-dujiang',500)+'</div>'+pic('event-scenes/prevention-improved',670));
  await page.screenshot({path:process.argv[2]||'comparison.png'});
 }finally{await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
