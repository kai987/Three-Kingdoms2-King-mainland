'use strict';
const {start,run,begin,frame,assert,out,fs}=require('../map-400/browser.cjs');
const hash=s=>require('crypto').createHash('sha256').update(s).digest('hex');
const baseline=process.env.BASE==='1';
run(async browser=>{
 const p=await start(browser);await begin(p);
 const map=p.locator('#world-map');
 const shot=async id=>{await p.evaluate(frame);await p.waitForTimeout(600);await map.screenshot({path:out+id+'.png'});};
 const survey=()=>p.evaluate(()=>[...document.querySelectorAll('.city-hit[data-road-town]')].map(el=>{
  const flag=el.querySelector('.fort-standard'),fort=el.querySelector('.fort-walls');
  const info={id:el.dataset.city,xy:el.dataset.roadTown,tier:el.querySelector('.map-fort')?.dataset.tier,
   flag:flag?.outerHTML,style:flag&&getComputedStyle(flag).transform,colour:flag&&getComputedStyle(flag).color,
   fit:el.querySelector('.fort-pivot')?.parentNode.getAttribute('transform'),mini:el.style.getPropertyValue('--miniature')||getComputedStyle(el.querySelector('.fort-pivot')).getPropertyValue('--miniature')};
  return {...info,wall:fort&&getComputedStyle(fort).display,size:fort&&getComputedStyle(fort).transform};
 }));
 const initial=await p.evaluate(()=>JSON.stringify(view.game));
 const paired={};
 const capture=async key=>{
  const rows=await survey();
  const common=rows.map(({wall,size,...rest})=>rest);
  const digest=arr=>hash(JSON.stringify(arr));
  paired[key]={count:rows.length,coords:digest(common.map(r=>[r.id,r.xy,r.fit])),flags:digest(common.map(r=>[r.id,r.flag,r.style,r.colour,r.mini])),identity:digest(common),points:common.map(r=>[r.id,r.xy,r.tier])};
  const lines=await p.evaluate(()=>[...document.querySelectorAll('#map-land-geometry,.road-line,.river-lane,.coastal-lane,.span-boards')].map(e=>[e.getAttribute('d'),e.style.getPropertyValue('--trail')]));
  paired[key].network=digest(lines);
  if(!baseline){
   const checked=rows.filter(r=>['normal','large','giant'].includes(r.tier));
   assert.equal(checked.length,195);
   assert(new Set(checked.map(r=>r.size)).size>3);
   assert(checked.every(r=>r.wall&&r.wall!=='none'&&r.size!=='none'));
   console.log(key,'all walls painted',checked.length,'sizes',new Set(checked.map(r=>r.size)).size);
  }
 };
 await p.waitForSelector('#world-map[data-d22=full] canvas',{state:'attached'});
 await capture('sample');await shot('d22');
 await p.locator('#map-art').click();await shot('clear');
 if(!baseline)assert(await p.evaluate(()=>[...document.querySelectorAll('.land-impacts,.fort-standard')].every(n=>getComputedStyle(n).opacity==='0')));
 await p.locator('#map-art').click();await p.locator('#map-version').click();
 await p.waitForSelector('#map-detail image[data-ready]',{state:'attached'});
 await capture('regular');await shot('regular');
 for(const id of ['nanjun','wei','henan','badong']){
  const pt=await p.evaluate(id=>{
   const el=document.querySelector('.city-hit[data-city="'+id+'"]');
   if(!el)return null;
   const [,,x,y]=el.dataset.roadTown.split(' ').map(Number);mapNavigation.focus(x,y,24);return [x,y];
  },id);
  if(!pt)throw Error(id);
  await p.waitForTimeout(650);
  await p.waitForFunction(()=>!document.querySelector('#roadside-detail[data-pending]'),{},{timeout:15000});
  const info=await p.evaluate(()=>[document.querySelectorAll('#roadside-detail image').length,document.querySelectorAll('.span-approach').length]);
  if(!baseline){
   assert(info[0]>0&&info[1]===1);
   assert(await p.evaluate(()=>document.querySelector('.span-approach').getAttribute('d').includes('Z')));
  }
  console.log(id,pt,info);
  await shot(id);
 }
 assert.equal(await p.evaluate(s=>s===JSON.stringify(view.game),initial),true);
 fs.writeFileSync(out+'survey.json',JSON.stringify(paired,null,1)+'\n');
 if(!baseline)assert.deepEqual(paired,JSON.parse(fs.readFileSync(process.env.CONTROL)));
 console.log('verified',paired.regular.count,paired.sample.count);
 p.check();await p.close();
}).catch(e=>{console.error(e);process.exitCode=1});
