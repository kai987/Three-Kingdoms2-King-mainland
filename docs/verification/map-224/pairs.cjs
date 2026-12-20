// Export the actual opening borders using the same registration and mesh as the UI.
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const base=path.resolve(process.argv[2]||'.','game');
for(const name of ['map-relief','map-corridors','map-registration','map-geography','map-canal-data','project-map','map-geo-bridges','map-extent','map-administration','map-history-data','map-history','map-landscape','map-realms'])require(path.join(base,name+'.js'));
const GameMapLandscape=require(path.join(base,'map-landscape.js'));
const GameMapRealms=require(path.join(base,'map-realms.js'));
const palettes=JSON.parse(fs.readFileSync(0,'utf8')),result={},mesh=GameMapRealms.geography(GameMapRelief);
const reg=GameMapRegistration;
for(const [name,palette] of Object.entries(palettes)){
 const data=require(path.join(base,'data/campaigns',name+'.json'));
 const active=new Set(data.active_cities),cities=data.cities.filter(c=>active.has(c.id));
 const sites=cities.map(c=>[c.id,...reg.position(c)]);
 const owners=cities.map(c=>data.initial_owners[c.id]||'neutral');
 const borders=new Set();
 for(const {a,b} of mesh(sites,data.world).edges){
  const pair=[owners[a],owners[b]].sort();
  if(pair[0]!==pair[1]&&!pair.includes('neutral')){
   assert(pair.every(id=>palette[id]),name+' missing '+pair);
   borders.add(pair.join(','));
  }
 }
 const colors=Object.fromEntries(Object.entries(palette).map(([id,c])=>[id,GameMapLandscape.pigment(id,c)]));
 result[name]={colors,borders:[...borders].sort()};
}
process.stdout.write(JSON.stringify(result));
