'use strict';
// Recompute all registered centres, including the expansion beyond the opening roster.
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const name of ['map-registration','map-geography','project-map','map-geo-bridges','map-extent','map-gis-data','map-gis'])
 require('../../game/'+name+'.js');
GameMapExtent.select(true);
globalThis.GameHarbours={symbols:''};
const A=require('../../game/map-landscape.js'),ref=new Map(),counts={},overlap=new Map();
const rows=fs.readFileSync('docs/verification/map-506/roads.tsv','utf8').trim().split('\n').slice(1);
for(const line of rows){
 const [date,id,tier,x,y,,,dx,dy,n,attached]=line.split('\t');
 ref.set(date+'/'+id,{tier,p:[+x,+y],c:[+x + +dx,+y + +dy],n:+n});
 assert.equal(attached,'1');
}
let sites=0,roads=0,adjusted=0;
const widths={normal:5.4,large:6.75,giant:8.1,outpost:3.0375};
for(const [date,e]of Object.entries(GameGISData.dates)){
 const chart=GameGIS.register(GameMapRegistration,date,true),{gis}=chart;
 const activeIds=new Set(Object.keys(e.sites)),centres=new Map(),pairs=[],degree=new Map();
 const seaRoutes=GameGISData.voyages.filter(v=>activeIds.has(v.from)&&activeIds.has(v.to));
 const markers=chart.markers([...activeIds].map(id=>({id})),()=>assert.fail('missing position'),{});
 const add=k=>degree.set(k,(degree.get(k)||0)+1);
 for(const i of e.roads){
  const [a,b,parts,pier]=GameGISData.roads[i];
  assert.deepEqual(parts[0][1][0],e.sites[a][0]);add(a);
  if(!pier.length){assert.deepEqual(parts.at(-1)[1].at(-1),e.sites[b][0]);add(b)}
 }
 for(const id of activeIds){
  const key=date+'/'+id,{tier,p,c,n}=ref.get(key);
  ref.delete(key);
  assert.deepEqual(markers.point({id}),p);
  assert.equal(degree.get(id),n);
  const [dx,dy]=gis.inland(id,tier)||[0,0];
  const draw=[p[0]+dx,p[1]+dy];
  if(id==='ito'||id==='fumi'){
   assert.deepEqual([dx,dy],id==='ito'?[0,4]:[4.5,4]);
   adjusted++;
  }else assert.deepEqual(draw,c);
  const poly=markers.hitPolygon(id,activeIds);
  if(poly){
   const pts=poly.split(' ').map(p=>p.split(',').map(Number));
   assert(pts.length>=3&&pts.every(([x,y],i)=>{
    const [u,v]=pts[(i+1)%pts.length];
    return (u-x)*(draw[1]-y)-(v-y)*(draw[0]-x)>=0;
   }),key+' centre outside hit cell');
  }
  const [,,w,h]=A.frame(tier,...p,true);
  assert.equal(w,h);
  const size=(w-2)*chart.iconScale(tier)*A.wallFit(tier,true)*A.miniature(tier,true);
  assert(Math.abs(size-widths[tier])<.001,key);
  for(const [k,q,side] of pairs){
   const gap=Math.max(Math.abs(q[0]-draw[0]),Math.abs(q[1]-draw[1]))-(size+side)/2;
   if(gap<0){
    const key=[k,id].sort().join('/');
    overlap.set(key,Math.min(gap,overlap.get(key)||0));
   }
  }
  pairs.push([id,draw,size]);
  counts[tier]=(counts[tier]||0)+1;
  centres.set(id,draw);sites++;roads+=n;
 }
 const scene=gis.scene({activeIds,centres,seaRoutes,riverLines:[],discoveredIds:new Set()});
 const paths=scene.lines.match(/id="gis-roads"[^>]* d="([^"]*)"/)[1].split('M').slice(1);
 const segments=new Set(paths),ends=new Set();
 for(const path of paths){
  const pts=path.split('L');ends.add(pts[0]);ends.add(pts.at(-1));
 }
 for(const [id,c]of centres){
  const a=e.sites[id][0].join(' '),b=c.join(' ');
  assert(ends.has(a)&&ends.has(b)&&(a===b||segments.has(a+'L'+b)),date+'/'+id);
 }
}
assert.equal(ref.size,0);
assert.equal(sites,5890);assert.equal(roads,22986);
console.log(Object.keys(GameGISData.dates).length,'dates',sites,'centres',counts,roads,'terminals, 0 unmatched, 0 survey moves, 0 hit misses,',adjusted,'adjusted offsets');
console.log('local sizes',widths,'intersecting square bounds across dates',Object.fromEntries(overlap));
assert.equal(adjusted,60);assert.equal(overlap.size,0);
