'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../game/app.js'),'utf8');
const context={view:{catalog:{cities:[{position:[0,0]},{position:[20,20]},{position:[40,0]},{position:[50,50]}]}},mapPosition:c=>c.position};
vm.createContext(context);vm.runInContext(source.slice(source.indexOf('function smoothMapPath('),source.indexOf('const mapAccessKey=')),context);
const {reversePath}=require('../game/build_route_geometry.cjs');
for(const shared of [[[0,0],[10,4]],[[0,0],[10,4],[22,15]],[[0,0],[6,8],[18,14],[32,3],[40,9]]]){
 assert.equal(reversePath(context.smoothMapPath(shared)),context.smoothMapPath([...shared].reverse()),'Opposite journeys use exactly the same physical water curve');
}
const points=[[2,1],[10,5],[19,22],[30,5],[42,1]],before=JSON.stringify(points);
const d=context.landMapPath(points);
assert(d.startsWith('M0 0'));assert(d.includes('L20 20M20 20'),'An explicit city vertex is reached by the curve, not merely its control point');assert(d.endsWith('L40 0'));
assert.equal(context.landMapPath(points,{smooth:false}),'M0 0L10 5L20 20L30 5L40 0','Access roads follow their existing painted polylines');
assert.equal(context.landMapPath([[0,0],[40,40],[60,60]]),'M0 0L20 20Q40 40 50 50L60 60','Passing near a city does not insert a new junction');
assert.equal(JSON.stringify(points),before);assert.equal(context.landMapPath([]),'');
// Explicit endpoint IDs reach the named city even when the old display road
// starts beyond the small native-grid tolerance. Nearby unrelated vertices
// still cannot become junctions, and the input geometry is never rewritten.
context.view.catalog.cities=[{id:'from',position:[0,0]},{id:'to',position:[100,100]},
 {id:'nearby',position:[50,50]}];
const offset=[[12,8],[50,38],[89,94]],offsetBefore=JSON.stringify(offset);
assert.equal(context.landMapPath(offset,{smooth:false,from:'from',to:'to'}),'M0 0L50 38L100 100');
assert.equal(context.landMapPath(offset,{from:'from',to:'to'}),'M0 0L25 19Q50 38 75 69L100 100');
assert.equal(context.landMapPath(offset,{smooth:false}),'M12 8L50 38L89 94','An unrelated road is not redirected toward a nearby city');
assert.equal(JSON.stringify(offset),offsetBefore);
const approach=[[12,8],[30,20],[80,30]];
assert.equal(context.landMapPath(approach,{smooth:false,from:'from'}),'M0 0L30 20L80 30','A harbour endpoint stays a harbour when only the source city is named');
assert.equal(context.landMapPath(approach,{smooth:false,to:'to'}),'M12 8L30 20L100 100','A destination approach leaves its original port/start intact');
assert.equal(context.landMapPath(approach,{smooth:false,from:'missing'}),'M12 8L30 20L80 30','Unknown city IDs cannot fabricate a center');
// Preview scenarios supply their own board, rather than the live catalog's
// similarly named city positions. Legacy VM tests need not define preview.
context.setupPreview={map_cities:[{id:'from',position:[200,200]},{id:'to',position:[300,300]},
 {id:'via',position:[250,250]}]};
const previewPath=[[0,0],[249,248],[100,100]],previewBefore=JSON.stringify(previewPath);
assert.equal(context.landMapPath(previewPath,{from:'from',to:'to'}),'M200 200L250 250M250 250L300 300');
assert.equal(JSON.stringify(previewPath),previewBefore);context.setupPreview=null;

