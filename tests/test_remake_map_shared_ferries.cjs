'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../game/'+name+'.js');
for(const name of ['map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-coasts','map-shores','map-survey-view','map-road-survey','regional-art','map-gis'])require('../game/'+name+'.js');
GameMapExtent.select(true);
const d=GameSurveyView.bohai(GameGISData);
const core=new Map();
for(const folder of ['campaigns','supplements']){
 for(const path of require('../game/data/'+folder+'/index.json').catalogs){
  const base=require('../game/data/'+path);
  core.set(String(base.start_year*100+base.start_month),new Set(base.active_cities));
 }
}
const original=JSON.stringify([d.roads,HistoricSurvey.roads]);
const chart=GameSurveyView.shareLandings(d.roads,HistoricSurvey.roads);
const rows=[...chart.roads,...Object.values(chart.extra)],raw=[...d.roads,...Object.values(HistoricSurvey.roads)];
const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const changed=[];
for(const [i,[a,b,parts,pier]] of rows.entries()){
 if(rows[i]===raw[i])continue;
 changed.push([a,b]);
 const [, ,prev,port]=raw[i];
 assert.deepEqual(port,pier);
 assert.deepEqual(parts[0][1][0],prev[0][1][0]);
 assert.deepEqual(parts.at(-1)[1].at(-1),prev.at(-1)[1].at(-1));
 for(const [j,[w,ps]] of parts.entries()){
  assert.equal(w,j%2);
  assert(ps.length>=2);
  if(j)assert.deepEqual(ps[0],parts[j-1][1].at(-1));
 }
}
assert.equal(JSON.stringify([d.roads,HistoricSurvey.roads]),original);
console.log('Shared approaches',changed.length,changed.map(a=>a.join(':')).join(' '));
if(process.env.ROAD_EVIDENCE)require('node:fs').writeFileSync(process.env.ROAD_EVIDENCE,'GameGISData='+JSON.stringify({
 roads:chart.roads.slice(0,569).concat(rows.filter((r,i)=>i>=569&&r!==raw[i]))}));
const near=new Set(),cases=new Set();
let scenes=0;
for(const [date,e] of Object.entries(d.dates)){
 for(const expanded of [false,true]){
  const activeIds=expanded?new Set(Object.keys(e.sites)):core.get(date);
  const seaRoutes=d.voyages.filter(v=>activeIds.has(v.from)&&activeIds.has(v.to));
  const {gis}=GameGIS.register(GameMapRegistration,date,expanded);
  for(const book of [null,{}]){
   const opts={activeIds,riverLines:[],seaRoutes,discoveredIds:new Set(),book};
   const frame=gis.scene(opts);
   assert.equal(frame,gis.scene(opts));
   const spans=[...frame.spans.matchAll(/data-ferry=""[^>]+ d="M([^"]+)"/g)].map(m=>m[1].split('L').map(p=>p.split(' ').map(Number)));
   const banks=[...frame.icons.matchAll(/data-ferry-bank="([^"]+)"/g)].map(m=>m[1]);
   for(let i=0;i<spans.length;i++){
    const p=spans[i],a=p[0],b=p.at(-1);
    for(let j=0;j<i;j++){
     const q=spans[j],c=q[0],f=q.at(-1);
     if(Math.min(Math.max(dist(a,c),dist(b,f)),Math.max(dist(a,f),dist(b,c)))<1.5)
      near.add([a,b,c,f].map(p=>p.map(v=>+v.toFixed(3))).join(':'));
    }
   }
   if(['yinping','zitong','fuxian'].every(k=>activeIds.has(k))){
    cases.add(date);
    const markers=banks.filter(k=>dist(k.split(',').map(Number),[851.6,544])<2);
    assert.deepEqual(markers.sort(),['850.375,544.4375','852.875,544.4375']);
    assert.equal(spans.filter(p=>dist(p[0],[851.6,544])<2).length,1);
    assert(!frame.lines.includes('850.375 543.35156244'));
    for(const from of ['fuxian','yinping']){
     for(const [a,b] of [[from,'zitong'],['zitong',from]]){
      const route=gis.journey(a+':'+b,a,b)[0].d;
      for(const bank of markers)assert(route.includes(bank.replace(',',' ')));
     }
    }
   }
   scenes++;
  }
 }
}
console.log('Dated scenes',scenes,'Zitong incl. both roads',cases.size,'remaining',near.size,[...near].slice(0,5));
assert.equal(scenes,120);
assert.equal(cases.size,30);
assert.equal(near.size,0);
