// Test the shipping registries in addition to legacy gallery framing.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
require('../game/court-rulers.js');
require('../game/officer-paintings.js');
const faces=require('../game/portraits.js').create();
const manifest=require('../docs/verification/art31/portraits.json');
const digest=new Map();
for(const [hash,[path,k,x,y,sheet,index,left,top,side,out,material]] of Object.entries(manifest)){
 const bytes=fs.readFileSync(__dirname+'/../game/assets/'+path);
 assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),hash,k);
 assert.equal(bytes.readUInt16LE(26)&16383,out);
 assert.equal(bytes.readUInt16LE(28)&16383,out);
 assert.ok(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x)<=25&&y>-10&&y<=16,k);
 if(path.startsWith('court/people/bust/clerk-')||path.startsWith('frontier/bust/local-')){
  assert.equal(out,274,path);
  assert.ok(Number.isInteger(side)&&side>=out,'Undersized portrait source: '+path);
 }
 if(material)assert.equal(material,path.includes('0503')?'coral':'jade');
 digest.set('/assets/'+path,out);
}
const count=prefix=>Object.keys(ClerkBusts).filter(k=>k.startsWith(prefix)).length;
assert.deepEqual([count('clerk-'),count('local-'),count('kin-')],[20,1220,10]);
for(const key of Object.keys(ClerkBusts)){
 const a=faces.civilAsset(key);
 assert.equal(a.width,key.startsWith('kin-')?224:274,key);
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
