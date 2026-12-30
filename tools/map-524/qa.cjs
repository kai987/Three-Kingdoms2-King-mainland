'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const d='docs/verification/map-524/',rows=JSON.parse(fs.readFileSync(d+'results.json'));
const host='http://127.0.0.1:9003/Three-Kingdoms2-King-mainland/';
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:860},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.setDefaultTimeout(30000);
  await page.goto('http://127.0.0.1:9002/');
  const ready=async()=>page.evaluate(()=>Promise.all([...document.querySelectorAll('article img')].map(i=>{i.loading='eager';return i.decode()})));
  for(const [group,n] of [['restore',8],['redraw',5],['late',28],['crown',5],['sun',1]]){
   await page.locator('[data-group="'+group+'"]').click();
   await page.waitForFunction(n=>document.querySelectorAll('article').length===n,n);
   await ready();
   const actual=await page.evaluate(()=>Array.from(document.querySelectorAll('article'),r=>[...r.querySelectorAll('figure:last-child img')].map(i=>i.getAttribute('src'))));
   assert.deepEqual(actual,rows.filter(r=>group==='sun'?r.n===1222&&r.year:r.group===group).map(r=>[r.path,r.path]));
   if(group==='sun')assert.equal(await page.locator('figure:first-child button img').getAttribute('src'),rows[2].path);
   await page.screenshot({path:d+group+'.jpg',quality:90});
  }
  await page.locator('[data-group=restore]').click();
  await page.locator('#chapter').selectOption('263');
  assert.equal(await page.locator('figure.on button img').first().getAttribute('src'),rows[5].original);
  await page.locator('#chapter').selectOption('279');
  assert.equal(await page.locator('figure.on button img').first().getAttribute('src'),rows[5].path);
  await page.setViewportSize({width:390,height:844});
  await ready();
  await page.screenshot({path:d+'mobile.jpg',quality:90});
  await page.locator('figure.on button').first().click();
  await page.waitForSelector('dialog[open]');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth));
  await page.keyboard.press('Escape');
  console.log('Gallery 46 pairs, 263/279, desktop and mobile passed');
  await page.setViewportSize({width:1280,height:840});
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto(host+'?full=1#red-fleet',{waitUntil:'domcontentloaded'});
  await page.locator('#game-loading-start').click({timeout:160000});
  await page.waitForSelector('#full-world',{state:'attached',timeout:90000});
  await page.waitForFunction(()=>window.GamePortraits&&window.PortraitLater&&document.querySelector('#begin'),null,{timeout:100000});
  const stat={count:0,max:0,margin:1,mirrored:0};
  const measured=await page.evaluate(async batch=>{
   const host=document.createElement('div');host.style.position='fixed';host.style.top=0;document.body.appendChild(host);
   host.innerHTML=batch.map(({id,name,n,year})=>GamePortraits.html(id.split('@')[0],name,{size:'roster',enthroned:n>=1220,year:year||230})).join('');
   GamePortraits.refresh(host);
   const images=[...host.querySelectorAll('img')];
   await Promise.all(images.map(el=>{el.loading='eager';return el.decode()}));
   const values=images.map((el,i)=>{
    const row=batch[i],s=getComputedStyle(el),m=new DOMMatrix(s.transform);
    const [x,y]=s.objectPosition.split(' ').map(t=>parseFloat(t)/100);
    const w=el.clientWidth,h=el.clientHeight;
    if(!w||!h||s.objectFit!=='cover'||(m.a<0)!==!!row.frame[3]||el.naturalWidth!==row.side||!el.src.endsWith(row.path))throw Error('render '+row.id+' '+el.src);
    const points=row.points.map(([u,v])=>{
     const side=Math.max(w,h);
     const p=m.transformPoint({x:side*u+(w-side)*x,y:side*v+(h-side)*y});
     return Math.max(Math.abs(p.x/w-.5),Math.abs(p.y/h-.5));
    });
    return [points[0],.5-Math.max(...points.slice(1)),m.a<0];
   });
   host.remove();return values;
  },rows);
  for(const [offset,margin,flip] of measured){
   stat.count++;stat.max=Math.max(stat.max,offset);stat.margin=Math.min(stat.margin,margin);stat.mirrored+=Number(flip);
  }
  console.log('Results',stat,errors.slice(0,3));
  assert(stat.max<=.05&&stat.margin>0&&stat.count===46);
  stat.previews=[];
  for(const [chapter,variant] of [['249-01','imperial/later/'],['234-02','imperial/'],['208-10','']]){
   const id='mainland'+chapter;
   await page.evaluate(id=>{
    const el=document.querySelector('#scenario');el.value=id;el.dispatchEvent(new Event('change',{bubbles:true}));
   },id);
   await page.waitForFunction(id=>setupPreview?.id===id,id);
   await page.evaluate(()=>{
    const el=document.querySelector('input[name=faction][value=wu]');el.checked=true;el.dispatchEvent(new Event('change',{bubbles:true}));
   });
   const result=await page.evaluate(async()=>{
    const img=document.querySelector('.setup-ruler-portrait img');
    if(!img)throw Error('No setup ruler');
    img.loading='eager';await img.decode();
    return img.getAttribute('src');
   });
   console.log(chapter,result);
   assert(result.endsWith('/assets/court/rulers/'+variant+'san14-candidate-0553.webp'));
   stat.previews.push([chapter,result]);
   if(chapter==='249-01')await page.screenshot({path:d+'game.jpg',quality:88});
  }
  assert.deepEqual(errors,[]);
  fs.writeFileSync(d+'browser.json',JSON.stringify(stat,null,2)+'\n');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
