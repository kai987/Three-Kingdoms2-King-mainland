// Read the actual compressed opening previews and the built city label helpers.
'use strict';
const fs=require('node:fs'),{execFileSync}=require('node:child_process'),assert=require('node:assert/strict');
const code=fs.readFileSync('build/web/app.js','utf8');
const {rows,shared}=JSON.parse(require('node:zlib').gunzipSync(fs.readFileSync('build/web/runtime/scenario-previews.json.gz')));
const pack=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',[
 'import json,sys',"sys.path.insert(0,'source')",'from remake.world_campaign import additions',
 "print(json.dumps(additions(json.load(open('game/data/campaigns/208-10.json')))))"].join('\n')]));
const labels=Function('setupPreview','pack','full',
 code.slice(code.indexOf('const seatIndexes='),code.indexOf('const mapColor='))+
 code.slice(code.indexOf('function expandedPreview('),code.indexOf('function selectFaction('))+
 'if(full)setupPreview=expandedPreview(setupPreview,pack);'+
 'return setupPreview.active_cities.map(id=>[id,districtName(id),cityName(id),mapCityName(id)]);');
assert.equal(rows.length,29);
for(const {values,refs} of rows){
 const base={...values};
 for(const [k,index] of Object.entries(refs))base[k]=shared[index].value;
 for(const full of [false,true]){
  const result=labels(base,pack,full);
  assert.equal(result.length,base.cities+(full?33:0));
  const changes=[];
  for(const [id,raw,city,map] of result){
   assert(city&&map,id);
   assert(!/[郡国國]$/u.test(city),id);
   assert(!/[郡国國]$/u.test(map),id);
   if(raw!==city){
    assert.equal(city,raw.slice(0,-1));
    changes.push([id,raw,city]);
   }
  }
  console.log(JSON.stringify({scenario:base.id,full,count:result.length,changes}));
 }
}
