'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../../game/'+name+'.js');
for(const name of ['map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-coasts','map-shores','map-ice-surfaces','map-survey-view','map-road-survey','regional-art','map-gis'])require('../../game/'+name+'.js');
GameMapExtent.select(true);
const {chromium}=require('../browser-tests/node_modules/playwright');
const fs=require('node:fs');
const out=process.argv[2]||'build/bohai66';
// Compare the rendered chart against the union of signed sea arcs, not
// against the unsmoothed navigation tracks that determine travel time.
function marine(){
 const {refs,lanes}=GameCoasts;
 const paths=GameSurveyView.bohai(GameGISData).paths;
 const sea=Object.keys(paths).filter(k=>paths[k][0]==='sea');
 const explore=Object.keys(paths).filter(k=>paths[k][0]==='explore');
 const edges=ps=>ps.slice(1).map((q,i)=>[String(ps[i]),String(q)].sort().join(':'));
 const rows=[['services','sections','arcs','previous_edges','drawn_edges','removed','old_units','new_units','shared_regular','exploration_only']];
 const regular=new Set();
 function length(arr){
  let n=0;
  for(const edge of arr){
   const [a,b]=edge.split(':').map(p=>p.split(',').map(Number));
   n+=Math.hypot(a[0]-b[0],a[1]-b[1]);
  }
  return n.toFixed(5);
 }
 function check(name,ids){
  const arcs=new Set(),original=[];
  for(const k of ids){
   // The new approach joins the shared exploration lane inside an arc.
   if(k==='sea425:992,184:west'){original.push(...edges(paths[k][1]));continue;}
   const chain=refs[k];
   if(chain)for(const n of chain)arcs.add(Math.abs(n));
  }
  for(const n of arcs)original.push(...edges(lanes[n-1]));
  const unique=new Set(original);
  for(const reverse of [false,true]){
   const seen=new Set(),shown=[];
   for(const k of reverse?ids.slice().reverse():ids){
    const [mode,ps]=paths[k];
    for(const [medium,p] of GameSurveyView.visibleReaches(seen,k,mode,ps,reverse)){
     if(medium==='sea'||medium==='explore')shown.push(...edges(p));
    }
   }
   assert.equal(shown.length,unique.size,name);
   assert.deepEqual(new Set(shown),unique,name);
  }
  if(!name)return;
  if(name==='regular')for(const edge of unique)regular.add(edge);
  const extra=original.length-unique.size;
  const common=original.filter(edge=>regular.has(edge)).length-[...unique].filter(edge=>regular.has(edge)).length;
  rows.push([name,ids.length,arcs.size,original.length,unique.size,extra,length(original),length(unique),common,extra-common]);
 }
 check('regular',sea);
 check('exploration',explore);
 check('combined',[...sea,...explore]);
 for(const k of [...sea,...explore])check(null,[k]);
 for(let n=0;n<4;n++)check('partial'+n,[...sea,...explore.filter((_,i)=>i%4===n)]);
 fs.writeFileSync(out+'/marine.tsv',rows.map(r=>r.join('\t')).join('\n')+'\n');
}
marine();
const {riverInk}=GameSurveyView;
// Reproduce the two fixed tail cuts of 85d1f6c for a separate comparison.
function northOnly(paths,active){
 const canal='941,165:956,135',short='956,135:933,141',inland='879,168:956,135';
 return (key,parts,rev)=>{
  const n=key===inland&&active.has(canal)?71:((key===canal||key===inland)&&active.has(short)?49:0);
  if(!n)return parts;
  return parts.map(([kind,p])=>[kind,rev?p.slice(n):p.slice(0,-n)]);
 };
}
function inspect(scene){
 const paths=[...scene.lines.matchAll(/<path class="river-lane[^"]*"[^>]* d="([^"]+)"/g)].map(m=>m[1]);
 const marine=new Set();
 for(const [,d] of scene.lines.matchAll(/<path class="coastal-lane[^"]*"[^>]* d="([^"]+)"/g)){
  const points=d.slice(1).split('L');
  for(let i=1;i<points.length;i++){
   const k=[points[i-1],points[i]].sort().join(':');
   assert(!marine.has(k),k);
   marine.add(k);
  }
 }
 assert(marine.size>0);
 const union=new Set();
 let edges=0,length=0;
 for(const d of paths){
  const points=d.slice(1).split('L');
  for(let i=1;i<points.length;i++){
   const a=points[i-1],b=points[i];
   if(a===b)continue;
   const [x,y]=a.split(' ').map(Number),[u,v]=b.split(' ').map(Number);
   length+=Math.hypot(x-u,y-v);
   edges++;
   union.add(a<b?a+':'+b:b+':'+a);
  }
 }
 assert(edges>100);
 return {paths,union,sections:scene.riverSections,stats:[edges,length.toFixed(5),paths.length,paths.join('').length]};
}
const tables=['raw','north','once'];
const rows=[['date','full',...tables.flatMap(k=>['edges','world_units','paths','chars'].map(f=>k+'_'+f))]];
let sample;
for(const folder of ['campaigns','supplements']){
 for(const path of require('../../game/data/'+folder+'/index.json').catalogs){
  const base=require('../../game/data/'+path),date=String(base.start_year*100+base.start_month);
  for(const full of [false,true]){
   const activeIds=new Set(full?Object.keys(GameGISData.dates[date].sites):base.active_cities);
   const {gis}=GameGIS.register(GameMapRegistration,date,full);
   // Match the opening preview's date gates, including dates before the canals open.
   const month=([year,m])=>year*12+m;
   const current=base.start_year*12+base.start_month;
   const open=({from,to})=>(!from||month(from)<=current)&&(!to||current<month(to));
   const riverLines=base.river_routes.filter(r=>(!r.availability||open(r.availability))&&!(r.closures||[]).some(open));
   const options={activeIds,riverLines,seaRoutes:base.sea_routes,discoveredIds:new Set()};
   const passes=[null,northOnly,riverInk].map((implementation,index)=>{
    GameSurveyView.riverInk=implementation;
    return inspect(gis.scene({...options,camp:tables[index]}));
   });
   for(const p of passes.slice(1)){
    assert.deepEqual(p.sections,passes[0].sections);
    assert.deepEqual(p.union,passes[0].union);
   }
   assert.equal(passes[2].stats[0],passes[2].union.size);
   rows.push([date,+full,...passes.flatMap(p=>p.stats)]);
   if(date==='27911'&&full){
    assert.equal(riverLines.length,base.river_routes.length);
    sample=passes.map(p=>p.paths);
   }
  }
 }
}
assert.equal(rows.length,61);
assert(sample);
fs.writeFileSync(out+'/ink.tsv',rows.map(r=>r.join('\t')).join('\n')+'\n');
console.log('60 scenes: all river edges and masks preserved. Sample:',rows.find(r=>r[0]==='27911'&&r[1]));
if(process.argv.includes('--counts-only'))process.exit(0);
// Isolate dashed CPU strokes from map generation, WebGL uploads and compositing.
(async()=>{
 const browser=await chromium.launch();
 try{
  const page=await browser.newPage();
  const measures=await page.evaluate(sets=>{
   const canvas=document.createElement('canvas');
   canvas.width=1200;canvas.height=900;
   const c=canvas.getContext('2d',{willReadFrequently:true});
   const paths=sets.map(ds=>ds.map(d=>new Path2D(d)));
   const views=[];
   for(const [name,x,y,scale] of [['overview',1000,510,.9],['bohai',1171,340,24]]){
    const batch=10,ms=[];
    c.setTransform(scale,0,0,scale,600-scale*x,450-scale*y);
    c.lineCap='round';c.lineJoin='round';c.strokeStyle='#81efff';
    c.lineWidth=1.3/scale;c.setLineDash([1.2/scale,3.4/scale]);
    function draw(ps){
     const t=performance.now();
     for(let n=0;n<batch;n++){
      c.clearRect(x-600/scale,y-450/scale,1200/scale,900/scale);
      for(const p of ps)c.stroke(p);
      c.getImageData(0,0,1,1);
     }
     return (performance.now()-t)/batch;
    }
    const permutations=[[0,1,2],[2,1,0],[1,2,0],[0,2,1],[2,0,1],[1,0,2]];
    for(let n=0;n<42;n++){
     const row=[];
     for(const i of permutations[n%6])row[i]=draw(paths[i]);
     if(n>=6)ms.push(row);
    }
    const median=sets.map((_,i)=>{
     const d=ms.map(r=>r[i]).sort((a,b)=>a-b);
     return (d[17]+d[18])/2;
    });
    views.push({name,x,y,scale,batch,median,ms});
   }
   return views;
  },sample);
  for(const {name,median} of measures)console.log(name,median);
  fs.writeFileSync(out+'/ink-timing.json',JSON.stringify({chromium:browser.version(),platform:process.platform,arch:process.arch,date:'27911',full:true,tables,measures},null,2)+'\n');
 }finally{await browser.close();}
})();
