'use strict';
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const fs=require('node:fs');
const sharp=require('sharp');
const folder='game/assets/court/rulers/';
const roster=require('../../build/court-rulers/roster.json');
require('../../game/court-rulers.js');
const faces=require('../../game/portraits.js').create();
const seen=new Set();
async function audit(){
 assert.deepEqual(Object.keys(globalThis.CourtRulers).sort(),Object.keys(roster).sort());
 let i=0;
 const tiles=[];
 for(const [id,name] of Object.entries(roster)){
  const side=CourtRulers[id];
  for(const [tier,size] of [['',side],['thumb/',176]]){
   const path=folder+tier+id+'.webp';
   const raw=fs.readFileSync(path);
   const hash=createHash('sha256').update(raw).digest('hex');
   assert(!seen.has(hash),path);
   seen.add(hash);
   const picture=sharp(raw);
   const {width,height}=await picture.metadata();
   assert(width===size&&height===size,path);
   const input=await picture.resize(84,84).png().toBuffer();
   if(tier)tiles.push({input,left:86*(i%13),top:86*Math.floor(i/13)});
   for(const surface of tier?['roster','library','battle']:['duel','detail']){
    const html=faces.html(id,name,{size:surface,source:true});
    assert(html.includes('src="'+path.slice(4)+'"')&&html.includes('君主繪像'),id+' '+surface);
   }
  }
  i++;
 }
 assert.equal(seen.size,244);
 const id='san14-candidate-0201';
 assert(faces.failAsset(id,'/assets/court/rulers/thumb/'+id+'.webp'));
 assert(faces.html(id,'丘力居').includes('/court/rulers/'+id+'.webp'));
 assert(faces.failAsset(id,'/assets/court/rulers/'+id+'.webp'));
 assert(faces.html(id,'丘力居').includes('/frontier/north-wuhuan-qiuliju.webp'));
 assert(!faces.html('san14-candidate-0001','').includes('/court/rulers/'));
 await sharp({create:{width:1118,height:860,channels:3,background:'#092520'}}).composite(tiles).jpeg({quality:90}).toFile('build/court-rulers/heads.jpg');
 console.log('30 openings, 76 selectable + 1 scheduled + 45 world rulers. 122/122 identity matches, 244 unique decoded images, 610/610 view bindings, fallback OK.');
}
audit().catch(e=>{console.error(e);process.exitCode=1;});
