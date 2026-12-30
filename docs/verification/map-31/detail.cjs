// Compare local texture at native resolution before overlay colours or flags.
// The four boxes are in the EQC map coordinates of the Cangwu screenshot.
const fs=require('node:fs'),{execFileSync}=require('node:child_process');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const windows=[[915,753,15,9],[914,775,15,9],[920,816,15,12],[996,765,12,12]];
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage(),rows=[];
  for(const rect of windows){
   const [x,y,w,h]=rect,col=Math.floor(x/312),row=Math.floor(y/300);
   if(x+w>(col+1)*312||y+h>(row+1)*300)throw Error('Window spans tiles');
   const file='game/assets/map-detail/eqc-'+col+'-'+row+'.webp';
   const sample={rect,file};
   for(const k of ['before','after']){
    const bytes=k==='before'?execFileSync('git',['show','23a33f16:'+file],{maxBuffer:4194304}):fs.readFileSync(file);
    sample[k]=await page.evaluate(async({src,x,y,w,h})=>{
     const im=new Image();im.src=src;await im.decode();
     const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h;
     const ctx=canvas.getContext('2d');
     ctx.drawImage(im,x,y,w,h,0,0,w,h);
     const pixels=ctx.getImageData(0,0,w,h).data;
     const gray=i=>(.299*pixels[4*i]+.587*pixels[4*i+1]+.114*pixels[4*i+2]);
     let near=0,far=0,count=0;
     for(let j=0;j<h-5;j++)for(let i=0;i<w-5;i++)for(const d of [1,w]){
      const p=j*w+i;
      near+=Math.abs(gray(p)-gray(p+d));
      far+=Math.abs(gray(p)-gray(p+5*d));
      count++;
     }
     return {count,near:near/count,far:far/count,ratio:near/far};
    },{src:'data:image/webp;base64,'+bytes.toString('base64'),x:(x%312)*8+1,y:(y%300)*8+1,w:w*8,h:h*8});
   }
   rows.push(sample);
  }
  console.log(JSON.stringify(rows,null,2));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
