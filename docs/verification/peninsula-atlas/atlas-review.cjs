const fs=require('node:fs');
const assert=require('node:assert/strict');
const root=process.cwd()+'/game/';
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
                    'project-map','map-geo-bridges','map-extent','map-administration'])require(root+name+'.js');
const realms=require(root+'map-realms.js').create(GameMapRelief);
GameMapExtent.select(true);
let sites=0, checked=0,bad=[];
for(const file of fs.readdirSync(root+'data/campaigns').filter(f=>/^\d+.*json$/.test(f))){
 const data=require(root+'data/campaigns/'+file);
 const position=GameMapRegistration.position;
 const world=GameMapExtent.world(data.world);
 const active=data.cities.filter(c=>data.active_cities.includes(c.id)).concat(Object.keys(GameWorldChart.sites).map(id=>({id})));
 const context={active,position,world};
 const layout=realms.districts(context);
 const {step,width}=layout.grid;
 if(realms.districts(context)!==layout)throw Error('recomputed mesh');
 for(const [i,c] of active.entries()){
  const [x,y]=position(c);
  const zone=layout.zones[Math.floor(y/step)*width+Math.floor(x/step)];
  if(zone!==i+1||!layout.paths[i]||!(layout.areas.get(c.id)>0))bad.push([file,c.id,active[zone-1]?.id]);
  sites++;
 }
 checked++;
}
console.log(JSON.stringify({checked,sites,bad:bad.slice(0,20),totalBad:bad.length}));
assert.equal(checked,29);
assert.equal(sites,5474);
assert.deepEqual(bad,[]);
