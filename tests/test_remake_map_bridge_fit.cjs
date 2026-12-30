'use strict';
const assert=require('node:assert/strict');
global.window=globalThis;
for(const file of ['map-registration','map-geography','land-chart','world-chart','project-map','map-extent','map-road-field','map-road-fit','map-bridge-banks'])require('../game/'+file+'.js');
const {survey,align,registered,banks}=require('../game/map-bridge-fit.js');
const {prepareRoads}=require('../game/map-landscape.js');

const road='M0 0L20 0',channel=x=>x>=5&&x<10;
const [deck]=survey([road],channel);
const ramps=[];
assert.deepEqual(survey([road],channel,()=>false,undefined,ramps),[deck]);
assert.equal(ramps.length,2);
for(const [i,shape] of ramps.entries()){
 assert.match(shape,/^M.*Z$/);
 const points=shape.slice(1,-1).split('L').map(pair=>pair.split(' ').map(Number));
 assert(points.every(([x,y])=>!channel(x)&&Math.abs(x-(i?10:5))<1.5&&Math.abs(y)<=.425));
 assert(Math.abs(points[0][1])>Math.abs(points[points.length/2-1][1]));
}
assert(deck[0][0]<5&&deck[0][0]>4.8&&deck.at(-1)[0]>=10&&deck.at(-1)[0]<10.2);
assert.equal(survey([road],()=>false).length,0);
assert.equal(survey([road],x=>channel(x)||x>=12&&x<16).length,2,'Dry island separates two spans');
assert.equal(survey(['M0 0L8 0','M20 0L8 0'],channel).length,1,'Split ownership of a single crossing');
assert.equal(survey(['M0 0L8 0','M20 0L8.1 0'],channel).length,0,'Never invent a connection between piers');
assert.equal(survey(['M0 0L7 0'],channel,registered(['M4 0L8 0'])).length,1,'Keep a registered landing inside a city');
assert.equal(survey(['M0 0L7 0'],channel,registered(['M4 3L8 3'])).length,0,'Nearby harbour not part of a bridge');
const [bend]=survey(['M0 0Q10 5 20 0'],channel);
assert(bend[0][1]>1.75&&bend.at(-1)[1]>2.4);
const grade={cost:()=>1},straight=Array.from({length:20},(_,i)=>'L'+(i+1)+' 0').join('');
// Keep short approaches whose bend penalty outweighs a small saving.
const mild=align([0,0],straight,(x,y)=>Math.abs(x-y-10)<2,grade);
assert(mild.endsWith('20 0'));
assert.equal(survey(['M0 0'+mild],(x,y)=>Math.abs(x-y-10)<2).length,1);
const diagonal=(x,y)=>Math.abs(x-1.6*y-10)<2;
const tilted=align([0,0],straight,diagonal,grade);
assert.notEqual(tilted,straight);
assert(tilted.endsWith('20 0'));
const [oblique]=survey(['M0 0'+tilted],diagonal);
assert(Math.hypot(oblique[0][0]-oblique.at(-1)[0],oblique[0][1]-oblique.at(-1)[1])<4);
const dx=oblique.at(-1)[0]-oblique[0][0],dy=oblique.at(-1)[1]-oblique[0][1];
assert(Math.abs(1.6*dx+dy)<=Math.sin(Math.PI/12)*Math.hypot(1.6,1)*Math.hypot(dx,dy),
 'Approaches turn to cross within 15 degrees of the channel normal');
const lagoon=(x,y)=>x>3&&x<16&&Math.abs(y)<1.25;
const bank=align([0,0],straight,lagoon,grade);
assert.notEqual(bank,straight);
assert(bank.endsWith('20 0'));
assert.deepEqual(survey(['M0 0'+bank],lagoon),[]);
assert.equal(align([0,0],straight,()=>false,grade),straight);
const eqc=banks('eqc'),laea=banks('laea');
for(const p of [[679,455],[720,420],[1170,380],[334,150]])assert.equal(eqc(...GameMapExtent.fromBase(p)),laea(...p));

// At Shouchun the handoff is in the river. Change only the approach,
// keeping the dry spit between the two channels out of the deck.
const south=align([1163.292,524.857],'L1165.216 522.509L1166.062 520.084',eqc,grade);
assert(south.endsWith('1166.062 520.084'));
const arms=survey(['M1163.292 524.857'+south],eqc,()=>true);
assert.equal(arms.length,2);
assert(arms[0].at(-1)[1]>arms[1][0][1]);
assert.deepEqual(arms[1].at(-1),[1166.062,520.084]);
// The two roads east of Tianshui once joined into one 6.9-unit deck
// following the river. Both must still reach the exact same junction.
const west=align([895.896,463.8],'L896.842 463.97L897.788 464.14Q898.734 464.309 899.696 464.394Q900.657 464.479 902.519 464.988',eqc,grade);
const east=align([902.519,464.988],'Q904.439 465.286 905.384 465.511Q906.33 465.735 907.282 465.922Q908.235 466.109 909.188 466.296',eqc,grade);
assert(west.endsWith('902.519 464.988')&&east.endsWith('909.188 466.296'));
const joined=survey(['M895.896 463.8'+west,'M902.519 464.988'+east],eqc);
assert.equal(joined.length,1);
assert(joined[0].reduce((sum,[x,y],i,ps)=>i?sum+Math.hypot(x-ps[i-1][0],y-ps[i-1][1]):0,0)<3);

function scene(d){
 let scans=0,reads=0,paints=0;
 const layer={ownerDocument:{createElementNS(){return {children:[],setAttribute(k,v){this[k]=v},append(n){this.children.push(n)}}}},
  append(node){paints++;this[node.class]=node.children[0].d},setAttribute(){}};
 const road={getAttribute:()=>d,setAttribute(){},style:{setProperty(){}}};
 const svg={dataset:{projection:'eqc'},querySelector(){return layer},querySelectorAll(key){
  scans++;
  return key.includes('bridge')?[{getAttribute(){reads++;return 'M960.516 518.552L972.9 519.3'}}]:[road];
 }};
 prepareRoads(svg,false);
 assert.equal(paints,1);
 for(const local of [true,true,false,true])prepareRoads(svg,local);
 assert.deepEqual([scans,reads,paints],[2,1,1],'One set of bridge spans at all scales');
 return layer['bridge-trails'];
}
assert(scene('M960.516 518.552L972.9 519.3').includes('L'));
assert.equal(scene('M734.532 327.453L734.7 327.6'),'','Replacement scene discards previous decks');
console.log('Bridge landings, piers, islands, oblique approaches, both projections and one fitting per scene passed');
