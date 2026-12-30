'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const revision=522;
const d='docs/verification/map-'+revision+'/',port=8988+2*(revision-517),host='http://127.0.0.1:'+(port+1)+'/Three-Kingdoms2-King-mainland/';
const poses=fs.readFileSync('build/m'+revision+'/after.jsonl','utf8').trim().split('\n').map(JSON.parse);
for(const {pose:[,p]} of poses){
 if(!p)continue;
 for(const i of [11,12,17,18])[p[i],p[i+2]]=[p[i+2],p[i]];
}
const rows=fs.readFileSync(d+'selection.jsonl','utf8').trim().split('\n').map(JSON.parse);
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:840},reducedMotion:'reduce'});
  page.setDefaultTimeout(100000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:'+port+'/');
  const ready=async()=>page.evaluate(()=>Promise.all([...document.images].map(i=>{i.loading='eager';return i.decode()})));
  const shot=async name=>{await ready();await page.screenshot({path:d+name+'.jpg',quality:90})};
  const tab=async(name,total)=>{
   await page.locator('[data-scope="'+name+'"]').click();
   assert.equal(parseInt(await page.locator('#pos').innerText()),total);
   await ready();
  };
  await page.waitForSelector('#grid article img');
  await tab('art',180);
  await shot('gallery');
  const seen=new Set();
  for(let n=0;n<15;n++){
   await ready();
   const items=await page.locator('article').evaluateAll(nodes=>nodes.map(el=>[Number(el.dataset.i),...Array.from(el.querySelectorAll('img'),img=>img.getAttribute('src'))]));
   for(const [i,before,after,face] of items){
    assert(!seen.has(i));
    assert.equal(before,'/old'+after);
    assert.equal(new URL(face,'http://127.0.0.1:'+port+'/').pathname,after);
    assert.notEqual(rows[i].key,'old');
    seen.add(i);
   }
   if(n<14)await page.locator('#next').click();
  }
  assert.equal(seen.size,180);
  await tab('helmet',4);
  await page.locator('article').first().click();
  await page.locator('dialog[open]').waitFor();
  assert.equal(await page.locator('dialog img').count(),4);
  await shot('helmet');
  await page.keyboard.press('Escape');
  await tab('women',55);
  await shot('women');
  await page.locator('#query').fill('赵士贞');
  assert.match(await page.locator('article').innerText(),/赵氏贞/);
  await tab('candidates',78);
  await page.locator('#reason').selectOption('保留');
  assert.equal(parseInt(await page.locator('#pos').innerText()),21);
  await page.locator('#reason').selectOption('另行调整');
  assert.equal(parseInt(await page.locator('#pos').innerText()),57);
  await shot('candidates');
  await tab('compare',143);
  await tab('remaining',32);
  await shot('remaining');
  await tab('all',1224);
  await page.locator('#query').fill('黄月英');
  await page.setViewportSize({width:390,height:844});
  await page.locator('article').first().click();
  await page.locator('dialog[open]').waitFor();
  await shot('mobile');
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth));
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:1280,height:840});
  await page.evaluate(async names=>{
   const cards=[];
   for(const name of names){
    const input=document.getElementById('query');input.value=name;
    input.dispatchEvent(new Event('input'));
    cards.push(document.querySelector('article').cloneNode(true));
   }
   document.getElementById('grid').replaceChildren(...cards);
  },rows.filter(r=>!poses[r.num].pose.every(Boolean)).map(r=>r.name));
  await ready();
  await page.locator('#grid').screenshot({path:d+'single-detection.jpg',quality:90});
  console.log('Verified 180 before/after sources on 15 pages, helmet, women, candidates, pairs, mobile, single detections.');
  await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
  await page.goto(host+'?full=1#red-fleet',{waitUntil:'domcontentloaded'});
  await page.locator('#game-loading-start').click({timeout:160000});
  await page.waitForSelector('#full-world',{state:'attached',timeout:90000});
  await page.waitForFunction(()=>window.GamePortraits&&window.PortraitFraming&&document.querySelector('#begin'),null,{timeout:100000});
  await page.screenshot({path:d+'game.jpg',quality:86});
  const stat={count:0,max:0,margin:1,mirrored:0};
  for(let start=0;start<rows.length;start+=48){
   const measured=await page.evaluate(async batch=>{
    const host=document.createElement('div');host.style.position='fixed';host.style.top=0;document.body.appendChild(host);
    host.innerHTML=batch.map(({id,name,num})=>GamePortraits.html(id.split('@')[0],name,{size:'roster',enthroned:num>=1220})).join('');
    const images=[...host.querySelectorAll('img')];
    await Promise.all(images.map(el=>{el.loading='eager';return el.decode()}));
    const values=images.map((el,i)=>{
     const row=batch[i],s=getComputedStyle(el),m=new DOMMatrix(s.transform);
     const [x,y]=s.objectPosition.split(' ').map(t=>parseFloat(t)/100);
     const w=el.clientWidth,h=el.clientHeight;
     if(!w||!h||s.objectFit!=='cover'||(m.a<0)!==row.flip||el.naturalWidth!==row.side)throw Error('render '+row.id);
     const points=row.points.map(([u,v])=>{
      const side=Math.max(w,h);
      const p=m.transformPoint({x:side*u+(w-side)*x,y:side*v+(h-side)*y});
      return Math.max(Math.abs(p.x/w-.5),Math.abs(p.y/h-.5));
     });
     return [points[0],.5-Math.max(...points.slice(1)),m.a<0];
    });
    host.remove();return values;
   },rows.slice(start,start+48).map(({num,id,name,flip})=>{
    const {side,pose}=poses[num],values=pose.filter(Boolean),mean=j=>values.reduce((s,p)=>s+p[j],0)/values.length;
    return {num,id,name,flip,side,points:[3,11,13,15,17,19].map(i=>[mean(i),mean(i+1)])};
   }));
   for(const [offset,margin,flip] of measured){
    stat.count++;stat.max=Math.max(stat.max,offset);stat.margin=Math.min(stat.margin,margin);stat.mirrored+=Number(flip);
   }
  }
  console.log('Results',stat,errors.slice(0,3));
  assert(stat.max<=.05&&stat.margin>0&&stat.count===1224);
  assert.deepEqual(errors,[]);
  fs.writeFileSync(d+'browser.json',JSON.stringify(stat,null,2)+'\n');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
