// Test the shipping registries in addition to legacy gallery framing.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const officers=require('../tools/art39/proof.cjs');
require('../game/court-rulers.js');
require('../game/officer-paintings.js');
const faces=require('../game/portraits.js').create();
const manifest=require('../docs/verification/art31/portraits.json');
const digest=new Map();
for(const [hash,[path,k,x,y,sheet,index,left,top,side,out,material]] of Object.entries(manifest)){
 const bytes=fs.readFileSync(__dirname+'/../game/assets/'+path);
 const latest=officers.installed['/assets/'+path]?.side??out;
 assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),officers.hash('/assets/'+path,hash),k);
 assert.equal(bytes.readUInt16LE(26)&16383,latest);
 assert.equal(bytes.readUInt16LE(28)&16383,latest);
 assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x)<=25&&y>-10&&y<=16,k);
 if(path.startsWith('court/people/bust/clerk-')||path.startsWith('frontier/bust/local-')){
  assert.equal(out,274,path);
  assert.ok(Number.isInteger(side)&&side>=out,'Undersized portrait source: '+path);
 }
 if(material)assert.equal(material,path.includes('0503')?'coral':'jade');
 digest.set('/assets/'+path,latest);
}
const revisedSons=new Map([['kin-13',494],['kin-15',494]]);
for(const [key,side] of revisedSons)assert.equal(ClerkBusts[key],side);
const count=prefix=>Object.keys(ClerkBusts).filter(k=>k.startsWith(prefix)).length;
assert.deepEqual([count('clerk-'),count('local-'),count('kin-')],[20,1220,10]);
for(const key of Object.keys(ClerkBusts)){
 const a=faces.civilAsset(key);
 assert.equal(a.width,revisedSons.get(key)??(key.startsWith('kin-')?224:274),key);
 assert.equal(a.height,a.width,key);
 assert.equal(digest.get(a.path),a.width);
 assert(faces.civilHtml(key,'文吏').includes(a.path));
}
for(const bad of ['clerk-21','local-zhouhu-26','local-zzz-18','__proto__','../clerk-10'])assert.equal(faces.civilEntry(bad),null);
assert(faces.civilAsset('clerk-1').path.endsWith('people/clerk-01.webp'));
faces.registerGenerated({people:[{id:'clerk-000001',portrait:'clerk-01'}]});
faces.registerReigns({factions:[{id:'wei',standard:['魏',220,10],ruler_person_id:'clerk-000001'}]},{year:230,month:1});
assert.equal(faces.ceremonyAvailable('clerk-000001'),false);
const wei=['wei','魏',220,10],han=['han','漢',184,1],wu=['wu','吳',229,4];
const whom={'0032':['yuan_shu','仲',197,2],'0345':['wei','晉',265,12],'0952':['shu','漢',221,4],'0945':['shu','漢',221,4]};
const grant={id:'wei',standard:wei.slice(1),ruler_person_id:'san14-candidate-0521'};
assert(!faces.mayWearMian(grant,{year:217,month:9}));
assert(faces.mayWearMian(grant,{year:217,month:10}));
assert(!faces.imperial(grant,{year:217,month:10}));
assert(!faces.mayWearMian({...grant,id:'shu'},{year:217,month:10}));
let looks=0;
for(const [id,dress] of Object.entries(CourtCostumes)){
 const n=id.slice(-4),[owner,mark,year,month]=whom[n]||(id.startsWith('historical')?han:n.startsWith('055')||n==='0548'||n==='0578'?wu:wei);
 const ruler={id:owner,standard:[mark,year,month],ruler_person_id:id};
 for(const date of [year,...(dress.from?[dress.from]:[])]){
  faces.registerReigns({factions:[ruler]},{year:date,month});
  assert(faces.ceremonyAvailable(id),id);
  const old=dress.from&&date>=dress.from;
  for(const size of ['roster','battle','duel','library','detail']){
   const daily=faces.asset(id,size),markup=faces.html(id,id,{size});
   assert.equal(digest.get(daily.path),old?dress.laterDaily:dress.daily,id);
   assert.equal(daily.path.includes('/later/'),!!old);
   assert(markup.includes('data-court-daily')&&!markup.includes('data-mian'));
   const formal=faces.html(id,id,{size,enthroned:true});
   assert(formal.includes('data-mian')&&!formal.includes('data-face-crop'),id);
   if(dress.ceremony)assert(formal.includes('/ceremony/'+(old?'later/':'')+id+'.webp'));
   looks++;
  }
  faces.registerReigns({factions:[]},null);
  assert(!faces.ceremonyAvailable(id));
 }
}
assert.equal(looks,95);
console.log(digest.size+' unique encodes, '+looks+' daily and ceremonial pairs, grant cutoff and legacy keys passed.');

// The same saved key must resolve in the household, event log and active roster.
{
 const members=[], unique=new Set();
 for(let n=1;n<=360;n++){
  const portrait='kin-'+String(n).padStart(2,'0'),side=revisedSons.get(portrait)??(n<=32&&n%2===1?224:274);
  const id='clerk-'+String(n).padStart(6,'0'), a=faces.civilAsset(portrait);
  const dir=Object.hasOwn(ClerkBusts,portrait)?'bust/':'';
  assert.equal(a.path,'/assets/frontier/'+dir+portrait+'.webp');
  assert.equal(a.width,side);assert.equal(a.height,side);
  const file=fs.readFileSync(__dirname+'/../game'+a.path);
  assert.equal(file.readUInt16LE(26)&16383,side,portrait);
  assert.equal(file.readUInt16LE(28)&16383,side,portrait);
  unique.add(crypto.createHash('sha256').update(file).digest('hex'));
  const html=faces.civilHtml(portrait,'子女',{className:'event-staff-face'});
  assert(html.includes('width="'+side+'" height="'+side+'"')&&html.includes(a.path));
  members.push({id,portrait});
 }
 assert.equal(unique.size,360);
 const pool={people:members},before=JSON.stringify(pool);
 faces.registerGenerated(pool);
 for(const {id,portrait} of members)for(const size of ['detail','roster','library','duel','battle']){
  const a=faces.civilAsset(portrait);
  assert.equal(faces.asset(id,size).path,a.path);
  assert(faces.html(id,'子女',{size}).includes(a.path));
 }
 assert.equal(JSON.stringify(pool),before);
 for(const key of ['kin-00','kin-032','kin-361','kin-33.webp'])assert.equal(faces.civilAsset(key),null);
}
