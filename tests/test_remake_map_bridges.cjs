'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {findWaterRuns,bridgePath}=require('../game/build_map_bridges.cjs');
const sample=(start,end,step=.5)=>Array.from({length:41},(_,i)=>({x:i*step,y:8,water:i*step>=start&&i*step<=end}));
const source=sample(7,11),snapshot=JSON.stringify(source),run=findWaterRuns(source);
assert.equal(run.length,1);assert.equal(run[0].water_length,4.5);assert.deepEqual(run[0].points[0],[5.5,8]);assert.deepEqual(run[0].points.at(-1),[12.5,8]);
assert.equal(bridgePath(run[0].points),'M5.5 8L12.5 8');assert.equal(JSON.stringify(source),snapshot);
assert.deepEqual(findWaterRuns(sample(0,11)),[],'A path starting at a harbour does not bridge the sea');
assert.deepEqual(findWaterRuns(sample(7,20)),[],'A path ending at a harbour does not bridge the sea');
assert.deepEqual(findWaterRuns(sample(7,7)),[],'One isolated blue sample is not a river crossing');
const two=sample(3,6);two.forEach(p=>{p.water ||= p.x>=13&&p.x<=16;});assert.equal(findWaterRuns(two).length,2);
const curve=source.map(p=>({...p,y:p.x*p.x/100}));const curved=findWaterRuns(curve)[0];
assert(bridgePath(curved.points).split('L').length>2,'A bridge follows its actual curved road across water');

const app=fs.readFileSync(require.resolve('../game/app.js'),'utf8');
const context={view:{catalog:{map_presentation:{road_bridges:{baked:['b1'],bridges:{b1:{d:'M1 2L4 5'},b2:{d:'M6 7L8 9'}},by_path:{LAND:['b1','b2'],SEA:['b2']},style:[{stroke:'#51371e',width:5.4},{stroke:'#e9bf7a',width:2.8}]}}}},escapeHtml:String};
vm.createContext(context);const start=app.indexOf('function mapBridgeLayer('),end=app.indexOf('const mapAccessKey=',start);vm.runInContext(app.slice(start,end),context);
let html=context.mapBridgeLayer(['<path class="road-underlay" d="LAND"/><path class="road-line" d="LAND"/>','<path class="road-underlay" d="LAND"/>']);
assert.equal((html.match(/data-river-bridge="b1"/g)||[]).length,1,'A shared baked/dynamic bridge draws once');
assert.equal((html.match(/data-river-bridge="b2"/g)||[]).length,1);assert(html.includes('stroke="#51371e" stroke-width="5.4"'));assert(html.includes('stroke="#e9bf7a" stroke-width="2.8"'));
assert(!context.mapBridgeLayer(['<path class="coastal-lane" d="SEA"/>']).includes('data-river-bridge="b2"'),'Sea-lane geometry never requests a bridge');
assert(!context.mapBridgeLayer(['<path class="river-lane" d="SEA"/>']).includes('data-river-bridge="b2"'),'Sailing along an inland river never requests a bridge');
assert(!context.mapBridgeLayer([]).includes('data-river-bridge="b2"'),'An inactive dynamic road does not show its bridge');
// Full-world approaches use the same deck in the printed atlas and campaign projection.
const route={id:'saro:gaya:land'};
context.GameLandChart={bridges:{[route.id]:[[[26,60],[52,90]]]}};
context.GameMapExtent={active:true,equalArea:(x,y)=>[x,y]};
html=context.mapBridgeLayer([],[],[route,route]);
assert.equal((html.match(/data-river-bridge="world-saro:gaya:land-0"/g)||[]).length,1);
assert(html.includes('d="M26 60L52 90"'));
context.GameMapExtent.active=false;
assert(context.mapBridgeLayer([],[],[route]).includes('d="M73 48L74 47"'));
assert(!context.mapBridgeLayer([],[],[]).includes('world-saro:gaya:land-0'));
context.view.catalog.map_presentation={};assert.equal(context.mapBridgeLayer([]),'','Absent optional metadata retains legacy display');
const scene=app.slice(app.indexOf('<svg id="world-map"')).split('</svg>')[0];
const order=['${regionalRoads}','${navigableSeas}','${navigableRivers}','${bridges}','${epicentres.contours}',
 'id="disaster-flows"','${marchRoutes}','${castles}','${epicentres.marks}','${labels}','id="disaster-marks"','${roadLayers.signs}'];
assert(order.every((part,i)=>scene.includes(part)&&(!i||scene.indexOf(part)>scene.indexOf(order[i-1]))),
 'Bridges remain under contours, previews and castle sprites. Incident badges stay below the road signs.');
const metadata=require('node:path').resolve(__dirname,'../game/assets/map-bridges.json');
if(fs.existsSync(metadata)){
 const data=JSON.parse(fs.readFileSync(metadata));assert.equal(data.schema,'tk2-map-bridges-v1');assert.deepEqual(data.world,[0,0,1352,1024]);
 for(const id of data.baked)assert(data.bridges[id]);for(const ids of Object.values(data.by_path))for(const id of ids)assert(data.bridges[id]);
 assert(data.audit.route_bridges['bajun:zangke']?.length>0,'Zangke–Jiangzhou river crossing has a bridge');
 assert(data.audit.route_bridges['fuling:zangke']?.length>0,'Zangke–Fuling river crossing has a bridge');
 assert(data.audit.route_bridges['changsha:jiangxia']?.length>0,'Jiangxia–Changsha land crossing has a bridge');
 const crossings=data.audit.route_bridges;
 assert.equal(crossings['anding:shuofang']?.length,1,'Anding–Shuofang crosses the Yellow River once');
 for(const road of ['shuofang:wuyuan','wuyuan:yunzhong'])
  assert.deepEqual(crossings[road],[],'The northern frontier road stays out of the river');
 const northern=crossings['yanmen:yunzhong'].map(id=>data.bridges[id].center);
 assert.equal(northern.length,2,'Yunzhong–Yanmen crosses the Dahei and upper Fen once each');
 for(const [name,x,y] of [['Dahei',674,73],['Fen',693,111]]){
  assert.equal(northern.filter(([u,v])=>Math.hypot(u-x,v-y)<3).length,1,name);
 }
 assert(data.audit.baked_bridges>0);assert(data.audit.dynamic_bridge_paths>0);
}
console.log('map bridges: exact water runs/banks, curved paths, harbour exclusions, shared crossings, native bridge style, active land roads and castles above bridges passed');
