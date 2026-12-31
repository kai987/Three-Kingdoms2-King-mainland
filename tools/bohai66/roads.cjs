'use strict';
// Inspect the actual preview stroke geometry, counting a <defs> path once.
// No save or campaign command is issued.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const base=new URL(process.argv[2]||'http://127.0.0.1:18966/');
assert.equal(base.hostname,'127.0.0.1');
const out=process.argv[3]||'build/bohai66';
function measure(d){
 const edges=new Set(),straight=new Map();
 let duplicates=0,partial=0,shared=0;
 for(const part of d.slice(1).split('M')){
  const ps=part.split('L');
  for(let i=1;i<ps.length;i++){
   const a=ps[i-1],b=ps[i];
   if(a===b)continue;
   const key=a<b?a+'|'+b:b+'|'+a;
   if(edges.has(key)){duplicates++;continue;}
   edges.add(key);
   const [x,y]=a.split(' ').map(Number),[u,v]=b.split(' ').map(Number);
   const horizontal=Math.abs(u-x)>=Math.abs(v-y);
   const m=horizontal?(v-y)/(u-x):(u-x)/(v-y),c=horizontal?y-m*x:x-m*y;
   const bucket=[horizontal,Math.round(m*1e9),Math.round(c*1e7)].join(':');
   if(!straight.has(bucket))straight.set(bucket,[]);
   const [lo,hi]=[horizontal?x:y,horizontal?u:v].sort((a,b)=>a-b);
   straight.get(bucket).push([lo,hi,m]);
  }
 }
 for(const list of straight.values()){
  let end=-Infinity;
  for(const [lo,hi,m] of list.sort((a,b)=>a[0]-b[0])){
   const overlap=Math.min(end,hi)-lo;
   if(overlap>1e-7){partial++;shared+=overlap*Math.hypot(1,m);}
   end=Math.max(end,hi);
  }
 }
 return [edges.size,duplicates,partial,shared.toFixed(6)];
}
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage({viewport:{width:1580,height:910},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(new URL('#oil',base).href);
  await page.locator('#game-loading-start:enabled').click({timeout:90000});
  await page.locator('#gis-roads').waitFor({state:'attached'});
  const ids=await page.locator('[data-chapter]').evaluateAll(els=>els.map(e=>e.dataset.chapter));
  assert.equal(ids.length,30);
  const rows=[['id','full','segments','repeats','overlaps','overlap_units']];
  for(const full of [false,true]){
   await page.locator('#full-world').evaluate((el,f)=>{if(el.checked!==f)el.click()},full);
   for(const id of ids){
    await page.locator('[data-chapter="'+id+'"]').evaluate(el=>el.click());
    await page.waitForFunction(([id,f])=>setupPreview?.id===id&&!!setupPreview.full_world===f,[id,full]);
    const d=await page.locator('#world-map #gis-roads').getAttribute('d');
    assert(d.startsWith('M'));
    rows.push([id,+full,...measure(d)]);
   }
   console.log('projection',full,'rows',rows.length-1);
  }
  fs.writeFileSync(out+'/roads.tsv',rows.map(r=>r.join('\t')).join('\n')+'\n');
  assert.deepEqual(errors,[]);
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
