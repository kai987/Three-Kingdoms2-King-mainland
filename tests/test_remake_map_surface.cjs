// Count dry ground independently of the display overlay, across all campaigns.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const {execFileSync}=require('node:child_process'),{inflateSync}=require('node:zlib');
const game=path.resolve(__dirname,'../game');
function survey(src=game){
 for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data',
   'map-canal-art','world-chart','land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-administration']){
  require(path.join(src,name+'.js'));
 }
 const realms=require(path.join(src,'map-realms.js')).create(GameMapRelief);
 const people=require(path.join(src,'map-people.js'));
 const relief=inflateSync(fs.readFileSync(path.join(game,'map-source/road-relief.zlib')));
 const land=[];
 for(const n of Buffer.from(GameMapGeography.land,'base64'))for(let j=0;j<=(n&63);j++)land.push(n>>6);
 assert.equal(land.length,676*512);assert.equal(relief.length,936*900);
 // The frozen route rasters predate the Jinzhou correction. Verify the
 // four restored land cells and their three projected sample centres
 // independently before including them in the dry-area expectation.
 if(GameMapExtent.isthmus){
  assert.deepEqual(GameMapExtent.isthmus,[51848,51849,52525,52526,53201]);
  assert.equal(land[51849],1);
  require(path.join(src,'map-bridge-banks.js'));
  const water=require(path.join(src,'map-bridge-fit.js')).banks('eqc');
  for(const p of [51848,52525,52526,53201]){
   assert.equal(land[p],0);
   const point=GameMapExtent.fromBase([2*(p%676)+1,2*Math.floor(p/676)+1]);
   assert(!water(...point),'wet isthmus '+p);
   land[p]=1;
  }
  for(const p of [154148,155085,155086]){
   assert.equal(relief[p],0);
   assert(!water(2*(p%936)+1,2*Math.floor(p/936)+1),'wet world neck '+p);
   relief[p]=1;
  }
 }
 const extra=Object.keys(GameWorldChart.sites).map(id=>({id,world_site:true}));
 const excluded=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',
  "import json,sys;sys.path.insert(0,'source');from remake.world_campaign import excluded_sites;print(json.dumps([sorted(excluded_sites(n)) for n in [1,2,3,4]]))"],
  {cwd:path.dirname(game)}));
 const results=[];
 function measure(id,active,world,wide){
  const context={active,world,position:GameMapRegistration.position,realms,game:{cities:{}},catalog:{}};
  const mesh=realms.districts(context);
  assert.equal(mesh,realms.districts(context),'reuse partition '+id);
  const {zones,grid,areas}=mesh;
  const physical=wide?relief:land,expected=new Float64Array(active.length);
  assert.equal(zones.length,physical.length);
  const cells=[],areaDiff=[];
  let assigned=0,wet=0;
  for(let y=0;y<grid.height;y++){
   const unit=wide?111.195**2*4/(26*30)*Math.cos((50-(2*y+1)/30)*Math.PI/180):grid.cellKm2;
   for(let p=y*grid.width;p<(y+1)*grid.width;p++){
    const zone=zones[p];if(!zone)continue;
    assigned++;
    const water=wide?physical[p]>=128:physical[p]===3;
    assert(physical[p]>0,'open sea assigned at '+p);
    if(water)wet++;else expected[zone-1]+=unit;
    if((grid.costs[p]===3)!==water)cells.push([p,active[zone-1].id,water?'water':'land']);
   }
  }
  const population=people.prepare(context);
  assert.equal(population.mesh,mesh);
  for(const [i,site] of active.entries()){
   const current=areas.get(site.id),area=Math.round(expected[i]);
   assert.equal(population.byId.get(site.id).area,current);
   if(current!==area)areaDiff.push([site.id,current,area]);
  }
  const geometry=require('node:crypto').createHash('sha256').update(JSON.stringify(active.map(s=>s.id)))
   .update(Buffer.from(zones.buffer)).update(JSON.stringify(mesh.paths)).digest('hex');
  results.push({id,geometry,assigned,wet,unassigned:zones.length-assigned,cells,areaDiff});
  return mesh;
 }
 for(const folder of ['campaigns','supplements']){
  const dir=path.join(game,'data',folder);
  for(const f of fs.readdirSync(dir).filter(f=>/^\d.*\.json$/.test(f)).sort()){
   const data=JSON.parse(fs.readFileSync(path.join(dir,f))),ids=new Set(data.active_cities);
   const active=data.cities.filter(c=>ids.has(c.id));
   const date=f.slice(0,-5);
   GameMapExtent.select(false);
   const regional=measure(date+'/core',active,data.world,false);
   GameMapExtent.select(true);
   const world=GameMapExtent.world(data.world);
   const wide=realms.districts({active,world,position:GameMapRegistration.position});
   assert.equal(regional.areas,wide.areas);assert.equal(regional.zones,wide.zones);
   const full=measure(date+'/full',active.concat(extra),world,true);
   if(date==='208-10'){
    for(const [i,omit] of excluded.entries()){
     const saved=active.concat(extra.filter(s=>!omit.includes(s.id)));
     assert.notEqual(full,measure(date+'/legacy'+(i+1),saved,world,true));
    }
    const restored=realms.districts({active:active.concat(extra),world,position:GameMapRegistration.position});
    assert.notEqual(restored,full);
    assert.deepEqual(restored.areas,full.areas);
    assert.deepEqual(restored.zones,full.zones);
   }
  }
 }
 return results;
}
module.exports={survey};
if(require.main===module){
 const rows=survey();
 for(const {id,cells,areaDiff} of rows){
  assert.deepEqual(cells,[],id+' water classification');
  assert.deepEqual(areaDiff,[],id+' land area');
 }
 console.log('Verified district terrain and dry area for',rows.length,'grids, including four legacy rosters');
}
