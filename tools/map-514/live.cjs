'use strict';
const {run,assert,fs,frame}=require('../../docs/verification/map-400/browser.cjs');
const url='http://127.0.0.1:'+(process.env.PORT||8976)+'/Three-Kingdoms2-King-mainland/';
const out='docs/verification/map-514/';
async function visit(browser,mobile){
 const tag=mobile?'touch':'desktop',errors=[];
 const page=await browser.newPage({viewport:mobile?{width:880,height:430}:{width:1440,height:930},reducedMotion:'reduce',isMobile:mobile,hasTouch:mobile});
 page.on('pageerror',e=>{errors.push(e.message);console.error(e.stack?.slice(0,700))});
 page.on('response',r=>{if(r.status()>=400)errors.push(r.url())});
 page.on('console',m=>{if(m.type()==='error')console.log(m.text().slice(-320))});
 await page.addInitScript(()=>localStorage.setItem('three-kingdoms-language','zh-Hant'));
 await page.goto(url+'?map5='+(mobile?'selenga':'kushan')+'&full=1#red-fleet');
 await page.locator('#game-loading-start').click({timeout:160000});
 await page.waitForSelector('#full-world',{state:'attached',timeout:25000});
 await page.waitForTimeout(750);
 console.log(tag,await page.evaluate(()=>[setupPreview?.id,setupPreview?.full_world,setupPreview?.year,document.querySelectorAll('[data-territory]').length,document.querySelectorAll('[data-rim-site]').length,document.querySelectorAll('input[name=faction]').length]));
 const districts=await page.evaluate(()=>{
  const chart=GameMapRegistration,active=setupPreview.map_cities.filter(c=>setupPreview.active_cities.includes(c.id));
  const world={projection:'eqc',...GameMapRim.bounds};
  const context={world,active,position:cityPoint};
  const mesh=mapRealms.districts(context);
  if(mesh!==mapRealms.districts(context))throw Error('uncached');
  const paths={},areas={},ids=Object.keys(GameRimDistricts.sites),miss=[];
  active.forEach((c,i)=>{
   const p=cityPoint(c),d=mesh.paths[i];
   const path=document.querySelector('[data-territory="'+c.id+'"]');
   if(!path||!path.isPointInFill(new DOMPoint(...p)))miss.push(c.id);
   if(!ids.includes(c.id))return;
   if(!d||!d.includes('Q')||!mesh.areas.get(c.id)||path?.getAttribute('d')!==d)throw Error(c.id+' shape');
   const [lon,lat]=GameRimDistricts.sites[c.id];
   if(Math.hypot(p[0]-26*(lon-72),p[1]-30*(50-lat))>=.01)throw Error(c.id+' pin');
   areas[c.id]=mesh.areas.get(c.id);paths[c.id]=d;
  });
  const routes={};
  for(const [key,,ps] of GameRimData.routes){
   const [a,b]=key.split('-').map(k=>GameRimDistricts.keys[k]);
   const f=chart.gis.journey('',a,b)[0].d,r=chart.gis.journey('',b,a)[0].d;
   if(f!==document.querySelector('[data-corridor="'+key+'"] path').getAttribute('d'))throw Error(key+' ink');
   const path=d=>{const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',d);return p};
   if(Math.abs(path(f).getTotalLength()-path(r).getTotalLength())>.025)throw Error(key+' reverse');
   routes[key]=f;
  }
  return {areas,paths,routes,miss};
 });
 console.log(districts.areas,'outside',districts.miss,errors);
 assert.equal(Object.keys(districts.paths).length,14);
 for(const k of Object.keys(districts.paths))assert(!districts.miss.includes(k));
 if(!mobile){
  const base=await page.evaluate(()=>{
   const active=setupPreview.map_cities.filter(c=>setupPreview.active_cities.includes(c.id)&&!GameRimDistricts.sites[c.id]);
   const world={projection:'eqc',...GameMapRim.bounds};
   const baseline=GameMapRealms.create(GameMapRelief).districts({active,world,position:cityPoint});
   const misses=[];
   for(const [i,c] of active.entries()){
    const q=document.createElementNS('http://www.w3.org/2000/svg','path');
    q.setAttribute('d',baseline.paths[i]);
    document.querySelector('#world-map').append(q);
    if(!q.isPointInFill(new DOMPoint(...cityPoint(c))))misses.push(c.id);
    q.remove();
   }
   return misses;
  });
  assert.deepEqual(districts.miss,base);
  fs.writeFileSync(out+'geometry.json',JSON.stringify(districts)+'\n');
 }
 else assert.deepEqual(districts,JSON.parse(fs.readFileSync(out+'geometry.json')));
 await page.locator('#map-fullscreen').click();
 for(const [id,x,y,z] of [['west',-80,422,9],['north',892,53,4.2],['kushan',-40,469,21],['camps',888,15,11]]){
  await page.evaluate(([x,y,z])=>mapNavigation.focus(x,y,z),[x,y,z]);await page.evaluate(frame);
  await page.waitForTimeout(850);
  if(id==='kushan'&&!mobile)assert.equal(await page.locator('[data-city-label="purusa"]').count(),1);
  await page.screenshot({path:out+tag+'-'+id+'.jpg',quality:91});
 }
 await page.locator('[data-map-panel=exit]').evaluate(el=>el.click());
 const faction=mobile?'realm_selenga':'realm_balkh';
 if(!mobile)await page.locator('[data-chapter="mainland249-01"]').evaluate(el=>el.click());
 await page.locator('input[name=faction][value="'+faction+'"]').evaluate(el=>el.click());
 const expected=await page.evaluate(()=>setupPreview.initial_owners);
 await page.evaluate(()=>{document.querySelector('#seed').value='2026';document.querySelector('#begin').click()});
 await page.waitForFunction(()=>!!view.game&&!busy,null,{timeout:45000});
 await page.waitForTimeout(650);
 const live=await page.evaluate(()=>{
  const ids=Object.keys(GameRimDistricts.sites);
  return [view.game.player,Object.fromEntries(ids.map(id=>[id,view.game.cities[id].owner])),
   document.querySelectorAll('[data-rim-site]').length,document.querySelectorAll('[href="#rim-camp"]').length,
   document.querySelectorAll('[data-corridor]').length];
 });
 console.log('live',live,errors);
 assert.equal(live[0],faction);
 for(const [k,v] of Object.entries(live[1]))assert.equal(v,expected[k]);
 assert.deepEqual(live.slice(2),[0,6,16]);assert.deepEqual(errors,[]);
 await page.close();
}
run(async browser=>{await visit(browser,false);await visit(browser,true)});
