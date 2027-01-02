'use strict';
const pw=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const dest='docs/verification/faces87/',host='http://127.0.0.1:19287/Three-Kingdoms2-King-mainland/';
const changes=require('../../game/config/portrait-revisions.json');
const active=Object.entries(changes).filter(([,r])=>r.after).map(([file])=>file.split('/').pop().slice(0,-5));
const names=active.filter(k=>!k.startsWith('kin-'));
const children=active.filter(k=>k.startsWith('kin-'));
require('../../game/officer-paintings.js');
const inventory=require('../../build/faces87/web/runtime/art.json');
async function check(engine){
 const phone=engine==='webkit';
 const b=await pw[engine].launch(phone?{}:{channel:engine});
 const report={engine,version:b.version(),viewport:phone?{width:430,height:932}:{width:1600,height:944},
  errors:[],views:[],responses:{}};
 try{
  const p=await b.newPage({viewport:report.viewport,isMobile:phone,hasTouch:phone,deviceScaleFactor:phone?3:1});
  p.setDefaultTimeout(45000);
  // Serve only previously published CDN artwork from its matching local source.
  await p.route(inventory.origin+'/**',async route=>{
   const url=new URL(route.request().url());
   const key=url.pathname.split('/').slice(3).join('/');
   if(!Object.hasOwn(inventory.files,key))return route.abort();
   return route.fulfill({path:'game/'+key,contentType:'image/webp',headers:{'Access-Control-Allow-Origin':'*'}});
  });
  p.on('pageerror',e=>report.errors.push(e.message.slice(0,180)));
  p.on('response',r=>{
   const key=r.url().split('/').pop().split('.')[0];
   if(active.includes(key))report.responses[key]=[r.url(),r.status()];
  });
  await p.goto(host);
  await p.locator('#game-loading-start:enabled').click();
  await p.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy&&setupPreview);
  console.log(engine,'ready');
  await p.locator('#scenario').selectOption('mainland227-02');
  await p.waitForFunction(()=>setupPreview?.id==='mainland227-02'&&!document.querySelector('#chapter-loading'));
  async function open(key){
   await p.evaluate(key=>{
    if(dialog.open)dialog.close();
    GameLineage.open({view,preview:setupPreview,key,dialog,openDialog,current:()=>view,faction,mode:'history',profile:()=>{},restore:()=>{}});
   },key);
   await p.locator('[data-person-key="'+key+'"][aria-current]').waitFor();
  }
  async function verify(loc,key){
   await loc.scrollIntoViewIfNeeded();
   const m=await loc.evaluate(async img=>{
    await img.decode();
    const r=img.getBoundingClientRect();
    return [img.naturalWidth,img.naturalHeight,r.width,r.height,img.src];
   });
   assert.deepEqual(m.slice(0,2),[OfficerPaintings[key],OfficerPaintings[key]]);
   assert(m[2]>0&&Math.abs(m[2]-m[3])<1,JSON.stringify(m));
   assert.equal(m[4],host+'assets/officers/'+key+'.webp');
   return m;
  }
  for(const key of names){
   await open(key);
   const card=p.locator('[data-person-key="'+key+'"][aria-current]');
   report.views.push(await verify(card.locator('img'),key));
   await card.screenshot({path:dest+engine+'-'+key+'.png'});
  }
  report.list=await p.evaluate(async keys=>{
   dialog.close();
   const holder=document.createElement('section');
   holder.id='audit-portraits';
   document.body.append(holder);
   holder.style.cssText='position:fixed;inset:0;z-index:2147483647;overflow:auto;background:#092521';
   const rows=[];
   const people=keys.filter(k=>k.startsWith('kin-')).map((portrait,i)=>({id:'clerk-'+String(800000+i),portrait}));
   GamePortraits.registerGenerated({people});
   for(const key of keys){
    const id=people.find(row=>row.portrait===key)?.id||key;
    const name=GameLineageData.people.find(row=>row[0]===key)?.[1]||key;
    const row=document.createElement('div');
    row.innerHTML=['roster','library','battle','duel','detail'].map(size=>GamePortraits.html(id,name,{size})).join('');
    holder.append(row);
    for(const img of row.querySelectorAll('img')){
     img.loading='eager';
     await img.decode();
     const r=img.getBoundingClientRect();
     rows.push([key,img.closest('[data-portrait-size]').dataset.portraitSize,img.naturalWidth,r.width,r.height,img.src]);
    }
   }
   return rows;
  },active);
  assert.equal(report.list.length,115);
  for(const [key,size,n,w,h,src] of report.list){
   const folder=children.includes(key)?'frontier':'officers';
   assert(n===(OfficerPaintings[key]||274)&&w>0&&Math.abs(w-h)<1,JSON.stringify([key,size,n,w,h]));
   assert.equal(src,host+'assets/'+folder+'/'+key+'.webp');
  }
  assert.deepEqual(Object.keys(report.responses).sort(),[...active].sort());
  for(const [url,status] of Object.values(report.responses))assert.equal(status,200,url);
  const retired=Object.keys(changes).filter(f=>changes[f].after===null);
  assert.equal(retired.length,44);
  report.redirects=await p.evaluate(async files=>{
   const results=[];
   for(const file of files){
    const old=file.split('/').pop().slice(0,-5);
    const temp=document.createElement('div');
    temp.innerHTML=GamePortraits.civilHtml(old,'文吏',{className:'event-staff-face'});
    const img=temp.querySelector('img');
    img.loading='eager';
    await img.decode();
    results.push([old,img.src,img.naturalWidth,img.naturalHeight]);
   }
   return results;
  },retired);
  for(const [old,src,w,h] of report.redirects){
   const key=old.replace(/-(\d+)$/,(_,n)=>'-'+(+n+12));
   const path='assets/frontier/bust/'+key+'.webp';
   assert(inventory.files[path]);
   assert.equal(src,inventory.origin+'/v1/'+inventory.groups.frontier+'/'+path);
   assert.deepEqual([w,h],[274,274]);
  }
  assert.deepEqual(report.errors,[]);
  console.log(engine,'verified',report.views.length,'family cards and',report.list.length,'render sizes');
 }finally{
  fs.writeFileSync(dest+engine+'.json',JSON.stringify(report,null,2)+'\n');
  await b.close();
 }
}
check(process.argv[2]||'chromium').catch(e=>{console.error(e);process.exitCode=1;});