// Exercise the actual rendering loops with a previously drawn/deduplicated
// first approach. Anchoring uses original draw indices, not indices after a
// filter that would mistake the next port or shared junction for a city.
const part=(points,mode='land',skip=false)=>({points,mode,skip}),draws={
 single:{from:'a',to:'b',draw:[part([[11,11],[91,91]])]},
 sea:{from:'a',to:'b',draw:[part([[11,11],[20,20]],'land',true),part([[20,20],[80,80]],'sea'),part([[80,80],[91,91]])]},
 region:{from:'a',to:'b',draw:[part([[11,11],[50,50]],'land',true),part([[50,50],[91,91]])]}
};
function renderCalls(start,end,extra){
 const calls=[],ctx={preview:null,chart:null,survey:null,docks:null,hazardous:true,activeIds:new Set(['a','b']),date:{year:217,month:7},
  view:{catalog:{world:{},map_presentation:{expansion_connections:[],added_land_roads:[]},sea_routes:[],regional_roads:[]}},
  firstAccess:p=>!p.skip,escapeHtml:String,smoothMapPath:()=> 'SEA',
  landMapPath:(points,options)=>{calls.push({points,options});return 'LAND';},...extra};
 // The scenario selector also declares roads. Only inspect the map renderer.
 const renderer=source.indexOf('function renderMap(');
 const at=source.indexOf(start,renderer),until=source.indexOf(end,at);
 assert(renderer>=0&&at>=renderer&&until>at);
 vm.createContext(ctx);
 vm.runInContext(source.slice(source.indexOf(' const ink=new Set(),bridgePaths='),source.indexOf(' const cityRoadBed=')),ctx);
 vm.runInContext(source.slice(source.indexOf(' const registeredPath='),source.indexOf(' const extras=preview?.road_additions')),ctx);
 if([' const regionalRoutes=',' const navigableSeas='].includes(start)){
  ctx.drawnRiverReaches=new Set();
  vm.runInContext(source.slice(source.indexOf(' const roadAvailable='),source.indexOf(' const seaPairs=')),ctx);
 }
 vm.runInContext(source.slice(at,until),ctx);return calls.map(row=>JSON.parse(JSON.stringify(row)));
}
let calls=renderCalls(' const expansionRoads=',' const seaRoutes=',{view:{catalog:{world:{},map_presentation:{expansion_connections:[draws.single,draws.sea]}}}});
assert.equal(calls.length,2);assert.deepEqual(calls[0].options,{smooth:false,from:'a',to:'b'});assert.deepEqual(calls[1].options,{smooth:false,from:null,to:'b'});
assert.deepEqual(calls[1].points,[[80,80],[91,91]],'The final original approach remains the destination approach');
calls=renderCalls(' const navigableSeas=',' const regionalRoutes=',{seaRoutes:[draws.sea],seaPairs:new Set(),discoveredIds:new Set()});
assert.equal(calls.length,1);assert.deepEqual(calls[0].options,{smooth:false,from:null,to:'b'});
const completeSea={...draws.sea,draw:draws.sea.draw.map(p=>({...p,skip:false}))};
calls=renderCalls(' const navigableSeas=',' const regionalRoutes=',{seaRoutes:[completeSea],seaPairs:new Set(),discoveredIds:new Set()});
assert.equal(calls.length,2);assert.deepEqual(calls[0].options,{smooth:false,from:'a',to:null});assert.deepEqual(calls[1].options,{smooth:false,from:null,to:'b'});
// A surveyed transfer paints both original ends once, through the harbour layer.
const ends=[],docks={approach:(route,i)=>{ends.push(i);return '<g/>'}};
calls=renderCalls(' const navigableSeas=',' const regionalRoutes=',{seaRoutes:[completeSea],seaPairs:new Set(),discoveredIds:new Set(),docks});
assert.deepEqual(ends,[0,2]);
assert.equal(calls.length,0);
calls=renderCalls(' const expansionRoads=',' const seaRoutes=',{docks,view:{catalog:{world:{},map_presentation:{expansion_connections:[draws.single,completeSea]}}}});
assert.equal(calls.length,1,'Expansion keeps the ordinary land road, leaving the shared sea transfer to the harbour layer');
calls=renderCalls(' const regionalRoutes=',' const offsets=',{preview:{regional_roads:[draws.region]}});
assert.equal(calls.length,1);assert.deepEqual(calls[0].options,{from:null,to:'b'},'The shared mountain junction is never replaced by the source city');
const yinping={from:'yinping',to:'shujun',new_branch:[[250,402],[196,447],[214,502]]};
calls=renderCalls(' const roads=',' const drawnAccess=',{extras:[['yinping','shujun']],view:{catalog:{map_presentation:{added_land_roads:[yinping]}}}});
assert.deepEqual(calls[0],{points:yinping.new_branch,options:{to:'shujun'}},'The one-way path draws the complete westward curve');
// A presentation-only background alias updates both rendered image layers
// without rewriting the world object or changing the camera's identity key.
const world=Object.freeze({x:0,y:0,width:1352,height:1024,background:'/assets/map-navigation.png'}),worldBefore=JSON.stringify(world);
assert.equal(context.mapBackgroundHref(world.background),world.background,'Absent presentation metadata keeps the existing image');
context.view.catalog.map_presentation={road_center_corrections:{backgrounds:{'/assets/map-navigation.png':'/assets/map-road-centers.png'}}};
assert.equal(context.mapBackgroundHref(world.background),'/assets/map-road-centers.png');
assert.equal(context.mapBackgroundHref('/assets/map-basin.png'),'/assets/map-basin.png');
const cameraContext={preview:null,game:null,view:{catalog:{world,scenarios:[]}},mapBackgroundHref:context.mapBackgroundHref};
vm.createContext(cameraContext);
const worldStart=source.indexOf(' const campaignWorld='),worldEnd=source.indexOf(' const playable=',worldStart);
vm.runInContext(source.slice(worldStart,worldEnd)+'\nglobalThis.renderedWorld={world,backgroundHref,cameraKey};',cameraContext);
assert.equal(cameraContext.renderedWorld.backgroundHref,'/assets/map-road-centers.png');
assert.equal(cameraContext.renderedWorld.cameraKey,'0:0:1352:1024:/assets/map-navigation.png');
assert.equal(cameraContext.renderedWorld.world,world);assert.equal(JSON.stringify(world),worldBefore);
const wideContext={...cameraContext,GameMapExtent:{
 active:true,world:source=>({...source,width:1872,height:1800}),asset:()=>'/assets/map-wide.webp'
}};
vm.createContext(wideContext);
vm.runInContext(source.slice(worldStart,worldEnd)+'\nglobalThis.display={backgroundHref,cameraKey};',wideContext);
assert.equal(wideContext.display.backgroundHref,'/assets/map-wide.webp');
assert.equal(wideContext.display.cameraKey,'0:0:1872:1800:/assets/map-navigation.png');
assert.equal(JSON.stringify(world),worldBefore);
// Check the rendered attributes, including the deferred GIS source.
// An eager href on the adaptive plate would download the full atlas.
const plate=source.match(/<image [^<>]+\/>(?=<g id="map-detail")/)[0];
const mountain=source.match(/data-terrain-recolor="chengdu-west">(<image [^<>]+\/>)/)[1];
for(const [survey,landscape,attr] of [[false,{detail:true},'href'],[true,null,'href'],[true,{detail:true},'data-atlas']]){
 const {backgroundHref}=cameraContext.renderedWorld;
 const render=image=>vm.runInNewContext('`'+image+'`',{survey,landscape,backgroundHref,world});
 const extent='x="0" y="0" width="1352" height="1024"';
 assert.equal(render(plate),`<image ${attr}="${backgroundHref}" ${extent}/>`);
 assert.equal(render(mountain),`<image href="${backgroundHref}" ${extent} filter="url(#western-mountain-color)"/>`);
}
assert(!source.includes('<image href="${world.background}"'));

