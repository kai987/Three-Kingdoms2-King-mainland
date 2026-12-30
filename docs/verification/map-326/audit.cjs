// Re-read public paths through the live registration API. No route solver here.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp');
const compiled=JSON.parse(require('node:child_process').execFileSync('python3',['-B','-c',`
import sys,json
sys.path.insert(0,'source')
from remake.march_preview import _world_geometry
print(json.dumps({k:v for k,v in _world_geometry().items() if v['mode'] in ('sea','river')}))
`],{maxBuffer:16*1024*1024}));
const out='build/m326/',t=require('../../../build/m326/survey.json');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../../../game/'+name+'.js');
const pts=d=>d.slice(1).split(/[ML]/).map(s=>s.split(' ').map(Number));
const distance=([x,y],[u,v])=>Math.hypot(x-u,y-v);
function inspect(line,wet){
 let dry=0,total=0,len=0;
 for(let i=1;i<line.length;i++){
  const a=line[i-1],b=line[i],l=distance(a,b),n=Math.max(1,Math.ceil(l/.04));
  len+=l;
  for(let j=0;j<=n;j++){
   if(!wet(a[0]+(b[0]-a[0])*j/n,a[1]+(b[1]-a[1])*j/n))dry++;
   total++;
  }
 }
 return [dry,total,+len.toFixed(2)];
}
async function test(projection){
 const wide=projection==='eqc',banks=GameBridgeFit.banks(projection);
 const project=wide?p=>p:([x,y])=>GameMapExtent.equalArea(72+x/26,50-y/30).map(n=>+n.toFixed(3));
 GameMapExtent.select(wide);
 GameMapChronology.select({id:'mainland208-10'});
 const chart=GameMapRegistration;
 const lines={},rows=[],issues=[];
 // Each WebP is a delta over every earlier open work, transparent where unchanged.
 const layers=new Map();
 let previous=banks;
 for(const [id,work] of Object.entries(GameCanalData).filter(([,w])=>w.course.length)
   .sort(([,a],[,b])=>a.opens[0]*12+a.opens[1]-b.opens[0]*12-b.opens[1])){
   const art=GameCanalArt[work.route][projection],under=previous;
   const {data,info:{width,height}}=await sharp('game/'+art.file).ensureAlpha().raw().toBuffer({resolveWithObject:true});
   const [x,y,w,h]=art.rect;
   previous=(u,v)=>{
    const i=Math.floor((u-x)*width/w),j=Math.floor((v-y)*height/h);
    return under(u,v)||i>=0&&i<width&&j>=0&&j<height&&data[4*(j*width+i)+3]>=128;
   };
   layers.set(id.replace('historical_canal_',''),previous);
 }
 for(const [key,l] of Object.entries(t.legs)){
  const a=l.a.replace(',',' '),b=l.b.replace(',',' ');
  const get=(a,b)=>pts(chart.path('M'+a+'L'+b));
  const line=lines[key]=get(a,b);
  assert.deepEqual(line,get(b,a).reverse(),key);
  const wet=layers.get(l.canal)??banks;
  const before=inspect(pts(l.d).map(project),wet),after=inspect(line,wet);
  if(after[0]||!after[2])issues.push([key,after]);
  rows.push([projection,key,l.canal||'-',...before,...after]);
 }
 // The canonical marching table can contain independently snapped city ends.
 assert.equal(Object.keys(compiled).length,281);
 const journeys=[['route','fromPort','toPort','legs','beforeDrySegments','afterDrySegments','chart']];
 const byKey=new Map(rows.map(row=>[row[1],row]));
 for(const [id,path] of Object.entries(t.routes)){
  const from=chart.harbourRoad(path[0]),to=chart.harbourRoad(path.at(-1));
  const segments=path.slice(1,-1).map(([key])=>byKey.get(key));
  if(compiled[id]){
   const parts=compiled[id].parts;
   assert.equal(parts.length,path.length);
   for(const [i,part] of parts.entries()){
    const k=path[i];
    const canonical=typeof k==='string'?(i?to.points.slice().reverse():from.points):
      (k[1]?lines[k[0]].slice().reverse():lines[k[0]]);
    assert.deepEqual(pts(chart.path(part.d,compiled[id].to)),canonical,id+' part '+i);
   }
  }
  journeys.push([id,from.key,to.key,segments.length,segments.filter(r=>r[3]).length,
   segments.filter(r=>r[6]).length,compiled[id]?'compiled':'additional']);
 }
 if(wide)fs.writeFileSync(out+'routes.tsv',journeys.map(r=>r.join('\t')).join('\n')+'\n');
 const joined=new Set(),ports=new Set(),missing=new Set(),gaps=new Set();
 for(const [f,ids] of Object.entries(t.scenes)){
  GameMapChronology.select({id:f.slice(0,-5)});
  const c=GameMapRegistration;
  for(const id of ids){
   const path=t.routes[id];
   let p;
   for(const [i,k] of path.entries()){
    let ps;
    if(typeof k==='string'){
     const road=c.harbourRoad(k);
     if(!road){missing.add(k);break}
     ports.add(road.key);
     const loc=wide?c.position({id:road.id}):GameMapExtent.fromBase(c.position({id:road.id}));
     const site=Object.entries(t.places[road.id]).find(([s])=>distance(loc,s.split(',').map(Number))<.02);
     assert(site&&distance(project(site[1]),road.start)<.003,k);
     ps=i?road.points.slice().reverse():road.points;
    }else ps=k[1]?lines[k[0]].slice().reverse():lines[k[0]];
    if(p&&distance(p,ps[0])>.002)gaps.add(id+' '+p+' vs '+ps[0]);
    p=ps.at(-1);
    if(i===path.length-1)joined.add(id);
   }
  }
 }
 console.log(projection,'legs',rows.length,'dry before',rows.filter(r=>r[3]).length,'after',issues.length,'routes',joined.size,'ports',ports.size,'missing',missing.size,'gaps',gaps.size);
 console.log(issues.slice(0,12),[...missing].slice(0,8),[...gaps].slice(0,8));
 if(issues.length+missing.size+gaps.size||joined.size!==Object.keys(t.routes).length)process.exitCode=1;
 return rows;
}
(async()=>{
 const rows=[['projection','leg','canal','beforeDry','beforeSamples','beforeLength','afterDry','afterSamples','afterLength']];
 for(const projection of ['eqc','laea'])rows.push(...await test(projection));
 fs.writeFileSync(out+'lanes.tsv',rows.map(a=>a.join('\t')).join('\n')+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
