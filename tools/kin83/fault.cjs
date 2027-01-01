// Corrupt just the return envelope, never the save, the renderer input, or any pixels.
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs'),assert=require('node:assert/strict');
const [arm,client]=process.argv.slice(2),root='build/kin83/',touch=client==='touch';
const stem=root+'fault-'+arm+'-'+client,errors=[],result={arm,client,errors};
(async()=>{
 const b=await chromium.launch({channel:'chromium'});
 try{
  const page=await b.newPage(touch?{viewport:{width:390,height:844},deviceScaleFactor:3,hasTouch:true,isMobile:true}:{viewport:{width:1728,height:900},deviceScaleFactor:1.5});
  page.setDefaultTimeout(55000);
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>{
   window.replies=[];
   window.Worker=class extends Worker{
    constructor(src,opt){
     super(src,opt);
     if(opt?.name!=='map-layers')return;
     this.addEventListener('message',e=>{
      const d=e.data;
      if(!d.images?.length)return;
      const mode=window.armed;
      replies.push([d.id,d.rect.x,d.rect.width,d.images.length,mode]);
      if(!mode)return;
      window.armed=null;
      if(mode==='offset')d.rect.x+=4096;
      if(mode==='incomplete')d.images.pop().close();
      if(mode==='delayed'){
       e.stopImmediatePropagation();
       window.deliver=()=>{this.onmessage(e);window.deliver=null;};
      }
     },true);
    }
   };
   window.checkLayers=()=>{
    const svg=document.querySelector('#world-map'),v=svg.viewBox.baseVal;
    const layers=[...svg.querySelectorAll('[data-gpu-layer]')];
    const bad=layers.filter(layer=>{
     const m=svg.getCTM().inverse().multiply(layer.getCTM());
     return m.e>v.x+.1||m.f>v.y+.1||m.e+m.a*layer.width.baseVal.value<v.x+v.width-.1||m.f+m.d*layer.height.baseVal.value<v.y+v.height-.1;
    });
    return [layers.length,bad.length,svg.querySelectorAll('[data-gpu-source]').length];
   };
  });
  await page.goto('http://127.0.0.1:19192/'+arm+'/');
  await page.locator('#game-loading-start:enabled').click();
  await page.waitForFunction(()=>typeof view!=='undefined'&&view&&!busy);
  assert(await page.evaluate(s=>loadSave(s),fs.readFileSync(process.env.SAVE||root+'save.json','utf8')));
  if(touch)await page.locator('#map-fullscreen').click();
  await page.evaluate(()=>mapNavigation.focus(885,468,6));
  await page.waitForFunction(()=>checkLayers()[0]>1);
  await page.waitForTimeout(850);
  for(const [mode,z] of [['offset',9],['incomplete',5],['delayed',12]]){
   await page.evaluate(([mode,z])=>{
    window.sawBad=0;window.armed=mode;window.done=false;
    function poll(){if(checkLayers()[1]>0)window.sawBad++;if(!window.done)requestAnimationFrame(poll)}
    requestAnimationFrame(poll);
    mapNavigation.focus(885,468,z);
   },[mode,z]);
   await page.waitForFunction(()=>!window.armed);
   if(mode==='delayed'){
    await page.evaluate(()=>{mapNavigation.focus(700,440,4);deliver()});
   }
   await page.waitForTimeout(1350);
   result[mode]=await page.evaluate(()=>{window.done=true;return {bad:sawBad,final:checkLayers()}});
  }
  result.replies=await page.evaluate(()=>replies);
  result.checksum=await page.evaluate(async()=>(await request('/api/save')).checksum);
  assert.equal(result.checksum,'ab472f5d460be12b66d57c3a45b4d8fc185067638950c2debfecd21bf21bd767');
  assert.deepEqual(errors,[]);
  if(arm!=='old')for(const key of ['offset','incomplete','delayed']){
   assert.equal(result[key].bad,0);
   assert(result[key].final[0]>1);
  }
  console.log(arm,client,result.offset,result.incomplete,result.delayed);
 }finally{fs.writeFileSync(stem+'.json',JSON.stringify(result));await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
