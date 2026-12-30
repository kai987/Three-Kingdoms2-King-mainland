'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process'),sharp=require('sharp');
const {list,assets:prior,work,source,hash}=require('./studies.cjs');
const {render}=require('./loom.cjs');
const {uncovered}=require('./paths.cjs');
const focus=require('../art52/focus.json');
const trial=require('../../docs/verification/art52/edition.json');
const prev='2d6ba1887731142f93cf7da170d3c036916a33bf';
const docs='docs/verification/art53/';
const out=path.join(process.env.ART53_OUT||'build/art31/local/covers40/oil53','/');
const read=f=>fs.readFileSync(f);
const save=(file,bytes)=>{
 fs.mkdirSync(path.dirname(out+file),{recursive:true});
 fs.writeFileSync(out+file,bytes);
};
const items=[],assets={},curves={},panels=[];
function record(file,body){
 const stamp=JSON.stringify(body,null,file==='rows.json'?0:2)+'\n';
 save(file,stamp);
 if(process.argv.includes('--record'))fs.writeFileSync(docs+file,stamp);
 else assert.equal(hash(read(docs+file)),hash(stamp),file);
}
async function painting(r){
 const {id,idx,x,y,w,h,sheet,cover}=r,f=id+'.webp';
 const {image,paths}=await render(r);
 const bytes=await image.png().toBuffer();
 const settings={quality:cover?95:96,effort:5,smartSubsample:true};
 const after=await sharp(bytes).webp(settings).toBuffer();
 const files=Object.entries(prior).filter(([,entry])=>entry.file.endsWith('/'+f));
 const target=files.find(([,a])=>a.file==='after/'+f)[0];
 const before=execFileSync('git',['show',prev+':'+target],{maxBuffer:4<<20});
 assert.equal(hash(before),prior[target].base);
 save('before/'+f,before);
 for(const [file,{base,file:name,sha:review}] of files){
   const data=name.startsWith('thumb/')?await sharp(after).resize(176).webp({...settings,quality:93}).toBuffer():
    name.startsWith('large/')?await sharp(bytes).resize(3840,2160).webp({...settings,quality:94,effort:3}).toBuffer():after;
   save(name,data);
   assets[file]={file:name,base,review,sha:hash(data)};
 }
 if(cover){
   const [left,top,size]=focus[id].region;
   for(const [kind,buffer] of Object.entries({before,after})){
     const section=await sharp(buffer).extract({left,top,width:size,height:size}).webp({lossless:true}).toBuffer();
     save(kind+'-detail/'+f,section);
   }
 }
 const rear=paths[1].map(line=>line.slice(1).map(([u,v])=>uncovered(idx,u,v)>.5?'1':'0').join(''));
 curves[id]={x,y,front:paths[0],rear:paths[1],visible:rear};
 items.push({...trial.items[idx],strands:12,sheet,region:[x,y,w,h],rearVisible:rear.join('').split('1').length-1});
 console.log(id,'rear',items.at(-1).rearVisible,'of 144');
}
async function build(){
 for(let i=0;i<7;i++){
   const base=source+'/panel'+i;
   const stamp=JSON.parse(read(base+'.json'));
   const bytes=read(base+'.png');
   const {width,height}=await sharp(bytes).metadata();
   const {W,H}=list.find(r=>r.sheet===i);
   assert(width>=W && height>=H && Math.abs(width/height-W/H)<.005);
   assert.deepEqual(stamp.refs,['build/art53/work/ref'+i+'.png','game/assets/loading/history/record-183.webp']);
   panels.push({width,height,ref:hash(read(work+'/ref'+i+'.png')),underpaint:hash(bytes),prompt:hash(read(base+'.json'))});
 }
 for(const r of list)await painting(r);
 assert.equal(items.length,31);
 assert.equal(Object.keys(assets).length,54);
 const style=read('game/assets/loading/history/record-183.webp');
 record('rows.json',curves);
 record('edition.json',{prev,style:hash(style),panels,items,assets});
 save('style.webp',style);
 save('index.html',read(__dirname+'/gallery.html').toString().replace('/*ITEMS*/',JSON.stringify(items)));
 if(process.argv.includes('--install')){
   // Validate every original before the first write. Preserve unrelated files.
   for(const [dest,v] of Object.entries(assets)){
     assert(dest.startsWith('game/assets/')&&[v.base,v.sha].includes(hash(read(dest))),dest);
     assert.equal(hash(read(out+v.file)),v.sha);
   }
   for(const [dest,v] of Object.entries(assets))fs.copyFileSync(out+v.file,dest);
   console.log('Installed',Object.keys(assets).length);
 }
}
build().catch(e=>{console.error(e);process.exitCode=1});
