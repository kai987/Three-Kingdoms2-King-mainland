'use strict';
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
const dir='build/m411/',base='http://127.0.0.1:'+(process.env.PORT||8963)+'/';
const {records,sources}=JSON.parse(fs.readFileSync(dir+'public/catalog.json'));
async function check(browser,width,height){
 const touch=width<=844;
 const page=await browser.newPage({viewport:{width,height},hasTouch:touch,isMobile:touch});
 const errors=[];
 page.on('console',e=>{if(e.type()==='error')errors.push(e.text())});
 page.on('pageerror',e=>errors.push(e.message));
 // Capture the actual CTM of line strokes to detect accidental double pan.
 await page.addInitScript(()=>{
  const P=CanvasRenderingContext2D.prototype,stroke=P.stroke,move=P.moveTo;
  P.moveTo=function(x,y){
   const p=this.getTransform().transformPoint({x,y});this.start=[p.x,p.y];
   return move.apply(this,arguments)
  };
  P.stroke=function(){
   if(this.strokeStyle==='#ad3513')window.lastOrigin=this.start;
   return stroke.apply(this,arguments)
  }
 });
 await page.goto(base);
 await page.waitForFunction(()=>document.querySelector('#load').hidden);
 const frame=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
 const snap=async n=>{await frame();await page.screenshot({path:dir+width+'-'+n+'.png',fullPage:true})};
 await snap('start');
 const sel=page.locator('#study'),canvas=page.locator('canvas');
 const select=async key=>{await sel.selectOption(key);await frame()};
 const register=async()=>{
  const result=await page.evaluate(()=>{
   const [x,y]=window.lastOrigin;
   // First control point of the Si river in the published research file.
   const rect=document.querySelector('canvas').getBoundingClientRect();
   const ratio=Math.min(devicePixelRatio,2);
   return Math.hypot(x/ratio-(ox+scale*(117.33-114)/6),y/ratio-(oy+scale*(40-35.64)*150/156/5))
  });
  assert(result<.01,'canvas registration '+result)
 };
 await select('p-lu');await register();
 await page.locator('#focus').click();await snap('si');
 const sig=()=>canvas.evaluate(c=>c.getContext('2d').getImageData(0,0,c.width,c.height).data.reduce((s,k)=>Math.imul(s,31)+k|0,0));
 const views=page.locator('#views button'),states=[];
 for(const i of [0,1,2]){
  await views.nth(i).click();await frame();states.push(await sig());
 }
 assert.equal(new Set(states).size,3);
 await views.nth(1).click();await frame();
 await page.click('#band');await frame();assert.notEqual(await sig(),states[1]);await page.click('#band');
 const id=await sel.inputValue();
 await page.click('#related');assert.equal(await sel.inputValue(),'si');
 await register();
 await page.click('#home');await frame();await register();
 const rect=await canvas.boundingBox();
 const pos=await page.evaluate(()=>({x:ox+scale*(117.01-114)/6,y:oy+scale*(40-35.64)/5*150/156}));
 if(touch)await canvas.tap({position:pos});else await canvas.click({position:pos});
 await frame();assert.equal(await sel.inputValue(),id);
 if(touch){
  const cdp=await page.context().newCDPSession(page);
  const size=await canvas.boundingBox();
  const pinch=(type,d)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:d?[-d,d].map((v,i)=>({x:size.x+size.width/2+v,y:size.y+size.height/2,id:i+1})):[]});
  await pinch('touchStart',27);await pinch('touchMove',62);await pinch('touchEnd',0);await frame();
 }else{
  await canvas.hover();await page.mouse.wheel(0,-200);await page.waitForTimeout(180);
  await page.mouse.down();await page.mouse.move(rect.x+rect.width*.6,rect.y+rect.height*.6,{steps:5});await page.mouse.up();await frame();
 }
 assert(parseInt(await page.innerText('#zoom'))>125);await register();
 for(const g of ['port','river','coast','ferry']){
  await page.click('[data-group='+g+']');
  const group=records.filter(r=>r.group===g);
  assert.equal(await sel.locator('option').count(),group.length);
  for(const r of touch?[group.at(-1)]:group){
   await select(r.id);assert(page.url().endsWith('#'+r.id));
   assert((await page.innerText('#detail')).includes(r.reason));
   const got=await page.locator('#refs a').evaluateAll(nodes=>nodes.map(a=>a.getAttribute('href')));
   assert.deepEqual(got,r.refs.map(k=>sources[k].url));
   if(!touch&&['yellow','north','baima','xin'].includes(r.id))await snap(r.id);
  }
 }
 await page.click('#next');assert.equal(await sel.inputValue(),'yanjin');
 await page.click('#prev');assert.equal(await sel.inputValue(),'zhanggong');
 await page.click('#method summary');
 for(const b of await page.locator('#modes button').all())await b.click();
 await page.click('#roads');await frame();
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(errors,[]);
 console.log(width,height,touch?'tap pinch':'35 records + citations, wheel drag','3 views, line registration, switches, no overflow/errors OK');
 await page.close();
}
(async()=>{
 for(const file of ['history.geojson','catalog.json','d22-208.gpkg','sites.geojson','network.json']){
  const r=await fetch(base+file);assert(r.ok);
  assert(Buffer.from(await r.arrayBuffer()).equals(fs.readFileSync((file==='sites.geojson'||file==='network.json'?'build/m410/':dir)+'public/'+file)));
 }
 assert.equal((await fetch(base+'research.py')).status,404);
 assert.equal((await fetch(base,{method:'POST'})).status,405);
 const browser=await chromium.launch({channel:'chromium'});
 try{for(const size of [[1440,900],[390,844],[844,390],[320,680]])await check(browser,...size)}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
