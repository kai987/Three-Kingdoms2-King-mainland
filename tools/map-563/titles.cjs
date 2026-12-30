'use strict';
const assert=require('node:assert/strict');
const {catalog}=require('../../build/m550/rivers/report/map563/openings.json');
for(const name of ['gis-data','survey','india','zhouhu','coasts','border-curves','survey-view'])require('../../game/map-'+name+'.js');
const {titleSites}=require('../../game/map-realms.js');
const row=(...fields)=>console.log(fields.join('\t'));
row('epoch','owner','label','seats','shown','sizes','land_km2','xy','layout');
assert.equal(Object.keys(catalog).length,30);
for(const [date,{sites,labels}] of Object.entries(catalog)){
 const ids=Object.keys(sites),owners=ids.map(id=>sites[id][4]);
 const mesh=GameSurveyView.districts(GameMapSurvey,date,ids);
 const spots=titleSites(mesh,ids.map(id=>[id,...sites[id].slice(0,2)]),owners,owners.map(o=>labels[o]||''));
 const {grid,zones}=mesh;
 for(const {x,y,i} of spots){
  const p=Math.floor((y-grid.oy)/grid.step)*grid.width+Math.floor((x-grid.ox)/grid.step);
  assert.equal(owners[zones[p]-1],owners[i]);
  assert.notEqual(grid.costs[p],3);
  assert(labels[owners[i]],owners[i]);
 }
 for(const owner of new Set(owners)){
  if(owner==='neutral')continue;
  const used=spots.filter(t=>owners[t.i]===owner);
  const seats=owners.filter(o=>o===owner).length;
  if(seats>1||labels[owner]==='曹操')assert(used.length,date+' '+owner);
  if(['realm_taxila','realm_paithan','realm_vijayapuri','realm_ujjain'].includes(owner))assert.equal(used.length,1,date+' '+owner);
  row(date,owner,labels[owner],seats,used.length,
      used.map(t=>t.size).join(',')||'-',used.map(t=>t.area).join(',')||'-',used.map(t=>[t.x,t.y]).join('|')||'-',
      used.map(t=>t.vertical?'V':'H').join(',')||'-');
 }
}
