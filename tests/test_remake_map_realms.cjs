'use strict';
const assert=require('node:assert/strict');
const R=require('../game/map-realms.js');
const land={width:7,height:3,step:1,costs:Uint8Array.from([
 1,1,1,1,0,1,1,
 1,1,1,1,0,1,1,
 1,1,1,1,0,1,1
])};
const sites=[['a',0,1],['b',3,1],['c',6,1]];
const zones=R.partition(land,sites);
assert.deepEqual([...zones],[1,1,2,2,0,3,3,1,1,2,2,0,3,3,1,1,2,2,0,3,3]);
assert.equal(R.partition(land,sites.slice(0,2))[6],0,'No expansion to an unseeded island');
const cut={width:2,height:2,step:1,costs:[1,0,0,1]};
assert.deepEqual([...R.partition(cut,[['a',0,0]])],[1,0,0,0]);
const line={width:7,height:1,step:1,costs:[1,3,3,1,1,1,1]};
assert.equal(R.partition(line,[['a',0,0],['b',6,0]])[3],2,'River cost influences the divide');
const mesh=R.trace(land,zones,3);
assert.equal(mesh.edges.length,1);
assert.deepEqual(mesh.edges[0],{a:0,b:1,d:'M2 0V3'});
assert.deepEqual(R.borders(mesh.edges,['wu','wei','wu']),{internal:'M2 0V3',frontier:''});
assert.deepEqual(R.borders(mesh.edges,['wu','wu','wei']),{internal:'',frontier:''});
assert.deepEqual(R.borders(mesh.edges,['wu','neutral','wu']),{internal:'',frontier:'M2 0V3'});
assert.deepEqual(R.borders(mesh.edges,['neutral','neutral','wu']),{internal:'',frontier:''});

// A diagonal staircase should have a straight interior, with no change to
// the discrete partition. No independent traces on opposite sides of a seam.
const ramp=Uint8Array.from({length:100},(_,i)=>i%10<=Math.floor(i/10)?1:2);
const before=ramp.slice();
const smooth=R.trace({width:10,height:10,step:2,costs:ramp,atlas:true,exclusive:true},ramp,2);
assert.deepEqual(ramp,before);
assert.equal(smooth.edges.length,1);
const controls=[...smooth.edges[0].d.matchAll(/Q([.0-9]+) ([.0-9]+)/g)];
assert(controls.length>10);
for(const [,x,y] of controls.slice(2,-2))assert.equal(Number(x)-Number(y),1);
assert(smooth.paths.every(d=>d.endsWith('Z')&&d.includes('Q')));
const island=R.trace({width:10,height:10,step:2,costs:ramp,atlas:true,exclusive:true},
                     ramp.map(id=>id===2?0:id),1);
assert.equal(island.edges.length,0);
assert.match(island.paths[0],/Q/);

const packed={width:7,height:3,step:1,runs:btoa(String.fromCharCode(67,0,69,0,69,0,65))};
assert.deepEqual(R.unpack(packed),land);
const build=R.geography(packed);
const geometry=build(sites,land);
assert.equal(build(structuredClone(sites),land),geometry,'Same coordinates share the traced geometry');
assert.equal(build(structuredClone(sites),land).areas,geometry.areas);
// All four test cells have the same scale. Sea and river cells must add nothing.
const sample=(...values)=>R.geography({width:4,height:1,step:2,
 runs:btoa(String.fromCharCode(...values.map(v=>v*64)))})([['port',0,0]],{x:0,y:0,width:8,height:2}).areas.get('port');
