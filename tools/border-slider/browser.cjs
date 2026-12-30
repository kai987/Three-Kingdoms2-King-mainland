'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const base=process.argv[2]||'http://127.0.0.1:18837/';
assert.equal(new URL(base).hostname,'127.0.0.1');
const out='build/border-slider';
const results=[];
const level=require('../../gis/map-contract.json').survey.smoothingPercent;
(async()=>{
 const browser=await chromium.launch({channel:'chromium',headless:true});
 try{
 for(const width of [1440,390,320]){
  const phone=width<500;
  const page=await browser.newPage({viewport:{width,height:phone?844:900},hasTouch:phone,isMobile:phone,permissions:['clipboard-read','clipboard-write']});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,100))});
  const el=q=>page.locator(q);
  const read=async()=>page.evaluate(()=>{
   const d=id=>document.getElementById(id).getAttribute('d');
   const shown=[...document.querySelectorAll('#colors path')].filter(e=>e.style.display!=='none');
   const fingerprint=s=>{let h=0;for(const c of s)h=(Math.imul(31,h)+c.charCodeAt(0))|0;return h};
   return {front:fingerprint(d('front')),city:fingerprint(d('local')),fill:fingerprint(shown.map(e=>e.getAttribute('d')).join('')),
    view:document.querySelector('#map').getAttribute('viewBox'),tiles:document.querySelectorAll('#map-detail image').length,
    river:fingerprint(d('river')),n:shown.length,amount:+document.querySelector('#map').dataset.amount};
  });
  const wait=v=>page.waitForFunction(v=>document.getElementById('map').dataset.amount==v,v);
  const settle=async()=>{await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(e=>e.dataset.ready));await page.waitForTimeout(120)};
  const picture=async name=>{await settle();await page.screenshot({path:out+'/'+name+'.jpg',quality:91});};
  await page.goto(base);
  await wait(level);await settle();
  assert.equal(await page.evaluate(()=>document.body.scrollWidth),width);
  const overlap=await page.evaluate(()=>[...document.querySelectorAll('.ticks button')].some((b,i,all)=>i&&b.getBoundingClientRect().left<all[i-1].getBoundingClientRect().right));
  assert.equal(overlap,false,'preset overlap '+width);
  assert.equal(await el('#date option').count(),30);
  if(width!==320)await picture('start-'+width);
  const before=await read();
  assert.ok(before.n>2&&before.tiles);
  const set=async v=>{await el('.ticks button[value="'+v+'"]').click();await wait(v);return read();};
  const raw=await set(0),maximum=await set(100),current=await set(level);
  assert.deepEqual(current,before);
  assert.match(await el('.ticks button.chosen').textContent(),/现行/);
  for(const k of ['front','city','fill']){
   assert.notEqual(raw[k],current[k]);
   assert.notEqual(maximum[k],current[k]);
   assert.notEqual(maximum[k],raw[k]);
  }
  assert.equal(raw.river,current.river);
  assert.equal(raw.view,current.view);
  const bar=await el('#strength').boundingBox();
  if(phone){
   const dev=await page.context().newCDPSession(page);
   const touch=async(type,p)=>dev.send('Input.dispatchTouchEvent',{type,touchPoints:p.map(([x,y],id)=>({x,y,id}))});
   const y=bar.y+bar.height/2;
   await touch('touchStart',[[bar.x+bar.width-11,y]]);
   for(let j=9;j>=4;j--)await touch('touchMove',[[bar.x+bar.width*j/10,y]]);
   await touch('touchEnd',[]);
   await wait(await el('#strength').inputValue());
   const moved=await read();
   assert.ok(moved.amount>=35&&moved.amount<=45);
   await touch('touchStart',[[100,280],[200,370]]);
   await touch('touchMove',[[80,260],[235,400]]);
   await touch('touchEnd',[]);
   await page.waitForTimeout(150);
   assert.notEqual((await read()).view,current.view);
   await el('#home').click();
  }else{
   await page.mouse.move(bar.x+bar.width-10,bar.y+bar.height/2);
   await page.mouse.down();
   await page.mouse.move(bar.x+bar.width*.4,bar.y+bar.height/2,{steps:15});
   await page.mouse.up();
   await wait(await el('#strength').inputValue());
   const v=(await read()).amount;
   assert.ok(v>=38&&v<=42);
   await el('#strength').press('ArrowRight');await wait(v+1);
  }
  await set(50);
  const button=await el('#compare').boundingBox();
  await page.mouse.move(button.x+20,button.y+16);
  await page.mouse.down();await wait(level);assert.deepEqual(await read(),before);await page.mouse.up();await wait(50);
  assert.equal((await read()).view,raw.view);
  await el('#trace').click();
  await page.waitForFunction(()=>document.querySelector('#ghost').getAttribute('d').length>10);
  await el('#in').click();
  await page.waitForTimeout(100);
  assert.notEqual((await read()).view,before.view);
  if(width===1440)await picture('trace');
  await el('#place').selectOption('bend');
  await settle();
  if(width!==320)await picture('bend-'+width);
  await el('#trace').click();
  const bend=await set(0);
  assert.notEqual((await set(100)).front,bend.front);
  await set(50);
  await el('#layer button[value=district]').click();
  await el('#place').selectOption('yongchang');
  if(width===1440)await picture('yongchang');
  await el('#extent button[value=full]').click();
  await page.waitForFunction(()=>document.querySelector('#map').dataset.scope==='full');
  await el('#date').selectOption('mainland208-10');
  await page.waitForFunction(()=>document.querySelector('#map').dataset.date==='mainland208-10');
  await el('#place').selectOption('city-hanzhong');
  await settle();
  const r=await el('#paper').boundingBox();
  await page.mouse.click(r.x+r.width/2,r.y+r.height/2);
  assert(await el('#tip').isVisible(),'hit test');
  assert.match(await el('#tip').textContent(),/汉中|漢中/);
  await el('#share').click();
  const saved=await page.evaluate(()=>navigator.clipboard.readText());
  assert.equal(saved,page.url());
  const previous=await read();
  await page.reload();await wait(50);await settle();
  assert.equal(await el('#date').inputValue(),'mainland208-10');
  assert.equal(await el('#layer [aria-pressed=true]').textContent(),'城池');
  assert.equal(await el('#extent [aria-pressed=true]').textContent(),'全域');
  assert.deepEqual(await read(),previous);
  await el('#restore').click();await wait(level);
  if(width===1440){
   await el('#trace').click();
   for(const region of ['liaodong','donglai','all']){
    await el('#place').selectOption(region);await page.waitForTimeout(420);
    await picture(region);
   }
  }
  assert.deepEqual(errors,[]);
  const report={width,before,raw,maximum,current,previous,saved,errors};
  results.push(report);console.log(width,'passed');
  await page.close();
 }
 fs.writeFileSync(out+'/browser.json',JSON.stringify(results,null,2)+'\n');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
