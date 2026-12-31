'use strict';
const assert=require('node:assert/strict');
const {expectedTalent,historicalPartners}=require('../../game/strategy.js');
require('../../game/lineage-data.js');
const rows=JSON.parse(require('node:fs').readFileSync('build/kin49/reference.json','utf8'));
assert.equal(rows.length,5050);
let cases=0;
for(let x=1;x<=100;x++)for(let y=x;y<=100;y++){
 const [i,j,total]=rows[cases++];
 assert.equal(x,i);assert.equal(y,j);
 assert.equal(expectedTalent(x,y),total);
 assert.equal(expectedTalent(y,x),total);
}
const data=globalThis.GameLineageData,partners=historicalPartners(data);
let historical=0,playable=0,literary=0;
for(const [kind,i,j,source] of data.edges){
 if(kind!=='w')continue;
 const a=data.people[i][0],b=data.people[j][0];
 const match=source!=='L';
 assert.equal(partners.get(a)?.has(b)??false,match);
 assert.equal(partners.get(b)?.has(a)??false,match);
 if(match){
  historical++;
  if(!a.startsWith('@')&&!b.startsWith('@'))playable++;
 }else literary++;
}
assert.equal([...partners.values()].reduce((n,set)=>n+set.size,0),2*historical);
console.log(JSON.stringify({cases,draws:cases*1700,orderedComparisons:10000,historical,playable,literary}));
