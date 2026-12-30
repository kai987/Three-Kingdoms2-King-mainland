'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const [width,height] of [[1440,960],[390,844],[844,390]]){
   const page=await browser.newPage({viewport:{width,height},hasTouch:width<900});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto(process.env.PREVIEW||'http://127.0.0.1:8956/d22/');
   await page.waitForSelector('#labels text',{state:'attached',timeout:5000});
   const metrics=await page.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.scrollHeight]);
   assert.deepEqual(metrics,[width,height]);
   await page.locator('img').evaluate(n=>n.decode());
   await page.screenshot({path:'build/d22/preview-'+width+'.png'});
   await page.click('#names');await page.click('#pins');
   assert.equal(await page.locator('#labels text:visible').count(),28);
   assert.equal(await page.locator('#nodes path:visible').count(),86);
   for(const name of ['original','terrain','roads','d22']){
    await page.click('[data-img='+name+']');
    const size=await page.locator('img').evaluate(async n=>{await n.decode();return [n.naturalWidth,n.naturalHeight]});
    assert.deepEqual(size,name==='original'?[1248,1200]:[3744,3600]);
   }
   await page.click('#one');assert.equal(await page.textContent('output'),'100%');
   const pos=()=>page.locator('#plane').evaluate(n=>n.getBoundingClientRect().left);
   const left=await pos();
   await page.mouse.move(150,200);await page.mouse.down();await page.mouse.move(220,230);await page.mouse.up();
   assert(Math.abs(await pos()-left-70)<1);
   await page.click('#fit');
   if(width===390){
    const cdp=await page.context().newCDPSession(page);
    const pinch=(type,dx)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:dx?[{x:190-dx,y:350},{x:190+dx,y:350}]:[]});
    const start=parseInt(await page.textContent('output'));
    await pinch('touchStart',30);await pinch('touchMove',90);await pinch('touchEnd');
    assert(parseInt(await page.textContent('output'))>start*2);
   }
   assert.deepEqual(errors,[]);
   console.log(width+'x'+height,'4 layers, labels, points, zoom & pan OK',width===390?'pinch OK':'');
   await page.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
