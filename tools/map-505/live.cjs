'use strict';
const {run,assert,frame,fs}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='build/m505/';
const leads={'197-07':'lubu','201-05':'yuan_shao','209-06':'wei','210-11':'wu','212-06':'ma_teng','235-01':'shu'};
const widths={'merchant-river':4.8,'guard-river':6.2,'merchant-sea':8,'guard-sea':10.4};
async function visit(b,mobile){
 const tag=mobile?'touch':'desktop';
 const page=await b.newPage({viewport:mobile?{width:844,height:390}:{width:1360,height:960},reducedMotion:mobile?'reduce':'no-preference',isMobile:mobile,hasTouch:mobile});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(mobile=>{
  localStorage.setItem('three-kingdoms-language',mobile?'zh-Hant':'ja');
  localStorage.setItem('three-kingdoms-realm-colour','off');
  window.framesSeen=[];
  new MutationObserver(()=>{
   const label=document.querySelector('.loading-cover-scenario')?.textContent;
   const painting=[...document.querySelectorAll('.cover-painting')].at(-1);
   if(painting&&label&&label!==framesSeen.at(-1)?.label)
    framesSeen.push({label,time:Math.round(performance.now()),art:painting.src.split('/').at(-1)});
  }).observe(document,{subtree:true,childList:true});
 },mobile);
 const shot=name=>page.screenshot({path:out+tag+'-'+name+'.jpg',quality:93});
 await page.goto(url+'?map5=jiangxia#red-fleet');
 await page.locator('#game-loading-start').waitFor({timeout:120000});
 const resume=page.locator('#title-resume');
 const icon=el=>getComputedStyle(el,'::before').backgroundImage;
 await page.mouse.move(8,8);
 const normal=await resume.evaluate(icon);
 assert.match(normal,/emblems-normal\.svg/);
 console.log(tag,'normal',normal);
 await shot('normal');
 await resume.hover();await page.waitForTimeout(380);
 const selected=await resume.evaluate(icon);
 assert.match(selected,/emblems-selected\.svg/);
 console.log(tag,'selected',selected);
 await shot('hover');
 await page.waitForFunction(()=>framesSeen.length>=3,null,{timeout:22000});
 const events=await page.evaluate(()=>framesSeen.slice(0,3));
 console.log(tag,JSON.stringify(events));
 assert.equal(new Set(events.map(e=>e.art)).size,3);
 for(let i=1;i<3;i++)assert(Math.abs(events[i].time-events[i-1].time-6000)<700);
 await page.waitForTimeout(1700);
 assert.equal(await page.locator('.history-slide').count(),1);
 await shot('third');
 await page.locator('#game-loading-start').click();
 await page.waitForSelector('#world-map[data-gis="426"]',{state:'attached'});
 await page.locator('#map-fullscreen').click();await page.waitForTimeout(450);
 async function focus(xy){
  await page.evaluate(p=>mapNavigation.focus(...p,24),xy);
  await page.evaluate(frame);
  await page.waitForFunction(()=>{
   const tiles=[...document.querySelectorAll('#map-detail image')];
   return tiles.length>0&&tiles.every(n=>n.dataset.ready==='1')&&document.querySelector('[data-vessel]');
  });
  await page.waitForTimeout(360);
 }
 await focus([1102.658,575]);
 await shot('jiangxia');
 const data=await page.evaluate(()=>{
  const rows=sel=>Array.from(document.querySelectorAll('#world-map '+sel));
  const craft=rows('[data-vessel]').map(n=>[n.dataset.vesselRole+'-'+n.dataset.vessel,...n.getAttribute('transform').match(/-?\d+\.?\d*/g).map(Number)]);
  return {craft,profiles:rows('[data-landing]').length,docks:rows('[data-ferry-bank]').length,
   piers:rows('[data-landing],[data-ferry-bank]').map(n=>[n.dataset.portKind||'ferry',...n.getAttribute('transform').match(/-?\d*\.?\d+/g).map(Number).slice(-2)]),
   paths:rows('[data-road-tier] use').map(n=>n.getAttribute('href')),sails:rows('#merchant-shipping image').map(n=>n.getAttribute('href'))};
 });
 const summary={};
 for(const [key,x,y,a,c] of data.craft){
  assert.equal(Math.abs(a),widths[key]);assert.equal(c,widths[key]);
  summary[key]=(summary[key]||0)+1;
 }
 console.log(tag,'ships',summary,'ports',data.profiles,'ferry banks',data.docks,'road paths',data.paths);
 assert.deepEqual(Object.keys(summary).sort(),Object.keys(widths).sort());
 assert(data.profiles>50&&data.docks>100);
 for(const [kind,w,h] of data.piers){
  assert.equal(Math.abs(w),{river:.051,sea:.076,ferry:.017}[kind]);
  assert.equal(h,Math.abs(w));
 }
 assert(data.sails.length===4&&data.sails.every(s=>s.match(/\.webp\?v=[a-f0-9]{64}$/)));
 assert.deepEqual(data.paths,['#gis-roads','#gis-roads','#gis-roads']);
 for(const [k,xy] of Object.entries({luan:[1213,305],ziwu:[932,497]})){
  await focus(xy);await shot(k);
 }
 for(const [key,x,y] of ['guard-river','guard-sea','merchant-sea'].map(kind=>data.craft.find(([k,x,y])=>k===kind&&Math.hypot(x-(kind==='guard-river'?945.7:1303.51),y-(kind==='guard-river'?580.31:370.41))<50)||data.craft.find(([k])=>k===kind))){
  console.log(tag,key,x,y);
  await focus([x,y]);await shot(key);
 }
 await page.locator('button[data-map-panel=exit]').click();
 await page.waitForFunction(()=>!document.body.hasAttribute('data-map-screen'));
 await page.locator('#all-map').evaluate(el=>el.click());
 for(const [id,lead] of Object.entries(leads)){
  const scenario='mainland'+id;
  const button=page.locator('[data-chapter="'+scenario+'"]');
  if(mobile)await button.evaluate(el=>el.click());
  else await button.click({timeout:6000});
  await page.evaluate(frame);
  const result=await page.evaluate(()=>[document.querySelector('#scenario').value,document.querySelector('[name=faction]:checked').value,setupPreview.faction,document.querySelector('#setup-summary').textContent.trim().slice(0,24)]);
  console.log(tag,result);
  assert.deepEqual(result.slice(0,3),[scenario,lead,lead]);
  if(id==='212-06'){
   assert.match(result[3],/^馬超/);
   await page.locator('#setup-summary').scrollIntoViewIfNeeded();
   if(!mobile)await page.locator('#region').click();
   await page.waitForTimeout(500);
   await shot('ma');
   await page.locator('input[name=faction][value=shu]').evaluate(el=>el.click());
   await page.locator('#full-world').evaluate(el=>el.click());
   assert.equal(await page.evaluate(()=>setupPreview.faction),'shu');
  }
 }
 assert.deepEqual(errors,[]);
 console.log(tag,'six protagonists, player override and all responses OK');
 await page.close();
}
run(async b=>{fs.mkdirSync(out,{recursive:true});for(const m of [false,true])await visit(b,m)}).catch(e=>{console.error(e);process.exitCode=1});
