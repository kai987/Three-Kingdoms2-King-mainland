'use strict';
// This probe changes only a disposable browser profile. It never starts a campaign.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const base=new URL(process.argv[2]||'http://127.0.0.1:18840/');
const out=process.argv[3]||'build/oil-ui/probe';
assert.ok(['localhost','127.0.0.1'].includes(base.hostname));
fs.mkdirSync(out,{recursive:true});
const errors=[],results=[];
async function run(browser,width,locale){
 const height=width>650?920:844;
 const page=await browser.newPage({viewport:{width,height},reducedMotion:'reduce'});
 const id=width+'-'+locale;
 const button=page.locator('#map-interface');
 const art=new Set();
 let commands=0;
 page.on('pageerror',e=>errors.push([id,e.message]));
 page.on('response',r=>{
  if(r.status()>=400)errors.push([id,r.status(),r.url()]);
  if(r.url().includes('/assets/oil/'))art.add(new URL(r.url()).pathname);
 });
 page.on('request',r=>{if(r.url().includes('/api/command'))commands++;});
 const geometry=()=>page.evaluate(()=>{
  const map=document.querySelector('#world-map');
  const list=s=>Array.from(map.querySelectorAll(s),e=>[e.getAttribute('d'),e.getAttribute('transform'),e.getAttribute('href')]);
  return {box:map.getAttribute('viewBox'),paths:list('[data-territory],#realm-border,.realm-river,.coastal-lane,.river-lane'),
   pins:list('use.fort-walls,use[data-landing],use[data-port-kind]')};
 });
 const shot=async name=>{
  await page.evaluate(()=>document.fonts.ready);
  await page.screenshot({path:path.join(out,id+'-'+name+'.jpg'),quality:91,animations:'disabled'});
 };
 try{
  await page.addInitScript(l=>localStorage.setItem('three-kingdoms-language',l),locale);
  await page.goto(base.href);
  await page.locator('#game-loading-start:enabled').click({timeout:90000});
  await button.waitFor({state:'visible',timeout:40000});
  await page.locator('#world-map [data-territory]').first().waitFor({state:'attached'});
  await page.waitForTimeout(500);
  const check=async expected=>{
   assert.equal(await button.getAttribute('aria-checked'),String(expected==='oil'));
   assert.equal(await page.locator('html').getAttribute('data-interface'),expected);
   const state=await page.evaluate(()=>{
    const btn=document.querySelector('#map-interface'),box=btn.getBoundingClientRect(),stage=document.querySelector('#stage').getBoundingClientRect();
    const tool=btn.parentElement;
    return {outside:Math.max(0,stage.left-box.left,box.right-stage.right,box.right-innerWidth),
     overflow:Math.max(tool.scrollWidth-tool.clientWidth,document.documentElement.scrollWidth-innerWidth),
     fort:document.querySelector('#fort-normal image')?.getAttribute('href'),
     port:document.querySelector('#quay-sea image')?.getAttribute('href'),
     relief:document.querySelector('#oil-relief')?.getAttribute('href'),
     projection:document.querySelector('#world-map').dataset.projection};
   });
   console.log(id,expected,state);
   assert.ok(state.outside<=1&&state.overflow<=1);
   for(const key of ['fort','port'])assert.equal(state[key]?.includes('/assets/oil/'),expected==='oil',key);
   return state;
  };
  await check('court');
  assert.equal(art.size,0);
  const before=await geometry(),count=commands;
  assert.ok(before.paths.length>100&&before.pins.length>100);
  await shot('court');
  await button.click();
  const oil=await check('oil');
  if(oil.projection==='eqc')assert.ok(oil.relief?.includes('relief.webp'));
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(450);
  await shot('oil');
  assert.deepEqual(await geometry(),before);
  await button.press('Space');
  await check('court');
  assert.deepEqual(await geometry(),before);
  await button.click();
  assert.equal(commands,count);
  if(width===1440){
   await page.evaluate(()=>mapNavigation.focus(1051,470,19));
   await page.waitForTimeout(850);
   await page.waitForFunction(()=>[...document.querySelectorAll('#map-detail image')].every(i=>i.dataset.ready));
   await shot('near-oil');
   const near=await geometry();
   await button.click();
   await shot('near-court');
   assert.deepEqual(await geometry(),near);
   await button.click();
   await page.locator('#map-projection').click();
   await page.locator('#world-map[data-projection=laea] #oil-relief').waitFor({state:'attached'});
   assert.ok((await page.locator('#oil-relief').getAttribute('href')).includes('lambert.webp'));
   await page.waitForLoadState('networkidle');
   const local=await geometry();
   assert.ok(local.pins.length>100);
   await shot('lambert-oil');
   await button.click();
   assert.deepEqual(await geometry(),local);
   assert.equal(await page.locator('#oil-relief').evaluate(e=>getComputedStyle(e).display),'none');
   await button.click();
   await page.locator('#map-projection').click();
   await page.locator('#world-map[data-projection=eqc] #oil-relief').waitFor({state:'attached'});
   await page.reload();
   assert.equal(await page.locator('html').getAttribute('data-interface'),'oil');
   await page.goto(base.href+'#court');
   await page.waitForFunction(()=>document.documentElement.dataset.interface==='court');
   assert.equal(await page.evaluate(()=>localStorage.getItem('three-kingdoms-interface')),'oil');
  }
  results.push({id,paths:before.paths.length,pins:before.pins.length,art:art.size,commands:commands-count,overflow:oil.overflow});
 }finally{await page.close();}
}
(async()=>{
 const browser=await chromium.launch();
 try{
  for(const w of [1440,390,320])for(const lang of ['zh-Hant','ja'])await run(browser,w,lang);
  assert.deepEqual(errors,[]);
 }finally{
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({version:browser.version(),results,errors},null,2)+'\n');
  await browser.close();
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
