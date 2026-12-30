'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:8976/Three-Kingdoms2-King-mainland/';
const before=process.argv.includes('--before'),dir='build/m511/'+(before?'before':'after')+'/';
async function visit(b,mobile){
 const tag=mobile?'touch':'desktop';
 const page=await b.newPage({viewport:mobile?{width:880,height:430}:{width:1440,height:900},isMobile:mobile,hasTouch:mobile,reducedMotion:'reduce'});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(()=>{
  localStorage.setItem('three-kingdoms-language','zh-Hant');
  localStorage.setItem('three-kingdoms-realm-colour','off');
 });
 await page.goto(url+'?map5='+(before?'jiangxia':'fengyi')+'#red-fleet');
 await page.locator('#game-loading-start').click({timeout:160000});
 await page.waitForSelector('#world-map[data-rim="510"]',{state:'attached',timeout:50000});
 await page.locator('#map-fullscreen').click();
 await page.waitForTimeout(600);
 const report=[];
 for(const [name,x,y] of [['fengyi',993,458],['runan',1097.5,494.3]]){
  if(before||name!=='fengyi')await page.evaluate(([x,y])=>mapNavigation.focus(x,y,24),[x,y]);
  await page.evaluate(frame);
  await page.waitForTimeout(400);
  await page.waitForFunction(()=>{
   const tiles=[...document.querySelectorAll('#map-detail image')];
   return tiles.length&&tiles.every(t=>t.dataset.ready);
  },null,{timeout:18000});
  const info=await page.evaluate(()=>{
   const svg=document.querySelector('#world-map');
   const measure=selector=>[...svg.querySelectorAll(selector)].map(el=>+(el.getBoundingClientRect().width/svg.getScreenCTM().a).toFixed(3));
   const widths=sel=>[...new Set(measure(sel))];
   return {center:[mapCamera.x,mapCamera.y],ports:measure('[data-port-kind=river]').length,
    river:widths('[data-port-kind=river]'),sea:widths('[data-port-kind=sea]'),city:widths('[data-tier=normal] .fort-art, .map-fort[data-tier=normal] use[href="#fort-normal"]'),
    ferries:svg.querySelectorAll('[data-ferry]').length,landings:svg.querySelectorAll('[data-ferry-bank]').length};
  });
  console.log(name,tag,JSON.stringify(info));report.push(info);
  assert(Math.hypot(x-info.center[0],y-info.center[1])<.01);
  assert(info.ports>0&&info.ferries>1);
  if(!before){assert.deepEqual(info.river,[2.8]);assert.deepEqual(info.sea,[7.6])}
  await page.screenshot({path:dir+tag+'-'+name+'.jpg',quality:93});
 }
 fs.writeFileSync(dir+tag+'.json',JSON.stringify(report,null,2)+'\n');
 assert.deepEqual(errors,[]);
 await page.close();
}
run(async b=>{
 await visit(b,false);await visit(b,true);
 const page=await b.newPage({viewport:{width:400,height:850}});
 for(const id of [12,60]){
  await page.goto('http://127.0.0.1:8977/map510/events.html#'+id);
  await page.waitForFunction(id=>document.querySelector('select')?.value===String(id),id);
  await page.evaluate(async()=>Promise.all([...document.images].map(i=>i.decode())));
  const rows=await page.locator('figure span').allTextContents();
  console.log(id,rows);
  assert.equal(rows.length,2);
  if(id===60)assert.deepEqual(rows,['219年・呂蒙白衣渡江','219年・關羽敗走麥城']);
 }
 await page.close();
}).catch(e=>{console.error(e);process.exitCode=1});
