'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {execFileSync}=require('node:child_process');
const {graph,layout}=require('../../game/lineage.js');
const plan=require('../../docs/verification/kin54/plan.json');
const father='san14-candidate-0147',daughter='san14-candidate-0157';
const read=s=>JSON.parse(s.split('globalThis.GameLineageData=')[1].trim().replace(/;$/,''));
const before=read(execFileSync('git',['show',plan.baseline+':game/lineage-data.js'],{encoding:'utf8'}));
const after=read(fs.readFileSync('game/lineage-data.js','utf8'));
const expected=structuredClone(before);
const links=expected.edges.filter(([kind,a,b])=>kind==='p'&&expected.people[a][0]===father&&expected.people[b][0]===daughter);
assert.equal(links.length,1);
assert.equal(links[0][3],'L');
links[0][3]='W';
assert.deepEqual(after,expected);
const rows=fs.readFileSync(process.argv[2],'utf8').trim().split('\n').map(s=>JSON.parse(s));
assert.equal(rows.length,60);
const results={};
for(const {file,full,roster} of rows){
 const maps=results[file]??={};
 const key=full?'full':'core';
 assert(!maps[key]);
 const officers=Object.fromEntries(Object.entries(roster).map(([slot,person_id])=>[slot,{person_id}]));
 const present=Object.values(roster);
 for(const data of [before,after]){
  const tree=graph(data,{}, {officers});
  for(const [a,b,group] of [[father,daughter,'down'],[daughter,father,'up']]){
   assert.equal(tree.people.has(a),present.includes(a),file);
   if(present.includes(a)){
    const nodes=layout(tree,a).nodes.filter(n=>n.id===b);
    assert.deepEqual(nodes.map(n=>n.group),present.includes(b)?[group]:[],file);
   }
  }
 }
 maps[key]=present.length===2?'both':present.includes(father)?'father':present.includes(daughter)?'daughter':'neither';
}
assert.equal(Object.keys(results).length,30);
for(const x of Object.values(results))assert(x.core&&x.full);
console.log('Historical source 147 -> 157 L to W, all other data unchanged.');
console.log('60 paired campaign roster checks passed. No missing pairs.');
console.log('Both present in',Object.keys(results).filter(k=>results[k].core==='both'||results[k].full==='both'));
