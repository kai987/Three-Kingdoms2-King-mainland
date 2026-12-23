// Extract the authored network before applying any display-only adjustments.
'use strict';
const fs=require('node:fs');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-chronology'])require('./'+name+'.js');
const {pack,extra}=JSON.parse(fs.readFileSync(0,'utf8'));
GameMapExtent.select(true);
GameMapRegistration.registerWorld(pack);
const approaches={},scenes={},legs={},ports={},routes={},places={};
for(const f of [...require('./data/campaigns/index.json').catalogs,'supplements/279-11.json']){
 const scene=require('./data/'+f);
 GameMapChronology.select(scene);
 const chart=GameMapRegistration,lines=[];
 for(const route of [...scene.river_routes,...scene.sea_routes,...scene.exploration_routes,...extra,...pack.sea_routes]){
  const steps=[];
  for(const [i,p] of route.draw.entries()){
   const a=p.points[0].join(),b=p.points.at(-1).join();
   if(p.mode==='land'){
    const id=i?route.to:route.from,code=i?a:b;
    const mode=route.draw[i?i-1:1].mode;
    const key=id+'@'+code;
    approaches[i?b+':'+a:a+':'+b]=key;
    const c=chart.position({id});
    const site=GameFortSites[id+':'+c.join()]?.slice(0,2)??c;
    (places[id]??={})[c.join()]=site;
    const row=ports[key]??={id,code,mode,point:chart.point(i?p.points[0]:p.points.at(-1)),canal:route.canal};
    if(!route.canal)delete row.canal;
    steps.push(key);
   }else{
    const key=p.mode+':'+[a,b].sort().join(':');
    if(!legs[key]){
     const d=chart.path('M'+p.points.map(v=>v.join(' ')).join('L'));
     legs[key]={a,b,mode:p.mode,canal:route.canal,reach:p.reach_id,d};
    }
    steps.push([key,legs[key].a!==a]);
   }
  }
  const code=route.id;
  if(routes[code]&&JSON.stringify(routes[code])!==JSON.stringify(steps))throw Error('Route changed '+code);
  routes[code]=steps;lines.push(code);
 }
 scenes[f]=lines;
}
console.log(JSON.stringify({approaches,legs,ports,places,routes,scenes}));
