'use strict';
// Measure payloads at the local server boundary. Include SVG and worker
// requests, count 304 as zero and keep the cold opening separate.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),http=require('node:http'),assert=require('node:assert/strict');
const plan=require('../../docs/verification/lod70/plan.json');
const port=Number(process.argv[2]),out=process.argv[3];
assert.ok(Number.isInteger(port)&&port>1024);
const rows=[],errors=[],requests=[];
let scene=-1,step=-1;
const proxy=http.createServer((req,res)=>{
 const path=req.url.split('?')[0],mark={scene,step};
 const headers={...req.headers,host:'127.0.0.1:'+port};
 if(headers.origin==='http://127.0.0.1:'+proxy.address().port)headers.origin='http://'+headers.host;
 const server=http.request({host:'127.0.0.1',port,path:req.url,method:req.method,headers},r=>{
  if(/\/map-426\/(?:.*\/)?(?:eqc-.*|world|expanded)\.webp$/.test(path)){
   const record={...mark,file:path.split('/map-426/')[1],status:r.statusCode,bytes:0};
   requests.push(record);
   r.on('data',data=>{record.bytes+=data.length});
   r.on('end',()=>{record.complete=r.complete});
  }
  res.writeHead(r.statusCode,r.headers);r.pipe(res);
 });
 server.on('error',e=>{errors.push(e.message);res.destroy()});
 req.pipe(server);
});
(async()=>{
 await new Promise(resolve=>proxy.listen(0,'127.0.0.1',resolve));
 const browser=await chromium.launch({channel:'chromium'});
 try{
  for(const [i,[width,height,dpr,fullscreen]] of plan.viewports.entries()){
   scene=i;step=-1;
   const mobile=width<1000;
   const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:dpr,hasTouch:mobile,isMobile:mobile,reducedMotion:'reduce'});
   page.on('pageerror',e=>errors.push(e.message));
   page.on('response',r=>{if(r.status()>=400)errors.push(new URL(r.url()).pathname)});
   await page.goto('http://127.0.0.1:'+proxy.address().port+'/');
   await page.locator('#game-loading-start:enabled').click({timeout:90000});
   await page.waitForFunction(()=>mapNavigation&&document.querySelector('#world-map[data-gis]'));
   if(fullscreen)await page.locator('#map-fullscreen').click();
   await page.evaluate(()=>document.fonts.ready.then(()=>true));
   await page.waitForTimeout(600);
   for(const [index,z] of plan.zoom.entries()){
    step=index;
    const info=await page.evaluate(async([x,y,z])=>{
     const svg=document.querySelector('#world-map'),detail=svg.querySelector('#map-detail');
     const canvas=()=>svg.querySelector('[data-gpu-layer=terrain] canvas');
     const old=canvas(),start=performance.now(),frame=()=>new Promise(requestAnimationFrame);
     mapNavigation.focus(x,y,z);
     const tiles=[...detail.querySelectorAll('image')];
     const direct=detail.hasAttribute('data-direct');
     while(!svg.dataset.gpu||tiles.some(t=>!t.dataset.ready)||Number(svg.dataset.zoom)!==z||
       (tiles.length&&!direct&&(!detail.hasAttribute('data-gpu-source')||!canvas()||canvas()===old))){
      if(performance.now()-start>25000)throw Error('Incomplete rendering at '+z);
      await frame();
     }
     const ctm=svg.getScreenCTM(),rect=svg.getBoundingClientRect(),target=canvas();
     const src=node=>node.getAttribute('href').split('?')[0].split('/map-426/').pop();
     return {view:svg.getAttribute('viewBox'),camera:mapNavigation.snapshot(),cities:svg.querySelectorAll('.city-hit').length,
      viewport:[rect.width,rect.height],display:+(ctm.a*devicePixelRatio).toFixed(4),direct,
      drawn:tiles.length&&!direct?+(target.width*ctm.a/target.getBoundingClientRect().width).toFixed(4):null,
      overview:src(svg.querySelector(':scope > image:first-of-type')),paths:tiles.map(src)};
    },[...plan.focus,z]);
    await page.waitForTimeout(info.drawn?95:430);
    rows.push({scene,step,z,...info});
    console.log(scene,z,info.display,info.drawn,info.overview,info.paths.length,info.paths[0]||'');
   }
   await page.close();
  }
  assert.deepEqual(errors,[]);
 }finally{
  await browser.close();proxy.close();
  fs.writeFileSync(out,JSON.stringify({version:browser.version(),rows,requests,errors},null,2)+'\n');
 }
})().catch(e=>{console.error(e);proxy.close();process.exitCode=1});
