'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const officers=require('../tools/art37/proof.cjs');
require('../game/court-rulers.js');
require('../game/officer-paintings.js');
// Verify legacy framing separately from test_remake_court_dress.cjs.
const faces=require('../game/portraits.js').create({courtDress:false});
const framing=new Map(require('../docs/verification/turn25/frames.json').map(r=>[r.path,r]));
const rows=require('../docs/verification/map-564/portraits.json').map(r=>officers.current({...r,...framing.get(r.path)}));
const css=fs.readFileSync(__dirname+'/../game/portraits.css','utf8');
const coral=new Set(['0501','0345','0529','0530']);
assert.equal(rows.length,13);
assert.equal(new Set(rows.map(r=>r.id)).size,12);
assert.equal(new Set(rows.map(r=>r.sha)).size,13);
for(const {id,path,frame,side,material,sha} of rows){
 const [person,royal]=id.split('@'),enthroned=!!royal,year=path.includes('/later/')?242:241;
 const bytes=fs.readFileSync(__dirname+'/../game'+path);
 assert.equal(bytes.toString('ascii',12,16),'VP8 ');
 assert.equal(bytes.readUInt16LE(26)&16383,side);
 assert.equal(bytes.readUInt16LE(28)&16383,side);
 assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'),sha);
 assert.equal(material,coral.has(person.slice(-4))?'coral':'jade');
 const detail=faces.html(person,'',{size:'detail',enthroned,year});
 assert(detail.includes('data-mian')&&detail.includes('src="'+path+'"')&&detail.includes('width="'+side+'"'),id);
 const [x,y,w,mirror]=frame;
 assert(Math.min(x,y,1000-x,1000-y)>=w/2);
 for(const size of ['roster','library','battle']){
  const html=faces.html(person,'',{size,enthroned,year});
  assert(html.includes('src="'+path+'"')&&!html.includes('data-mian'));
  assert.equal(html.includes('data-face-mirror'),!!mirror);
  for(const attr of ['data-face-x="'+x+'"','data-face-y="'+y+'"','data-face-crop="s'+w+'"']){
   assert(html.includes(attr)&&css.includes('['+attr+']'),id+' '+attr);
  }
 }
 if(royal)assert(!faces.html(person,'',{size:'detail',year}).includes('data-mian'));
}
for(const id of ['0503','0548'])assert(!faces.html('san14-candidate-'+id,'',{size:'detail'}).includes('data-mian'));
console.log('13 formal paintings, material, dated full preview and 39 matching compact crops verified');
