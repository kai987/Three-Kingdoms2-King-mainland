'use strict';
const assert=require('node:assert/strict');
const {prepareRoads,castles,miniature}=require('../game/map-landscape.js');
for(const file of ['map-registration','map-geography','project-map'])require('../game/'+file+'.js');
const {markers}=globalThis.GameMapRegistration;
const cities=[{id:'a',xy:[0,0]},{id:'b',xy:[18,1]},{id:'c',xy:[150,1]}];
const profiles={a:{tier:'large'},b:{tier:'large'},c:{tier:'large'}};
let reads=0;
const fit=active=>markers(active,c=>{reads++;return c.xy},profiles);
const {spacing}=fit(cities);
assert.equal(reads,3);
assert.equal(spacing.get('a'),spacing.get('b'));
assert(miniature('large',spacing.get('a'))<miniature('large',spacing.get('c')));
assert.equal(fit([cities[0]]).spacing.get('a'),spacing.get('c'));
assert.equal(reads,4);
assert.deepEqual(cities.map(c=>c.xy),[[0,0],[18,1],[150,1]]);
assert.doesNotMatch(castles,/class="fort-art" transform=/);
const {wallFit}=require('../game/map-landscape.js');
for(const tier of ['normal','large','giant']){
 assert(wallFit(tier,spacing.get('a'))<wallFit(tier,spacing.get('c')));
 assert(wallFit(tier,1.09)<=1);
}
assert(wallFit('normal')<wallFit('large')&&wallFit('large')<wallFit('giant'));
assert.equal(wallFit('outpost',.73),1);

function ink(paths,bridges=[]){
 let scans=0,writes=0;
 const nodes=paths.map(d=>{
  const node={getAttribute:()=>d,style:{setProperty(k,v){assert.equal(k,'--trail');node.curve=v;writes++}},
   setAttribute(k){assert.equal(k,'data-trail')}};
  return node;
 });
 const svg={querySelectorAll(k){
  scans++;
  return k.includes('bridge')?bridges.map(d=>({getAttribute:()=>d})):nodes;
 }};
 prepareRoads(svg);prepareRoads(svg);
 assert.equal(scans,2); // One road index and one bridge index per SVG.
 assert.equal(writes,paths.length);
 assert.deepEqual(nodes.map(n=>n.getAttribute('d')),paths);
 return nodes.map(n=>n.curve.slice(6,-2));
}
const main='M0 0L20 0L20 20',back='M20 20L20 0L0 0';
const [curve,same]=ink([main,main]);
assert.equal(curve,same);
assert(curve.startsWith('M0 0Q')&&curve.endsWith('20 20'));
const pairs=d=>[...d.matchAll(/(-?[\d.]+) (-?[\d.]+)/g)].map(m=>m.slice(1).map(Number));
assert.deepEqual(pairs(curve),pairs(ink([back])[0]).reverse());
assert(pairs(curve).some(([x,y])=>x<16&&Math.abs(y)>.2));
const [fork]=ink([main,'M20 0L37 2']);
assert(fork.includes('20 0Q'));
const [cross]=ink(['M0 0L26 0'],['M10 0L13 0L16 0']);
assert(pairs(cross).some(([x,y])=>x===13&&y===0));
assert.equal(ink(['M0 0L1 1M4 4L5 5'])[0],'M0 0L1 1M4 4L5 5');
console.log('Map 3.2: stable reverse curves, fork and bridge anchors, one scan per layer, density and gate orientation passed');
