'use strict';
const assert=require('node:assert/strict');
require('../game/court-rulers.js');
const frames=[],doc={querySelectorAll:()=>frames};
const faces=require('../game/portraits.js').create({document:doc});
const rules=[
 ['0521','wei','魏',220,10,'wei'],
 ['0952','shu','漢',221,4,'han'],
 ['0553','wu','吳',229,4,'wu'],
 ['0032','yuan_shu','仲',197,2,null]
];
const faction=([key,id,mark,year,month])=>({id,standard:[mark,year,month],ruler_person_id:'san14-candidate-'+key});
const rows=rules.map(faction);
let scans=0;
const catalog={get factions(){scans++;return rows;}};
let renders=0;
function set(date){
 faces.registerReigns(catalog,date);
 if(date)renders++;
}
function expect(person,royal){
 const at='/assets/court/rulers/'+(royal?'imperial/':'');
 for(const size of ['roster','library','battle','duel','detail']){
  const markup=faces.html(person,'君主',{size});
  assert(markup.includes('src="'+at+person+'.webp"'),person+' '+size);
  assert.doesNotMatch(markup,/\sstyle=/);
  if(!person.endsWith('0032')&&['roster','library','battle'].includes(size)){
   assert.match(markup,/data-face-crop="s1000"/);
   assert.deepEqual(faces.asset(person,size).crop,[0,0,1]);
   assert.equal(faces.asset(person,size).width,1080);
  }else if(royal&&size==='roster')assert.match(markup,/data-face-crop="royal-159"/);
  assert.equal(markup.includes('data-face-crop'),!['duel','detail'].includes(size));
 }
 assert.equal(faces.asset(person).path,at+person+'.webp');
}
for(const [i,[key,id,mark,year,month,arc]] of rules.entries()){
 const leader=rows[i].ruler_person_id,date={year,month};
 const regular={year,month:month-1};
 set(regular);expect(leader,false);
 assert(!faces.imperial(rows[i],regular));
 if(arc){
  catalog.history_choices=[{kind:'historical_arc_'+arc}];
  set(date);expect(leader,false);
  delete catalog.history_choices;
 }
 set(date);
 for(let repeat=0;repeat<10;repeat++)expect(leader,true);
 // Looking at another opening must not reset the active game, or vice versa.
 const opt={enthroned:faces.imperial(rows[i],regular)};
 assert(!faces.html(leader,'',opt).includes('/imperial/'));
 assert(faces.imperial(rows[i],date));
 assert(faces.html(leader,'',{source:true}).includes('帝服繪像'));
 const prev=rows[i];
 rows[i]={...prev,standard:undefined};set(date);expect(leader,false);
 rows[i]={...prev,standard:['晉',year,month]};set(date);expect(leader,false);
 rows[i]={...prev,ruler_person_id:'san14-candidate-0526'};set(date);expect(leader,false);
 assert(!faces.imperial(rows[i],date));
 rows[i]=prev;set(date);expect(leader,true);
 set(regular);expect(leader,false);
 set(null);expect(leader,false);
 assert.equal(scans,renders);
}
const id=rows[0].ruler_person_id;
const base='/assets/court/rulers/';
frames.push(...['1','0'].map(portraitImperial=>({dataset:{portraitPerson:id,portraitSize:'detail',portraitImperial},setAttribute(){}})));
faces.refresh();
assert(frames[0].innerHTML.includes('/imperial/'));
assert(!frames[1].innerHTML.includes('/imperial/'));
assert(faces.failAsset(id,base+'imperial/'+id+'.webp'));
assert(!frames[0].innerHTML.includes('/imperial/'));
assert.equal(faces.failAsset(id,base+'imperial/thumb/'+id+'.webp'),false);
assert(frames.every(el=>el.innerHTML.includes(base+id+'.webp')));
assert.equal(scans,renders);
console.log('4 rulers, 5 sizes, '+renders+' dated renders, '+scans+' faction reads. Choice, restoration, preview isolation, succession and both fallback paths passed.');
