'use strict';
// Optional visual review. Measure decoded RGB without modifying the images.
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const fs=require('node:fs'),crypto=require('node:crypto');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  for(const file of process.argv.slice(2)){
   const bytes=fs.readFileSync(file);
   const rows=await page.evaluate(async src=>{
    const im=new Image();im.src=src;await im.decode();
    const c=document.createElement('canvas');c.width=im.width;c.height=im.height;
    const g=c.getContext('2d');g.drawImage(im,0,0);
    const data=g.getImageData(0,0,c.width,c.height).data;
    const sets={dark:[],mid:[],lit:[],cool:[]};
    for(let i=0;i<data.length;i+=4){
     const r=data[i],g=data[i+1],b=data[i+2],l=.3*r+.59*g+.11*b;
     if(l<20||l>205)continue;
     sets[b>r+15?'cool':l<68?'dark':l<126?'mid':'lit'].push([r,g,b,Math.max(r,g,b)-Math.min(r,g,b)]);
    }
    return Object.entries(sets).map(([key,v])=>[key,Math.round(400*v.length/data.length),
      ...[0,1,2,3].map(i=>Math.round(v.reduce((n,a)=>n+a[i],0)/v.length))]);
   },'data:image/png;base64,'+bytes.toString('base64'));
   console.log(JSON.stringify({file,sha256:crypto.createHash('sha256').update(bytes).digest('hex'),rows}));
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
