// Compare the chart used by both directions of play to the archived GIS.
const fs=require('node:fs'),assert=require('node:assert/strict');
const original=require('../../build/m416/public/atlas.json');
for(const name of ['map-corridors','map-registration','map-geography','map-canal-data','map-canal-art','world-chart',
 'land-chart','map-river-curves','project-map','map-geo-bridges','map-extent','map-road-field',
 'map-road-fit','map-bridge-banks','map-bridge-fit','map-fort-sites','map-harbour-data','map-d22-412-data',
 'map-d22-412','map-harbours','map-chronology'])require('../../game/'+name+'.js');
GameMapExtent.select(true);
GameMapChronology.select({id:'mainland208-10'});
const chart=GameD22.register(GameHarbourData);
const changed={};
for(const [key,pts] of Object.entries(original.lanes)){
 const line=chart.lanes[key];
 if(JSON.stringify(pts)===JSON.stringify(line))continue;
 assert.deepEqual(pts[0],line[0]);
 assert.deepEqual(pts.at(-1),line.at(-1));
 changed[key]=line;
 const pair=key.split(':').map(s=>s.replace(',',' '));
 for(const rev of [false,true]){
  const path='M'+pair.join('L');
  const expected='M'+(rev?[...line].reverse():line).map(p=>p.join(' ')).join('L');
  assert.equal(GameMapRegistration.path(path),expected);
  assert.equal(GameMapRegistration.seaPath(path),expected);
  pair.reverse();
 }
}
assert.deepEqual(Object.keys(changed),['995,187:1017,177']);
console.log('208-10 path and seaPath forward/reverse OK',Object.keys(changed));
fs.writeFileSync('build/m417/sea.json',JSON.stringify(changed));
