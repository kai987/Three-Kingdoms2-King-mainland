'use strict';
// Measure the final SVG after CSS and <use> transforms in map units.
const {run,assert,frame,fs}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const before=process.argv.includes('--before'),dir='build/m509/'+(before?'before':'after')+'/';
fs.mkdirSync(dir,{recursive:true});
async function visit(b,mobile){
 const tag=mobile?'touch':'desktop';
 const page=await b.newPage({viewport:mobile?{width:880,height:430}:{width:1440,height:930},reducedMotion:'reduce',isMobile:mobile,hasTouch:mobile});
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 await page.addInitScript(()=>{
  localStorage.setItem('three-kingdoms-language','zh-Hant');
  localStorage.setItem('three-kingdoms-realm-colour','off');
 });
 await page.goto(url+'?map5=jiangxia#red-fleet');
 await page.locator('#game-loading-start').click({timeout:150000});
 await page.waitForSelector('#world-map[data-gis="426"]',{state:'attached'});
 const all=['opening\trange\tid\ttier\tx\ty\tdelta\troad\twidth\theight\tdegrees'];
 const done=()=>fs.writeFileSync(dir+tag+'.tsv',all.join('\n')+'\n');
 async function focus(x,y,scale,key){
  await page.evaluate(([x,y,scale])=>{
   const unit=document.querySelector('#world-map').getScreenCTM().a/mapCamera.zoom;
   mapNavigation.focus(x,y,scale?scale/unit:24);
  },[x,y,scale]);
  await page.evaluate(frame);
  if(!key)return;
  await page.waitForFunction(()=>{
   const tiles=[...document.querySelectorAll('#map-detail image')];
   return tiles.length>0&&tiles.every(n=>n.dataset.ready==='1');
  });
  await page.waitForTimeout(480);
  if(key==='islands'&&!before){
   const hits=await page.evaluate(()=>['matsura','ito','na','fumi'].map(id=>{
    const svg=document.querySelector('#world-map'),node=svg.querySelector('[data-city="'+id+'"]');
    const [,,x,y]=node.dataset.roadTown.split(' ').map(Number);
    const p=new DOMPoint(x,y).matrixTransform(svg.getScreenCTM());
    return [id,document.elementFromPoint(p.x,p.y)?.closest('[data-city]')?.dataset.city];
   }));
   console.log('island hits',hits);
   for(const [id,hit] of hits)assert.equal(hit,id);
  }
  await page.screenshot({path:dir+tag+'-'+key+'.jpg',quality:93});
 }
 for(const date of ['20810','22107']){
  if(date==='22107'){
   await page.locator('button[data-map-panel=exit]').click();
   await page.waitForFunction(()=>!document.body.hasAttribute('data-map-screen'));
   await page.locator('[data-chapter="mainland221-07"]').evaluate(el=>el.click());
   await page.waitForSelector('[data-city="shuofang"] [data-tier="outpost"]',{state:'attached'});
  }
  await page.locator('#map-fullscreen').click();
  await page.waitForTimeout(450);
  for(const [range,scale] of [['atlas',.85],['regional',1.7],['local',0]]){
   await focus(1106,579,scale,scale||date!=='20810'?'':'jiangxia');
   const {actual,rows}=await page.evaluate(()=>{
    const svg=document.querySelector('#world-map'),ends=new Set(),rows=[];
    for(const path of svg.querySelector('#gis-roads').getAttribute('d').split('M').slice(1)){
     const pts=path.split('L');ends.add(pts[0]);ends.add(pts.at(-1));
    }
    const inv=svg.getScreenCTM().inverse();
    for(const n of svg.querySelectorAll('[data-road-town]')){
     const a=n.querySelector('.fort-walls');
     if(!a)continue;
     const [,,x,y]=n.dataset.roadTown.split(' ').map(Number);
     const tier=n.querySelector('.map-fort').dataset.tier;
     const img=svg.querySelector(a.getAttribute('href')+' .fort-art');
     const box=img.getBBox();
     const tr=inv.multiply(a.getScreenCTM()).translate(a.x.baseVal.value,a.y.baseVal.value)
      .multiply(img.parentNode.getScreenCTM().inverse().multiply(img.getScreenCTM()));
     const p=new DOMPoint(box.x+box.width/2,box.y+box.height/2).matrixTransform(tr);
     rows.push([n.dataset.city,tier,x,y,Math.hypot(p.x-x,p.y-y),+ends.has(x+' '+y),
      box.width*Math.hypot(tr.a,tr.b),box.height*Math.hypot(tr.c,tr.d),Math.atan2(tr.b,tr.a)*180/Math.PI]);
    }
    return {actual:svg.dataset.range,rows};
   });
   assert.equal(actual,range);
   all.push(...rows.map(row=>[date,range,...row.map(x=>typeof x==='number'?+x.toFixed(7):x)].join('\t')));
   done();
   const sizes={};
   for(const t of new Set(rows.map(r=>r[1]))){
    const w=rows.filter(r=>r[1]===t).map(r=>r[6]);
    sizes[t]=[Math.min(...w),Math.max(...w)].map(v=>+v.toFixed(4));
   }
   console.log(tag,date,range,rows.length,JSON.stringify(sizes),'centre',Math.max(...rows.map(r=>r[4])).toFixed(6),'angle',rows[0][8].toFixed(2),'missing',rows.filter(r=>!r[5]).map(r=>r[0]));
   assert(rows.length>170);
   assert(rows.every(r=>r[4]<.001&&r[5]&&Math.abs(r[6]-r[7])<.001&&Math.abs(r[8]-(before?5:0))<.001));
   if(!before)for(const [tier,[lo,hi]] of Object.entries(sizes)){
    assert(hi-lo<.001);
    assert(Math.abs(lo-({outpost:3.0375,normal:5.4,large:6.75,giant:8.1})[tier])<.001);
   }
  }
  if(mobile&&!before&&date==='20810')await focus(1516,495,0,'islands');
  if(!mobile){
   if(date==='20810'){
    await focus(840,586,0,'shu');
    await focus(1516,495,0,'islands');
    await focus(997.1,901,0,'zhuya');
   }else await focus(911.69,284.37,0,'outpost');
  }
 }
 assert.deepEqual(errors,[]);
 await page.close();
}
run(async b=>{await visit(b,false);await visit(b,true)}).catch(e=>{console.error(e);process.exitCode=1});
