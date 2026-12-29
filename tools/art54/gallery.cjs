'use strict';
// Static local proof pairs. Only ship the WebPs in game/assets.
const {base,docs,dir,old,sha}=require('./plan.cjs');
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const out=process.env.ART54_OUT||'build/art31/local/officers54/';
const refs=require('../../docs/verification/art54/references.json');
const catalog=fs.readFileSync('game/loading-cover.js','utf8');
const titles=Object.fromEntries([...catalog.matchAll(/\["mainland[^"]*","([^"]+)","[^"]+","([^"]+)"/g)].map(m=>[m[1],m[2]]));
for(const row of require('../art40/scope.json'))titles[row.id]=row.cn;
Object.assign(titles,{xiaoyao:'逍遥津之战',yiling:'夷陵之战','white-robes':'白衣渡江'});
const pending=process.argv.includes('--preview');
const data=pending?Object.values(require('./results.cjs').collect().selected):Object.values(require('../../docs/verification/art54/installed.json'));
const rows=[];
for(const f of ['old','refs','new','covers'])fs.mkdirSync(out+f,{recursive:true});
for(const {id,side,source,sha:hash} of data){
 const {name,key,path:file,group}=base[id];
 const t={name,key,id,group,side,flip:base[id].mirror};
 const bytes=fs.readFileSync(pending?dir+'chips/'+source+'.webp':'game/'+file);
 assert.equal(sha(bytes),hash);
 fs.writeFileSync(out+'old/'+id+'.webp',old(id));
 fs.writeFileSync(out+'new/'+id+'.webp',bytes);
 if(refs[id]){
  const {path:cover,sha:digest}=refs[id];
  assert.equal(sha(fs.readFileSync(cover)),digest);
  t.cover=path.basename(cover);
  t.title=titles[t.cover.slice(0,-5)]||t.cover.slice(0,-5);
  fs.copyFileSync(cover,out+'covers/'+t.cover);
  fs.copyFileSync(dir+'ref/cover-'+id+'.png',out+'refs/'+id+'.png');
 }
 rows.push(t);
}
const markup=fs.readFileSync(__dirname+'/gallery.html','utf8').replace('__ROWS__',JSON.stringify(rows));
fs.writeFileSync(out+'index.html',pending?markup.replace('<a href="./pairs.html">相似画像</a>',''):markup);
console.log(out,rows.length);
if(!pending){
 const {review}=require('../../docs/verification/art54/audit.json');
 const faces={},staged=new Set(rows.map(t=>t.id));
 const ordered=review.slice().sort((a,b)=>b[2]-a[2]);
 for(const [a,b] of ordered)for(const id of [a,b]){
  if(faces[id])continue;
  const {name,group,mirror,path:file}=base[id];
  faces[id]=[name,group.toLowerCase().includes('later')?'晚年':group.toLowerCase().includes('royal')?'帝服':'常服',mirror];
  if(!staged.has(id))fs.copyFileSync('game/'+file,out+'new/'+id+'.webp');
 }
 const sheet=fs.readFileSync(__dirname+'/pairs.html','utf8');
 const head=markup.slice(0,markup.indexOf('<header>')).replace('写实历史油画','相似画像复核');
 fs.writeFileSync(out+'pairs.html',head+sheet.replace('__DATA__',JSON.stringify({faces,ordered})));
}
