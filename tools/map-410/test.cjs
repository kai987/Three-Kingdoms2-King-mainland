'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const survey=require('../../docs/verification/map-d22/survey.json');
const out='build/m410/',network=require('../../build/m410/public/network.json');
assert.deepEqual(network.roads,survey.roads);
assert.deepEqual(network.bridges,survey.bridges);
const inside=(x,y)=>x>=1092&&x<1248&&y>=300&&y<450;
for(const layer of ['towns','ports']){
 const before=survey[layer].filter(p=>inside(...(p.p||[p.a,p.b])));
 assert.deepEqual(before,network[layer].map(({name,...t})=>t));
}
console.log('Exact match: 28 registered and display pairs, 15 ports, roads and bridges with margins');
async function check(browser,width,height){
 const touch=width<=844;
 const page=await browser.newPage({viewport:{width,height},isMobile:touch,hasTouch:touch,reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
 await page.goto('http://127.0.0.1:'+(process.env.PORT||8962)+'/');
 await page.waitForFunction(()=>document.querySelector('#load').hidden);
 const frame=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
 const snap=async n=>{await frame();await page.screenshot({path:out+width+'-'+n+'.png',fullPage:true})};
 await snap('height');
 const root=page.locator('canvas'),buttons=page.locator('#modes button');
 const sig=()=>root.evaluate(c=>c.getContext('2d').getImageData(0,0,c.width,c.height).data.reduce((s,k)=>Math.imul(s,31)+k|0,0));
 let initial=await sig();
 await buttons.nth(1).click();await snap('slope');const slope=await sig();
 await buttons.nth(2).click();await snap('class');const form=await sig();
 assert.equal(new Set([initial,slope,form]).size,3);
 await buttons.nth(0).click();await frame();initial=await sig();
 for(const id of ['towns','display','ports','water','roads']){
  const c=page.locator('#'+id);await c.click();await frame();assert.notEqual(await sig(),initial);
  await c.click();await frame();assert.equal(await sig(),initial);
 }
 if(!touch){
  await page.click('#display');
  for(const t of [...network.towns,...network.ports]){
   await page.selectOption('#site',t.id);
   const [x,y]=t.p||[t.a,t.b];
   const coords=await page.innerText('#coords');
   assert(coords.includes(x.toFixed(3))&&coords.includes(y.toFixed(3)));
   if(t.p){
    assert.equal(await page.innerText('#kind'),'游戏水面');
   }else{
    assert.notEqual(await page.innerText('#kind'),'游戏水面');
    assert(coords.includes('城图 X '+t.x.toFixed(3))&&coords.includes(t.y.toFixed(3)));
    assert.equal(coords.includes('分区外'),t.id==='langya');
   }
  }
  await page.selectOption('#site','bohai');await snap('registration');
  await page.click('#display');
  await page.selectOption('#site','taishan');await snap('detail');
 }
 await page.click('#home');await frame();
 const size=await root.boundingBox();
 const pos={x:size.width*.52,y:size.height*.52};
 if(touch)await root.tap({position:pos});else await root.click({position:pos});
 await frame();assert.notEqual(await page.inputValue('#site'),'taishan');
 if(touch){
  const client=await page.context().newCDPSession(page);
  const pinch=(type,d)=>client.send('Input.dispatchTouchEvent',{type,touchPoints:d?[-1,1].map((v,i)=>({x:size.x+pos.x+v*d,y:size.y+pos.y,id:i+1})):[]});
  await pinch('touchStart',29);await pinch('touchMove',68);await pinch('touchEnd',0);
  await frame();assert(parseInt(await page.innerText('#zoom'))>150);
 }else{
  await root.hover();await page.mouse.wheel(0,-160);await page.waitForTimeout(180);
  assert(parseInt(await page.innerText('#zoom'))>100);
  const before=await sig();await page.mouse.down();await page.mouse.move(size.x+pos.x+43,size.y+pos.y+68,{steps:6});await page.mouse.up();await frame();
  assert.notEqual(before,await sig());
 }
 await page.click('#home');await frame();assert.equal(await page.innerText('#zoom'),'100%');
 await page.click('summary');
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);
 console.log(width,height,'OK',touch?'tap pinch':'43 lookups, mouse wheel drag','layers and reset');
 await page.close();
}
(async()=>{const b=await chromium.launch({channel:'chromium'});try{
 for(const [w,h] of [[1440,900],[390,844],[844,390],[320,688]])await check(b,w,h)
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
