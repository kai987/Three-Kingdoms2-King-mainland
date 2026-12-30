'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const base='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='build/m510/';
const timeline=fs.readFileSync('docs/verification/map-510/timeline.tsv','utf8').trim().split('\n').slice(1).map(s=>s.split('\t'));
const keys=timeline.map(row=>row[1]);
const groups=Map.groupBy(timeline,r=>r[0]);
const errors=[];
const attach=page=>{
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push([r.url(),r.status()]);});
};
const shot=(p,key)=>p.screenshot({path:out+key+'.jpg',quality:91});
async function boot(page,touch=false){
 attach(page);
 await page.addInitScript(lang=>localStorage.setItem('three-kingdoms-language',lang),touch?'ja':'zh-Hant');
 await page.goto(base);
 await page.waitForSelector('#game-loading-start:visible',{timeout:135000});
}
async function carousel(page){
 // Advance only the cover clock. Keep network, image decoding and input real.
 await page.addInitScript(()=>{
  const set=window.setTimeout,clear=window.clearTimeout;
  const ticks=new Map();let counter=-1;
  window.setTimeout=(fn,ms,...args)=>{
   if(ms!==6000||!String(fn).includes('advanceScene'))return set(fn,ms,...args);
   ticks.set(--counter,fn);return counter;
  };
  window.clearTimeout=h=>{if(!ticks.delete(h))clear(h)};
  window.turnPainting=()=>{
   if(ticks.size!==1)throw Error('Expected one pending tick '+ticks.size);
   const [[n,f]]=ticks;ticks.delete(n);f();
  };
 });
 await boot(page);
 const rows=['frame\tkey\twidth\theight\tcaption'];
 for(let i=0;i<=keys.length;i++){
  const key=keys[i%keys.length];
  if(i)await page.evaluate(()=>window.turnPainting());
  await page.waitForFunction(k=>{
   const last=[...document.querySelectorAll('img.cover-painting')].at(-1);
   return last.complete&&last.naturalWidth&&last.src.endsWith('/4k/'+k+'.webp');
  },key,{timeout:18000});
  const [width,height,title]=await page.evaluate(async()=>{
   const img=[...document.querySelectorAll('img.cover-painting')].at(-1);
   await img.decode();
   return [img.naturalWidth,img.naturalHeight,document.querySelector('.loading-cover-scenario').textContent];
  });
  assert.deepEqual([width,height],[3840,2160]);assert(title&&!title.includes('undefined'));
  if(['record-012','white-robes','record-152','197-07'].includes(key))await shot(page,'cover-'+key);
  rows.push([i+1,key,width,height,title].join('\t'));
  fs.writeFileSync(out+'frames.tsv',rows.join('\n')+'\n');
 }
 console.log('UHD carousel 208/208 including transition to IF and return to first. Browser decoded every image.');
}
async function menu(page,touch){
 const activate=el=>touch?el.tap({timeout:6000}):el.click({timeout:6000});
 const mode=touch?'touch':'desktop';
 await activate(page.locator('#title-gallery'));
 const list=page.locator('[data-gallery] img');
 assert.deepEqual(await list.evaluateAll(a=>a.map(i=>i.src.split('/').at(-1).slice(0,-5))),keys);
 console.log(mode,'gallery order matches.');
 await activate(page.locator('#dialog [data-cancel]'));
 await activate(page.locator('#game-loading-start'));
 const ids=page.locator('.court-chapter[data-chapter]');
 await ids.first().waitFor({state:'attached'});
 assert.deepEqual(await ids.evaluateAll(a=>a.map(n=>n.dataset.chapter)),[...groups.keys()]);
 const result=['scenario\timage\tpreview\tfull\tcaption\tshortTitle'];
 for(const [id,plates] of groups){
  await activate(page.locator('[data-chapter="'+id+'"]'));
  await page.evaluate(frame);
  const strip=page.locator('.court-scenes');
  const previews=await strip.locator('button').evaluateAll(async buttons=>Promise.all(buttons.map(async b=>{
   const i=b.querySelector('img');await i.decode();
   return [i.src.split('/').at(-1).slice(0,-5),i.naturalWidth,i.naturalHeight,b.title,b.offsetWidth,b.offsetHeight,b.innerText.trim()];
  })));
  assert.deepEqual(previews.map(p=>p[0]),plates.map(p=>p[1]));
  assert.equal(new Set(previews.map(p=>p[6])).size,plates.length,id);
  for(const [,w,h,title,bw,bh] of previews){
   assert.deepEqual([w,h],[1672,941]);assert(title&&bw>0&&bh>0,title);
  }
  if(id==='mainland208-10'){
   if(touch)await strip.scrollIntoViewIfNeeded();
   await shot(page,mode+'-chibi');
   const button=page.locator('[data-plate-step="1"]');
   await activate(button);await page.waitForFunction(()=>document.querySelector('.court-scenes').scrollLeft>1);
   await activate(page.locator('[data-plate-step="-1"]'));
   await page.waitForFunction(()=>document.querySelector('.court-scenes').scrollLeft<1);
  }
  for(const [i,[,key]] of plates.entries()){
   const card=strip.locator('button').nth(i);
   if(!touch||['record-012','white-robes','record-152','197-07'].includes(key)){
    await activate(card);
    const full=page.locator('#dialog .scenario-art-full');
    const m=await full.evaluate(async img=>{await img.decode();return [img.naturalWidth,img.naturalHeight,img.src.split('/').at(-1)]});
    assert.deepEqual(m,[3840,2160,key+'.webp']);
    if(key==='record-045')await shot(page,mode+'-wedding');
    await activate(page.locator('#dialog [data-cancel]'));
   }
   result.push([id,key,'1672x941',!touch||['record-012','white-robes','record-152','197-07'].includes(key)?'3840x2160':'-',previews[i][3],previews[i][6]].join('\t'));
   fs.writeFileSync(out+mode+'.tsv',result.join('\n')+'\n');
  }
 }
 console.log(mode,'30 chapters. 208 previews,',touch?4:208,'enlargements.');

}
async function timed(page){
 await boot(page,true);
 const readings=await page.evaluate(()=>new Promise((resolve,reject)=>{
  const start=performance.now(),a=[];
  const observer=new MutationObserver(records=>{
   for(const r of records)for(const n of r.addedNodes)if(n.classList?.contains('history-slide')){
    a.push([n.src.split('/').at(-1),Math.round(performance.now()-start),n.naturalWidth,n.naturalHeight]);
    if(a.length===3){observer.disconnect();resolve(a);}
   }
  });
  observer.observe(document.querySelector('#game-loading-cover'),{childList:true});
  setTimeout(()=>reject(Error('real clock timed out')),26000);
 }));
 const gaps=readings.slice(1).map((r,i)=>r[1]-readings[i][1]);
 console.log('Real-time intervals',gaps,'ms',readings);
 assert(gaps.every(n=>Math.abs(n-6000)<700));
}
run(async b=>{
 const opt={viewport:{width:1920,height:1080},reducedMotion:'reduce'};
 const phone={viewport:{width:880,height:430},hasTouch:true,isMobile:true,reducedMotion:'reduce'};
 async function task(key,opts,handler){
  if(process.argv[2]&&process.argv[2]!==key)return;
  const page=await b.newPage(opts);
  try{await handler(page);}
  catch(e){await shot(page,'fail-'+key);throw e;}
  finally{await page.close()}
 }
 await task('carousel',opt,carousel);
 await task('desktop',{...opt,viewport:{width:1430,height:900}},p=>boot(p).then(()=>menu(p,false)));
 await task('touch',phone,p=>boot(p,true).then(()=>menu(p,true)));
 await task('timed',phone,timed);
 assert.deepEqual(errors,[]);
}).catch(e=>{console.error(errors.slice(0,4),e);process.exitCode=1});
