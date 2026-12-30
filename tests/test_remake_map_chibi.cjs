// Cross-check the dated table with projected roads, wharf signs, sea lanes
// and the native water masks. Inactive towns keep their original build rules.
'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-registration','map-geography','map-canal-data','map-canal-art',
 'world-chart','land-chart','map-river-curves','project-map','map-geo-bridges','map-extent',
 'map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites',
 'map-chronology'])require('../game/'+name+'.js');
const T=GameMapChronology,E=GameMapExtent;
const cases=[
 ['beihai',23112,'劇',23201,'平壽'],['zhangwu',21412,'章武縣',21501,'東平舒'],
 ['zhangwu',24912,'東平舒',25001,'章武縣'],['zhangwu',26305,'章武縣',27911,'東平舒'],
 ['yiyang_runan',21907,'弋陽',22107,'西陽'],['nanguang',23712,'南廣縣',23801,'南廣'],
 ['gaoliang',20810,'高涼縣',22107,'高涼'],['shuofang',22107,'朔方故地',23501,'朔方（復置）'],
 ['zangke',26305,'故且蘭',27911,'萬壽'],['lujiang',26305,'皖',27911,'皖（吳）'],
 ['zhuya',24112,'島上據點',24201,'徐聞（僑治）']
];
for(const [id,start,a,end,b] of cases){
 assert.equal(T.seats(start)[id][0],a+'～');
 assert.equal(T.seats(end)[id][0],b+'～');
}
const ports={fuling:[491,578],badong:[568,507],cangwu:[611,793],
 nanhai:[737,796],wei:[811,278],dongjun:[825,273]};
const near=(a,b)=>assert(Math.hypot(a[0]-b[0],a[1]-b[1])<.01,JSON.stringify([a,b]));
assert(GameTidalCells.length&&GameTidalCells.every(n=>Number.isInteger(n)&&n>=0&&n<676*512));
const files=[...require('../game/data/campaigns/index.json').catalogs,'supplements/279-11.json'];
let checks=0;
for(const wide of [true,false]){
 E.select(wide);
 const wet=GameBridgeFit.banks(wide?'eqc':'laea');
 const eq=p=>wide?p:E.fromBase(p);
 for(const file of files){
  const scene=require('../game/data/'+file);
  T.select(scene);
  const chart=GameMapRegistration;
  T.select({...scene,year:280,month:12});
  assert.equal(GameMapRegistration,chart);
  const records=T.seats(chart.epoch);
  if(chart.epoch===27911){
   assert.equal(scene.initial_owners.lujiang,'wu');
   near(eq(chart.position({id:'lujiang'})),E.project(116.57,30.63));
  }
  if(chart.epoch>=24201){
   assert.match(chart.seat('zhuya'),/僑治徐聞/);
   near(eq(chart.position({id:'zhuya'})),E.project(110.35,19.97));
  }
  for(const id of ['anding','zangke','beihai','rinan','zhangwu','lujiang','yiyang_runan']){
   const p=eq(chart.position({id})),ref=E.project(...records[id].slice(-2));
   assert(Math.hypot(p[0]-ref[0],p[1]-ref[1])<4.01,id+' exceeds dry landing search');
  }
  for(const [anchor,position] of Object.entries(ports)){
   const {berth}=chart.wharf({anchor,position});
   near(berth,chart.point(position));
   assert(wet(...berth),anchor);
   checks++;
  }
  for(const [a,b,target] of [['964 199','995 187',[1203.9,375.6]],['995 187','1017 177'],['710 426','845 525',[1099.28,583.2]]]){
   const read=p=>p.split(' ').map(Number),link=(x,y)=>chart.path('M'+x+'L'+y).slice(1).split('L').map(read);
   const path=link(a,b);
   assert.deepEqual(path,link(b,a).reverse());
   near(path[0],chart.point(read(a)));
   near(path.at(-1),chart.point(read(b)));
   if(target)near(eq(path.at(-1)),target);
   assert(path.every(p=>wet(...p)),a+' on dry land');
  }
 }
}
assert.equal(checks,360);
console.log('Map 3.17 ·',cases.length,'period checks,',checks,'wharf registrations and both directions of three network junctions passed');
