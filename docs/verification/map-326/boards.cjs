// Verify the active SVG, including shared ink, rather than a count of route records.
'use strict';
const {chromium}=require('../../../tools/browser-tests/node_modules/playwright');
const assert=require('node:assert/strict'),fs=require('node:fs');
// An old approach may have subdivided a trunk edge. Check both the
// endpoints and every removed/inserted vertex against the same edge.
function equivalent(a,b){
 if(a===b)return true;
 const parts=d=>d.slice(1).split('M').map(p=>p.split('L'));
 const x=parts(a),y=parts(b);
 if(x.length!==y.length)return false;
 function overlay(p,q){
  if(p[0]!==q[0]||p.at(-1)!==q.at(-1))return false;
  let j=1;
  for(const v of p.slice(1)){
   if(q[j]===v){j++;continue}
   if(j>=q.length)return false;
   const [u,w]=v.split(' ').map(Number),[x,y]=q[j-1].split(' ').map(Number),[r,s]=q[j].split(' ').map(Number);
   const t=((u-x)*(r-x)+(w-y)*(s-y))/((r-x)**2+(s-y)**2);
   if(!(t>=0&&t<=1)||Math.hypot(u-x-t*(r-x),w-y-t*(s-y))>.002)return false;
  }
  return j===q.length;
 }
 return x.every((p,i)=>overlay(p,y[i])||overlay(y[i],p));
}
function inspect(svg){
 GameMapLandscape.prepareRoads(svg,true);
 const read=s=>[...svg.querySelectorAll(s)];
 const ids=Object.fromEntries(read('[data-road-town]').map(n=>[n.dataset.city,n.dataset.roadTown.split(' ').map(Number).slice(-2)]));
 const issues=[],land=new Set(),water=new Set();
 function edges(d,cb){
  for(const part of d.split(/(?=M)/)){
   const points=part.slice(1).split('L');
   for(let i=1;i<points.length;i++)cb([points[i-1],points[i]].sort().join(':'),points[i-1],points[i]);
  }
 }
 const roads=read('#map-land-geometry,path.road-underlay');
 for(const n of roads)edges(n.getAttribute('d'),e=>{
  if(land.has(e))issues.push('duplicate '+e);
  land.add(e);
 });
 for(const n of read('.river-lane,.coastal-lane'))edges(n.getAttribute('d'),(_,a,b)=>{water.add(a);water.add(b)});
 const signs=read('[data-landing]'),links=read('[data-harbour-road]');
 const markers=new Set(signs.map(n=>n.dataset.landing));
 const seen=new Set(links.map(n=>n.dataset.harbourRoad));
 for(const n of signs){
  const key=n.dataset.landing,entry=GameMapRegistration.harbourRoad(key);
  const m=n.transform.baseVal.consolidate().matrix;
  if(!seen.has(key))issues.push('no road '+key);
  if(!water.has(entry.position.join(' ')))issues.push('no water '+key);
  if(Math.hypot(m.e-entry.position[0],m.f-entry.position[1])>.002)issues.push('displaced '+key);
  const centre=ids[entry.id];
  if(!centre||Math.hypot(centre[0]-entry.start[0],centre[1]-entry.start[1])>.005)issues.push('city '+key+' '+centre+' / '+entry.start);
  edges(entry.d,e=>{if(!land.has(e))issues.push('road gap '+key)});
 }
 for(const key of seen)if(!markers.has(key))issues.push('no icon '+key);
 if(!svg.querySelector('.bridge-trails .span-boards')?.getAttribute('d'))issues.push('no bridge layer');
 return {issues,cities:setupPreview.map_cities.map(c=>[c.id,cityPoint(c)]),trunk:roads[0].getAttribute('d'),
  projection:svg.dataset.projection,river:read('[data-port-kind=river]').length,sea:read('[data-port-kind=sea]').length,links:links.length};
}
(async()=>{
 const browser=await chromium.launch({channel:'chromium'});
 try{
  const page=await browser.newPage({viewport:{width:1620,height:1020},reducedMotion:'reduce'});
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('http://127.0.0.1:8947/Three-Kingdoms2-King-mainland/#red-fleet');
  await page.locator('#game-loading-start').click({timeout:165000});
  const ids=await page.locator('#scenario option').evaluateAll(os=>os.map(o=>o.value));
  assert.equal(ids.length,30);
  for(const projection of ['eqc','laea']){
   if(projection==='laea'){
    await page.locator('#full-world').uncheck();
    await page.locator('#map-projection').click();
    await page.locator('#world-map[data-projection="laea"]').waitFor();
   }
   for(const id of ids){
    await page.locator('#scenario').selectOption(id);
    for(const world of (projection==='eqc'?[false,true]:[false])){
     await page.locator('#full-world').setChecked(world);
     await page.waitForFunction(([epoch,world])=>GameMapRegistration.epoch===epoch&&!!setupPreview.full_world===world,
      [+id.match(/(\d{3})-(\d{2})/).slice(1).join(''),world]);
     const name=id+'-'+(projection==='laea'?'laea':+world);
     const base=JSON.parse(fs.readFileSync((process.env.REFERENCE||'build/m325/verified')+'/'+name+'.json'));
     const data=await page.locator('#world-map').evaluate(inspect);
     assert.deepEqual(errors,[]);
     assert.equal(data.projection,projection);
     assert.deepEqual(data.cities,base.cities);
     if(!equivalent(data.trunk,base.roads[0])){
      fs.writeFileSync('build/m326/'+name+'.trunk',data.trunk);
      const i=[...data.trunk].findIndex((c,i)=>c!==base.roads[0][i]);
      data.issues.push('trunk '+i+' '+data.trunk.slice(i,i+40)+' vs '+base.roads[0].slice(i,i+40));
     }
     assert(data.river&&data.sea);
     if(data.issues.length){console.error(name,data.issues.slice(0,6));process.exitCode=1}
     console.log(name,data.cities.length,data.river,data.sea,data.links,data.trunk===base.roads[0]?'identical':'resampled',data.issues.length);
    }
   }
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
