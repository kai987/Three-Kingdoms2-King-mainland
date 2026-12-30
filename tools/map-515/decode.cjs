'use strict';
const {run,assert,fs}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='docs/verification/map-515/';
run(async browser=>{
 const page=await browser.newPage(),requests=new Set(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('request',r=>{if(r.url().endsWith('.webp'))requests.add(r.url())});
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 // Keep this isolated from the map so no preloading can hide a missing painting.
 await page.goto(url+'portraits.css');
 await page.setContent('<link rel="stylesheet" href="portraits.css"><main></main>');
 await page.evaluate(base=>window.GamePaths={asset:key=>base+key.slice(1)},url);
 for(const js of ['court-rulers','officer-paintings','portraits'])await page.addScriptTag({url:url+js+'.js'});
 const stats=await page.evaluate(async()=>{
  const ids=Object.keys({...CourtRulers,...OfficerPaintings}),host=document.querySelector('main');
  const pairs=ids.map(id=>[id,false]);
  for(const k of ['0521','0952','0553','0032'])pairs.push(['san14-candidate-'+k,true]);
  let images=0,cropped=0;
  const missing=[];
  for(let i=0;i<pairs.length;i+=24){
   const rows=pairs.slice(i,i+24);
   host.innerHTML=rows.map(([id,enthroned])=>['detail','roster','library','battle','duel'].map(size=>
    GamePortraits.html(id,id,{size,enthroned})).join('')).join('');
   const batch=[...host.querySelectorAll('img')];
   await Promise.all(batch.map(async el=>{
    el.loading='eager';
    try{await el.decode()}catch{missing.push(el.src)}
    images++;
    if(el.hasAttribute('data-face-crop')){
     const style=getComputedStyle(el);
     if(style.transform!=='none'&&style.objectFit==='cover'&&getComputedStyle(el.parentElement).overflow==='hidden')cropped++;
    }
   }));
   rows.forEach(([id],j)=>{
    if(new Set(batch.slice(j*5,j*5+5).map(el=>el.currentSrc)).size!==1)missing.push(id);
   });
  }
  return {images,cropped,missing};
 });
 Object.assign(stats,{errors,uniqueRequests:requests.size,thumbRequests:[...requests].filter(k=>k.includes('/thumb/'))});
 console.log(JSON.stringify(stats).slice(0,256));
 fs.writeFileSync(out+'decode.json',JSON.stringify(stats,null,1)+'\n');
 assert.deepEqual(stats,{images:6120,cropped:3672,missing:[],errors:[],uniqueRequests:1224,thumbRequests:[]});
 await page.close();
});
