'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const officers=require('../tools/art37/proof.cjs');
require('../game/court-rulers.js');
require('../game/officer-paintings.js');
const {create}=require('../game/portraits.js');
const revised=require('../docs/verification/map-564/portraits.json');
const framing=new Map(require('../docs/verification/turn25/frames.json').map(r=>[r.path,r]));
const rows=require('../docs/verification/map-524/results.json').map(row=>{
 const replacement=revised.find(p=>p.path===row.path);
 return officers.current({...row,...replacement,...framing.get(row.path)});
});
const dated=rows.filter(row=>row.year),regular=dated.filter(row=>row.n<1220);
const sizes=['roster','library','battle','duel','detail'];
const wu={id:'wu',standard:['吳',229,4],ruler_person_id:'san14-candidate-0553'};
let scans=0,renders=0;
const catalog={get factions(){scans++;return [wu]}};
// Verify legacy framing separately from test_remake_court_dress.cjs.
const faces=create({courtDress:false});
function set(year,imperial=false){
 faces.registerReigns(imperial?catalog:{factions:[]},year&&{year,month:12});
 if(year&&imperial)renders++;
}
assert.equal(dated.length,41);
assert.equal(Object.keys(PortraitLater).length,dated.length+1);
assert.deepEqual(PortraitLater['historical-han-xian'],[200,officers.installed['/assets/officers/later/historical-han-xian.webp'].side,500,500,1000,0]);
for(const year of [189,199,200,201,189]){
 set(year);
 for(const size of sizes){
  const path='/assets/officers/'+(year>=200?'later/':'')+'historical-han-xian.webp';
  assert.equal(faces.asset('historical-han-xian',size).path,path);
  assert(fs.existsSync(__dirname+'/../game'+path));
 }
}
assert.equal(regular.length,40);
assert.equal(rows.filter(r=>!r.year).length,5);
const seen=new Set();
for(const row of rows){
 const bytes=fs.readFileSync(__dirname+'/../game'+row.path);
 assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),row.sha);
 assert(!seen.has(row.sha));seen.add(row.sha);
 const id=row.id.split('@')[0],royal=row.id.endsWith('@royal');
 if(!row.year){
  assert.deepEqual(PortraitFraming[row.id],row.frame);
  assert(faces.html(id,row.name,{enthroned:royal,year:230}).includes('src="'+row.path+'"'));
  continue;
 }
 assert.deepEqual(PortraitLater[row.id],[row.year,row.side,...row.frame]);
 for(const year of [row.year-1,row.year,row.year+1,row.year-1]){
  set(year,royal);
  const late=year>=row.year;
  const frame=late?row.frame:PortraitFraming[row.id];
  const src=late?row.path:row.original;
  for(const size of sizes){
   const art=faces.asset(id,size),html=faces.html(id,row.name,{size});
   assert.equal(art.path,src);
   assert.deepEqual(art.center,frame.slice(0,3));
   assert.equal(art.mirror,!!frame[3]);
   assert(html.includes('src="'+src+'"'));
   const compact=!['duel','detail'].includes(size);
   assert.equal(!!art.crop,compact);
   assert.equal(html.includes('data-face-crop="s'+frame[2]+'"'),compact);
   if(compact){
    const [left,top,span]=art.crop;
    assert(left>=0&&top>=0&&left+span<=1&&top+span<=1);
   }
  }
  const preview=faces.html(id,row.name,{enthroned:royal,year:late?row.year-1:row.year});
  assert(preview.includes('src="'+(late?row.original:row.path)+'"'));
  assert.equal(faces.asset(id).path,src);
 }
 set(null);
 assert(!faces.asset(id).path.includes('/later/'));
}
let openings=0,fiction=0,inRoster=0,older=0;
const imperialSun=dated.find(r=>r.n===1222);
for(const group of ['campaigns','supplements']){
 for(const file of require('../game/data/'+group+'/index.json').catalogs){
  const scenario=require('../game/data/'+file);
  const year=scenario.start_year;
  const byRuntime=new Map(scenario.people.map(p=>[p.runtime_id,p.person_id]));
  const present=new Set([...scenario.initial_officers,...scenario.initial_free_officers].map(p=>p.person_id));
  const factions=scenario.factions.map(f=>({...f,ruler_person_id:byRuntime.get(scenario.faction_rulers[f.id])}));
  const month=scenario.start_month;
  faces.registerReigns({get factions(){scans++;return factions}},{year,month});
  renders++;
  const ruler=factions.find(f=>f.id==='wu');
  const [mark,start,m]=ruler?.standard||[];
  const emperor=ruler?.ruler_person_id===wu.ruler_person_id&&mark==='吳'&&year*12+month>=start*12+m;
  for(const row of regular){
   const expected=emperor&&row.id===wu.ruler_person_id?imperialSun:row;
   const src=year>=expected.year?expected.path:expected.original;
   assert.equal(faces.asset(row.id,'battle').path,src,file+' '+row.name);
   if(!present.has(row.id))continue;
   inRoster++;older+=Number(year>=expected.year);
   assert(faces.html(row.id,row.name,{size:'library'}).includes('src="'+src+'"'));
   if(row.n===681&&[263,279].includes(year))assert.equal(src.includes('/later/'),year===279);
  }
  if(scenario.main_scenario.group==='if')fiction++;
  openings++;
 }
}
assert.equal(openings,30);
assert.equal(fiction,6);
assert(inRoster>older&&older>=40);
console.log(inRoster+' roster appearances, '+older+' later portraits.');
assert.equal(scans,renders);
const sun=wu.ruler_person_id;
const late=dated.find(r=>r.n===1222),plain=regular.find(r=>r.id===sun);
faces.registerReigns({factions:[wu],history_choices:[{kind:'historical_arc_wu'}]},{year:249,month:1});
assert.equal(faces.asset(sun).path,plain.path);
set(249,true);
assert.equal(faces.asset(sun).path,late.path);
const node={dataset:{portraitPerson:sun,portraitName:'孫權',portraitYear:'208',portraitSize:'roster'},setAttribute(){}};
faces.refresh({querySelectorAll:()=>[node]});
assert(node.innerHTML.includes('src="'+plain.original+'"'));
assert(!faces.failAsset(sun,'/assets/officers/later/bad.webp'));
for(const [bad,expected] of [[late.path,late.original],[late.original,plain.path],[plain.path,plain.original]]){
 assert(faces.failAsset(sun,bad));
 assert.equal(faces.asset(sun).path,expected);
}
assert.equal(scans,renders);
console.log(openings+' opening dates, 42 cutovers, 5 views, '+scans+' scans for '+renders+' dated faction registrations. Previews, refresh, loads, succession and missing paths passed.');
