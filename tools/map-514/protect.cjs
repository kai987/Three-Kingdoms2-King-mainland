// Build the protected core from all 30 pre-expansion geographic partitions.
const fs=require('node:fs'),root=__dirname+'/../../game/';
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','world-chart','land-chart',
 'project-map','map-geo-bridges','map-extent','map-administration','map-gis-data','map-gis','map-chronology'])
 require(root+name+'.js');
const realms=require(root+'map-realms.js').create(GameMapRelief);
GameMapExtent.select(true);
const mask=Buffer.alloc(936*900),frontier=Object.keys(GameWorldChart.districts).map(id=>({id}));
for(const folder of ['campaigns','supplements']){
 for(const file of require(root+'data/'+folder+'/index.json').catalogs){
  const base=require(root+'data/'+file);
  GameMapChronology.select(base,false);
  const core=base.cities.filter(c=>base.active_cities.includes(c.id));
  const mesh=realms.districts({world:{projection:'eqc'},position:GameMapRegistration.position,active:core.concat(frontier)});
  for(let p=0;p<mask.length;p++)if(mesh.zones[p]&&mesh.zones[p]<=core.length)mask[p]=1;
 }
}
process.stdout.write(mask);
