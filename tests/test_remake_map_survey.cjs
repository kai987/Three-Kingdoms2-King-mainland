// Independent comparison of both cameras, both sailing directions and all dated owners.
'use strict';
const assert=require('node:assert/strict'),path=require('node:path');
const {execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'../game');
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'map-river-curves','project-map','map-geo-bridges','map-extent','map-administration','map-rim-districts','map-rim-data','map-rim',
 'map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-coasts','map-shores','map-border-curves','map-survey-view','map-gis','map-chronology'])require(path.join(root,name+'.js'));
const R=require('../game/map-realms.js'),realms=R.create(GameMapRelief),atlas=GameMapSurvey;
const pack=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',[
 'import json,sys',"sys.path.insert(0,'source')",'from remake.world_campaign import additions',
 "with open('game/data/campaigns/208-10.json') as f: print(json.dumps(additions(json.load(f))))"
].join('\n')],{cwd:path.dirname(root)}));
GameMapExtent.select(true);
GameMapRim.prepare(pack);
GameMapRegistration.registerWorld(pack);
const world={projection:'eqc',...GameMapRim.bounds};
let count=0,seats=0,changes=0,sections=0,strokes=0;
const contract=require('../gis/map-contract.json').survey;
const gates=require(path.resolve(root,'..',contract.gates));
const length=ps=>ps.reduce((s,[x,y],i)=>s+(i?Math.hypot(x-ps[i-1][0],y-ps[i-1][1]):0),0);
const nodeTypes=new Map();
for(const [key,[mode,ps]] of Object.entries(GameGISData.paths)){
 const chunks=GameSurveyView.reaches(atlas,key,mode,ps);
 const back=GameSurveyView.reaches(atlas,key,mode,ps,true);
 assert.deepEqual(back,chunks.map(([t,a])=>[t,a.slice().reverse()]).reverse());
 assert.deepEqual(chunks[0][1][0],ps[0]);
 assert.deepEqual(chunks.at(-1)[1].at(-1),ps.at(-1));
 assert(Math.abs(length(ps)-chunks.reduce((s,[,p])=>s+length(p),0))<contract.sectionLengthTolerance,key);
 const chain=chunks.length===1?chunks[0][1]:chunks[0][1].slice(0,-1).concat(chunks[1][1].slice(1));
 assert.deepEqual(chain,ps,key);
 if(chunks.length>1){
  assert.deepEqual(chunks[0][1].at(-1),chunks[1][1][0]);
  assert.notEqual(chunks[0][0],chunks[1][0]);
 }
 for(const [q,t] of [[ps[0],chunks[0][0]],[ps.at(-1),chunks.at(-1)[0]]]){
  const id=q.join(',');
  if(!nodeTypes.has(id))nodeTypes.set(id,new Set());
  nodeTypes.get(id).add(t);
 }
 sections++;strokes+=chunks.length;
}
const mixed=[...nodeTypes].filter(([,m])=>m.has('river')&&(m.has('sea')||m.has('explore'))).map(([p])=>p);
assert.deepEqual(mixed.sort(),gates.filter(g=>g.node).map(g=>g.node.join(',')).sort());
for(const g of gates){
 for(const key of g.whole||[])assert.deepEqual(atlas.mouths[key],[0]);
 if(g.cut)assert.equal(atlas.mouths[g.cut][0],g.riverEnd);
}
// Reconstruct both orientations from the compiled controls independently.
// Hit geometry is always the original GIS sequence, including small islands.
const drawings=atlas.arcs.map((line,i)=>{
 const ctrl=GameBorderCurves[i+1];
 if(ctrl){
  assert.equal(ctrl.length%6,2);
  assert.deepEqual(ctrl.slice(0,2),line.slice(0,2).map(v=>2*v));
  assert.deepEqual(ctrl.slice(-2),line.slice(-2).map(v=>2*v));
 }
 function path(a,scale,reverse){
  const pts=[];
  for(let j=0;j<a.length;j+=2)pts.push(a[j]/scale+' '+a[j+1]/scale);
  if(reverse)pts.reverse();
  const head=pts.shift();
  const body=scale===64?'C'+pts.join(' '):'L'+pts.join('L');
  return {head,body};
 }
 return [false,true].map(reverse=>({
  ink:ctrl?path(ctrl,64,reverse):path(line,32,reverse),hit:path(line,32,reverse)
 }));
});
function expected(rings,kind){
 return rings.map(r=>r.map((ref,j)=>{
  const {head,body}=drawings[Math.abs(ref)-1][+(ref<0)][kind];
  return (j?'':'M'+head)+body;
 }).join('')+'Z').join('');
}
// Check the two drawing layers independently against signed ring membership.
// Splitting a line must neither lose nor duplicate a directed segment.
const rivers=new Set(Object.keys(GameGISData.paths));
const spans=new Map();
for(const [id,runs] of Object.entries(GameShores.riverStrokes)){
 const {head,body}=drawings[id-1][0].ink;
 assert(!GameBorderCurves[id]);
 const points=(head+body).split('L'),labels=Array(points.length-1).fill(null);
 for(const [a,b,keys] of runs){
  assert(keys.length&&keys.every(k=>rivers.has(k))&&0<=a&&a<b&&b<points.length);
  assert(labels.slice(a,b).every(x=>x===null));
  labels.fill(keys,a,b);
 }
 const land=[],water=[];
 for(let i=0;i<labels.length;){
  const key=labels[i],start=i++;
  while(i<labels.length&&labels[i]===key)i++;
  (key?water:land).push(points.slice(start,i+1).join('L'));
 }
 spans.set(+id,{land,water});
}
// The Fei reach at 409 is now inland. The western sections of former
// 735 and 952 remain on the water and are shared by Shouchun and Lujiang.
assert.equal(spans.size,contract.riverInterfaces);
assert(!spans.has(409));
for(const id of [364,936])assert.deepEqual(spans.get(id).land,[]);
for(const id of [331,332])assert.equal(GameShores.riverStrokes[id].at(-1)[1],GameShores.arcs[id].length/2-1);
for(const id of [363,935])assert.equal(GameShores.riverStrokes[id][0][0],0);
assert.equal(Object.values(GameShores.riverStrokes).filter(rows=>rows.some(r=>r[2].includes("980,412:945,381"))).length,2);
assert(!spans.has(72)); // non-navigable Yalu
assert.equal(spans.get(400).land.length,0);
assert.equal(spans.get(453).land.length,0);
assert(spans.get(451).land.length&&spans.get(451).water.length);
// A partially active route and a same-turn transfer on the same mesh.
{
 const e={a:0,b:1,d:'M0 0L1 0L2 0L3 0',ink:{land:'M0 0L1 0',
  water:[{keys:['a'],d:'M1 0L2 0'},{keys:['unavailable','b'],d:'M2 0L3 0'}]}};
 const mesh={paths:['',''],edges:[e],outer:[],provinces:['n','s'],provincePath:e.d};
 const owners=['wei','wu'],active=new Set(['b']);
 const split=R.realmStrokes(mesh,owners,active);
 assert.equal(split.solid,e.ink.land);
 assert.equal(split.provinces,split.solid);
 assert.equal(split.cities.get(0),split.solid);
 assert.equal(split.cities.get(1),split.solid);
 assert.equal(split.river,'M1 0L2 0');
 assert.equal(split.covered,'M2 0L3 0');
 owners[1]='wei';
 const same=R.realmStrokes(mesh,owners,active);
 assert.equal(same.solid+same.river+same.covered,'');
 assert.equal(same.provinces,e.d);
 assert.equal(same.cities.size,0);
}
// Build the expected perimeter directly from GIS ring membership, independent
// of runtime adjacency, path order or the number of faces in a district.
function check(mesh,ids,owners,epoch){
 const uses=new Map();
 ids.forEach((id,i)=>{
  const [rings,area]=atlas.shapes[atlas.dates[epoch][id]];
  assert.equal(area,mesh.areas.get(id));
  for(const r of rings)for(const ref of r){
   const a=Math.abs(ref);
   if(!uses.has(a))uses.set(a,[]);
   uses.get(a).push([owners[i],Math.sign(ref)]);
  }
 });
 const internal=[],frontier=[],dry=[],wet=[];
 for(const [a,pair] of uses){
  assert(pair.length===1||pair.length===2&&pair[0][1]===-pair[1][1]);
  const left=pair[0][0],right=pair[1]?.[0]??'neutral';
  if(left===right)continue;
  const {head,body}=drawings[a-1][0].ink;
  const split=spans.get(a);
  if(split){dry.push(...split.land);wet.push(...split.water);}
  else dry.push(head+body);
  (left==='neutral'||right==='neutral'?frontier:internal).push(head+body);
 }
 const on=R.realmStrokes(mesh,owners,rivers),off=R.realmStrokes(mesh,owners);
 assert.equal(on.cities,off.cities,'route changes reuse political geometry');
 assert.equal(on.solid,off.solid);
 assert.equal(on.covered,off.river);
 assert.equal(on.river+off.covered,'');
 assert.deepEqual(on.solid.split('M').slice(1).sort(),dry.sort(),String(epoch));
 assert.deepEqual(on.covered.split('M').slice(1).sort(),wet.sort(),String(epoch));
 const visible=R.outlines(mesh,owners);
 assert(mesh.edges.every(e=>!e.subtle));
 assert.equal(visible.frontier,mesh.outer.filter(e=>owners[e.a]!=='neutral').reduce((s,e)=>s+e.d,
  R.borders(mesh.edges,owners).frontier));
 const seen=R.borders(mesh.edges,owners,mesh.outer);
 assert.equal(seen.internal,visible.internal);
 assert.deepEqual(seen.internal.split('M').slice(1).sort(),internal.sort(),String(epoch));
 assert.deepEqual(seen.frontier.split('M').slice(1).sort(),frontier.sort(),String(epoch));
}
for(const folder of ['campaigns','supplements']){
 for(const file of require(path.join(root,'data',folder,'index.json')).catalogs){
  const base=require(path.join(root,'data',file)),active=new Set(base.active_cities);
  const core=base.cities.filter(c=>active.has(c.id)),full=core.concat(pack.cities);
  function read(cities,expanded){
   GameMapChronology.select(base,expanded);
   const ctx={active:cities,world,position:GameMapRegistration.position};
   const mesh=realms.districts(ctx);
   assert.equal(mesh,realms.districts(ctx));
   return mesh;
  }
  const local=read(core,false),mesh=read(full,true),epoch=GameMapRegistration.epoch;
  assert.equal(local.grid,mesh.grid,'reuse one atlas per opening');
  for(const [layer,cost] of [['wet',3],['dry',1]]){
   const cells=GameShores.surface[layer];
   assert(cells.length);
   for(const key of cells)assert.equal(mesh.grid.costs[key],cost,'estuary '+epoch+' '+key);
  }
  const outside=base.start_year>=pack.late_year?pack.late:base.start_year>=pack.middle_year?pack.middle:pack;
  const ids=full.map(c=>c.id),owners=ids.map(id=>base.initial_owners[id]??outside.initial_owners[id]??'neutral');
  const era=epoch<22202?'liuzhong':'haitou',site=GameXiyu[era].site;
  owners[ids.indexOf('xiyu')]=epoch>=22202?'wei':epoch<=18806?'han':'realm_xiyu';
  assert.equal(GameMapRegistration.seat('xiyu'),site[1]);
  assert.deepEqual(GameMapRegistration.point(site[2]),site[0]);
  assert.deepEqual(GameMapRegistration.position({id:'xiyu'}),site[0]);
  for(const [a,b,rows] of [...GameXiyu[era].roads,...GameIndia.roads,...GameSilkRoad.roads]){
   const line=rows.flatMap(r=>r[1]);
   const route=a+':'+b+':land';
   const journey=(from,to)=>GameMapRegistration.gis.journey(route,from,to)[0].d;
   assert.equal(journey(a,b),'M'+line.map(p=>p.join(' ')).join('L'));
   assert.equal(journey(b,a),'M'+line.reverse().map(p=>p.join(' ')).join('L'));
  }
  const {trip,path:seaPath}=GameShores.service;
  for(const [from,to] of [[trip.from,trip.to],[trip.to,trip.from]]){
   const parts=GameMapRegistration.gis.journey(trip.id,from,to);
   assert.deepEqual(parts.map(p=>p.mode),['land','sea','land']);
   const course=from===trip.from?seaPath[1]:seaPath[1].slice().reverse();
   assert.equal(parts[1].d,'M'+course.map(p=>p.join(' ')).join('L'));
  }
  const {paths,areas,grid,zones}=mesh;
  assert.equal(ids.length,Object.keys(atlas.dates[epoch]).length);
  const district=id=>atlas.shapes[atlas.dates[epoch][id]];
  assert(district('hefei')[1]<district('jiujiang')[1],epoch);
  for(const [a,b] of [['hefei','jiujiang'],['donglai','beihai']]){
   const shared=district(a)[0].flat().filter(n=>district(b)[0].flat().includes(-n));
   assert(shared.length,epoch+' '+a+' / '+b);
   if(a==='donglai'){
    const valley=shared.flatMap(n=>atlas.arcs[Math.abs(n)-1]);
    assert(valley.some((x,i)=>i%2===0&&Math.abs(x/832+72-119.59)<.01&&
      Math.abs(50-valley[i+1]/960-36.86)<.01),epoch);
   }
  }
  const raw=GameSurveyView.districts(atlas,epoch,ids,null);
  assert.deepEqual(raw.zones,zones);
  assert.deepEqual(raw.grid,grid);
  assert.deepEqual(raw.areas,areas);
  assert.deepEqual(raw.paths,mesh.hitPaths);
  assert.deepEqual(local.hitPaths,mesh.hitPaths.slice(0,core.length));
  for(const [i,c] of full.entries()){
   const [rings]=atlas.shapes[atlas.dates[epoch][c.id]];
   assert.equal(mesh.hitPaths[i],expected(rings,'hit'),c.id);
   assert.equal(paths[i],expected(rings,'ink'),c.id);
   const [x,y]=GameMapRegistration.position(c);
   assert.equal(zones[Math.floor((y-grid.oy)/2)*grid.width+Math.floor((x-grid.ox)/2)],i+1,c.id);
   if(i<core.length){
    assert.equal(local.paths[i],paths[i],c.id);
    assert.equal(local.areas.get(c.id),areas.get(c.id),c.id);
   }
  }
  const places=full.map(c=>[c.id,...GameMapRegistration.position(c)]);
  const titles=R.titleSites(mesh,places,owners);
  for(const {i,x,y,size,area} of titles){
   const p=Math.floor((y-grid.oy)/grid.step)*grid.width+Math.floor((x-grid.ox)/grid.step);
   assert.equal(owners[zones[p]-1],owners[i]);
   assert.notEqual(owners[i],'neutral');
   assert.notEqual(grid.costs[p],3);
   assert(size>=contract.titleSize.min&&size<=contract.titleSize.max&&area>0);
  }
  if(epoch===20810&&folder==='campaigns'){
   const by=id=>titles.filter(t=>owners[t.i]===id);
   assert.equal(by('wei').length,1);
   assert.equal(by('realm_taxila').length,1);
   assert(by('wei')[0].size>by('wu')[0].size);
   assert(mesh.outer.every(e=>!e.subtle));
   assert.equal(atlas.shapes[atlas.dates[epoch].mokji][0].length,10);
   assert.equal(R.titleSites(mesh,places,owners.map(()=>'neutral')).length,0);
  }
  check(local,ids.slice(0,core.length),owners,epoch);
  check(mesh,ids,owners,epoch);
  if(epoch===18402){
   const subset=read(core.slice(1),false);
   assert.deepEqual(subset.paths,local.paths.slice(1));
   check(subset,ids.slice(1,core.length),owners.slice(1),epoch);
  }
  for(const owner of ['neutral','other']){
   owners[ids.indexOf('henan')]=owner;
   check(mesh,ids,owners,epoch);
   changes++;
  }
  if(epoch===22107){
   // A live 221 game founds Ruyin before the February 222 embassy.
   const founded=id=>base.cities.find(c=>c.id===id);
   const grown=full.concat(founded('ruyin')),after=read(grown,true);
   const current=grown.map(c=>c.id);
   const expected=GameSurveyView.districts(atlas,22507,current);
   assert.deepEqual(after.paths,expected.paths);
   assert.deepEqual(after.zones,expected.zones);
   assert.equal(read(grown,true),after);
   assert.deepEqual(read(core.concat(founded('ruyin')),false).paths,after.paths.slice(0,core.length).concat(after.paths.at(-1)));
   assert.equal(GameMapRegistration.epoch,22107);
   assert.equal(GameMapRegistration.seat('xiyu'),'柳中城');
   assert.deepEqual(read(full,true).paths,paths);
   // No standard edition yet has Changli alone. Keep Jeju offshore in
   // that intermediate roster and preserve the following city's zone.
   const interim=grown.concat(founded('changli')),fallback=read(interim,true);
   const island=ids.indexOf('zhouhu');
   for(const [start,end] of GameZhouhu.runs)
    assert(fallback.zones.subarray(start,end).every(code=>code===island+1));
   assert(fallback.areas.get('changli')>0&&fallback.areas.get('ruyin')>0);
  }
  if(epoch===20810||epoch===24901){
   GameMapChronology.select(base,true,true);
   assert.deepEqual(GameMapRegistration.position({id:'xiyu'}),[465.92,285.6]);
   GameMapChronology.select(base,true);
   assert.deepEqual(GameMapRegistration.position({id:'xiyu'}),site[0]);
  }
  count++;seats+=ids.length;
 }
}
assert.deepEqual([count,seats,sections,strokes],[contract.openings,contract.seats,contract.sections,contract.strokes]);
console.log('openings',count,'seats',seats,'owner changes',changes,'sections',sections,'strokes',strokes);
