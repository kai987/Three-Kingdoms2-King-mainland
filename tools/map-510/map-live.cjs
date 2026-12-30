'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='build/m510/';
async function visit(b,mobile){
 const tag=mobile?'touch':'desktop';
 const page=await b.newPage({viewport:mobile?{width:880,height:430}:{width:1440,height:930},reducedMotion:'reduce',isMobile:mobile,hasTouch:mobile});
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(()=>{
  localStorage.setItem('three-kingdoms-language','zh-Hant');
  localStorage.setItem('three-kingdoms-realm-colour','off');
 });
 await page.goto(url+'?map5=kushan#red-fleet');
 await page.locator('#game-loading-start').click({timeout:135000});
 await page.waitForSelector('#world-map[data-rim="510"]',{state:'attached',timeout:30000});
 await page.locator('#map-fullscreen').click();
 await page.waitForTimeout(620);
 const report=[];
 for(const id of ['kushan','bactria','selenga','baikal','all','jiangxia','westedge','northwest','northeast','southwest']){
  if(id==='jiangxia')await page.evaluate(()=>mapNavigation.focus(1102.658,575,24));
  else if(id==='westedge')await page.evaluate(()=>mapNavigation.focus(0,482,24));
  else if(id==='northwest')await page.evaluate(()=>mapNavigation.focus(-304,-299,24));
  else if(id==='northeast')await page.evaluate(()=>mapNavigation.focus(1871,-299,24));
  else if(id==='southwest')await page.evaluate(()=>mapNavigation.focus(-310,1798,24));
  else if(id!=='kushan')await page.selectOption('#map-landmark',id);
  await page.evaluate(frame);
  await page.waitForTimeout(430);
  if(!['all','baikal'].includes(id)){
   if(mobile||id==='selenga')await page.evaluate(()=>mapNavigation.focus(mapCamera.x,mapCamera.y,24));
   await page.waitForFunction(()=>{
    const tiles=[...document.querySelectorAll('#map-detail image')];
    return tiles.length&&tiles.every(t=>t.dataset.ready);
   },null,{timeout:9000});
  }
  const info=await page.evaluate(()=>{
   const svg=document.querySelector('#world-map'),overview=svg.querySelector(':scope > image');
   return {view:svg.getAttribute('viewBox'),center:[mapCamera.x,mapCamera.y],zoom:mapCamera.zoom,
    scale:svg.getScreenCTM().a,overview:overview.getAttribute('href').split('?')[0],
    layers:[...svg.querySelectorAll('#map-detail image')].map(x=>x.dataset.tile),
    sites:svg.querySelectorAll('[data-rim-site]').length,links:svg.querySelectorAll('[data-corridor]').length,
    towns:svg.querySelectorAll('[data-city]').length};
  });
  console.log(tag,id,info.center,info.layers,errors);
  assert(info.overview.endsWith('/expanded.webp'));
  assert.equal(info.sites,14);assert.equal(info.links,16);assert(info.towns>180);
  if(['kushan','bactria','westedge'].includes(id))assert(info.layers.some(n=>n.startsWith('eqc--1-')));
  if(id==='selenga')assert(info.layers.some(n=>n.endsWith('--1')));
  if(id==='northwest')assert(info.layers.includes('eqc--2--2'));
  if(id==='northeast')assert(info.layers.includes('eqc-11--2'));
  if(id==='southwest')assert(info.layers.includes('eqc--2-11'));
  if(id==='all')assert.equal(info.layers.length,0);
  if(id==='jiangxia'){
   const city=await page.evaluate(()=>{
    const svg=document.querySelector('#world-map'),node=svg.querySelector('[data-city="jiangxia"]');
    const [,,x,y]=node.dataset.roadTown.split(' ').map(Number);
    const p=new DOMPoint(x,y).matrixTransform(svg.getScreenCTM());
    return document.elementFromPoint(p.x,p.y)?.closest('[data-city]')?.dataset.city;
   });
   assert.equal(city,'jiangxia');
  }
  if(!['northwest','southwest','northeast'].includes(id))await page.screenshot({path:out+tag+'-'+id+'.jpg',quality:92});
  report.push({id,...info});
  fs.writeFileSync(out+tag+'-map.json',JSON.stringify(report,null,2)+'\n');
 }
 assert.deepEqual(errors,[]);
 await page.close();
}
run(async b=>{await visit(b,false);await visit(b,true)}).catch(e=>{console.error(e);process.exitCode=1});
