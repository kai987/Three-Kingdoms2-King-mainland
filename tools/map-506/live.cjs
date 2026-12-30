'use strict';
const {run,assert,frame,fs}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const dir='build/m506/shots/';
async function visit(b,mobile){
 const tag=mobile?'touch':'desktop';
 const page=await b.newPage({viewport:mobile?{width:880,height:430}:{width:1312,height:852},reducedMotion:'reduce',isMobile:mobile,hasTouch:mobile});
 const errors=[];
 page.on('pageerror',e=>{errors.push(e.message);console.warn(e.message)});
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(()=>{
  localStorage.setItem('three-kingdoms-language','zh-Hant');
  localStorage.setItem('three-kingdoms-realm-colour','off');
 });
 await page.goto(url+'?map5=zhuya#red-fleet');
 await page.locator('#game-loading-start').click({timeout:150000});
 await page.waitForSelector('#world-map[data-gis="426"]',{state:'attached'});
 await page.locator('#map-fullscreen').click();await page.waitForTimeout(450);
 async function focus(key,xy){
  await page.evaluate(p=>mapNavigation.focus(...p,24),xy);
  await page.evaluate(frame);
  await page.waitForFunction(()=>{
   const tiles=[...document.querySelectorAll('#map-detail image')];
   return tiles.length>0&&tiles.every(n=>n.dataset.ready==='1');
  });
  await page.waitForTimeout(460);
  await page.screenshot({path:dir+tag+'-'+key+'.jpg',quality:94});
 }
 await focus('zhuya',[997.1,901]);
 const rows=await page.evaluate(()=>{
  const svg=document.querySelector('#world-map');
  const ends=new Set();
  for(const path of svg.querySelector('#gis-roads').getAttribute('d').split('M').slice(1)){
   const pts=path.split('L');
   ends.add(pts[0]);ends.add(pts.at(-1));
  }
  const data=[];
  for(const n of svg.querySelectorAll('[data-road-town]')){
   const a=n.querySelector('.fort-walls');
   if(!a)continue;
   const box=a.getBBox();
   const tr=svg.getScreenCTM().inverse().multiply(a.getScreenCTM());
   const p=new DOMPoint(box.x+box.width/2,box.y+box.height/2).matrixTransform(tr);
   const [,,x,y]=n.dataset.roadTown.split(' ').map(Number);
   const tier=n.querySelector('.map-fort').dataset.tier;
   data.push([n.dataset.city,tier,x,y,Math.hypot(p.x-x,p.y-y),ends.has(x+' '+y),box.width*Math.hypot(tr.a,tr.b)]);
  }
  return data;
 });
 console.log(tag,rows.length,'max delta',Math.max(...rows.map(r=>r[4])),'without active road',rows.filter(r=>!r[5]).map(r=>r[0]),rows.find(r=>r[0]==='zhuya'));
 console.log('largest deltas',rows.filter(r=>r[4]>.1).slice(0,2));
 fs.writeFileSync(dir+tag+'.tsv',rows.map(r=>r.join('\t')).join('\n')+'\n');
 if(!mobile){
  for(const key of ['outpost','giant','large']){
   const match=rows.find(r=>r[1]===key);
   if(match)await focus(key,match.slice(2,4));
  }
  await focus('jiangxia',[1102.658,575]);
  await focus('grassland',[848,42]);
  await focus('ganges',[353,719]);
  await page.locator('button[data-map-panel=exit]').click();
  await page.waitForFunction(()=>!document.body.hasAttribute('data-map-screen'));
  await page.locator('[data-chapter="mainland221-07"]').evaluate(el=>el.click());
  await page.waitForSelector('[data-city="shuofang"] [data-tier="outpost"]',{state:'attached'});
  await page.locator('#map-fullscreen').click();
  await page.waitForTimeout(450);
  await focus('outpost',[911.69,284.37]);
  const sizes=await page.evaluate(()=>{
   const widths=t=>{
    const p=document.querySelectorAll('#world-map [data-tier="'+t+'"] .fort-walls');
    return [...p].map(n=>n.getBoundingClientRect().width);
   };
   return [Math.max(...widths('outpost')),Math.min(...widths('normal'))];
  });
  console.log('221-07 max outpost / min ordinary wall px',sizes);
  assert(sizes[0]<sizes[1]);
 }
 assert(rows.length>170&&rows.every(r=>r[4]<=.1&&r[5]));
 assert(rows.find(r=>r[0]==='zhuya')[5]);
 assert.deepEqual(errors,[]);
 await page.close();
}
fs.mkdirSync(dir,{recursive:true});
run(async b=>{await visit(b,false);await visit(b,true)}).catch(e=>{console.error(e);process.exitCode=1});
