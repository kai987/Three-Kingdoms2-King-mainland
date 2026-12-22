'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  const results={};
  for(const name of ['grand','xu','yang','cangwu','badong','steppe','east']){
   const pair=results[name]={};
   for(const suffix of ['old','map']){
    const bytes=fs.readFileSync('build/m34/'+name+'-'+suffix+'.png');
    const counts=await page.evaluate(async src=>{
     const im=new Image();im.src=src;await im.decode();
     const c=document.createElement('canvas');c.width=im.width;c.height=im.height;
     const ctx=c.getContext('2d');ctx.drawImage(im,0,0);
     const data=ctx.getImageData(0,0,c.width,c.height).data;
     let green=0,gold=0;
     for(let i=0;i<data.length;i+=4){
      const r=data[i],g=data[i+1],b=data[i+2];
      if(g>r+5&&g>b+10)green++;
      if(r>145&&r>g*1.08&&g>b*1.65)gold++;
     }
     return {pixels:data.length/4,gold,green};
    },'data:image/png;base64,'+bytes.toString('base64'));
    pair[suffix]={...counts,sha256:crypto.createHash('sha256').update(bytes).digest('hex')};
   }
   assert.equal(pair.old.pixels,pair.map.pixels);
  }
  console.log(JSON.stringify(results,null,1));
  assert(results.xu.map.gold>results.xu.old.gold);
  assert(results.steppe.map.green<results.steppe.old.green);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
