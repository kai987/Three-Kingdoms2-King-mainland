// Exercise actual rendering code with a recording canvas, without a browser or a campaign.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const land=require('../game/battle-land.js');
let seeds=0,stamps=[],lines=[],scales=[];
const noop=()=>{};
const g={
 save:noop,restore:noop,scale:(x,y)=>scales.push([x,y]),translate:noop,transform:noop,
 drawImage:noop,moveTo:noop,lineTo:(x,y)=>lines.push([x,y]),beginPath:noop,bezierCurveTo:noop,
 fillRect:noop,closePath:noop,stroke:noop,fill:noop,fillText:noop,ellipse:noop,
 createLinearGradient:()=>({addColorStop:noop}),globalAlpha:1
};
const window={
 GameBattleLand:{...land,shade:noop,sheet:()=>g,stamp:(_g,_im,_r,x,y)=>stamps.push([x,y]),
  rng:seed=>{seeds++;return land.rng(seed);}},
 GameBattleEncounter:{flight:noop}
};
for(const name of ['companies','flotilla']){
 const file=require.resolve('../game/battle-'+name+'.js');
 vm.runInNewContext(fs.readFileSync(file,'utf8'),{window},{filename:file});
}
const C=window.GameBattleCompanies,F=window.GameBattleFlotilla;
const atlas={},lens=land.camera();
const troops=[{x:8,y:8},{x:248,y:152},{x:248,y:136},{x:488,y:280}].map(p=>({...p,kind:'infantry',teams:8,letter:'周'}));
function project(){
 stamps=[];scales=[];
 C.tactical(g,atlas,troops.slice(),0,lens);
 return stamps;
}
assert.equal(project().length,4);
lens.set(3,248,152);
assert.deepEqual(project(),[[248,141],[248,157]]);
assert(scales.some(([x])=>x===8.3),'a packed row must use its short flag');
lens.set(3,0,0);
assert.deepEqual(project(),[[8,13]]);
lens.set(3,496,304);
assert.deepEqual(project(),[[488,285]]);
lens.set(1,0,0);
assert.equal(project().length,4);
const report={formation:'wedge',order:'board',weather:{wind:0,storm:0,flow:1},owner:'wu',enemy:'wei',stages:[1,-3,2]};
function draw(t){
 stamps=[];lines=[];
 const shown=F.paint(g,{river:{},fleet:{}},report,t);
 return {stamps,lines,phase:shown.phase,delta:shown.delta};
}
const a=draw(.43),initialSeeds=seeds;
assert.equal(initialSeeds,6,'surface plus five distinct hull types');
assert.equal(a.stamps.length,10);assert.equal(a.phase,1);assert.equal(a.delta,-3);
assert.notDeepEqual(draw(.64).lines,a.lines);
report.weather.storm=3;
assert.equal(draw(.43).lines.length,a.lines.length+300);
report.weather.storm=0;
assert.deepEqual(draw(.43),a);
assert.equal(seeds,initialSeeds,'no regeneration on subsequent frames');
console.log('Battle renderer: zoom, pan, compact flags, seeded wakes, rain and rewind passed');
