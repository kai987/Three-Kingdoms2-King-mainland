// Read-only gallery. The 1080px links use the exact game bytes. Only the
// presentation is mirrored, for the same two costume keys as in the game.
'use strict';
const fs=require('node:fs');
const sharp=require('sharp');
const assert=require('node:assert/strict');
const {original,base,hash}=require('./assemble.cjs');
const installed=require('../../docs/verification/art45/installed.json');
const rows=require('../art40/scope.json');
const dir='build/art31/local/covers40/oil45/';
const docs='docs/verification/art45/';
const people=[
 ['cao','曹操','river-dusk','record-143',[1169,1171,1170]],
 ['liu','刘备','212-12','record-154',[1172,1174,1173]],
 ['sun','孙权','215-08','record-163',[1175,1179,1177,1176,1180,1178]]
];
async function sheet(ids,file,n,w,old=false){
 const layers=[];
 for(const i of ids){
  const b=base[i],source='game/'+b.path;
  for(const image of old?[original(source),fs.readFileSync(source)]:[fs.readFileSync(source)]){
   const input=await sharp(image).flop(b.mirror).resize(w).png().toBuffer();
   layers.push({input,left:(w+4)*(layers.length%n),top:(w+4)*Math.floor(layers.length/n)});
  }
 }
 await sharp({create:{width:n*(w+4)-4,height:(w+4)*layers.length/n-4,channels:3,background:'#1c1916'}})
     .composite(layers).jpeg({quality:94,chromaSubsampling:'4:4:4'}).toFile(docs+file+'.jpg');
}
async function gallery(){
 fs.mkdirSync(dir,{recursive:true});
 const albums=[];
 for(const [key,name,cover,formal,ids] of people){
  const covers=[cover,formal].map(id=>{
    const r=rows.find(x=>x.id===id);
    const src=id+'.webp';
    fs.copyFileSync(r.target,dir+src);
    return {src,title:r.title};
  });
  const looks=ids.map(id=>{
    const b=base[id],file='game/'+b.path,art=installed['/'+b.path];
    const old=original(file),current=fs.readFileSync(file);
    assert.equal(hash(current),art.sha);
    assert.equal(hash(old),art.old);
    fs.writeFileSync(dir+id+'-old.webp',old);
    fs.writeFileSync(dir+id+'.webp',current);
    return {id,mirror:b.mirror,label:b.look};
  });
  albums.push({key,name,covers,looks});
  await sheet(ids,key,2,500,true);
 }
 await sheet(people.flatMap(p=>p[4]),'all',3,460);
 const {review}=require('../../docs/verification/art45/audit.json');
 await sheet(review.flatMap(([a,b])=>[a,b]),'review',2,328);
 const html=fs.readFileSync('tools/art45/gallery.html','utf8').replace('/*ALBUMS*/',JSON.stringify(albums));
 fs.writeFileSync(dir+'index.html',html);
 console.log(dir);
}
gallery().catch(e=>{console.error(e);process.exitCode=1});
