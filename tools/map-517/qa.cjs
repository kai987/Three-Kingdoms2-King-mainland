'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const revision=[518,519,520].includes(Number(process.env.TK2_PORTRAITS))?Number(process.env.TK2_PORTRAITS):517;
const d='docs/verification/map-'+revision+'/',port=8988+2*(revision-517),host='http://127.0.0.1:'+(port+1)+'/Three-Kingdoms2-King-mainland/';
const poses=fs.readFileSync('build/m'+revision+'/after.jsonl','utf8').trim().split('\n').map(JSON.parse);
const rows=fs.readFileSync(d+'selection.jsonl','utf8').trim().split('\n').map(JSON.parse);
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:840},reducedMotion:'reduce'});
  page.setDefaultTimeout(100000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:'+port+'/');
  await page.waitForSelector('#grid article img');
  await page.evaluate(()=>Promise.all([...document.images].map(i=>{i.loading='eager';return i.decode()})));
  if(revision>=518){
   assert.equal(await page.locator('#matrix button').count(),6);
   assert.equal(parseInt(await page.locator('#count').innerText()),rows.filter(r=>r.key!=='old').length);
   assert.equal(await page.locator('article strong').first().innerText(),revision===520?'黄月英':revision===519?'夏侯荣':'诸葛亮');
  }
  await page.screenshot({path:d+'gallery.jpg',quality:90});
  await page.locator('#grid article').first().click();
  await page.locator('dialog[open]').waitFor();
  await page.keyboard.press('Escape');
  await page.locator('#scope').selectOption({index:1});
  assert.equal(await page.locator('article').count(),4);
  await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
  await page.screenshot({path:d+'royal.jpg',quality:88});
  if(revision>=519){
   await page.locator('#scope').selectOption('women');
   assert.equal(parseInt(await page.locator('#count').innerText()),55);
   assert.equal(await page.locator('article strong').first().innerText(),revision===520?'黄月英':'蔡琰');
   await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
   await page.screenshot({path:d+'women.jpg',quality:90});
   if(revision===520){
    await page.locator('#scope').selectOption('pairs');
    assert.equal(parseInt(await page.locator('#count').innerText()),1475);
    await page.locator('#next').click();
    await page.locator('#search').fill('黄月英');
    assert.deepEqual(await page.locator('article strong').allTextContents(),['黄月英','夏侯氏']);
    await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
    await page.screenshot({path:d+'pair.jpg',quality:90});
    await page.locator('#clear').click();
    for(const [view,names] of [['nearest',['马岱','张宝']],['womenNear',['甄氏','樊氏']]]){
     await page.locator('#scope').selectOption(view);
     assert.deepEqual(await page.locator('.match').first().locator('strong').allTextContents(),names);
     await page.evaluate(()=>Promise.all([...document.images].map(i=>{i.loading='eager';return i.decode()})));
     await page.screenshot({path:d+view+'.jpg',quality:90});
    }
   }
  }
  await page.locator('#scope').selectOption({index:0});
  await page.locator('#search').fill(revision===520?'黄月英':revision===519?'夏侯荣':'诸葛亮');
  await page.setViewportSize({width:390,height:844});
  await page.locator('#grid article').first().click();
  await page.locator('dialog[open]').waitFor();
  await page.evaluate(()=>Promise.all([...document.querySelectorAll('dialog img')].map(i=>i.decode())));
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await page.screenshot({path:d+'mobile.jpg',quality:90});
  await page.keyboard.press('Escape');
  await page.setViewportSize({width:1280,height:840});
  await page.evaluate(async list=>{
   const cards=[];
   for(const name of list){
    const input=document.getElementById('search');input.value=name;
    input.dispatchEvent(new Event('input'));
    cards.push(document.querySelector('article').cloneNode(true));
   }
   const grid=document.getElementById('grid');grid.replaceChildren(...cards);
   await Promise.all([...grid.querySelectorAll('img')].map(i=>i.decode()));
  },rows.filter(r=>!poses[r.num].pose.every(Boolean)).map(r=>r.name));
  await page.locator('#grid').screenshot({path:d+'single-detection.jpg',quality:90});
  console.log('Gallery, mobile comparison and regalia verified');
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
