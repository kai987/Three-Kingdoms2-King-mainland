// Exercise routes that are dormant at every opening. No campaign is changed.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
global.window=globalThis;
for(const name of ['map-registration','map-geography','map-geo-bridges','land-chart','world-chart','project-map','map-extent','map-road-field','map-road-fit','map-bridge-banks','map-bridge-fit'])
 require('../../../game/'+name+'.js');
const {prepareRoads}=require('../../../game/map-landscape.js');
const base='build/m313/',catalog=JSON.parse(fs.readFileSync(base+'paths.json'));
const seen=new Set(fs.readdirSync(base+'before').filter(f=>f.endsWith('.json')).flatMap(f=>JSON.parse(fs.readFileSync(base+'before/'+f)).ids));
const missing=Object.keys(catalog).filter(k=>!seen.has(k));
const stroke=p=>'M'+p.map(q=>q.join(' ')).join('L');
const sites=new Map(),routes=[];
for(const id of missing){
 const key=id.startsWith('world-')?id.slice(6,id.lastIndexOf('-')):id;
 if(sites.has(key))continue;
 const outer=GameLandChart.frontier[key+'/0'];
 let path,ids;
 if(outer){
  path=stroke(outer);ids=missing.filter(n=>n.startsWith('world-'+key+'-'));
 }else [path,ids]=Object.entries(GameMapGeoBridges.by_path).find(([d,ids])=>ids.includes(id));
 sites.set(key,ids);
 const d=GameMapExtent.convert(path);
 const spans=ids.map(k=>stroke(catalog[k]));
 const road={d,getAttribute(){return this.d},setAttribute(k,v){if(k==='d')this.d=v},style:{setProperty(k,v){this.stroke=v.slice(6,-2)}}};
 const layer={ownerDocument:{createElementNS(){return {children:[],setAttribute(k,v){this[k]=v},append(node){this.children.push(node)}}}},
  append(group){this[group.class]=group.children[0].d},setAttribute(){}};
 const svg={dataset:{projection:'eqc'},querySelector(){return layer},querySelectorAll(k){
  return k.includes('bridge')?spans.map(line=>({getAttribute:()=>line})):[road];
 }};
 prepareRoads(svg,true);
 assert.equal(d,road.d);
 assert(road.style.stroke.startsWith(d.split('L')[0]));
 assert(road.style.stroke.endsWith(d.split('L').at(-1)));
 routes.push({key,ids,d,stroke:road.style.stroke,atlas:layer['bridge-roads'],close:layer['bridge-trails']});
 console.log(key,ids.length,'registered, decks',layer['bridge-roads'].split('M').length-1,layer['bridge-trails'].split('M').length-1);
}
assert.deepEqual(missing.filter(id=>!routes.some(r=>r.ids.includes(id))),[]);
fs.writeFileSync(base+'reserve.json',JSON.stringify(routes));
