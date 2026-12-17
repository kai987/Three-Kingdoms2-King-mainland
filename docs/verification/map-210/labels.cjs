'use strict';
// Hold the new map fixed while comparing the two actual layout functions.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const exec=require('node:child_process').execFileSync;
const root='../../../game/';
require(root+'map-registration.js');
require(root+'map-corridors.js');
const art=require(root+'map-landscape.js'),registration=GameMapRegistration;
const campaign=require(root+'data/campaigns/200-01.json');
const water=new Set();
for(const [start,n] of require(root+'map-source/atlas-water.json').spans)
 for(let i=start;i<start+n;i++)water.add(i);
const overlap=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
function planner(source){
 const body=source.slice(source.indexOf('function layoutCityLabels('),source.indexOf('// The permanent network'));
 return vm.runInNewContext(body+';layoutCityLabels',{GameMapLandscape:art,
  GameI18n:{t:s=>s},GameMapRegistration:registration,mapPosition:registration.position});
}
function measure(layout,data,all=false){
 const {world,city_profiles:profiles,initial_owners:owners,city_label_offsets:offsets}=data;
 const active=new Set(data.active_cities);
 const cities=all?data.cities:data.cities.filter(c=>active.has(c.id));
 const names=new Map(cities.map(c=>[c.id,c.name]));
 const flags=[],walls=[];
 for(const c of cities){
  const [x,y]=registration.position(c),site=c.settlement_site&&(owners[c.id]||'neutral')==='neutral';
  const tier=site?'site':art.tier(profiles[c.id]),k=tier==='outpost'?.75:1;
  const [l,t,w,h]=art.frame(tier,x,y);
  walls.push([l,t,l+w,t+h]);
  if(!site)flags.push([x,y-33*k,x+26*k,y-4*k]);
 }
 const labels=layout(cities,offsets,world,id=>names.get(id),()=>true,{profiles,owners,size:16});
 const metrics={count:0,wet:0,flags:0,walls:0,labels:0,outside:0},boxes={};
 for(const {city,bounds:p} of labels){
  const [l,t,r,b]=p;
  metrics.count++;
  for(let y=Math.ceil((t-1)/2);2*y+1<b;y++)for(let x=Math.ceil((l-1)/2);2*x+1<r;x++)
   if(water.has(y*676+x))metrics.wet++;
  metrics.flags+=flags.filter(q=>overlap(p,q)).length;
  metrics.walls+=walls.filter(q=>overlap(p,q)).length;
  metrics.labels+=Object.values(boxes).filter(q=>overlap(p,q)).length;
  if(l<0||t<0||r>world.width||b>world.height)metrics.outside++;
  boxes[city.id]=p;
 }
 return {metrics,boxes};
}
const old=planner(exec('git',['show','1fe701343024900cc88efc375ecf96a250d8a785:game/app.js'],{encoding:'utf8'}));
const current=planner(fs.readFileSync('game/app.js','utf8'));
const before=measure(old,campaign,true),after=measure(current,campaign,true);
const active={};
for(const name of require(root+'data/campaigns/index.json').catalogs){
 const sample=require(root+'data/'+name);
 active[name]=[old,current].map(layout=>measure(layout,sample).metrics);
 const [prior,next]=active[name];
 for(const m of [prior,next])assert.equal(m.count,sample.active_cities.length);
 assert.equal(next.labels,0,name);
 assert.equal(next.outside,0,name);
 for(const key of ['wet','flags'])assert(next[key]<prior[key],name+' '+key);
}
console.log(JSON.stringify({before,after,active},null,1));
assert.equal(Object.keys(active).length,29);
assert.equal(before.metrics.count,158);
assert.equal(after.metrics.count,158);
for(const key of ['flags','wet'])assert(after.metrics[key]<before.metrics[key],key);
for(const key of ['walls','outside','labels'])assert(after.metrics[key]<=before.metrics[key],key);
