/* Three immutable civil templates get HD assets without changing identities. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const {create}=require('../game/portraits.js'),{check}=require('../tools/civil-portraits/build.cjs');
assert.equal(check().portraits,3);
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const originalHashes=['a38597416450cb9032c7f54203dfafd70bc747c3dadebb49c6854752b6542b3a','c50b0fe4e7a0589c0e14a21bd2cbe1002c1cb7b9a64dcfa3c7ba1d8a01f7dfc3','28238152a87b79fcbdeeff9c952f52db5c65d30704f564d892feb98629bac834'];
for(let i=1;i<=3;i++)assert.equal(sha(fs.readFileSync(`game/assets/civil-staff/clerk-${i}.png`)),originalHashes[i-1],'Keep every native32x40 file byte-identical');
const frames=[],doc={querySelectorAll:()=>frames,addEventListener(){},createElement(){return{setAttribute(){},textContent:'',className:''};}},i18n={locale:'zh-Hant',t:value=>value};
let portraits=create({document:doc,i18n,fetch:async()=>({ok:true,json:async()=>({schema:'tk2-portraits-v1',width:32,height:40,people:{}})})});
const pool={people:[1,2,3].map((n)=>({id:`clerk-${String(n).padStart(6,'0')}`,name:'文吏'+n,portrait:'clerk-'+n}))},before=JSON.stringify(pool);
portraits.registerGenerated(pool);
for(let i=1;i<=3;i++){
 const id='clerk-'+String(i).padStart(6,'0'),key='clerk-'+i,row=portraits.entry(id),asset=portraits.asset(id);
 assert.equal(row.path,`/assets/court/people/clerk-0${i}.webp`);
 assert.equal(asset.width,274);assert.equal(asset.height,274);assert.equal(portraits.personId({},id),id);
 assert.equal(row.path,portraits.civilAsset('clerk-0'+i).path);
 for(const size of ['roster','library','battle','duel','detail'])assert(portraits.html(id,'文吏',{size}).includes(`src="${asset.path}"`));
 for(const locale of ['zh-Hant','ja']){const html=portraits.civilHtml(key,'<文吏>',{locale,className:'event-staff-face'});assert(html.includes('width="274" height="274"'));assert(html.includes('event-staff-face'));assert(html.includes('&lt;文吏&gt;'));assert(html.includes(locale==='ja'?'架空の文吏':'架空文吏'));}
 assert(!portraits.failAsset(id,'/assets/court/people/another.webp'));assert.equal(portraits.asset(id).path,asset.path);
 assert(portraits.failAsset(id,row.path));assert.equal(portraits.asset(id),null);assert(!portraits.html(id,'文吏').includes('<img'));
}
assert.equal(JSON.stringify(pool),before,'Asset registration and failures do not mutate generated people or saved portrait keys');
// Civil cards and event snapshots share the same fallback policy even when an
// event refers to an expired candidate absent from the current runtime pool.
const fallback=create({document:doc,i18n}),key='clerk-2',painted='/assets/court/people/clerk-02.webp';
function image(src){const attrs={'data-civil-portrait':key,src},img={className:'event-staff-face',replaced:null,hasAttribute:k=>Object.hasOwn(attrs,k),getAttribute:k=>attrs[k],setAttribute(k,v){attrs[k]=v;},replaceWith(node){this.replaced=node;}};return img;}
for(const img of [image(painted),image(painted)]){
 fallback.imageError({target:img});
 assert(img.replaced);assert.equal(img.replaced.textContent,'');
 assert(!fallback.civilHtml(key,'文吏').includes('<img'),'Failed paintings never revert to archived images');
}
assert(fallback.civilHtml('clerk-1','文吏').includes('/people/clerk-01.webp'),'One missing template cannot poison another');
for(const key of ['local-xiongnu-1','local-zhouhu-12','local-zhouhu-17']){
 const path='/assets/frontier/'+key+'.webp';
 assert.equal(fallback.civilAsset(key).path,path);
 assert(fs.existsSync('game'+path));
 for(const locale of ['zh-Hant','ja'])assert(fallback.civilHtml(key,'',{locale,className:'event-staff-face'}).includes(path));
}
for(const invalid of ['local-zhouhu-0','local-zhouhu-18','local-zhouhu-01','local-../-1','clerk-4','../clerk-1','clerk-1?x=1','https://evil.example/a.png','" onerror="x']){assert.equal(fallback.civilAsset(invalid),null);assert(!fallback.civilHtml(invalid,'文吏').includes('<img'));}
assert(!fallback.civilHtml('clerk-1','文吏',{className:'" onerror="x'}).includes('onerror'));
const staff=require('../game/civil-staff.js');assert(staff.portrait(pool.people[0]).includes('/assets/court/people/clerk-01.webp'));
const fresh={people:Array.from({length:10},(_,i)=>({id:`clerk-${String(i+100).padStart(6,'0')}`,portrait:`clerk-${String(i+1).padStart(2,'0')}`}))};
portraits=create({document:doc,i18n});
portraits.registerGenerated(fresh);
for(const person of fresh.people){
 const path=`/assets/court/people/${person.portrait}.webp`;
 assert.equal(portraits.asset(person.id).path,path);
 assert.equal(portraits.asset(person.id).width,274);
 assert(portraits.html(person.id,'文吏',{size:'battle'}).includes(path));
 assert(portraits.civilHtml(person.portrait,'文吏',{className:'event-staff-face'}).includes(path));
 assert(staff.portrait(person).includes(path));
 assert(portraits.failAsset(person.id,path));
 assert.equal(portraits.asset(person.id),null);
 assert.equal(portraits.civilAsset(person.portrait),null);
}
for(const invalid of ['clerk-00','clerk-11','clerk-010','clerk-08.png','clerk-09?x=1'])assert.equal(fallback.civilAsset(invalid),null);
const dialogue=require('../game/dialogue.js'),css=fs.readFileSync('game/events.css','utf8');
const digests=new Set();
for(const role of 'ruler officer messenger clerk merchant doctor teacher recruit soldier steward attendant'.split(' ')){
 const name=role==='officer'?'soldier':role;
 for(const language of ['ja','zh-Hant'])for(const compact of [true,false]){
  const markup=dialogue.html([{role,name:'書記',text:'…'}],{language,compact});
  assert(markup.includes('data-dialogue-role="'+role+'"'));
  assert(!markup.includes('>書<'));
 }
 assert(css.includes('assets/court/people/'+name+'.webp'));
 digests.add(sha(fs.readFileSync('game/assets/court/people/'+name+'.webp')));
}
for(const person of fresh.people)digests.add(sha(fs.readFileSync('game'+staff.portrait(person).match(/src="([^"]+)"/)[1])));
assert.equal(digests.size,20);
console.log('Civil portraits: archival hashes, 3 legacy keys, 10 new portraits and 11 dialogue roles, failure, locale and snapshot checks passed');

// Resolve every retired v1 template through the same regional and gender slot.
require('../game/officer-paintings.js');
const revisions=require('../game/config/portrait-revisions.json');
const retired=Object.keys(revisions).filter(k=>revisions[k].after===null);
assert.equal(retired.length,44);
for(const file of retired){
 const [,prefix,n]=file.match(/^assets\/frontier\/(local-[a-z_]+-)([1-5])\.webp$/);
 const old=prefix+n,next=prefix+(Number(n)+12);
 assert(!Object.hasOwn(ClerkBusts,old)&&Object.hasOwn(ClerkBusts,next));
 const asset=portraits.civilAsset(old);
 assert.equal(asset.path,'/assets/frontier/bust/'+next+'.webp');
 assert(fs.existsSync('game'+asset.path));
 assert(portraits.civilHtml(old,'文吏').includes(asset.path));
}
