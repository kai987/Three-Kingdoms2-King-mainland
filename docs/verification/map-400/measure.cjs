'use strict';
const {start,run,begin,frame,assert,out,fs}=require('./browser.cjs');
// Replay a burst of three input events between two animation frames.
// Use frame timestamps for throughput, wall time for the JS work.
// A following animation frame is a browser-side proxy, not display hardware latency.
async function trace({kind,mobile,count}){
 const svg=document.querySelector('#world-map'),r=svg.getBoundingClientRect();
 const x=r.x+r.width*.5,y=r.y+r.height*.5;
 const raf=()=>new Promise(resolve=>requestAnimationFrame(resolve));
 const pointer=(name,u,v)=>svg.dispatchEvent(new PointerEvent(name,{bubbles:true,cancelable:true,pointerType:mobile?'touch':'mouse',pointerId:13,clientX:u,clientY:v,buttons:1}));
 const wheel=d=>svg.dispatchEvent(new WheelEvent('wheel',{deltaY:d,clientX:x,clientY:y,bubbles:true,cancelable:true}));
 const times=[],cost=[],commits=[],transforms=[];
 let writes=0;
 const obs=new MutationObserver(ms=>{writes+=ms.length});
 obs.observe(svg,{attributes:true,attributeFilter:['viewBox']});
 const drag=kind!=='zoom';
 if(drag)pointer('pointerdown',x,y);
 await raf();
 let t=await raf();
 for(let i=0;i<count;i++){
  const t0=performance.now();
  for(let n=1;n<=3;n++){
   const u=(i+n/3)*Math.PI/12;
   if(drag)pointer('pointermove',x+Math.min(r.width*.18,kind==='edge'?130:45)*Math.sin(u),y+24*Math.sin(2*u));
   else wheel((i%24<12?1:-1)*1.5);
  }
  cost.push(performance.now()-t0);
  const next=await raf();times.push(next-t);t=next;
  await Promise.resolve();commits.push(writes);writes=0;
  transforms.push(svg.style.transform);
 }
 obs.disconnect();
 const end=performance.now();
 if(drag)pointer('pointerup',x,y);
 while(svg.style.transform&&performance.now()-end<1500)await raf();
 await raf();
 const settled=performance.now()-end,c=mapNavigation.snapshot(),b=svg.viewBox.baseVal;
 if(svg.style.transform||Math.hypot(b.x+b.width/2-c.x,b.y+b.height/2-c.y)>.01)throw Error('Stale camera');
 return {times,cost,commits,transforms,settled,camera:mapNavigation.snapshot(),size:[r.width,r.height],area:svg.dataset.d22||'legacy'};
}
const avg=a=>a.reduce((u,v)=>u+v,0)/a.length;
async function bench(browser,mobile){
 const page=await start(browser,mobile);await begin(page);
 const results=[];
 const initial=await page.evaluate(()=>JSON.stringify(view.game));
 for(const version of ['old','new','new','old']){
  const on=version==='new';
  await page.evaluate(on=>{
   const el=document.querySelector('#map-version');if((el.getAttribute('aria-pressed')==='true')!==on)el.click();
  },on);
  for(const kind of ['pan','zoom','edge']){
   const move=()=>page.evaluate(kind=>mapNavigation.focus(kind==='edge'?1216:1169,378,kind==='zoom'?23:22),kind);
   await move();await page.waitForTimeout(400);
   await page.evaluate(trace,{kind,mobile,count:8});await move();await page.evaluate(frame);
   const sample=await page.evaluate(trace,{kind,mobile,count:Number(process.env.FRAMES||48)});
   assert(Math.abs(sample.camera.x-(kind==='edge'?1216:1169))<.02);
   if(on){
    assert(sample.commits.every(n=>n<=1));
    assert(new Set(sample.transforms).size>=8);
   }
   results.push({version,kind,...sample});
   console.log(mobile?'mobile':'desktop',version,kind,(1000/avg(sample.times)).toFixed(1),'fps',avg(sample.cost).toFixed(2),'ms/input burst',avg(sample.commits).toFixed(2),'writes',sample.area);
  }
  await page.evaluate(()=>mapNavigation.focus(1169,378,22));await page.evaluate(frame);
  const layers=await page.evaluate(async()=>{
   const list=[];
   for(const id of ['#map-realm-colour','#map-roads']){
    const el=document.querySelector(id);
    for(let i=0;i<6;i++){
     const old=el.getAttribute('aria-pressed'),t=performance.now();
     el.click();await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
     if(old===el.getAttribute('aria-pressed'))throw Error(id);
     list.push({id,ms:performance.now()-t});
    }
   }
   return list;
  });
  results.push({version,kind:'layers',layers});
 }
 assert(await page.evaluate(before=>JSON.stringify(view.game)===before,initial));
 const stats=await page.evaluate(()=>GameMapCanvas.stats());
 assert.equal(stats.decodes,1);assert.equal(stats.paints,1);
 page.check();
 const file=out+(mobile?'mobile':'desktop')+'.json';
 fs.writeFileSync(file,JSON.stringify({browser:browser.version(),stats,results},null,1)+'\n');
 await page.close();
}
run(async b=>{for(const m of [false,true])await bench(b,m)}).catch(e=>{console.error(e);process.exitCode=1});
