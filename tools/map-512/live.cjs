'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const before=process.argv.includes('--before'), tag=before?'before':'after';
const dir='build/m512/'+tag+'/';
const url='http://127.0.0.1:8976/Three-Kingdoms2-King-mainland/?map5='+(before?'runan':'huai')+'#red-fleet';
const width=before?[4.8,6.2,8,10.4]:[3.6,4.65,6,7.8];
async function visit(browser,mobile){
 const device=mobile?'touch':'desktop';
 const page=await browser.newPage({viewport:mobile?{width:880,height:430}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(()=>{
  localStorage.setItem('three-kingdoms-language','zh-Hant');
  localStorage.setItem('three-kingdoms-realm-colour','off');
 });
 await page.goto(url);await page.locator('#game-loading-start').click({timeout:320000});
 await page.waitForFunction(()=>globalThis.document.querySelector('#world-map[data-rim="510"]')&&setupPreview?.id==='mainland208-10',null,{timeout:60000});
 await page.locator('#map-fullscreen').click();
 await page.waitForTimeout(600);
 for(const [key,x,y] of [['huai',1101.8,529.8],['fengyi',993,458],['jiangxia',1102.658,575],['selenga',-1,-1]]){
  if(key==='selenga'&&mobile)continue;
  if(key==='selenga')await page.evaluate(()=>mapNavigation.focus(890,-90,16));
  else if(before||key!=='huai')await page.evaluate(([x,y])=>mapNavigation.focus(x,y,24),[x,y]);
  await page.evaluate(frame);await page.waitForTimeout(600);
  await page.waitForFunction(()=>{const tiles=[...document.querySelectorAll('#map-detail image')];return tiles.length&&tiles.every(t=>t.dataset.ready)},null,{timeout:70000});
  const info=await page.evaluate(()=>{
   const vessels=[...document.querySelectorAll('[data-vessel]')].map(el=>[el.dataset.vesselRole+'-'+el.dataset.vessel,...el.getAttribute('transform').match(/-?\d+\.?\d*/g).map(Number)]);
   return {center:[mapCamera.x,mapCamera.y],ports:document.querySelectorAll('[data-port-kind]').length,
    banks:document.querySelectorAll('[data-ferry-bank]').length,scenario:setupPreview.id,vessels}
  });
  if(key!=='selenga')assert.deepEqual(info.center,[x,y]);
  const sizes=['merchant-river','guard-river','merchant-sea','guard-sea'].map(type=>[...new Set(info.vessels.filter(v=>v[0]===type).map(v=>v[4]))]);
  assert.deepEqual(sizes,width.map(w=>[w]));
  console.log(key,device,info.center,info.ports,info.banks,info.vessels.length,sizes);
  if(key==='huai'){
   const file=device+'.json';
   if(!before){
    const norm=o=>({...o,vessels:o.vessels.map(([id,x,y,s])=>[id,x,y,Math.sign(s)])});
    assert.deepEqual(norm(info),norm(JSON.parse(fs.readFileSync('build/m512/before/'+file))));
   }
   fs.writeFileSync(dir+file,JSON.stringify(info)+'\n');
  }
  await page.screenshot({path:dir+device+'-'+key+'.jpg',quality:95});
 }
 assert.deepEqual(errors,[]);
 await page.close();
}
run(async b=>{await visit(b,false);await visit(b,true)}).catch(err=>{console.error(err);process.exitCode=1});
