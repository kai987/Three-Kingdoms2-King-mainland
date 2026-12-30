// Run with the exact browser script order. The canonical scripts alone do not
// exercise the projected map consumed by the player.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const root=__dirname+'/../game/';
const html=fs.readFileSync(root+'index.html','utf8');
let last=-1;
for(const name of ['map-relief','map-corridors','map-registration','map-geography','project-map','map-geo-bridges']){
 const pos=html.indexOf('/'+name+'.js');
 assert(pos>last,name+' load order');last=pos;
 require(root+name+'.js');
}
const R=require(root+'map-realms.js'),people=require(root+'map-people.js');
const atlas=GameMapGeography,reg=GameMapRegistration,relief=GameMapRelief;
const realms=R.create(relief);
const physical=[];
for(const v of Buffer.from(atlas.land,'base64'))
 for(let i=0;i<=(v&63);i++)physical.push(v>>6);
assert.equal(physical.length,676*512);
const cell=([x,y])=>Math.floor(y/2)*676+Math.floor(x/2);
const cases={},errors=[];
const reference=require(root+'data/campaigns/208-10.json').city_coordinates;
assert.equal(Object.keys(atlas.cities).length,160);
assert.equal(Object.keys(reference).length,160);
for(const [anchor,position] of Object.entries({
 fuling:[491,578],badong:[568,507],cangwu:[611,793],nanhai:[737,796],wei:[811,278],dongjun:[825,273]
})){
 const marker=reg.wharf({anchor,position});
 assert.deepEqual(marker.berth,reg.point(position));
 assert.equal(physical[cell(marker.berth)],3,anchor+' off river');
 for(const [x,y] of Object.values(atlas.cities))
  assert(Math.max(Math.abs(x-marker.position[0]),Math.abs(y-marker.position[1]))>9,anchor+' covers castle');
}
let visits=0,sites;
for(const name of fs.readdirSync(root+'data/campaigns').filter(f=>/^\d.*\.json$/.test(f)).sort()){
 const c=require(root+'data/campaigns/'+name),ids=new Set(c.active_cities);
 assert.deepEqual(c.city_coordinates,reference);
 const active=c.cities.filter(s=>ids.has(s.id));
 const ctx={active,world:c.world,position:reg.position,realms};
 const mesh=realms.districts(ctx),palette=R.districtColours(mesh);
 const {byId}=people.prepare({...ctx,game:{cities:{}},catalog:{}});
 assert.equal(mesh,realms.districts(ctx),'reuse identical geography');
 assert.equal(mesh.paths.length,active.length);
 const cells=new Uint32Array(active.length);
 for(const {a,b} of mesh.edges)assert.notEqual(palette[a],palette[b]);
 for(let i=0;i<physical.length;i++){
  const zone=mesh.zones[i];
  if(!zone)continue;
  assert(physical[i],name+' territory in ocean');
  if(physical[i]!==3)cells[zone-1]++;
 }
 for(const [i,site] of active.entries()){
  const p=reg.position(site),index=cell(p);
  if(![1,2].includes(physical[index])||mesh.zones[index]!==i+1)
   errors.push({name,site:site.id,p,terrain:physical[index],zone:mesh.zones[index],expected:i+1});
  const area=Math.round(cells[i]*(2/.301)**2);
  assert(area>0&&area===mesh.areas.get(site.id)&&area===byId.get(site.id).area,site.id);
  assert.match(mesh.paths[i],/^M.+Z$/);
  visits++;
 }
 cases[name]={n:active.length,area:[...mesh.areas.values()].reduce((a,b)=>a+b,0)};
 if(name==='208-10.json'){
  sites=c.cities.map(t=>({id:t.id,geo:c.city_coordinates[t.id],legacy:reg.sourcePosition(t),
   center:reg.position(t),projected:reg.project(...c.city_coordinates[t.id]),active:ids.has(t.id)}));
 }
}
assert.deepEqual(errors.slice(0,6),[]);
assert.equal(visits,4111);assert.equal(Object.keys(cases).length,29);
const points=d=>d.slice(1).split('L').map(p=>p.split(' ').map(Number));
const meters={land:0,sea:0,river:0};
const sample=(p,q,kind,tag)=>{
 const n=Math.max(1,Math.ceil(Math.hypot(q[0]-p[0],q[1]-p[1])*5));
 for(let j=0;j<=n;j++){
  const xy=p.map((v,i)=>v+(q[i]-v)*j/n),v=physical[cell(xy)];
  meters[kind]++;
  if(kind==='sea'?v!==0:kind==='river'?v!==3&&v!==0:
     v===0&&Math.min(...[p,q].map(([u,w])=>Math.hypot(xy[0]-u,xy[1]-w)))>.1){
   if(errors.length<8)errors.push({kind,tag,p,q,xy,v});
   break;
  }
 }
};
let sea=0,river=0;
const routes=require(root+'config/route-geometry.json').routes;
// Du tributaries drain into the Han. A land divide must separate both
// headwaters from the Yangtze, even when the shipping overlay is hidden.
assert.deepEqual(atlas.cities.badong,[629,431]);
for(let y=416;y<430;y+=2)for(let x=618;x<=652;x+=2)
 assert([1,2].includes(physical[cell([x,y])]),'Du / Yangtze divide '+[x,y]);
