// Resolve every opening independently, keeping transit stops and geographic references.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-d22-412-data',
 'map-d22-412','map-harbours','map-chronology'])require('../../game/'+name+'.js');
GameMapExtent.select(true);
const root='game/data/',out='build/m421/';
const input=['campaigns','supplements'].flatMap(dir=>fs.readdirSync(root+dir).filter(f=>/^\d/.test(f)).map(f=>dir+'/'+f));
const epochs=[],cities={},roads={},sources={};
for(const file of input){
 const a=JSON.parse(fs.readFileSync(root+file)),date=GameMapChronology.opening(a);
 GameMapChronology.select(a);
 const chart=GameMapRegistration, seats=GameMapChronology.seats(date),active={};
 for(const c of a.cities){
  const id=c.id,h=a.city_history[id];
  cities[id]??={name:c.name,base:a.city_coordinates[id],history:h};
  const label=h?.names?.find(n=>n.start<=a.start_year&&n.end>=a.start_year)?.name||c.name;
  if(a.active_cities.includes(id))active[id]={label,xy:chart.position(c),ref:seats[id]||null};
 }
 assert.equal(Object.keys(active).length,a.active_cities.length);
 for(const r of a.travel_routes){
  const {id,from,to,mode,history,terrain}=r;
  const via=r.transit_variants?.find(v=>v.from===from&&v.to===to)?.via||[];
  roads[id]??={id,from,to,mode,history,terrain,via};
  assert.deepEqual(roads[id].via,via);
  assert.equal(roads[id].from,from);
 }
 Object.assign(sources,a.road_history?.sources);
 epochs.push({file,date,title:a.title,active});
}
fs.writeFileSync(out+'register.json',JSON.stringify({epochs,cities,roads,sources}));
const wet=require('../../game/map-bridge-fit.js').banks('eqc');
const w=1248*8,h=1200*8,image=Buffer.alloc(w*h);
for(let y=0;y<h;y++)for(let x=0;x<w;x++)image[y*w+x]=+wet(312+(x+.5)/8,(y+.5)/8);
fs.writeFileSync(out+'water.bin',image);
console.log(epochs.length,Object.keys(cities).length,Object.keys(roads).length);
