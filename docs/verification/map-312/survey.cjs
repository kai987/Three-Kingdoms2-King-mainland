// Replay pre-merge SVG paths captured in Map 3.11. Require an exact
// match with the prior on-screen routes before measuring any changes.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const root='build/m312/',inputs='build/m311/before/';
const read=name=>JSON.parse(fs.readFileSync(name));
const context={window:{}};
vm.runInNewContext(fs.readFileSync(root+'base/map-landscape.js','utf8').replace('const api={marine,','const api={trail,marine,'),context);
global.window=globalThis;
for(const name of ['field','fit'])require('../../../game/map-road-'+name+'.js');
const current=require('../../../game/map-landscape.js');
function draw(api,data){
 const nodes=data.roads.map((d,i)=>({
  d,trail:'',parentNode:{dataset:data.arrows.includes(d)?{oneway:'true'}:{},remove(){nodes[i].d=''}},
  getAttribute(){return this.d},setAttribute(k,v){if(k==='d')this.d=v},
  style:{setProperty(k,v){nodes[i].trail=v.slice(6,-2)}}
 }));
 let scans=0;
 const svg={dataset:{projection:data.projection},querySelectorAll(k){
  scans++;
  return k.includes('bridge')?data.bridges.map(d=>({getAttribute:()=>d})):nodes;
 }};
 for(const local of [false,true,false,true])api.prepareRoads(svg,local);
 assert.equal(scans,2);
 return {roads:nodes.map(n=>n.d).filter(Boolean),trails:nodes.map(n=>n.trail).filter(Boolean)};
}
for(const name of ['curves','after'])fs.mkdirSync(root+name,{recursive:true});
const scenes=new Map();
for(const file of fs.readdirSync(inputs).filter(n=>n.endsWith('.json')).sort()){
 const data=read(inputs+file),reference=read(root+'before/'+file);
 const key=JSON.stringify([data.roads,data.bridges,data.arrows]);
 if(!scenes.has(key)){
  const previous=context.window.GameMapLandscape;
  const a=draw(previous,data);
  // Isolate consolidation by using the old decorative stroke on the new graph.
  const fit=GameRoadFit.fit;
  GameRoadFit.fit=(points,field,clearance)=>previous.trail(points,clearance);
  const merged=draw(current,data);
  GameRoadFit.fit=fit;
  const b=draw(current,data);
  assert.deepEqual(merged.roads,b.roads);
  const id=scenes.size;
  fs.writeFileSync(root+'curves/'+id+'.json',JSON.stringify({a:a.trails,merged:merged.trails,b:b.trails}));
  scenes.set(key,{id,old:a.roads,roads:b.roads});
 }
 const {id,old,roads}=scenes.get(key);
 assert.deepEqual({...data,roads:old},reference,file);
 fs.writeFileSync(root+'after/'+file,JSON.stringify({...data,roads}));
 console.log(file,id);
}