// Existing owned castles need their outline above roads just as new castles
// do. Relying on the background outline lets dynamic center-bound paths
// paint across their black edge. Both masks keep the same native geometry.
const castleContext={view:{catalog:{}},chart:null,rim:null,camp:null,court:null,landscape:null,factionsById:new Map(),active:[{id:'old',position:[100,200]},{id:'empty',position:[300,400]},{id:'outpost',position:[500,600]}],
 owners:{old:'shu',empty:'neutral'},cityPoint:c=>c.position,mapColor:id=>id==='neutral'?'#ffffff':'#0088ff',
 cityProfiles:{outpost:{kind:'frontier_outpost'}},cityTypeLabel:()=> '邊塞據點',
 focused:null,preview:null,mapAction:null,mapCityName:id=>id,ownerName:id=>id,escapeHtml:String};
vm.createContext(castleContext);
vm.runInContext(source.slice(source.indexOf('function mapAuthority('),source.indexOf('function setPreviewFaction(')),castleContext);
vm.runInContext(source.slice(source.indexOf(' const ownerDetail='),source.indexOf(' const added=preview?.added_city_ids')),castleContext);
vm.runInContext(source.slice(source.indexOf('const factionCastleStyles='),source.indexOf('function smoothMapPath(')),castleContext);
const castleStart=source.indexOf(' const markers=chart?.markers?.('),castleEnd=source.indexOf(' const extras=',castleStart);
assert(castleStart>=0&&castleEnd>castleStart);
vm.runInContext(source.slice(castleStart,castleEnd)+'\nglobalThis.renderedCastles=castles;',castleContext);
const rendered=castleContext.renderedCastles;
assert.equal((rendered.match(/class="castle-border"/g)||[]).length,3,'Every city redraws its full outline above roads');
assert(rendered.includes('data-city-kind="frontier_outpost" aria-label="outpost，邊塞據點，neutral"'));
assert(rendered.includes('translate(500 600) scale(0.75)'),'A border outpost has a smaller sprite and retains its center');
assert(rendered.includes('href="#castle-outline-pixels" x="100" y="200" fill="#000"'));
assert(rendered.includes('href="#castle-outline-pixels" x="300" y="400" fill="#fff"'),'Unowned borders remain pure white');
assert(rendered.includes('href="#castle-fill-pixels" x="300" y="400" fill="#ffffff"'));
const worldLayers=source.slice(source.indexOf('<svg id="world-map"')).split('</svg>')[0];
let previousLayer=-1;
for(const layer of ['${roads}','${expansionRoads}','${regionalRoads}','${navigableSeas}',
  '${navigableRivers}','${bridges}','${epicentres.contours}','id="disaster-flows"',
  '${marchRoutes}','${castles}','${epicentres.marks}','${labels}','${infrastructure}',
  'id="disaster-marks"','${roadLayers.signs}']){
  const index=worldLayers.indexOf(layer);
  assert(index>previousLayer,`Missing or misplaced world map layer: ${layer}`);
  previousLayer=index;
}
console.log('road paths: semantic endpoints, preview board, native-grid junctions, untouched ports/bypasses/inputs, original draw indices, westward Yinping road and presentation-only background alias and complete castles above every road layer passed');

