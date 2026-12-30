'use strict';
// Locate the three strongest horizontal scene changes, then encode the
// original paintings with a small safety inset on each edge.
const fs=require('node:fs'), {execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const inputs=fs.readFileSync(__dirname+'/sources.sha256','utf8').trim().split('\n').map(row=>row.split('  ')[1]);
const correctedLuBu=inputs.pop();
const keys=fs.readFileSync('source/remake/history_stories.py','utf8').split('\n')
 .filter(row=>/^[a-z]+\|\d{5}\|/.test(row)).map(row=>row.split('|')[0]);
if(keys.length!==inputs.length*4)throw Error('wrong number of scenes');
execFileSync('shasum',['-a','256','-c',__dirname+'/sources.sha256']);
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
 const page=await browser.newPage();
 for(const [index,file] of inputs.entries()){
  await page.goto(pathToFileURL(file).href);
  const [w,...breaks]=await page.evaluate(async()=>{
   const img=document.images[0];await img.decode();
   const c=document.createElement('canvas'),w=c.width=img.naturalWidth,h=c.height=img.naturalHeight;
   const ctx=c.getContext('2d');ctx.drawImage(img,0,0);
   const rgba=ctx.getImageData(0,0,w,h).data;
   const edges=[w,0];
   for(let i=1;i<4;i++){
    let best=-1,cut;
    for(let y=Math.round(h*i/4)-55;y<=h*i/4+55;y++){
     let score=0;
     for(let x=0;x<w*4;x+=4){
      const n=y*w*4+x;
      score+=Math.abs(rgba[n+1]-rgba[n+1-w*4])+Math.abs(rgba[n]-rgba[n-w*4]);
     }
     if(score>best){best=score;cut=y;}
    }
    edges.push(cut);
   }
   return [...edges,h];
  });
  console.log(index+1,w,breaks);
  for(let n=0;n<4;n++){
   const fileName='game/assets/event-scenes/historical-arc-'+keys[4*index+n]+'.webp';
   if(keys[4*index+n]==="lubu"){
    execFileSync("cwebp",["-quiet","-q","90","-m","5","-resize",2172,724,correctedLuBu,"-o",fileName]);
    continue;
   }
   const top=breaks[n],height=breaks[n+1]-top;
   const h=Math.min(2*Math.floor(w/6),2*Math.floor((height-10)/2));
   const x=2*Math.floor((w-3*h)/4),y=top+Math.floor((height-h)/2);
   execFileSync('cwebp',['-quiet','-q','90','-m','5','-crop',x,y,h*3,h,'-resize',2172,724,file,'-o',fileName]);
  }
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
