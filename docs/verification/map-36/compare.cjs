'use strict';
// Compare edge contrast at the same water pixels, in the same view.
const fs=require('node:fs'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const dir='build/m36/',first=process.argv.includes('--first')?'pass1/':'';
const sha=p=>crypto.createHash('sha256').update(p).digest('hex');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage();
  const entries={};
  for(const key of Object.keys(JSON.parse(fs.readFileSync(dir+'baseline.json')))){
   if(key==='pan')continue;
   const files=[key+'-old.png',first+key+'-map.png'].map(name=>fs.readFileSync(dir+name));
   const out=await page.evaluate(async sources=>{
    const canvases=await Promise.all(sources.map(async src=>{
     const image=new Image();image.src=src;await image.decode();
     const c=document.createElement('canvas');c.width=image.width;c.height=image.height;
     const ctx=c.getContext('2d');ctx.drawImage(image,0,0);
     return ctx.getImageData(0,0,c.width,c.height);
    }));
    const {width:w,height:h}=canvases[0];
    if(w!==canvases[1].width||h!==canvases[1].height)throw Error('size mismatch');
    const pixels=canvases.map(im=>im.data);
    const water=pixels.map(p=>{
     const a=new Uint8Array(w*h);
     for(let i=0;i<a.length;i++){
      const j=i*4;
      a[i]=Number(p[j+2]-p[j]>34&&p[j+2]>=p[j+1]+1&&p[j+1]>62);
     }
     return a;
    });
    const y=pixels.map(p=>{
     const a=new Float32Array(w*h);
     for(let i=0;i<a.length;i++)a[i]=.299*p[i*4]+.587*p[i*4+1]+.114*p[i*4+2];
     return a;
    });
    const metrics={water:[0,0,0],bank:[0,0,0],land:[0,0,0]};
    for(let row=50;row<h-12;row++)for(let col=12;col<w-12;col++){
     const p=row*w+col;
     const wet=i=>water[0][i]&&water[1][i];
     const off=[p-8,p+8,p-8*w,p+8*w];
     const m=wet(p)?metrics.water:(!water[0][p]&&!water[1][p])?(off.some(wet)?metrics.bank:metrics.land):null;
     if(!m)continue;
     m[0]++;
     for(const k of [0,1]){
      const a=y[k];
      m[k+1]+=(Math.abs(a[p-1]-a[p+1])+Math.abs(a[p-w]-a[p+w]))/2;
     }
    }
    for(const [key,[count,a,b]] of Object.entries(metrics))metrics[key]={count,old:+(a/count).toFixed(3),new:+(b/count).toFixed(3)};
    return {width:w,height:h,...metrics};
   },files.map(f=>'data:image/png;base64,'+f.toString('base64')));
   entries[key]={...out,sha:files.map(sha)};
  }
  console.log(JSON.stringify(entries,null,1));

  const score=(views,layer)=>{
   const values=views.map(k=>entries[k][layer]);
   const mean=k=>values.reduce((s,v)=>s+v[k],0)/views.length;
   console.error(layer,mean('old'),mean('new'));
   assert(values.every(v=>v.count>=1000));
   assert(mean('new')>=mean('old'));
  };
  score(['ye','badong','yang','cangwu'],'bank');
  score(['altai','khangai','khentii','qilian'],'land');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
