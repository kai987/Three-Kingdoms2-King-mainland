// Run on the native lattice. Heat colors, rendering projection and ownership
// must not change the denominator or the passability table.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const root=__dirname+'/../game/';
for(const f of ['map-relief','map-corridors','map-registration','map-geography','project-map',
 'map-geo-bridges','map-extent','map-history-data','map-administration'])require(root+f+'.js');
const R=require(root+'map-realms.js'),P=require(root+'map-people.js');
const registry=GameMapAdministration;
const baseline=process.env.MAP219_ORIGINAL?require(process.env.MAP219_ORIGINAL):R;
assert.deepEqual(registry.ids,GameHistoricalPlaces.filter(p=>['A','C'].includes(p.region)).map(p=>p.id));
assert.equal(Object.keys(registry.provinces).length,180);
assert.equal(new Set(Object.values(registry.provinces)).size,15);
assert.match(registry.border,/Q/);
const grid=R.unpack(GameMapRelief),realms=R.create(GameMapRelief);
const cases={},totals={visits:0,land:0,guided:0,before:0,after:0,changed:0};
let sample;
for(const name of fs.readdirSync(root+'data/campaigns').filter(f=>/^\d.*\.json$/.test(f)).sort()){
 const data=require(root+'data/campaigns/'+name),ids=new Set(data.active_cities);
 const active=data.cities.filter(c=>ids.has(c.id)),position=GameMapRegistration.position;
 const sites=active.map(c=>[c.id,...position(c)]);
 const ctx={active,world:data.world,position,realms};
 const m=realms.districts(ctx);
 const hints=R.surveyHints(grid,sites),original=baseline.partition(grid,sites);
 if(baseline!==R)assert.deepEqual(original,R.partition(grid,sites));
 const cells=new Uint32Array(active.length),old=new Uint32Array(active.length);
 const result={visits:active.length,land:0,guided:0,before:0,after:0,changed:0};
 for(let i=0;i<original.length;i++){
  const a=original[i],b=m.zones[i],guide=hints[i];
  assert.equal(!!a,!!b,'unclaimed land or sea changed');
  if(!a||grid.costs[i]===3)continue;
  cells[b-1]++;old[a-1]++;result.land++;
  if(!guide)continue;
  result.guided++;
  if(a===guide)result.before++;
  if(b===guide)result.after++;
 }
 for(const [i,[key,x,y]] of sites.entries()){
  assert.equal(m.zones[R.seed(grid,x,y)],i+1,key);
  // Each regional district has one outline. Closed pinholes and isolated
  // diagonal cells (notably Badong and Pingyuan) used to add extra rings.
  assert.match(m.paths[i],/^M[^MZ]+Z$/,name+' '+key);
  assert(cells[i]>0);
  assert.equal(m.areas.get(key),Math.round(cells[i]*grid.cellKm2));
  if(old[i]!==cells[i])result.changed++;
 }
 const province=m.edges.filter(({a,b})=>m.provinces[a]&&m.provinces[b]&&m.provinces[a]!==m.provinces[b]);
 assert.equal(m.provincePath,province.map(e=>e.d).join(''));
 assert.match(m.provincePath,/Q/);
 assert(result.after>result.before,name);
 if(name==='208-10.json'){
  sample=sites.map(([id],i)=>({id,oldKm2:Math.round(old[i]*grid.cellKm2),km2:m.areas.get(id)}));
  const g={cities:Object.fromEntries(sites.map(([id])=>[id,{owner:'wu'}]))};
  const city={population:333333};
  const catalog={city_development:{cities:{henan:city}}};
  const report=()=>P.prepare({...ctx,game:g,catalog});
  const first=report();
  assert.equal(first.mesh,m);
  assert.equal(first.byId.get('henan').density,city.population/m.areas.get('henan'));
  g.cities.henan.owner='wei';city.population=100000;
  const second=report();
  assert.equal(second.mesh,m);
  assert.equal(second.byId.get('henan').density,100000/m.areas.get('henan'));
  assert.equal(second.byId.get('henan').owner,'wei');
  const owners=active.map(({id})=>g.cities[id].owner);
  const rim=R.borders(m.edges,owners);
  assert(rim.internal.includes('Q'));
  assert.equal(rim.internal,m.edges.filter(e=>owners[e.a]!==owners[e.b]).map(e=>e.d).join(''));
  const layers={},stage={querySelector:id=>layers[id]??={}};
  const draw=scope=>P.paint({stage,position,escape:v=>v},second,{metric:'density',scope});
  draw('wei');
  assert.equal((layers['#people-areas'].innerHTML.match(/data-people-district=/g)||[]).length,1);
  assert(layers['#people-areas'].innerHTML.includes('data-people-district="henan"'));
  draw('wu');
  assert.equal(layers['#people-areas'].innerHTML,'');
  assert.notEqual(realms.districts({...ctx,active:active.slice(1)}),m);
 }
 cases[name]=result;
 for(const key of Object.keys(totals))totals[key]+=result[key];
}
assert.equal(totals.visits,4111);
assert.equal(Object.keys(cases).length,29);
console.log(JSON.stringify(process.argv.includes('--json')?{totals,cases,sample}:totals,null,2));
