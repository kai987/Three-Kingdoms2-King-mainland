'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const {base}=require('../art46/scope.cjs');
const {create}=require('../../game/portraits.js');
const {items}=require('../../docs/verification/art53/edition.json');
const out='docs/verification/art53/',root='build/art31/local/covers40/oil53/game/';
async function run(){
 const api=create({courtDress:true});
 const views=['roster','library','battle','detail','duel'];
 const html=items.filter(r=>!r.cover).map(r=>{
   const b=base[r.id.slice(6)];
   const year=b.group==='laterRoyal'?247:189;
   return '<section>'+views.map(size=>{
     const body=api.html(b.key,b.name,{size,year,enthroned:true});
     assert(body.includes('src="/'+b.path+'"'),r.id+' '+size);
     return body.replace('src="/','src="./').replace('loading="lazy"','loading="eager"');
   }).join('')+'</section>';
 }).join('');
 const browser=await chromium.launch();
 const frames=['width,id,view,frameWidth,frameHeight,fit,mirror'];
 try{
  for(const width of [390,1440]){
   const page=await browser.newPage({viewport:{width,height:900}});
   await page.goto(pathToFileURL(root+'portraits.css').href);
   await page.setContent('<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="./portraits.css">'+
    '<style>body{margin:0;background:#12251f;display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr))}section{padding:6px}</style>'+html);
   const result=await page.locator('img').evaluateAll(async imgs=>Promise.all(imgs.map(async el=>{
     await el.decode();
     const style=getComputedStyle(el),box=el.getBoundingClientRect();
     return [box.width,box.height,style.objectFit,style.transform!=='none',el.naturalWidth,el.naturalHeight];
   })));
   assert.equal(result.length,95);
   for(const [index,[w,h,fit,mirror,a,b]] of result.entries()){
     const row=items[Math.floor(index/views.length)];
     assert.deepEqual([a,b,mirror],[1080,1080,row.mirror],row.id);
     assert(w>0&&h>0&&(fit==='contain'||(fit==='cover'&&w===h)),[row.id,fit,w,h]);
     frames.push([width,row.id,views[index%views.length],w,h,fit,mirror].join(','));
   }
   await page.screenshot({path:out+'portraits-'+width+'.jpg',quality:95,fullPage:true});
   await page.close();
  }
  fs.writeFileSync(out+'portraits.csv',frames.join('\n')+'\n');
  console.log(frames.length-1,'costume, framing and mirror checks in Chromium');
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
