// Check the accepted joints separately from curve generation.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
for(const f of ['map-geography','map-extent','map-bridge-banks','map-bridge-fit'])require('../../../game/'+f+'.js');
const root='build/m323/', boards=JSON.parse(fs.readFileSync(root+'accepted-ramps.json'));
const tangent=(a,b)=>Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;
const known=new Set();
let maxTurn=0;
console.log('首次開局\t轉折\t接法\t最大切線差\t水陸轉換次數\t水面取樣數');
for(const [board,rows] of Object.entries(boards)){
 const {projection}=JSON.parse(fs.readFileSync(root+'accepted/'+board+'.json'));
 const wet=GameBridgeFit.banks(projection);
 for(const r of rows){
  if(!r.pair)continue;
  const key=JSON.stringify([projection,r.kind,r.pair]);
  if(known.has(key))continue;
  known.add(key);
  const type=r.landing?'landing':r.deck?'span':r.kind;
  let gap=0,prev=null,steps=0,hits=0,n=0,water;
  for(const {a,c,b} of r.pair){
   if(prev){
    assert.deepEqual(prev.b,a);
    gap=Math.max(gap,Math.abs((tangent(prev.c,a)-tangent(a,c)+540)%360-180));
   }
   prev={c,b};
   for(let i=0;i<=256;i++){
    const t=i/256,p=a.map((v,j)=>(1-t)**2*v+2*(1-t)*t*c[j]+t*t*b[j]);
    const state=wet(...p);
    if(n&&water!==state)steps++;
    water=state;n++;
    if(state)hits++;
   }
  }
  console.log([board,r.start.join(),type,gap.toFixed(4),steps,hits].join('\t'));
  maxTurn=Math.max(maxTurn,gap);
  assert(gap<=2);
  assert(type==='landing'?steps===1:type==='span'?hits===n:hits===0);
 }
}
console.error('Distinct curves',known.size,'max tangent gap',maxTurn);
assert.equal(Object.keys(boards).length,90);