// Map 2.10 registration is shared by the road bed, military columns and march
// previews. All surveyed legs must connect with the same ports on the road and river sides.
{
 require('../game/map-corridors.js');
 require('../game/map-registration.js');
 const {position,path,labelCost}=globalThis.GameMapRegistration;
 const atlas=GameMapLabelCosts;
 // Check summed-area indexing, including a run spanning two rows and a
 // new atlas with the same dimensions. No label should read the old grid.
 try{
  globalThis.GameMapLabelCosts={width:3,height:2,step:4,runs:btoa('\x13\x51')};
  assert.equal(labelCost([0,0,12,8]),14/6);
  assert.equal(labelCost([4,4,12,8]),5);
  assert.equal(labelCost([0,0,4,8]),1);
  globalThis.GameMapLabelCosts={...GameMapLabelCosts,runs:btoa('\x05')};
  assert.equal(labelCost([0,0,12,8]),0);
 }finally{globalThis.GameMapLabelCosts=atlas;}
 assert(labelCost([956,132,960,136])>0,'Hai confluence is not clear ground');
 const catalog=require('../game/data/campaigns/200-01.json');
 const sites=Object.fromEntries(catalog.cities.map(c=>[c.id,position(c).join(' ')]));
 const routes=Object.values(require('../game/config/route-geometry.json').routes);
 assert.equal(routes.length,569);
 let straits=0;
 const connections=new Set();
 const first=d=>d.match(/^M([\d.]+ [\d.]+)/)[1],last=d=>d.match(/([\d.]+ [\d.]+)$/)[1];
 const changes=catalog.cities.filter(c=>position(c)!==c.position);
 assert.equal(changes.length,39);
 assert.deepEqual(position({id:'hedong',position:[11,22]}),[11,22]);
 assert.equal(sites.hedong,'650 308');
 assert.equal(sites.xiangyang,'707 437');
 for(const row of routes){
  const label=row.from+'→'+row.to;
  let endpoint=sites[row.from];
  for(const part of row.parts){
   const d=path(part.d,row.to);
   assert.equal(first(d),endpoint,label);
   const pieces=d.split(/(?=M)/);
   for(let i=0;i<pieces.length;i++){
    const piece=pieces[i];
    if(i)assert.equal(first(piece),last(pieces[i-1]),label+' internal junction');
    if(part.mode==='land')connections.add([first(piece),last(piece)].sort().join(':'));
   }
   if(part.mode==='sea'){
    const ports={'1095 329':'1079 329','1125 355':'1087 355','1161 393':'1103 387','1183 415':'1143 405',
                 '1176 428':'1154 431','1177 429':'1154 431',
                 '1101 359':'1069 359','1155 425':'1113 409','1112 208':'1113 205','1048 233':'1047 229','1283 201':'1283 203','1120 688':'1141 697','1134 925':'1127 923','552 868':'567 921',
                 '796 824':'743 779','716 852':'709 835','532 844':'532 842','452 876':'419 871','451 879':'419 871',
   '1148 568':'1151 569','1188 536':'1183 537','1189 537':'1183 537',
   '400 908':'389 907','436 996':'429 1009','1071 691':'1063 683'};
    const links=GameMapSeaLanes.refs[first(part.d)+':'+last(part.d)]||
                GameMapSeaLanes.refs[last(part.d)+':'+first(part.d)];
    assert(links?.length,label+' belongs to the shared fairway graph');
    assert.equal(GameMapRegistration.seaPath(part.d),d);
    assert.equal(new Set(links.map(Math.abs)).size,links.length,label+' no retracing');
    if(links.some(i=>Math.abs(i)===Math.abs(GameMapSeaLanes.refs['619 865:565 871'][0])))straits++;
    assert.equal(first(d),ports[first(part.d)]||first(part.d));
    assert.equal(last(d),ports[last(part.d)]||last(part.d));
   }else if(part.mode==='river'){
    const a=first(part.d),b=last(part.d);
    const revised=GameMapRivers[a+':'+b]||GameMapRivers[b+':'+a];
    if(!revised)assert.equal(d,part.d,label+' unsurveyed river geometry');
    else{
     const knots=GameMapRivers[a+':'+b]?revised:revised.slice().reverse();
     assert.equal(d,'M'+knots.map(p=>p.join(' ')).join('L'),label+' surveyed water geometry');
    }
   }
   endpoint=last(d);
  }
  assert.equal(endpoint,sites[row.to],label);
  const military=path(row.parts.map(part=>part.d).join(''));
  assert.equal(first(military),sites[row.from],label);
  assert.equal(last(military),sites[row.to],label);
  assert.equal(military,row.parts.map(part=>path(part.d,row.to)).join(''),label+' columns match preview');
 }
 assert.equal(straits,69,'Crossings through the shared Qiongzhou Strait');
 for(const key of Object.keys(GameMapCorridors))assert(connections.has(key),key);
 const {city_road_bed}=require('../game/assets/map-presentation.json');
 const trunks=GameMapRegistration.bed(city_road_bed.path).split(/(?=M)/);
 const unmatched=trunks.map(d=>[first(d),last(d)].sort().join(':')).filter(k=>!connections.has(k));
 assert.deepEqual(unmatched,[],'every visible trunk belongs to a usable route');
 console.log('Map 2.13:',changes.length,'moved sites,',routes.length,'connected routes,',straits,'strait passages, registered rivers and matching military curves');
}