assert.equal(sample(1,3,3,1),sample(1,2,0,0));
assert.ok(sample(1,1,1,1)>sample(1,3,3,1));
assert.equal(build(sites,{...land,width:8}),null);
assert.notEqual(build(sites.slice(1),land),geometry,'Founding or retiring a city invalidates geometry');
assert.equal(build(sites,land),geometry,'Returning to a previous survey reuses its mesh');
assert.notEqual(build([['a',0,0],...sites.slice(1)],land),geometry,'A moved seat must redraw the divide');
const city=(id,owner,...officers)=>({id,owner,roster:{officer_ids:officers}});
const game={player:'wu',cities:{a:city('a','wu'),b:city('b','wei'),c:city('c','wu',38),d:city('d','neutral')},
 extension:{leaders:{wu:38},travel:{marches:[]}}};
const catalog={factions:[{id:'wu',city:'a'},{id:'wei',city:'b'}],city_profiles:{a:{tier:'giant'}}};
assert.equal(R.headquarters(game,catalog).get('wu'),'a');
catalog.factions[0].city='b';
assert.equal(R.headquarters(game,catalog).get('wu'),'c');
game.extension.leaders.wu=42;
assert.equal(R.headquarters(game,catalog).get('wu'),'a');
catalog.facilities={headquarters:{wu:'c',wei:'b',neutral:'d'}};
assert.deepEqual([...R.headquarters(game,catalog)],[['wu','c'],['wei','b']]);
delete catalog.facilities;
const attack={kind:'attack',owner:'wu',target:'b',status:'outbound'};
const marches=[attack,{...attack},{...attack,owner:'wei',target:'a'},{...attack,target:'c'},
 {...attack,target:'d',kind:'transfer'},{...attack,target:'d',status:'returning'},
 {...attack,target:'d',supply:{retreat_requested:true}}];
assert.deepEqual([...R.contested({...game,player:'observer',extension:{travel:{marches}}})],['b','a']);
let scans=0;
game.extension.travel.marches={*[Symbol.iterator](){scans++;yield* marches;}};
const realm=R.create(packed);
const snapshot={game,catalog,revision:1};
const first=realm.status(snapshot);
assert.equal(first,realm.status(snapshot));
assert.equal(scans,1);
assert.deepEqual([...first.targets],['b']);
assert.equal(first.seats.get('wei'),'b');
game.cities.b.owner='wu';
const next=realm.status({...snapshot,revision:2});
assert.equal(scans,2);
assert.equal(next.seats.has('wei'),false);
assert.equal(next.seats.get('wu'),'b');
assert.equal(next.targets.size,0);
realm.reset();
assert.equal(realm.status(snapshot).targets.size,0);
assert.equal(scans,3);
console.log('Map 2.1: land, water, seams, annexation, active domain, headquarters, retreat, fog of war, one scan per revision, reset passed');

// Labels must stay inside the same realm as the territory under their centres.
{
 require('../game/map-relief.js');
 require('../game/map-registration.js');
 const source=JSON.parse(require('node:fs').readFileSync('game/data/campaigns/219-07.json'));
 const active=source.cities.filter(c=>source.active_cities.includes(c.id));
 // Test the displayed anchors: the canonical Hepu position is now offshore.
 const sites=active.map(c=>[c.id,...GameMapRegistration.position(c)]);
 assert.deepEqual(sites.find(([id])=>id==='hepu'),['hepu',550,807]);
 const owners=active.map(c=>source.initial_owners[c.id]||'neutral');
 const mesh=R.geography(globalThis.GameMapRelief)(sites,source.world);
 const anchors=R.titleSites(mesh,sites,owners);
 assert.deepEqual(anchors.map(a=>owners[a.i]).sort(),['gongsun','shi_xie','shu','wei','wu']);
 for(const {i,x,y} of anchors){
  const k=Math.floor(y/2)*mesh.grid.width+Math.floor(x/2);
  assert.equal(owners[mesh.zones[k]-1],owners[i]);
  assert([1,2].includes(mesh.grid.costs[k]));
 }
 assert.deepEqual(R.titleSites(mesh,sites,owners.map(()=>'neutral')),[]);
 assert(mesh.edges.some(e=>e.d.includes('Q')));
 console.log('Map 2.6: 219 territory titles, land anchors, neutral reset and rounded seams passed');
}

