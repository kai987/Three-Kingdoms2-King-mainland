'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const {prepareRoads}=require('../game/map-landscape.js');
function scene(paths,{bridges=[],directed=-1}={}){
 let scans=0,paints=0;
 const groups=paths.map((d,i)=>{
  const group={dataset:i===directed?{oneway:'a-b'}:{},remove(){this.removed=true}};
  group.nodes=['bed','line'].map(()=>({
   parentNode:group,d,getAttribute(){return this.d},
   setAttribute(k,value){if(k==='d')this.d=value},
   style:{setProperty(k,v){assert.equal(k,'--trail');paints++;this.trail=v}}
  }));
  return group;
 });
 const svg={querySelectorAll(sel){
  scans++;
  return sel.includes('bridge')?bridges.map(d=>({getAttribute:()=>d})):groups.flatMap(g=>g.nodes);
 }};
 prepareRoads(svg,false);
 assert.equal(scans,2);
 assert.equal(paints,0);
 const visible=groups.filter(g=>!g.removed);
 const result=visible.map(({nodes:[a,b]})=>{assert.equal(a.d,b.d);return a.d});
 for(const local of [false,true,false,true])prepareRoads(svg,local);
 assert.equal(scans,2);
 assert.equal(paints,visible.length*2);
 for(const {nodes:[a,b]} of visible)assert.equal(a.style.trail,b.style.trail);
 return {result,curves:visible.map(g=>g.nodes[0].style.trail)};
}
const base='M0 0L40 0';
const duplicate='M40 0L20 0L10 0L0 0';
assert.deepEqual(scene([base,duplicate]).result,['M0 0L10 0L20 0L40 0']);
assert.deepEqual(scene([base,'M55 0L15 0L-10 0']).result,
 ['M0 0L15 0L40 0','M55 0L40 0M0 0L-10 0']);
assert.deepEqual(scene(['M0 0L0 0',base,'M0 0L8 0.7L23 -1L40 0']).result,[base]);
const branch='M0 0L12 1L20 1L30 19',reverse='M30 19L20 1L12 1L0 0';
const {result,curves}=scene([base,branch]);
const fork=result[0].split('L')[1];
assert(+fork.split(' ')[0]>=18);
assert.equal(result[1],'M'+fork+'L30 19');
assert(curves[0].includes(fork+'Q')&&curves[1].includes('M'+fork));
assert.deepEqual(scene(['M40 0L0 0',reverse]).result,['M40 0L'+fork+'L0 0','M30 19L'+fork]);
for(const other of ['M0 1L40 1','M20 -18L20 18','M0 0L20 15L40 0','M0 0L4 1L6 25']){
 assert.deepEqual(scene([base,other]).result,[base,other]);
}
assert.deepEqual(scene([base,branch],{directed:1}).result,[base,branch]);
assert.deepEqual(scene([base,branch],{bridges:['M4 0L7 0L11 0']}).result,[base,branch]);
const three=scene([base,'M12 0L12 15','M0 0L12 0L20 -7']);
assert.deepEqual(three.result,['M0 0L12 0L40 0','M12 0L12 15','M12 0L20 -7']);

// Project shared land strokes once per preview. Supply alternatives and
// waterways retain their own colour and arrows, and quotes stay untouched.
const source=fs.readFileSync(require.resolve('../game/app.js'),'utf8');
for(const file of ['map-registration','map-geography','project-map'])require('../game/'+file+'.js');
let calls=0;
const context={escapeHtml:String,GameMapRegistration:{
 path:d=>{calls++;return d},uniqueSegments:globalThis.GameMapRegistration.uniqueSegments
}};
vm.createContext(context);
vm.runInContext(source.slice(source.indexOf('function renderMapMarchRoutes('),source.indexOf('\n}',source.indexOf('function renderMapMarchRoutes('))+2),context);
const layer={querySelectorAll:()=>[]};
const land={from:'a',to:'b',route_id:'road',mode:'land',d:'M0 0L10 0L20 0'};
const split={...land,to:'c',d:'M10 10L10 0L0 0'};
const water={...land,mode:'river',d:'M10 0L0 0'};
const data={options:[{segments:[land,split,water,land]}],supplyDetour:{segments:[land]}};
const original=JSON.stringify(data);
context.renderMapMarchRoutes(data,layer);
assert.equal(calls,3);
assert.deepEqual([...layer.innerHTML.matchAll(/class="map-march-line" d="([^"]+)"/g)].map(m=>m[1]),
 [land.d,'M10 10L10 0',water.d,land.d]);
assert.equal(JSON.stringify(data),original);
console.log('Roads: partial and reverse overlaps, shared exits, crossings, bridges, alternate routes, zoom reuse and march projections passed');