for(const p of [[622,408],[640,414],[644,394],[646,384],[628,432]])
 assert.equal(physical[cell(p)],3,'missing reach '+p);
// Sample both the retired heads and the downstream mouths. Removing a
// whole tributary would also pass a test of the divide alone.
for(const [name,points] of Object.entries({
 'Dadu / Yellow':[[417,335],[419,337],[419,339],[425,349]],
 'Nanpan / Jinsha':[[427,585],[429,585]],
 'Lo / Yu':[[491,721],[493,721],[491,723],[493,727]],
 'Datong / Shule':[[353,171],[355,171],[355,173],[359,173]],
 'Yalu / Tumen':[[1095,37],[1095,39]],
 'Zuli and Tao / Wei':[[495,283],[495,285],[497,289],[489,291]],
 'N’Mai / Nu':[[297,511],[297,513]]
}))for(const p of points)assert([1,2].includes(physical[cell(p)]),name+' divide '+p);
for(const p of [[467,475],[545,625],[515,507],[641,687],[449,241]])
 assert.equal(physical[cell(p)],3,'missing confluence '+p);
const navigable=Object.values(routes).filter(row=>row.parts.some(p=>p.mode==='river'));
for(const legs of [navigable,require(root+'config/river-network.json').connections])
 assert(!legs.some(({from,to})=>[from,to].sort().join(':')==='badong:shangyong'));
for(const tag of ['xicheng:shangyong:river','shangyong:xincheng:river','fuling:badong:river','badong:yidu:river'])
 assert(routes[tag].parts.some(p=>p.mode==='river'),tag);
assert(routes['badong:xincheng:land'].parts.every(p=>p.mode==='land'));
const connected=new Set(),byCity=atlas.cities;
for(const [tag,row] of Object.entries(routes)){
 let now=byCity[row.from];
 const result=[];
 for(const part of row.parts){
  const d=reg.path(part.d,row.to);
  result.push(d);
  if(part.mode==='sea'){
   assert.equal(reg.seaPath(part.d),d);
   sea++;
  }
  if(part.mode==='river')river++;
  for(const piece of d.split(/(?=M)/)){
   assert(!piece.includes('Q'),tag+' unregistered curve');
   const line=points(piece);
   assert.deepEqual(now,line[0],tag+' broken approach');
   for(let i=1;i<line.length;i++)sample(line[i-1],line[i],part.mode,tag);
   if(part.mode==='land')connected.add([line[0],line.at(-1)].sort().join(':'));
   now=line.at(-1);
  }
 }
 assert.deepEqual(now,byCity[row.to],tag+' wrong destination');
 assert.equal(reg.path(row.parts.map(p=>p.d).join('')),result.join(''),tag+' preview mismatch');
}
assert.deepEqual(errors,[]);
const {city_road_bed}=require(root+'assets/map-presentation.json');
for(const line of reg.bed(city_road_bed.path).split(/(?=M)/).map(points))
 assert(connected.has([line[0],line.at(-1)].sort().join(':')),'unconnected trunk');
assert.equal(Object.keys(routes).length,569);assert.equal(sea,328);
const bridges=Object.keys(GameMapGeoBridges.bridges).length;
assert.equal(bridges,363);
for(const [id,b] of Object.entries(GameMapGeoBridges.bridges)){
 assert.equal(physical[cell(b.center)],3,id+' center off water');
 assert(b.water_length>0&&b.water_length<=16,id+' span');
}
assert.equal(river,193);
const report={cases,visits,paths:Object.keys(routes).length,sea,river,bridges,samples:meters,sites};
if(process.argv.includes('--json'))console.log(JSON.stringify(report,null,2));
else console.log('Map 2.16',visits,'sites,',report.paths,'routes,',sea,'sea legs,',river,'river legs,',bridges,'bridges');
