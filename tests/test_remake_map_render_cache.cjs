/* Run the real map renderer against a small DOM: scene hits must retain it. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const GameMapRenderCache=require('../game/map-render-cache.js');
const source=fs.readFileSync(require.resolve('../game/app.js'),'utf8');
class Element{
 constructor(dataset={}){this.dataset=dataset;this.attributes={};this.classes=new Set();this.classList={toggle:(name,on)=>on?this.classes.add(name):this.classes.delete(name)};this.disabled=false;}
 setAttribute(name,value){this.attributes[name]=String(value);}
 toggleAttribute(name,on){
  if(on)this.setAttribute(name,'');
  else delete this.attributes[name];
  return on;
 }
 focus(){this.focused=true;}
 querySelectorAll(){return [];}
}
function environment(withTopics=false){
 const counts={writes:0,attaches:0,destroys:0,paths:0,city:0,observer:0,information:[]};
 const elements=new Map([['date',new Element()],['inspector',new Element()]]);let cityElements=[],markup='';
 const stage=new Element();elements.set('stage',stage);
 Object.defineProperty(stage,'innerHTML',{get:()=>markup,set:value=>{
  counts.writes++;markup=value;
  for(const id of [...elements.keys()])if(!['stage','date','inspector'].includes(id))elements.delete(id);
  for(const match of value.matchAll(/\bid="([^"]+)"/g))elements.set(match[1],new Element());
  cityElements=[...value.matchAll(/\bdata-city(?:-label)?="([^"]+)"/g)].map(match=>new Element({[match[0].startsWith('data-city-label')?'cityLabel':'city']:match[1]}));
 }});
 const game={player:'wei',year:200,month:1,day:1,turn:1,phase:'city',cities:{a:{id:'a',owner:'wei',reserves:100},b:{id:'b',owner:'neutral'}},officers:{1:{troops:300}},rng:{draws:0}};
 const presentation={colors:{wei:'#00f',wu:'#f00',neutral:'#fff'},castle_fill_pixels:[[0,0]],castle_outline_pixels:[[-4,-4]],
  city_names:{},labelled_city_ids:['a','b'],added_land_roads:[{from:'a',to:'b',new_branch:[[100,100],[200,200]]}],expansion_connections:[]};
 const catalog={scenario_id:'scenario-200',cities:[{id:'a',name:'甲',position:[100,100]},{id:'b',name:'乙',position:[200,200]}],active_cities:['a','b'],
  city_profiles:{a:{tier:'giant'},b:{tier:'large'}},
  factions:[{id:'wei',name:'曹操'},{id:'wu',name:'孫權'}],world:{x:0,y:0,width:1352,height:1024,background:'/map.png'},map_presentation:presentation,
  road_additions:[['a','b']],travel_hazards:true,sea_routes:[],discovered_routes:[],regional_roads:[],scenarios:[]};
 const context={view:{game,catalog},setupPreview:null,selectedCity:'a',busy:false,mapMode:'all',cityLabels:'major',mapAction:null,
  mapCamera:null,mapCameraKey:'',mapNavigation:null,GameMapRenderCache,GameI18n:{locale:'zh-Hant',t:String},
  GameCalendar:{text:d=>`${d.year}-${d.month}-${d.day}`,iso:d=>`${d.year}-${d.month}-${d.day}`,period:day=>String(day)},
  $:selector=>selector.startsWith('#')?elements.get(selector.slice(1)):cityElements.find(el=>selector===`[data-city="${el.dataset.city}"]`),
  document:{querySelectorAll:selector=>{
   if(selector==='.map-zoom-controls,#map-zoom')return [elements.get('map-zoom')];
   assert.equal(selector,'[data-city],[data-city-label]');return cityElements;}},
  escapeHtml:String,cityCommandText:text=>text,battleText:text=>text,cityPoint:city=>city.position,mapBackgroundHref:value=>value,
  mapColor:id=>context.view.catalog.map_presentation.colors[id]||'#fff',
  landMapPath:points=>{counts.paths++;return 'M'+points.map(p=>p.join(' ')).join('L');},smoothMapPath:points=>'M'+points.map(p=>p.join(' ')).join('L'),
  mapAccessKey:points=>JSON.stringify(points),mapBridgeLayer:()=>'',setPreviewFaction(){},
  gameAudio:{play(){}},isObserver:()=>context.view.game?.player==='observer',renderObserver(){counts.observer++;},
  renderCity(){counts.city++;},showCityInformation:id=>counts.information.push(id),finishMapAction(){},cancelMapAction(){},renderMapMarchPreview(){},
  MapNavigation:{attach(svg,{initial,onChange}){
   counts.attaches++;let camera={x:150,y:150,zoom:1,...initial};
   const notify=()=>onChange({...camera},withTopics ? .55:undefined);notify();
   return {destroy(){counts.destroys++;},shouldSuppressClick:()=>false,snapshot:()=>({...camera}),
    focus(x,y,zoom){camera={x,y,zoom};notify();},reset(){camera={x:150,y:150,zoom:1};notify();},zoomBy(factor){camera.zoom*=factor;notify();}};
  }}
 };
 if(withTopics)context.GameMapTopics={
  toolbar:()=>'<div id="map-topics"></div>',
  create:()=>({refresh:({redraw})=>redraw?.(),label:(id,name)=>name+' 123',hasValues:true})
 };
 vm.createContext(context);
 const namesStart=source.indexOf('\n',source.indexOf('const cityPoint='))+1;
 vm.runInContext(source.slice(namesStart,source.indexOf('const mapColor=')),context);
 vm.runInContext(source.slice(source.indexOf('const factionCastleStyles='),source.indexOf('function smoothMapPath(')),context);
 vm.runInContext(source.slice(source.indexOf('function factionDisplayName('),source.indexOf('function setPreviewFaction(')),context);
 vm.runInContext(source.slice(source.indexOf('function layoutCityLabels('),source.indexOf('\nasync function showCityInformation(')),context);
 vm.runInContext(source.slice(source.indexOf('function mapMarchArrowMarker('),source.indexOf('function renderMapMarchRoutes(')),context);
 return {context,counts,elements,stage,cities:()=>cityElements,render:()=>context.renderMap(),markup:()=>markup};
}
// A new scene gets its projection before the camera's first measured paint.
// Do not draw an estimated layout, then repaint using stale and current values.
{
 const topics=environment(true),layout=topics.context.layoutCityLabels;
 let passes=0;
 topics.context.layoutCityLabels=(...args)=>{passes++;return layout(...args);};
 topics.render();
 assert.equal(passes,1);
 assert.match(topics.elements.get('map-names').innerHTML,/甲 123/);
 topics.render();assert.equal(passes,1);
 topics.context.selectedCity='b';topics.render();assert.equal(passes,2);
 assert.match(topics.elements.get('map-names').innerHTML,/乙 123/);
}
const env=environment(),{context,counts,elements}=env;
{
 const rows=[{id:'a:b:land',kind:'closed',source:'a',target:'b',paths:['M1 2L3 4'],reason:'coastal_road_seasonal_flood_record',reopens:[207,8]},
  {id:'b:a:land',kind:'ziwu',source:'b',target:'a',paths:['M2 1L4 3'],rain:true}];
 const layers=context.roadMapLayers(rows);
 assert.match(layers.lines,/class="map-condition closed" data-road-condition="a:b:land"/);
 assert.match(layers.signs,/濱海道水患 · 207年8月恢復通行/);
 assert.match(layers.notes,/子午谷雨季/);
 assert.doesNotMatch(layers.signs,/b:a:lulong/);
 context.GameI18n.locale='ja';
 assert.match(context.roadMapLayers(rows).notes,/207年8月に再開/);
 context.GameI18n.locale='zh-Hant';
 assert.equal(context.roadMapLayers([]).lines,'');
}
// A static alias must never replace or join the dated name on any map control.
context.view.catalog.map_presentation.city_names.a={displayName:'後甲'};
env.render();const svg=elements.get('world-map'),nav=context.mapNavigation,city=env.cities()[0],zoom=elements.get('map-zoom-in');
assert.match(env.markup(),/data-city-label="a" aria-hidden="true">甲<\/text>/);
assert.match(env.markup(),/aria-label="甲，曹操"/);
assert.match(env.markup(),/data-city="a" data-owner="wei"[^>]*>[\s\S]*?castle-outline-pixels" x="100" y="100" fill="#000"/);
assert.match(env.markup(),/<option value="a"[^>]*>甲 · 曹操<\/option>/);
assert(!env.markup().includes('後甲'));
city.focus();const camera=JSON.stringify(context.mapCamera);assert.equal(counts.writes,1);assert.equal(counts.paths,1);
// Native/Worker responses may replace the complete state object. Training,
// recruitment, reserve allocation, resources and RNG do not alter the scene.
context.view=JSON.parse(JSON.stringify(context.view));
context.view.game.cities.a.reserves=0;context.view.game.officers[1].troops=400;context.view.game.rng.draws=9;context.view.revision=22;
env.render();assert.equal(elements.get('world-map'),svg);assert.equal(env.cities()[0],city);assert(city.focused);
assert.equal(context.mapNavigation,nav);assert.equal(elements.get('map-zoom-in'),zoom);assert.equal(JSON.stringify(context.mapCamera),camera);
assert.deepEqual([counts.writes,counts.paths,counts.attaches,counts.destroys],[1,1,1,0],'No SVG parsing, road construction or navigation observer/listener recreation on a scene hit');
// Reused controls receive current state, including phase transitions whose
// map stays identical. A stale closure would incorrectly render a city menu.
context.view.game={...context.view.game,phase:'ai'};env.render();env.cities()[0].onclick({detail:1});
assert.equal(counts.city,0);assert.deepEqual(counts.information,['a']);assert.equal(elements.get('world-map'),svg);
context.busy=true;env.render();assert.equal(elements.get('city-jump').disabled,true);context.busy=false;env.render();assert.equal(elements.get('city-jump').disabled,false);
// A camera gesture itself retains the node; a changed view mode is accounted
// for on the next render, and subsequent same-mode renders are reused again.
context.mapNavigation.zoomBy(2);const panned=JSON.stringify(context.mapCamera);env.render();
assert.notEqual(elements.get('world-map'),svg);assert.equal(JSON.stringify(context.mapCamera),panned);
const afterMode=elements.get('world-map');env.render();assert.equal(elements.get('world-map'),afterMode);
function invalidates(label,change){
 const before=elements.get('world-map'),attached=counts.attaches,destroyed=counts.destroys;change();env.render();
 assert.notEqual(elements.get('world-map'),before,label);assert.equal(counts.attaches,attached+1,label);assert.equal(counts.destroys,destroyed+1,label);
 const current=elements.get('world-map');env.render();assert.equal(elements.get('world-map'),current,`${label}: next unchanged scene reuses DOM`);
}
context.GameMapExtent={active:true,world:base=>({...base}),asset:()=>'/map.png',controls:()=>'',marks:()=>'',bind(){}};
invalidates('full world enabled',()=>context.view.catalog.full_world=true);
assert.equal(elements.get('world-map').attributes['data-full-world'],'');
assert.match(env.markup(),/id="map-zoom" aria-label="[^"]*32/);
invalidates('regular world restored',()=>context.view.catalog.full_world=false);
assert.match(env.markup(),/id="map-zoom" aria-label="[^"]*32/);
assert.equal(context.view.catalog.world.maxZoom,undefined,'The catalog must not store the camera limit');
assert(!Object.hasOwn(elements.get('world-map').attributes,'data-full-world'));
delete context.GameMapExtent;
invalidates('year',()=>context.view.game.year++);
invalidates('month',()=>context.view.game.month++);
invalidates('period/day',()=>context.view.game.day=11);
invalidates('ownership',()=>context.view.game.cities.b.owner='wu');assert(env.markup().includes('data-owner="wu"'));
invalidates('owner name',()=>context.view.catalog.factions[1].name='孫堅');assert(env.markup().includes('孫堅'));
invalidates('successor display with stable owner ID',()=>context.view.catalog.factions[1].display_name='孫策');assert(env.markup().includes('孫策'));assert(env.markup().includes('data-owner="wu"'));
invalidates('faction color',()=>context.view.catalog.map_presentation.colors.wu='#f0f');assert(env.markup().includes('fill="#f0f"'));
invalidates('historical name',()=>context.view.catalog.cities[1].name='新乙');assert(env.markup().includes('新乙'));
invalidates('same-array city replacement',()=>context.view.catalog.cities[1]={...context.view.catalog.cities[1],name:'新城'});
assert(env.markup().includes('新城'));
invalidates('ordinary district label',()=>context.view.catalog.map_names={b:'朔方'});
assert.match(env.markup(),/aria-label="朔方，孫策"/);
assert.equal(context.seatName('b'),'新城');
invalidates('district label removed',()=>delete context.view.catalog.map_names.b);
assert.match(env.markup(),/aria-label="新城，孫策"/);
invalidates('city positions',()=>context.view.catalog.cities[1].position=[210,220]);
invalidates('label layout',()=>context.view.catalog.city_label_offsets={b:[20,-20,'start']});
invalidates('selected city and its major label',()=>context.selectedCity='b');
invalidates('label mode',()=>context.cityLabels='none');assert(!env.markup().includes('data-city-label'));
invalidates('city scale',()=>context.view.catalog.city_profiles.a.tier='normal');
invalidates('language',()=>context.GameI18n.locale='ja');
invalidates('city action highlight',()=>context.mapAction={source:'a',kind:'depart',targets:['b']});assert(env.markup().includes('data-action-eligible="true"'));
const departureMap=elements.get('world-map');context.mapAction.selection={id:'b',state:'ready'};env.render();
assert.equal(elements.get('world-map'),departureMap,'A route reply retains the map and camera');
invalidates('action target change',()=>context.mapAction.targets=['a']);
invalidates('action cancellation',()=>context.mapAction=null);
invalidates('discovered sea route',()=>context.view.catalog.discovered_routes.push({id:'new',from:'a',to:'b',draw:[{mode:'sea',points:[[100,100],[200,200]]}]}));assert(env.markup().includes('data-discovered-route="new"'));
invalidates('route geometry in place',()=>context.view.catalog.discovered_routes[0].draw[0].points[1]=[220,220]);
invalidates('road geometry',()=>context.view.catalog.map_presentation.added_land_roads[0].new_branch[1]=[205,205]);
invalidates('active city set',()=>context.view.catalog.active_cities=['a']);assert(!env.markup().includes('data-city="b"'));
// Inactive historical nodes also exist in the native background. Restore only
// their original sprite pixels from the audited ground, below roads and cities.
invalidates('inactive native castle mask',()=>Object.assign(context.view.catalog.map_presentation,
 {inactive_castle_ids:['b'],inactive_castle_ground:'/assets/map-city-ground.png'}));
assert(env.markup().includes('data-inactive-city="b"'));
assert(env.markup().includes('href="/assets/map-city-ground.png"'));
assert(env.markup().indexOf('data-inactive-city="b"')<env.markup().indexOf('data-city="a"'));
assert(env.markup().includes('clip-path="url(#inactive-castle-b)"'));
invalidates('historical city reappears',()=>context.view.catalog.active_cities=['a','b']);
assert(!env.markup().includes('data-inactive-city="b"'));
invalidates('world/background',()=>context.view.catalog.world={...context.view.catalog.world,width:1400,background:'/next.png'});
assert.equal(context.mapCamera.zoom,1,'A changed world retains the existing reset-to-fit rule');
const preview={id:'preview-225',year:225,month:7,day:1,initial_owners:{a:'wu',b:'wei'},factions:context.view.catalog.factions,
 map_cities:context.view.catalog.cities,active_cities:['a','b'],city_names:{a:'早甲',b:'乙'},faction:'wu',focus:'a',world:context.view.catalog.world};
invalidates('preview board',()=>context.setupPreview=preview);
assert.match(env.markup(),/aria-label="早甲，孫策"/);
assert.match(env.markup(),/<option value="a"[^>]*>早甲 · 孫策<\/option>/);
assert(!env.markup().includes('後甲'));
invalidates('preview selected faction',()=>preview.faction='wei');assert(env.markup().includes('preview-owned'));
invalidates('preview date',()=>preview.month=8);
invalidates('return from preview',()=>context.setupPreview=null);
// The stage can be replaced by battle or an error screen. A signature alone
// must never cause a detached map to be reused, or skip navigation reattach.
const key=GameMapRenderCache.key({a:1}),first={},second={};GameMapRenderCache.remember(first,key);
assert(GameMapRenderCache.matches(first,key));assert(!GameMapRenderCache.matches(second,key));assert(!GameMapRenderCache.matches(null,key));
env.stage.innerHTML='<section id="battle"></section>';env.render();assert(elements.get('world-map'));
context.mapNavigation=null;const prior=elements.get('world-map');env.render();assert.notEqual(elements.get('world-map'),prior);
const legacy=environment();delete legacy.context.GameMapRenderCache;legacy.render();legacy.render();assert.equal(legacy.counts.writes,2,'A previously cached HTML shell without the optional module retains legacy map rendering');
// Every city footprint is cleared and repainted from the same canonical road
// geometry before sprites. Unopened cities keep their center junctions.
const roadBedEnv=environment(),roadView=roadBedEnv.context.view;
roadView.catalog.map_presentation.city_road_bed={schema:'tk2-city-road-bed-v1',ground:'/assets/map-city-ground.png',path:'M100 100L200 200'};
roadView.catalog.map_presentation.inactive_castle_ids=['b'];roadView.catalog.map_presentation.inactive_castle_ground='/assets/map-city-ground.png';
roadView.catalog.active_cities=['a'];const roadState=JSON.stringify(roadView.game);roadBedEnv.render();const bedMarkup=roadBedEnv.markup();
assert(bedMarkup.includes('data-city-road-bed'));assert(bedMarkup.includes('x="200" y="200" width="4" height="4"'),'The absent city remains a masked road junction');
assert(bedMarkup.includes('data-inactive-city="b"'));assert(!bedMarkup.includes('class="city-hit unowned'));
assert(bedMarkup.includes('d="M100 100L200 200"'));assert(bedMarkup.indexOf('data-city-road-bed')<bedMarkup.indexOf('class="city-hit'));
assert.equal(JSON.stringify(roadView.game),roadState);
// Modern raster already cleared former roads. Repainting those masks with
// unstyled hydrology creates cutouts along restyled coasts.
roadView.catalog.map_presentation.city_road_bed.repair_path='M245 245L260 260';
roadView.catalog.world={...roadView.catalog.world,background:'/assets/map-road-centers.png'};
roadBedEnv.render();
const canonicalMask=roadBedEnv.markup().match(/<mask id="city-road-bed-mask"[^>]*>([\s\S]*?)<\/mask>/)[1];
assert(!canonicalMask.includes('M245 245L260 260'));
assert(!canonicalMask.includes('x="100" y="100"'));
assert(canonicalMask.includes('x="200" y="200" width="4" height="4"'));
// Shared reaches are independent of which endpoint lists them first. Keep
// truly different curves, even if they use the same two harbour endpoints.
const riverEnv=environment(),riverPoints=[[100,100],[150,130],[200,200]];
riverEnv.context.view.catalog.river_routes=[
 {id:'ab',from:'a',to:'b',draw:[{mode:'river',reach_id:'shared',points:riverPoints}]},
 {id:'ba',from:'b',to:'a',draw:[{mode:'river',reach_id:'shared',points:[...riverPoints].reverse()}]},
 {id:'other',from:'a',to:'b',draw:[{mode:'river',reach_id:'other',points:[[100,100],[170,120],[200,200]]}]}
];riverEnv.render();assert.equal((riverEnv.markup().match(/class="river-lane"/g)||[]).length,2);
assert.equal((riverEnv.markup().match(/data-river-reach="shared"/g)||[]).length,1);
// Scale filters are exact catalog tiers; selecting an ordinary or newly added
// city must not leak its label into the giant/large modes. Cycling is UI only.
const filtered=environment(),filteredView=filtered.context.view;
filteredView.catalog.cities.push({id:'c',name:'丙',position:[300,300]});
filteredView.catalog.active_cities.push('c');filteredView.catalog.added_city_ids=['c'];
filteredView.catalog.city_profiles.c={tier:'normal'};filtered.context.selectedCity='c';
const stateBefore=JSON.stringify(filteredView.game),labels=()=>[...filtered.markup().matchAll(/data-city-label="([^"]+)"/g)].map(match=>match[1]);
filtered.render();assert.deepEqual(labels(),['a','b','c']);
for(const[mode,expected,compact]of [['giant',['a'],'名：巨'],['large',['b'],'名：大'],['all',['a','b','c'],'名：全'],['none',[],'名：隐'],['major',['a','b','c'],'名：主']]){
 filtered.elements.get('map-labels').onclick();assert.equal(filtered.context.cityLabels,mode);assert.deepEqual(labels(),expected,mode);
 assert(filtered.markup().includes(`data-label-mode="${mode}"`));assert(filtered.markup().includes(compact));
}
filtered.context.setupPreview={id:'different-year',year:225,month:7,day:1,initial_owners:{a:'wei',b:'wu',c:'neutral'},factions:filteredView.catalog.factions,
 map_cities:filteredView.catalog.cities,active_cities:['a','b','c'],city_names:{a:'甲',b:'乙',c:'丙'},faction:'wu',focus:'c',
 city_profiles:{a:{tier:'normal'},b:{tier:'giant'},c:{tier:'large'}},added_city_ids:['a']};
filtered.context.cityLabels='giant';filtered.render();assert.deepEqual(labels(),['b'],'A different scenario uses its own scale metadata');
filtered.context.GameI18n.locale='ja';filtered.render();assert.deepEqual(labels(),['b']);assert.equal(filtered.context.cityLabels,'giant');
filtered.elements.get('map-labels').onclick();assert.deepEqual(labels(),['c']);
filtered.context.GameI18n.locale='zh-Hant';filtered.render();assert.deepEqual(labels(),['c']);
assert.equal(JSON.stringify(filteredView.game),stateBefore,'City label modes, preview and language changes never alter campaign state/RNG');

// Visibility adapts to the actual fitted SVG scale, independent of camera pan.
const namesEnv=environment(),namesCatalog=namesEnv.context.view.catalog;
const namePlan=namesEnv.context.mapNamePlan({active:namesCatalog.cities,world:namesCatalog.world,
 offsets:{},profiles:{},owners:{},focused:'a',capitals:new Set(),major:new Set(['a']),mode:'major'});
const overview=namePlan.settings(1,.27),local=namePlan.settings(3,.81);
assert.equal(overview.key,namePlan.settings(1,.27).key);
assert(overview.size*.27>=11);
assert.doesNotMatch(namePlan.markup(overview),/data-city-label="b"/);
assert.match(namePlan.markup(local),/data-city-label="b"/);
assert.equal(namePlan.settings(1.5625,.38).level,1);
assert.equal(namePlan.settings(1.953125,.52).level,2);

const crowded=environment(),crowdedView=crowded.context.view;
crowdedView.catalog.cities[0].position=[106,44];
crowdedView.catalog.cities[1].position=[100,100];
crowdedView.catalog.city_label_offsets={a:[0,38,'middle']};
crowded.context.cityLabels='all';crowded.render();
assert.match(crowded.markup(),/x="106" y="82" text-anchor="middle" data-city-label="a"/);
assert.match(crowded.markup(),/x="100" y="138" text-anchor="middle" data-city-label="b"/,
 'A neighboring label already occupies the usual space above the city');
assert.match(crowded.markup(),/class="city-hit-area" x="85" y="23" width="42" height="42"/);
assert.match(crowded.markup(),/class="city-outline" x="86" y="33" width="40" height="30"/);
const observing=environment();
observing.context.view.game.player='observer';
observing.render();
const picker={value:'wei',options:[{value:'wei'},{value:'wu'}]};
observing.elements.set('observer-faction',picker);
observing.context.view.game.cities.b.owner='wu';
observing.cities().find(city=>city.dataset.city==='b').onclick({detail:1});
assert.equal(observing.context.selectedCity,'b');
assert.equal(picker.value,'wu');
observing.context.pickObservedFaction(null,'neutral');
assert.equal(picker.value,'wu');
assert.equal(observing.context.view.game.player,'observer');
assert.equal(observing.counts.observer,1);
assert.equal(observing.counts.city,0,'Observation selects cities without opening faction orders');
assert.deepEqual(observing.counts.information,['b']);
console.log('map render cache: same-scene SVG/control/focus/navigation reuse, current-snapshot handlers, full visual invalidation, new routes and battle/stage recovery passed');

// Freeze the visible order and exact bounds of the pre-index layout, including
// negative positions, labels spanning several strips and a second zoom level.
{
 const layoutSource=source.slice(source.indexOf('function layoutCityLabels('),source.indexOf('// The permanent network'));
 const layout=vm.runInNewContext(layoutSource+';layoutCityLabels',{
  GameI18n:{t:name=>name},cityPoint:city=>[city.x,city.y]
 });
 const cities=Array.from({length:60},(_,id)=>({id,x:-128+64*(id%10),y:40+Math.floor(id/10)*92}));
 const world={x:-230,y:-65,width:860,height:680};
 const city=[{id:0,x:100,y:100}];
 const baseline=layout(city,{},world,()=>'江陵 -12,962')[0];
 const [left,top,right,bottom]=baseline.bounds;
 assert.equal(right-left,100,'signed numeric suffix uses half-width glyphs');
 const dock=[(left+right)/2,(top+bottom)/2];
 const [a,b,c,d]=layout(city,{},world,()=>'江陵 -12,962',undefined,{wharves:[{position:dock}]})[0].bounds;
 assert(a>=dock[0]+12||c<=dock[0]-12||b>=dock[1]+12||d<=dock[1]-12,'grain amount must clear the wharf target');
 const results=[];
 for(const size of [12,16,24,44])for(const sparse of [false,true]){
  const labels=layout(cities,{},world,id=>id%5?'南郡':'安東都護府邊塞據點',
   c=>c.id%13!==1,{size,sparse,priority:c=>c.id%7});
  results.push(labels.map(l=>[l.city.id,l.anchor,l.x,l.y,l.bounds]));
 }
 const digest=require('node:crypto').createHash('sha256').update(JSON.stringify(results)).digest('hex');
 assert.equal(digest,'5e4349c36e07fc10f71d67c860df5de0f62e3e303a16a339fbeba52e1f85b394','label placement changed across strip boundaries');
}

// Real Map 2.6 layer. No intermediate city lists or scans on camera updates.
{
 const check=environment(),land=require('../game/map-landscape.js');
 const {context,counts}=check;
 let calls=0,reads=0,draws=0;
 context.GameMapLandscape={...land,project(...args){calls++;return land.project(...args);},
  paint(...args){draws++;return land.paint(...args);}};
 const weather={cities:{a:{climate_region_id:'north'},b:{climate_region_id:'south'}},
  regions:{north:{severity:1,depth:4,depth_limit:30},south:{severity:0,depth:0}}};
 context.mapMode='custom'; // Keep camera mode constant when isolating a weather-only update.
 context.weatherLayerVisible=true;
 context.cityTypeLabel=()=>land.tierName('outpost',false);
 context.view.catalog.weather=weather;
 const position=context.cityPoint;
 context.cityPoint=c=>{reads++;return position(c);};
 const saved=JSON.stringify(context.view.game);
 check.render();
 assert.match(check.markup(),/data-season="winter"/);
 assert.match(check.markup(),/data-footprint="a" data-depth="4"/);
 assert.doesNotMatch(check.markup(),/data-footprint="b"/);
 const first=reads;
 context.mapNavigation.zoomBy(1.25);context.mapNavigation.focus(150,170,2);
 assert.equal(reads,first);assert.equal(calls,1);
 weather.regions.north.snowpack_risk=9000;
 check.render();assert.equal(counts.writes,1);assert.equal(draws,1);
 weather.regions.north.depth=11;
 check.render();assert.equal(counts.writes,2);assert.equal(draws,2);
 assert.match(check.markup(),/data-footprint="a" data-depth="11"/);
 weather.regions.north={depth:0,severity:0};
 check.render();assert.equal(counts.writes,3);
 assert.doesNotMatch(check.markup(),/data-footprint=/);
 assert.equal(JSON.stringify(context.view.game),saved);
 context.view.game.month=3;
 check.render();assert.match(check.markup(),/data-season="spring"/);
 assert.equal(calls,5);assert.equal(draws,4);
 assert.match(check.markup(),/data-tier="giant"[^>]*><use class="fort-walls" href="#fort-giant"/);
 for(const [profile,icon] of [[{tier:'normal'},'normal'],[{tier:'large'},'large'],
   [{tier:'normal',kind:'frontier_outpost'},'outpost'],[{tier:'giant'},'giant']]){
  context.view.catalog.city_profiles.a=profile;
  const before=counts.writes;
  check.render();check.render();
  assert.equal(counts.writes,before+1);
  const city=check.markup().split('data-city="a"')[1].split('class="city-hit-area"')[0];
  assert(city.includes('data-tier="'+icon+'"'));
  assert(city.includes('href="#fort-'+icon+'"'));
 }
 const start=counts.writes;
 context.view.catalog.factions[0].captain='曹操';
 check.render();check.render();
 assert.equal(counts.writes,start+1);
 assert.match(check.markup(),/class="banner-mark" x="100" y="100"[^>]*>曹<\/text>/);
 context.view.catalog.factions[0].captain='司馬懿';
 check.render();check.render();
 assert.equal(counts.writes,start+2);
 assert.match(check.markup(),/class="banner-mark" x="100" y="100"[^>]*>司<\/text>/);
 assert.equal(land.insignia('<script>'),'');
 context.view.game.cities.a.owner='neutral';
 context.view.catalog.cities[0].settlement_site=true;
 check.render();
 assert.match(check.markup(),/data-tier="site"/);
 const old=counts.writes;
 context.view.catalog.cities[0].settlement_site=false;
 check.render();
 assert.equal(counts.writes,old+1);
 assert.doesNotMatch(check.markup(),/data-tier="site"/);
 console.log('Map 2.6: camera reuse, same-turn snow change, thaw and season invalidation passed');
}
{
 let d='M0 0L8 0',visits=0;
 const path={getAttribute:()=>d,getTotalLength:()=>{visits++;return 8;},getPointAtLength:x=>({x,y:visits})};
 assert.deepEqual(GameMapRenderCache.midpoint(path),{x:4,y:1});
 assert.deepEqual(GameMapRenderCache.midpoint({...path}),{x:4,y:1});
 d='M8 8L0 8';
 assert.deepEqual(GameMapRenderCache.midpoint(path),{x:4,y:2});
 assert.equal(visits,2);
}
