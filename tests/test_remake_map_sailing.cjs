'use strict';
const assert=require('node:assert/strict');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-harbours','map-chronology'])require('../game/'+name+'.js');
for(const name of ['map-gis-data','map-survey','map-india','map-silk-road','map-zhouhu','map-xiyu','map-survey-view','regional-art','map-gis'])require('../game/'+name+'.js');
GameMapExtent.select(true);
const voyage={id:'jincheng:shuofang:river',from:'jincheng',to:'shuofang',mode:'river',one_way:true};
const reverse={...voyage,from:voyage.to,to:voyage.from};
const open={...voyage,one_way:false};
let cases=0;
for(const [date,edition] of Object.entries(GameGISData.dates)){
 const chart=GameGIS.register(GameMapRegistration,date,true);
 const activeIds=new Set(Object.keys(edition.sites));
 if(!activeIds.has(voyage.from)||!activeIds.has(voyage.to))continue;
 const show=(...riverLines)=>chart.gis.scene({activeIds,riverLines,seaRoutes:[],discoveredIds:new Set()});
 const first=show(voyage);
 assert.strictEqual(show({...voyage}),first);
 const angles=s=>Array.from(s.lines.matchAll(/data-arrow-range="\w+" transform="translate\(([-.\d]+) ([-.\d]+)\) rotate\(([-.\d]+)\)/g),m=>m.slice(1).map(Number));
 const down=angles(first),up=angles(show(reverse)).reverse();
 assert.equal(down.length,11);
 assert(down[0][1]>down.at(-1)[1]);
 assert.equal(up.length,down.length);
 down.forEach(([x,y,a],i)=>{
  assert.deepEqual(up[i].slice(0,2),[x,y]);
  assert(Math.abs(Math.abs(up[i][2]-a)-180)<.02);
 });
 for(const opts of [[open],[open,voyage],[voyage,open],[voyage,reverse],[]])
  assert(!show(...opts).lines.includes('sailing-direction'));
 assert.deepEqual(angles(show(voyage,voyage)),down);
 cases++;
}
assert(cases>0);
console.log(cases,'registered openings with bidirectional, reversed and shared-lane checks');
// A restored price selects its own path even if the camera and date are unchanged.
const pearl='611,793:737,796';
for(const prior of [false,true,false]){
 GameMapChronology.select({id:'mainland208-10',year:208,month:10},true,false,prior);
 const chart=GameMapRegistration.gis;
 const expected=(prior?GameGISData.priorGuangxin:GameGISData.paths)[pearl][1];
 const leg=chart.journey('cangwu:nanhai:river','cangwu','nanhai')[1];
 assert.equal(leg.d,'M'+expected.map(p=>p.join(' ')).join('L'));
 const scene=chart.scene({activeIds:new Set(['cangwu','nanhai']),discoveredIds:new Set(),seaRoutes:[],
  riverLines:[{id:'cangwu:nanhai:river',from:'cangwu',to:'nanhai',mode:'river'}]});
 assert(scene.lines.includes(leg.d));
}
