'use strict';
// Exercise input transitions, including events that arrive before the next paint.
const {chromium}=require('../browser-tests/node_modules/playwright');
const assert=require('node:assert/strict');
const url=new URL(process.argv[2]||'http://127.0.0.1:18842/');
assert.ok(['localhost','127.0.0.1'].includes(url.hostname));
(async()=>{
 const browser=await chromium.launch(),errors=[],samples=[];
 try{
  for(const width of [1440,390]){
   const page=await browser.newPage({viewport:{width,height:width===390?844:920},reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   await page.goto(url.href);
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.locator('#world-map [data-territory]').first().waitFor({state:'attached',timeout:90000});
   await page.evaluate(async()=>{await document.fonts.ready;mapNavigation.focus(1051,470,6);});
   await page.waitForTimeout(600);
   samples.push(await page.evaluate(async width=>{
    const svg=document.querySelector('#world-map'),parent=svg.parentElement;
    const {left,top,width:w,height:h}=svg.getBoundingClientRect();
    const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
    const moving=()=>parent.classList.contains('moving')&&!!svg.style.transform;
    const box=()=>svg.getAttribute('viewBox');
    const position=()=>mapNavigation.snapshot();
    const send=(kind,id,x,y=.5)=>svg.dispatchEvent(new PointerEvent('pointer'+kind,{
     pointerType:'touch',bubbles:true,cancelable:true,pointerId:id,button:0,
     buttons:['up','cancel'].includes(kind)?0:1,clientX:left+x*w,clientY:top+y*h}));
    const check=(ok,step)=>{if(!ok)throw new Error(step);};
    const settled=step=>{
     const [x,y,a,b]=box().split(' ').map(Number),p=position();
     check(!moving()&&!svg.style.transform&&!parent.classList.contains('moving')&&
       Math.abs(x+a/2-p.x)<1e-7&&Math.abs(y+b/2-p.y)<1e-7,step);
    };
    const start=position(),initial=box();
    send('down',1,.25);send('move',1,.35);send('up',1,.35);
    settled('release before paint');check(initial!==box(),'queued motion lost');
    const end=box();await frame();check(end===box(),'frame arrived after release');
    send('down',2,.2);send('move',2,.3);await frame();
    check(moving()&&box()===end,'ordinary single-pointer motion');
    send('move',2,.72);await frame();
    check(!moving()&&end!==box(),'overrun did not rebase');
    send('move',2,.78);await frame();
    check(moving(),'motion did not resume');
    send('cancel',2,.78);settled('pointercancel');
    send('down',3,.25);send('move',3,.3);await frame();
    send('down',4,.65);send('move',4,.74);
    settled('immediate pinch');check(position().zoom>start.zoom,'pinch did not zoom');
    send('up',4,.74);send('move',3,.35);await frame();
    check(moving(),'pinch to single drag');
    mapNavigation.resize();settled('resize mid drag');
    send('up',3,.35);
    const old=position();
    svg.dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:-75,
      clientX:left+w/2,clientY:top+h/2}));
    settled('wheel');check(position().zoom>old.zoom,'wheel deferred');
    return {width,start,afterPinch:old,end:position(),settled:true};
   },width));
   await page.close();
  }
  assert.deepEqual(errors,[]);
  console.log(JSON.stringify({version:browser.version(),samples,errors},null,2));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
