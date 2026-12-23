// Pure GIS overlay on the frozen 4.17 registry. No game modules are loaded.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
const original=require('../../build/m417/public/atlas.json');
const lanes={...original.lanes};
const inner='bohai@941,165',outer='bohai@992,184';
const start=original.ports[outer].points[0];
const bank=[1180.1875,336.25],berth=[1180.3125,336.1875];
function trace(origin,...curves){
 const ps=[origin];
 for(const [b,c,d] of curves){
  const a=ps.at(-1);
  for(let i=1;i<=24;i++){
   const t=i/24,u=1-t;
   ps.push(a.map((v,j)=>+(u*u*u*v+3*u*u*t*b[j]+3*u*t*t*c[j]+t*t*t*d[j]).toFixed(5)));
  }
 }
 return ps;
}
// The map marker is displaced from the survey seat. Both roads share
// their outer reach from the same dry junction to the foot of the pier.
const fork=[1173.625,350.125];
const approach=trace(fork,[[1174.3,346.6],[1175.8,345.2],[1177.6,342.8]],
 [[1179.2,340.667],[1178.8,338.2],bank]);
const road=trace(start,[[1171.8,359.4],[1172.95,353.65],fork]).concat(approach.slice(1));
const survey=trace(original.towns.bohai.xy,[[1168.5,354.4],[1172.95,353.65],fork]).concat(approach.slice(1));
const river=trace(lanes['863,224:941,165'].at(-1),
 [[1166.6,347.4],[1166.3,345.65],[1167.14,343.5]],
 [[1168.05,341.17],[1170.1,338.98],[1172.34,337.8]],
 [[1175.1,336.35],[1178.7,335.05],berth]);
lanes['941,165:992,184']=river;
const merge=[1198.9,330.77],split=[1203.47,331.95];
const south=trace(berth,[[1185,336.95],[1191.5,330.72],merge]);
const shared=trace(merge,[[1200.78,330.78],[1202.1,331.22],split]);
const north='993,155:1017,177';
lanes[north]=trace(lanes[north][0],[[1194,329.42],[1196,330.75],merge]).concat(
 shared.slice(1),trace(split,[[1205.31,332.93],[1206.82,335.45],lanes[north].at(-1)]).slice(1));
const lead=south.concat(shared.slice(1));
for(const [key,src] of Object.entries(original.lanes)){
 const [a,b]=key.split(':');
 if(a!=='992,184'&&b!=='992,184')continue;
 const reverse=b==='992,184',ps=reverse?[...src].reverse():src;
 const idx=ps.findIndex(([x,y])=>Math.hypot(x-split[0],y-split[1])<.03);
 if(idx<0)throw Error('Bohai offshore junction missing: '+key);
 const line=lead.concat(ps.slice(idx+1));
 lanes[key]=reverse?line.reverse():line;
}
const changed=Object.fromEntries(Object.entries(lanes).filter(([k,ps])=>original.lanes[k]!==ps));
assert.equal(Object.keys(changed).length,19);
assert.equal(original.ports[outer].links.length,17);
console.log('GIS overlay: 17 sea approaches, 1 northern trunk, 1 inter-port transfer');
const b={inner,outer,river,south,road,survey,bank,berth,merge,split};
fs.writeFileSync('build/m418/chart.json',JSON.stringify({lanes:changed,b}));
