'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const out='docs/verification/map-516/',version=process.argv[2]||'base';
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
run(async browser=>{
 const rows=[];
 for(const full of [false,true]){
  const page=await browser.newPage({viewport:{width:1440,height:930}}),errors=[];
  page.on('pageerror',e=>{console.log(e.message);errors.push(e.message)});
  await page.goto(url+'?full='+Number(full)+'#red-fleet');
  await page.locator('#game-loading-start').click({timeout:160000});
  await page.waitForSelector('#scenario',{state:'attached'});await page.waitForTimeout(800);
  await page.evaluate(()=>{
   const original=renderMap;
   window.renders=[];
   renderMap=function(...args){const now=performance.now();try{return original.apply(this,args)}finally{renders.push(performance.now()-now)}};
  });
  const dev=process.env.PROFILE&&await page.context().newCDPSession(page);
  if(dev){await dev.send('Profiler.enable');await dev.send('Profiler.start')}
  for(const id of ['190-01','235-01','208-10','190-01','235-01','208-10']){
   const row=await page.evaluate(async id=>{
    const button=document.querySelector('[data-chapter="mainland'+id+'"]');
    window.renders.length=0;
    const now=performance.now();
    button.click();
    const dispatch=performance.now()-now,feedback=!!document.querySelector('#chapter-loading:not([hidden])');
    let frames=0;
    do{
     await new Promise(requestAnimationFrame);
     if(++frames>120)throw Error('selection timeout');
    }while(setupPreview.id!=='mainland'+id||document.querySelector('#chapter-loading:not([hidden])'));
    await new Promise(requestAnimationFrame);
    const done=performance.now()-now;
    const map=document.querySelector('#world-map');
    const data=JSON.stringify([setupPreview.id,setupPreview.faction,setupPreview.initial_owners,
     [...map.querySelectorAll('[data-city]')].map(n=>[n.dataset.city,n.getAttribute('transform')]),
     [...map.querySelectorAll('[data-landing]')].map(n=>[n.dataset.landing,n.getAttribute('transform')]),
     map.querySelector('#gis-roads')?.getAttribute('d')]);
    const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(data))),n=>n.toString(16).padStart(2,'0')).join('');
    return {id,full:!!setupPreview.full_world,faction:setupPreview.faction,feedback,dispatch,done,map:renders.slice(),sha};
   },id);
   rows.push(row);
   console.log(row.full,id,Math.round(row.dispatch),Math.round(row.done),row.map.map(Math.round));
   assert.equal(row.full,full);
   await page.waitForTimeout(240);
  }
  if(dev){
   const {profile}=await dev.send('Profiler.stop');
   console.log(profile.nodes.sort((a,b)=>b.hitCount-a.hitCount).slice(0,15).map(n=>[n.callFrame.functionName,n.callFrame.url.split('/').pop().split('?')[0],n.callFrame.lineNumber+1,n.hitCount]));
  }
  assert.deepEqual(errors,[]);
  await page.close();
 }
 fs.writeFileSync(out+version+'-selection.json',JSON.stringify(rows,null,1)+'\n');
});
