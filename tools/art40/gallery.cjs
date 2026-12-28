'use strict';
// Local review only. Never add the review page to the web bundle.
const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
const sharp=require('sharp');
const rows=require('./scope.json');
const {boards}=require('./regalia.cjs');
const previous='2ac9f115cf20ddb110bee22c2311646c9eb0c4ab';
const base='b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81';
const out='build/art31/local/covers40/';
const source=process.env.ART40_INPUT || 'build/art40/input';
async function build(){
  for(const dir of ['before','draft','now','4k'])fs.mkdirSync(out+dir,{recursive:true});
  const data=[];
  for(const {id,title,cn,special,revision,attireOnly,hero,target,large,restoreOriginal} of rows){
    const key=id+'.webp';
    fs.writeFileSync(out+'before/'+key,execFileSync('git',['show',(restoreOriginal?previous:base)+':'+target],{maxBuffer:8<<20}));
    fs.copyFileSync(target,out+'now/'+key);
    fs.copyFileSync(large,out+'4k/'+key);
    const draft=Boolean(hero || (revision && !attireOnly));
    if(draft)await sharp(path.join(source,id+'.png')).webp({quality:94,effort:3,smartSubsample:true}).toFile(out+'draft/'+key);
    data.push({id,title,cn,special,revision,draft,hero,restoreOriginal,crown:Object.hasOwn(boards,id)});
  }
  fs.copyFileSync('game/assets/loading/history/record-183.webp',out+'master.webp');
  for(const file of ['crowns.jpg','weapons.jpg'])fs.copyFileSync('docs/verification/art40/'+file,out+file);
  const template=fs.readFileSync('tools/art40/gallery.html','utf8');
  fs.writeFileSync(out+'index.html',template.replace('@ROWS@',JSON.stringify(data)));
  console.log(path.resolve(out+'index.html'));
}
build().catch(err=>{console.error(err);process.exitCode=1});
