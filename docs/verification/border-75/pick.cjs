// Test the thin strip between survey ownership and the rendered 75% curve.
const assert=require('node:assert/strict');
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const url=process.argv[2]||'http://127.0.0.1:18838/#map5=border';
assert.equal(new URL(url).hostname,'127.0.0.1');
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1280,height:940},hasTouch:true,reducedMotion:'reduce'});
  await page.goto(url);
  await page.locator('#game-loading-start:enabled').click({timeout:90000});
  await page.locator('#world-map').waitFor();
  if(await page.locator('#map-fullscreen').isVisible())await page.locator('#map-fullscreen').click();
  for(const district of [false,true]){
   if(district)await page.locator('#map-districts').click();
   await page.evaluate(()=>mapNavigation.focus(775,867,19));
   await page.waitForTimeout(600);
   const point=await page.evaluate(d=>{
    const svg=document.querySelector('#world-map'),matrix=svg.getScreenCTM(),inv=matrix.inverse();
    const raw=svg.querySelector(d?'[data-district-hit="xinggu"]':'[data-realm-hit="xinggu"]');
    const ink=svg.querySelector(d?'[data-district="xinggu"]':'[data-territory="xinggu"]');
    if(!ink.getAttribute('d').includes('C')||raw.getAttribute('d').includes('C'))throw Error('unexpected path type');
    const offset=p=>raw.isPointInFill(p)&&!ink.isPointInFill(p);
    for(let x=740;x<798;x+=.125)for(let y=833;y<850;y+=.125){
     const p=new DOMPoint(x,y);
     if(!offset(p))continue;
     const s=p.matrixTransform(matrix),a=Math.round(s.x),b=Math.round(s.y);
     if([-.5,0,.5].every(v=>offset(new DOMPoint(a+v,b+v).matrixTransform(inv))&&document.elementFromPoint(a+v,b+v)===raw))
      return [a,b];
    }
   },district);
   assert(point);
   if(district)await page.touchscreen.tap(...point);
   else await page.mouse.click(...point);
   await page.waitForFunction(d=>(d?setupPreview.district:setupPreview.focus)==='xinggu',district,{timeout:4500});
   console.log(district?'district touch':'realm mouse',point,'selected xinggu');
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
