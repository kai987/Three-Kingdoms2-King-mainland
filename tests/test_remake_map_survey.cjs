// Independent comparison of both cameras, both sailing directions and all dated owners.
'use strict';
const assert=require('node:assert/strict'),path=require('node:path');
const {execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'../game');
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'map-river-curves','project-map','map-geo-bridges','map-extent','map-administration','map-rim-districts','map-rim-data','map-rim',
 'map-gis-data','map-survey','map-zhouhu','map-survey-view','map-gis','map-chronology'])require(path.join(root,name+'.js'));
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
 const internal=[],frontier=[];
 for(const [a,pair] of uses){
  assert(pair.length===1||pair.length===2&&pair[0][1]===-pair[1][1]);
  const left=pair[0][0],right=pair[1]?.[0]??'neutral';
  if(left===right)continue;
  const points=[],arc=atlas.arcs[a-1];
  for(let i=0;i<arc.length;i+=2)points.push(arc[i]/32+' '+arc[i+1]/32);
  (left==='neutral'||right==='neutral'?frontier:internal).push(points.join('L'));
 }
 const seen=R.borders(mesh.edges,owners,mesh.outer);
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
  const outside=base.start_year>=pack.late_year?pack.late:pack;
  const ids=full.map(c=>c.id),owners=ids.map(id=>base.initial_owners[id]??outside.initial_owners[id]??'neutral');
  const {paths,areas,grid,zones}=mesh;
  assert.equal(ids.length,Object.keys(atlas.dates[epoch]).length);
  for(const [i,c] of full.entries()){
   const [x,y]=GameMapRegistration.position(c);
   assert.equal(zones[Math.floor((y-grid.oy)/2)*grid.width+Math.floor((x-grid.ox)/2)],i+1,c.id);
   if(i<core.length){
    assert.equal(local.paths[i],paths[i],c.id);
    assert.equal(local.areas.get(c.id),areas.get(c.id),c.id);
   }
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
  count++;seats+=ids.length;
 }
}
assert.deepEqual([count,seats,sections,strokes],[contract.openings,contract.seats,contract.sections,contract.strokes]);
console.log('openings',count,'seats',seats,'owner changes',changes,'sections',sections,'strokes',strokes);
