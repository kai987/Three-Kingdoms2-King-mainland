// Use the same preview composition and names as the browser with real session projections.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const realms=require('../../game/map-realms.js');
const ctx=vm.createContext({GameMapRealms:realms,GameI18n:{locale:'zh-Hant'}});
const source=fs.readFileSync('game/app.js','utf8');
vm.runInContext(source.slice(source.indexOf('function expandedPreview('),source.indexOf('// Title actions share'))+
 source.slice(source.indexOf('function factionDisplayName('),source.indexOf('function setPreviewFaction(')),ctx);
const load=key=>JSON.parse(fs.readFileSync('build/han184/'+key+'.json','utf8'));
const keys=Object.keys(load('catalogs'));
assert.equal(keys.length,60);
let seats=0,titles=0,polities=0;
for(const key of keys){
 const {preview,pack,factions,owners}=load(key);
 const map=pack?ctx.expandedPreview(preview,pack):preview;
 const initial=new Map(map.factions.map(f=>[f.id,f]));
 const counts={};
 assert.deepEqual(Object.keys(owners).sort(),[...map.active_cities].sort(),key);
 for(const [id,owner] of Object.entries(owners)){
  assert.equal(map.initial_owners[id],owner,key+' '+id);
  seats++;
  const kind=realms.authority(map,id,owner);
  if(key.startsWith('184-02')){
   assert.equal(!!kind,id!=='luzon',key+' '+id);
   counts[kind||'unbuilt']=(counts[kind||'unbuilt']||0)+1;
   if(owner==='neutral'&&kind)assert.match(realms.districtOwner(map,id,owner),/^district:/);
  }else assert.equal(kind,'');
 }
 if(key.startsWith('184-02')){
  assert.deepEqual(counts,{court:7,official:108,volunteer:2,yellow:8,tribe:pack?81:4,unbuilt:1});
  assert.equal(realms.districtOwner(map,'wujun','wu'),'wu');
  assert.equal(realms.authority(map,'wujun','wu'),'');
  console.log(key,JSON.stringify(counts));
 }
 for(const row of factions){
  const info=key+' '+row.id;
  assert.ok(initial.has(row.id),info);
  const name=ctx.mapFactionName(row);
  assert.ok(name,info);
  assert.doesNotMatch(name,/[國国]$/u,info);
  assert.equal(ctx.mapFactionName(initial.get(row.id)),name,info);
  titles++;
  if(row.world_realm||['goguryeo','wuhuan'].includes(row.id)){
   assert.equal(ctx.mapFactionName({...row,captain:'測試繼任',display_name:'測試繼任'}),name,info);
   assert.equal(name,row.name.replace(/帝?[國国]$/u,''),info);
   polities++;
  }
 }
}
console.log(JSON.stringify({openings:keys.length,seats,titles,polities}));
