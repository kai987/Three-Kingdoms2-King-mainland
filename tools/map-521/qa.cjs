'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright'),assert=require('node:assert/strict');
const path='docs/verification/map-521/',data=require('../../'+path+'review.json');
const site='http://127.0.0.1:8996/';
(async()=>{
 const browser=await chromium.launch();
 try{
 const p=await browser.newPage({viewport:{width:1328,height:925}});
 p.setDefaultTimeout(12000);
 const errors=[];
 p.on('pageerror',e=>errors.push(e.message));
 p.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await p.goto(site);
 await p.waitForSelector('article');
 const decode=()=>p.evaluate(()=>Promise.all([...document.images].map(i=>{i.loading='eager';return i.decode()})));
 const shot=async name=>{await decode();await p.screenshot({path:path+name+'.jpg',quality:89})};
 for(const [scope,expected] of Object.entries({art:123,women:55,helmet:4,compare:143,picks:78,detail:29,all:1224})){
  await p.locator('[data-scope="'+scope+'"]').click();
  const count=parseInt(await p.locator('#pos').textContent());
  assert.equal(count,expected);
  if(['women','helmet','compare'].includes(scope))await shot(scope);
  if(scope==='helmet'){
   await p.locator('article').first().click();await shot('xiahou');await p.keyboard.press('Escape');
  }
  if(scope==='women'){
   await p.locator('#reason').selectOption('重绘');assert.equal(await p.locator('article').count(),9);
   await p.locator('#reason').selectOption('精修');assert.equal(await p.locator('article').count(),9);
   await p.locator('#reason').selectOption('指定保留');
   assert.deepEqual(await p.locator('article').evaluateAll(a=>a.map(t=>Number(t.dataset.i))),[20,31]);
   await p.locator('#query').fill('赵士贞');assert.equal(await p.locator('article').count(),1);
  }
  if(scope==='compare'){
   await p.locator('article').first().click(); await p.locator('dialog button[data-j]').first().click();
   assert.match(await p.locator('#large h2').textContent(),/阎行/);await p.keyboard.press('Escape');
  }
 }
 for(const [reason,expected] of [['重绘',29],['精修',94]]){
  await p.goto(site+'?reason='+encodeURIComponent(reason));await p.waitForSelector('article');
  assert.equal(parseInt(await p.locator('#pos').textContent()),expected);
  const seen=[];
  while(true){
   await decode();
   seen.push(...await p.locator('article').evaluateAll(items=>items.map(t=>Number(t.dataset.i))));
   if(await p.locator('#next').isDisabled())break;
   await p.locator('#next').click();
  }
  const expectedIds=data.people.filter(r=>r.action===reason).sort((a,b)=>a.order-b.order).map(r=>r.n);
  assert.deepEqual(seen,expectedIds);
 }
 const roster=await p.evaluate(async list=>{
  const out=[];
  for(let start=0;start<list.length;start+=60){
   const div=document.createElement('div');document.body.append(div);
   const chunk=list.slice(start,start+60);
   div.innerHTML=chunk.map(r=>GamePortraits.html(r.id.split('@')[0],r.name,{size:'roster',enthroned:r.n>=1220})).join('');
   const imgs=[...div.querySelectorAll('img')];
   await Promise.all(imgs.map(i=>{i.loading='eager';return i.decode()}));
   imgs.forEach((im,j)=>{
    if(new URL(im.src).pathname!==chunk[j].path||im.naturalWidth!==chunk[j].side||getComputedStyle(im).objectFit!=='cover')throw Error(chunk[j].name);
    out.push(chunk[j].n);
   });
   div.remove();
  }
  return out;
 },data.people);
 assert.deepEqual(roster,data.people.map(r=>r.n));
 await p.setViewportSize({width:390,height:844});
 for(const s of ['compare','women','helmet']){
  await p.goto(site+'?scope='+s); await p.waitForSelector('article');await decode();
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.locator('article').first().click();await decode();
  assert(await p.evaluate(()=>document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth+1));
  if(s==='women')await shot('mobile');
  await p.keyboard.press('Escape');
 }
 assert.deepEqual(errors,[]);console.log(JSON.stringify({count:roster.length,artPages:[29,94],scopes:7,locked:[20,31],mobile:true,errors}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