// Setup inspection reuses the population geometry. Ownership and language
// have no effect on districts. Moving or retiring a site changes the mesh.
{
 const preview=R.create(packed);
 const inputs={active:sites.map(([id,x,y])=>({id,x,y})),position:c=>[c.x,c.y],world:land};
 const first=preview.districts(inputs);
 assert.equal(first.areas,preview.areas({...inputs,language:'ja',game:{}}));
 assert.equal(first,preview.districts({...inputs,active:structuredClone(inputs.active)}));
 const tints=R.districtColours(first);
 assert.notEqual(tints[0],tints[1]);
 assert.deepEqual(R.districtColours(first),tints);
 inputs.active[1].x=2;
 const moved=preview.districts(inputs);
 assert.notEqual(moved,first);
 inputs.active.pop();
 assert.equal(preview.districts(inputs).areas.has('c'),false);
 assert.equal(preview.districts({...inputs,world:{...land,width:8}}),null);
 console.log('Map 2.14: preview shared area, adjacent colours and site invalidation passed');
}

// Owned outer shores, enclaves and islands use the very same curves as fills.
{
 const mask=Uint8Array.from([1,1,1,0,1, 1,0,1,0,0, 1,1,1,0,0]);
 const rings=R.trace({width:5,height:3,step:1,costs:mask},mask,1);
 const edge=R.borders(rings.edges,['wu'],rings.outer);
 assert.equal(edge.internal,'');
 assert.equal(edge.frontier.split('M').length-1,3);
 assert.equal(edge.frontier,rings.paths[0].replaceAll('Z',''));
 assert.equal(R.borders([],['neutral'],rings.outer).frontier,'');
 const shore=mesh.outer.map(e=>e.d).join('');
 assert.equal(mesh.outer.length,3);
 assert.deepEqual(R.borders(mesh.edges,['wu','neutral','wu'],mesh.outer),
  {internal:'',frontier:mesh.edges[0].d+mesh.outer.filter(e=>e.a!==1).map(e=>e.d).join('')});
 const nodes={};
 function node(key){return {cloneNode:()=>node(key),replaceWith:other=>{nodes[key]=other}}}
 for(const k of ['#realm-marks','#realm-areas'])nodes[k]=node(k);
 const inputs={game,catalog,active:sites.map(([id,x,y])=>({id,x,y})),position:c=>[c.x,c.y],
  stage:{dataset:{},querySelector:key=>nodes[key]},world:land,escape:String,owner:id=>game.cities[id].owner};
 const render=revision=>{
  realm.paint({...inputs,revision});
  return nodes['#realm-areas'].innerHTML.match(/id="realm-border" d="([^"]*)"/)[1];
 };
 const shape=realm.districts(inputs);
 assert.equal(render(3),shore);
 const cached=nodes['#realm-areas'],boxes=realm.titleBoxes();
 assert.equal(render(3),shore);
 assert.equal(nodes['#realm-areas'],cached);
 assert.equal(realm.titleBoxes(),boxes,'unchanged ownership reuses the title layout');
 game.cities.b.owner='wei';
 assert.equal(render(4),mesh.edges[0].d+shore);
 const changed=realm.titleBoxes();
 assert.notEqual(changed,boxes);
 assert.equal(render(4),mesh.edges[0].d+shore);
 assert.equal(realm.titleBoxes(),changed);
 inputs.owner=id=>'new name for '+game.cities[id].owner;
 assert.equal(render(4),mesh.edges[0].d+shore);
 assert.notEqual(realm.titleBoxes(),changed,'a longer name needs new clearance');
 assert.equal(realm.districts(inputs),shape);
 assert.equal(scans,5);
 console.log('Owned shoreline, hole, detached island, neutral land, redraw and ownership change passed');
}
