'use strict';
const assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const root=__dirname+'/../../game/';
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'project-map','map-geo-bridges','map-extent','map-history-data','map-administration'])require(root+name+'.js');
const R=require(root+'map-realms.js'),original=require(process.env.MAP219_ORIGINAL);
const campaigns=['campaigns','supplements'].flatMap(key=>require(root+'data/'+key+'/index.json').catalogs);
const packs=JSON.parse(execFileSync('python3',['-B','-c',`
from remake.world_campaign import additions
import json,sys
for_file=lambda f: additions(json.load(open('game/data/'+f,encoding='utf8')))
print(json.dumps([{k:p[k] for k in ['cities','initial_owners']} for p in map(for_file,json.load(sys.stdin))]))
`],{input:JSON.stringify(campaigns),maxBuffer:5000000}));
// Each owned realm has even endpoint incidence, including holes, islands and triple junctions.
function check(m,owners){
 const ends=new Map(),toggle=(o,v)=>{
  if(o==='neutral'||!o)return;
  const key=o+':'+v;
  if(ends.has(key))ends.delete(key);else ends.set(key,1);
 };
 let shared='',outer='',neutral='',coasts=0,interfaces=0,inside=0;
 for(const {a,b,d} of [...m.edges,...m.outer]){
  const x=owners[a],y=owners[b];
  if(x===y){inside++;continue}
  if(y===undefined){assert.equal(b,owners.length);if(x==='neutral')continue;outer+=d;coasts++}
  else if(x==='neutral'||y==='neutral')neutral+=d;
  else {shared+=d;interfaces++}
  for(const part of d.split('M').slice(1)){
   const points=part.match(/-?[\d.]+ -?[\d.]+/g);
   const linear=part.match(/([HV])(-?[\d.]+)$/);
   if(linear){
    const xy=points.at(-1).split(' ');
    xy[linear[1]==='H'?0:1]=linear[2];
    points.push(xy.join(' '));
   }
   for(const o of [x,y]){toggle(o,points[0]);toggle(o,points.at(-1))}
  }
 }
 assert.equal(ends.size,0,[...ends.keys()].slice(0,5).join(','));
 assert.deepEqual(R.borders(m.edges,owners,m.outer),{internal:shared,frontier:neutral+outer});
 assert(coasts>0);
 return {coasts,interfaces,inside};
}
console.log('scenario,mode,sites,ownedOuterPairs,sharedPairs,sameOwnerOmitted,openEnds,geometryChanges');
for(const [i,path] of campaigns.entries()){
 const data=require(root+'data/'+path),pack=packs[i],ids=new Set(data.active_cities);
 const owners={...data.initial_owners,...pack.initial_owners};
 const before=original.geography(GameMapRelief),after=R.geography(GameMapRelief);
 for(const mode of ['region','eqc','world']){
  GameMapExtent.select(mode!=='region');
  const active=data.cities.filter(c=>ids.has(c.id));
  if(mode==='world')active.push(...pack.cities);
  const sites=active.map(c=>[c.id,...GameMapRegistration.position(c)]),world=GameMapExtent.world(data.world);
  const a=before(sites,world),b=after(sites,world);
  for(const k of ['paths','zones','areas','edges','provincePath'])assert.deepEqual(b[k],a[k],path+' '+mode+' '+k);
  assert.equal(after(sites,world),b);
  const {coasts,interfaces,inside}=check(b,active.map(c=>owners[c.id]||'neutral'));
  console.log([data.id,mode,active.length,coasts,interfaces,inside,0,0].join(','));
 }
}
assert.equal(campaigns.length,30);
