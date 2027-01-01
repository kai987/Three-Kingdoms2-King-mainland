'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const host=global.window={};
const {detail,castles}=require('../game/map-landscape.js');
delete global.window;
// All four tiers share only the original wall art and its loading fallback.
assert.doesNotMatch(castles,/fort-ground|fort-foot|shore-brushes|map-riparian/);
for(const kind of ['normal','large','giant','outpost']){
 const group=castles.split('<g id="fort-'+kind+'">')[1].split('</g>')[0];
 assert.equal((group.match(/<image /g)||[]).length,1);
 assert(group.includes('map-fort-'+kind+'.webp'));
 assert.doesNotMatch(group,/<ellipse|<use |<filter/);
}
const receipt=require('../game/map-source/extent.json');
assert.deepEqual(receipt.stats.masterPixels,[1872*8,1800*8]);
assert.deepEqual(receipt.stats.pixels,[1872*3,1800*3]);
for(const [projection,n,w,h] of [['eqc',6,312,300],['laea',4,338,256]]){
 let reads=0,writes=0;
 const layer={children:[],toggleAttribute(k,v){this[k]=v},get firstChild(){return this.children[0]},
  replaceChildren(){this.children=[];writes++},append(el){el.parentNode=this;this.children.push(el);writes++}};
 const ships={firstChild:null,set innerHTML(s){this.firstChild=s}};
 const air={transform:'scale(0)',getAttribute(k){return this[k]},setAttribute(k,v){this[k]=v;writes++}};
 const box={x:0,y:0,width:w,height:h};
 const svg={viewBox:{baseVal:box},dataset:{projection},
  querySelector:s=>s==='#map-detail'?layer:s==='#map-horizon'?air:ships,
  querySelectorAll:()=>{reads++;return [24,24,79,130,192,240].map((x,i)=>({
   classList:{contains:name=>(i===2||i===5)&&name==='coastal-lane'},
   getTotalLength:()=>i===3?19:50,getPointAtLength:s=>({x:i===5&&s>26.5?x-1:x,y:48})}))},
  ownerDocument:{createElementNS:()=>({dataset:{},setAttribute(k,v){this[k]=v},addEventListener(type,fn){this[type]=fn},remove(){this.parentNode=null;layer.children.splice(layer.children.indexOf(this),1);writes++}})}};
 for(let row=0;row<n;row++)for(let col=0;col<n;col++){
  box.x=col*w;box.y=row*h;
  detail(svg,8);
  assert.equal(layer.children.length,1);
  assert.equal(air.transform,`translate(${box.x} ${box.y}) scale(${w} ${h*.35})`);
  const tile=layer.firstChild;
  const path='assets/map-detail/'+projection+'-'+col+'-'+row+'.webp';
  assert.equal(tile.href,'/'+path);
  assert.deepEqual([tile.x,tile.y,tile.width,tile.height],[box.x-.125,box.y-.125,w+.25,h+.25]);
  const bytes=fs.readFileSync(__dirname+'/../game/'+path);
  assert.equal(require('node:crypto').createHash('sha256').update(bytes).digest('hex'),receipt.outputs[path]);
  assert(bytes.length<4*1024*1024);
  assert.equal(bytes.toString('ascii',12,16),'VP8X');
  assert.deepEqual([bytes.readUIntLE(24,3)+1,bytes.readUIntLE(27,3)+1],[w*8+2,h*8+2]);
  const before=writes;
  let scans=0;
  const key=tile.dataset.tile;
  Object.defineProperty(tile.dataset,'tile',{configurable:true,get(){scans++;return key;}});
  detail(svg,9);
  assert.equal(scans,0,'No tile enumeration inside the unchanged window');
  assert.equal(writes,before);
  assert.equal(layer.firstChild,tile);
 }
 assert.equal(reads,1);
 assert.match(ships.firstChild,/translate\(24 48\)/);
 assert.match(ships.firstChild,/href="#merchant-river" data-vessel="river" transform="translate\(24 48\)/);
 assert.match(ships.firstChild,/href="#merchant-sea" data-vessel="sea" transform="translate\(79 48\)/);
 assert.deepEqual(Array.from(ships.firstChild.matchAll(/href="#([\w-]+)" data-vessel="\w+" transform="translate\(([^)]+)\) scale\(([^)]+)\)"/g),m=>m.slice(1)),[
  ['merchant-river','24 48','3.6 3.6'],['merchant-sea','79 48','6 6'],
  ['guard-river','192 48','4.65 4.65'],['guard-sea','240 48','-7.8 7.8']
 ]);
 assert.equal(ships.firstChild.match(/data-vessel=/g).length,4);
 const failed=layer.firstChild;
 failed.error();
 assert.match(failed.href,/\.webp\?retry=1$/);
 failed.error();
 assert.equal(layer.children.length,0);
 detail(svg,8);
 assert.doesNotMatch(layer.firstChild.href,/retry/);
 box.x=w/2;box.y=h/2;
 detail(svg,7);
 assert.equal(layer.children.length,4);
 detail(svg,1);
 assert.equal(air.transform,'scale(0)');
 assert.equal(layer.children.length,0);
 assert.equal(reads,1);
 if(projection==='eqc'){
  Object.assign(box,{x:0,y:0,width:78,height:75});
  Object.assign(svg.dataset,{gis:'426',zoom:'24'});
  detail(svg,14);
  assert.equal(layer.children.length,1);
  assert.match(layer.firstChild.href,/map-426\/eqc-0-0.webp/);
  for(const [folder,months] of [['winter/',[12,1,2]],['spring/',[3,4,5]],['summer/',[6,7,8]],['',[9,10,11]]]){
   const previous=layer.firstChild;
   let first;
   for(const month of months){
    svg.dataset.mapMonth=String(month);
    detail(svg,14);
    assert.equal(layer.children.length,1);
    assert.equal(layer.firstChild.href,'/assets/map-426/'+folder+'eqc-0-0.webp');
    assert.notEqual(layer.firstChild,previous);
    if(first)assert.equal(layer.firstChild,first);
    first=layer.firstChild;
   }
  }
  const native=layer.firstChild;
  const contract=require('../gis/map-contract.json');
  assert.equal(contract.maxZoomPercent,3200);
  const {tilePixelsPerUnit,overviewPixelsPerUnit,upgradeRatio,returnRatio}=contract.terrain;
  assert.deepEqual(tilePixelsPerUnit,[4,6,8,12,16]);
  assert.deepEqual(overviewPixelsPerUnit,[.5,1,2,3]);
  let pending,hold=false;
  let base={after(node){pending=node},remove(){if(base===this)base=pending;pending=null},cloneNode(){return {...this,href:undefined,error:undefined}},replaceWith(node){base=node},
   dataset:{atlas:'/app/assets/map-426/winter/expanded.webp?v=abc'},
   setAttribute(k,v){this[k]=v;if(!hold&&k==='href')this.load?.()},addEventListener(k,fn){this[k]=fn}};
  const select=svg.querySelector;
  svg.querySelector=s=>s.includes('[data-atlas]')?base:select(s);
  for(const zoom of ['32','24','20','12','8']){
   svg.dataset.zoom=zoom;
   detail(svg,18);
   assert.equal(layer.firstChild,native,'native detail at the measured density');
  }
  box.width=1500;box.height=1100;
  for(const [density,folder] of [[.25,'atlas1/'],[.9,'atlas2/'],[1.7,'atlas4/'],[2.4,'']]){
   detail(svg,density);
   assert.equal(layer.children.length,0);
   assert.equal(base.href,'/app/assets/map-426/'+folder+'winter/expanded.webp?v=abc');
  }
  hold=true;
  const previous=base;
  detail(svg,.4);
  const stale=pending;
  assert.equal(base,previous,'keep the working plate while downloading a new one');
  detail(svg,2.4);
  stale.load();
  assert.equal(base,previous,'a reversed request cannot win a late load');
  detail(svg,.4);
  pending.error();
  assert.equal(base,previous,'a failed upgrade keeps the last displayed plate');
  hold=false;
  detail(svg,1);detail(svg,1.7);
  const held=base;
  detail(svg,1);detail(svg,1.7);
  assert.equal(base,held,'reuse the last small SVG image on reversal');
  // At most 12 x 7 cells on the expanded map. A pan changes tile IDs
  // but must never trigger the full overview. Core keeps its lower bound.
  assert.equal(contract.terrain.expandedWindowMaxTiles,84);
  assert.equal(contract.terrain.smallWindowMaxTiles,64);
  box.width=1600;box.height=820;
  detail(svg,2.4);assert.equal(layer.children.length,0);
  svg.dataset.rim='510';
  detail(svg,2.4);assert.ok(layer.children.length>0);
  const windowBase=base;
  box.x=100;detail(svg,2.4);assert.equal(base,windowBase);
  assert.ok(layer.children.length>0);
  host.GameMapLayers={terrainDensity:()=>2.5};
  detail(svg,3.9);assert.equal(layer['data-direct'],true);
  assert.equal(base,windowBase);
  host.GameMapLayers.terrainDensity=()=>contract.terrain.directBelowPixelsPerUnit;
  detail(svg,3.9);assert.equal(layer['data-direct'],false);
  delete host.GameMapLayers;
  box.width=1750;detail(svg,2.4);assert.equal(layer.children.length,0);
  delete svg.dataset.rim;
  box.x=0;box.width=78;box.height=75;
  detail(svg,2.4);
  assert.equal(layer.firstChild.href,'/assets/map-426/d4/eqc-0-0.webp');
  detail(svg,2);
  const dirs=['d4/','d6/','mid/','d12/',''];
  for(const [i,level] of tilePixelsPerUnit.entries()){
   const prior=tilePixelsPerUnit[i-1]||2;
   const boundary=prior*upgradeRatio;
   detail(svg,boundary);
   const lower=layer.firstChild;
   detail(svg,boundary+.001);
   const tile=layer.firstChild,pad=1/level;
   assert.notEqual(tile,lower);
   assert.equal(tile.href,'/assets/map-426/'+dirs[i]+'eqc-0-0.webp');
   assert.deepEqual([tile.x,tile.y,tile.width,tile.height],[-pad,-pad,156+2*pad,150+2*pad]);
   detail(svg,prior*(upgradeRatio+returnRatio)/2);
   assert.equal(layer.firstChild,tile,'retain the tile in the narrow return band');
   detail(svg,prior*returnRatio);
   assert.notEqual(layer.firstChild,tile);
   detail(svg,level);
  }
  svg.dataset.zoom='32';
  for(const [pixels,folder] of [[8.725,'mid/'],[13.55,'d12/'],[18.07,'']]){
   detail(svg,pixels);
   assert.equal(layer.firstChild.href,'/assets/map-426/'+folder+'eqc-0-0.webp');
  }
  for(const [folder,month] of [['winter/',1],['spring/',4],['summer/',7],['',10]]){
   svg.dataset.mapMonth=String(month);
   for(const [i,pixels] of tilePixelsPerUnit.entries()){
    detail(svg,pixels);
    assert.equal(layer.children.length,1);
    assert.equal(layer.firstChild.href,'/assets/map-426/'+dirs[i]+folder+'eqc-0-0.webp');
   }
  }
  detail(svg,8);
  const failedMid=layer.firstChild;
  failedMid.error();
  assert.match(failedMid.href,/retry=1/);
  svg.dataset.zoom='32';
  detail(svg,18);
  assert.equal(layer.firstChild.href,native.href);
  assert.equal(layer.children.length,1);
  detail(svg,.4);base.error();
  assert.equal(base.href,base.dataset.atlas,'a missing preview falls back to the original');

  // An inward sequence may skip one intermediate image at the focus.
  // Direct jumps, data saver and moves to another season stay literal.
  function focus(zoom,cx=78){
   svg.dataset.zoom=String(zoom);
   const width=600/zoom,height=400/zoom;
   Object.assign(box,{x:cx-width/2,y:75-height/2,width,height});
   detail(svg,zoom/2);
   assert.equal(layer.children.length,1);
   return layer.firstChild;
  }
  assert.match(focus(10).href,/\/d6\//);
  detail(svg,.4);
  focus(6);focus(8);
  const promoted=focus(10);
  assert.match(promoted.href,/\/mid\//);
  assert.equal(promoted.width,156+2/8);
  assert.equal(focus(14),promoted);
  focus(16);
  const high=focus(20);
  assert.equal(high.href,native.href);
  assert.equal(focus(28),high);
  svg.dataset.mapMonth='1';
  assert.match(focus(20).href,/\/d12\/winter\//);
  host.navigator={connection:{saveData:true}};
  focus(6);focus(8);
  assert.match(focus(10).href,/\/d6\/winter\//);
  delete host.navigator;
  focus(6);focus(8);
  assert.match(focus(10,234).href,/\/d6\/winter\//);
 }
 console.log(projection,n*n,'verified tiles, one shipping pass, no repeated writes, four-way seam and zoom-out passed');
}

// Dredging a mapped river must not replace it with an opaque trench.
// Works still open by the historical schedule and retain their route path.
const canals=require('../game/map-canals.js');
globalThis.GameMapRegistration={path:x=>x};
for(const [id,w] of Object.entries(GameCanalData)){
 const [from,to]=w.route.split(':');
 const canal=w.course.length?id.slice('historical_canal_'.length):null;
 const routes=[{mode:'river',canal,from,to,draw:[{mode:'river',points:'M0 0L12 8'}]}];
 const render=([year,month])=>canals.layer(routes,{year,month},p=>p);
 assert.doesNotMatch(render([180,1]),/data-work-channel/);
 assert.match(render(w.start),/class="excavation"/);
 const built=render(w.opens);
 assert(built.includes('d="M0 0L12 8" data-work-channel="'+id+'"'));
 assert(built.includes('class="'+(canal?'canal-bed':'canal-dredged')+'"'));
 assert.equal(built.includes('class="canal-bank"'),!!canal);
}
console.log('canal stages',Object.keys(GameCanalData).length);
