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
const {sites,roads}=GameSurveyView.farms;
let tested=0;
for(const folder of ['campaigns','supplements']){
 for(const file of require(path.join(root,'data',folder,'index.json')).catalogs){
  const base=require(path.join(root,'data',file));
  const active=new Set(base.active_cities);
  const core=base.cities.filter(c=>active.has(c.id));
  const epoch=GameMapChronology.opening(base);
  const original=JSON.stringify(atlas.dates[epoch]);
  function read(cities,expanded){
   GameMapChronology.select(base,expanded);
   const ctx={active:cities,world,position:GameMapRegistration.position};
   const mesh=realms.districts(ctx);
   assert.equal(mesh,realms.districts(ctx));
   return mesh;
  }
  const before=read(core,false);
  const sum=mesh=>[...mesh.areas.values()].reduce((a,b)=>a+b,0);
  for(const seat of ['piling','xiangcheng']){
   core.push({id:seat,name:sites[seat][1],position:sites[seat][2]});
   const local=read(core.slice(),false),full=core.concat(pack.cities),mesh=read(full,true);
   const ids=full.map(c=>c.id),raw=GameSurveyView.districts(atlas,epoch,ids,null);
   assert.equal(sum(local),sum(before));
   assert.equal(local.grid,mesh.grid);
   assert.deepEqual(raw.areas,mesh.areas);
   assert.deepEqual(raw.zones,mesh.zones);
   const shapes=Object.values(atlas.dates[epoch]).map(i=>GameSurveyView.farms.variants[i]);
   assert.equal(mesh.areas.get(seat),shapes.find(row=>row?.id===seat).child[1]);
   const {grid,zones}=mesh;
   for(const [i,c] of full.entries()){
    const [x,y]=GameMapRegistration.position(c);
    const at=Math.floor((y-grid.oy)/2)*grid.width+Math.floor((x-grid.ox)/2);
    assert.equal(zones[at],i+1,epoch+' '+c.id+' '+ids[zones[at]-1]);
    if(i<core.length)assert.equal(local.paths[i],mesh.paths[i]);
   }
   const [a,b,rows]=seat==='piling'?roads.wu:roads[epoch>=22107?'xu':'yangdi'];
   const line=rows.flatMap(r=>r[1]);
   const journey=(from,to)=>GameMapRegistration.gis.journey(a+':'+b+':land',from,to)[0].d;
   assert.deepEqual(line[0],GameMapRegistration.position({id:a}));
   assert.deepEqual(line.at(-1),GameMapRegistration.position({id:b}));
   assert.equal(journey(a,b),'M'+line.map(p=>p.join(' ')).join('L'));
   assert.equal(journey(b,a),'M'+line.reverse().map(p=>p.join(' ')).join('L'));
   const owners=ids.map(id=>base.initial_owners[id]||'neutral');
   owners[ids.indexOf(seat)]='separate';
   assert(R.outlines(mesh,owners).frontier.length>0);
   assert.equal(original,JSON.stringify(atlas.dates[epoch]));
   GameMapExtent.select(false);
   GameMapChronology.select(base,false);
   const region=realms.districts({active:core,world:base.world,position:GameMapRegistration.position});
   assert.deepEqual(region.areas,local.areas);
   assert.deepEqual(region.zones,local.zones);
   assert.deepEqual(GameMapRegistration.position({id:seat}),region.projectAnchor(sites[seat][0]));
   const projected=local.paths.at(-1).replace(/(-?[\d.]+) (-?[\d.]+)/g,(_,x,y)=>
    GameMapExtent.equalArea(...GameMapExtent.inverse([+x,+y])).map(v=>+v.toFixed(3)).join(' '));
   assert.equal(region.paths.at(-1),projected);
   GameMapExtent.select(true);
   tested++;
  }
 }
}
assert.equal(tested,60);
console.log('30 dated surveys, 60 district splits, both cameras, ownership, pins and reverse routes passed');
