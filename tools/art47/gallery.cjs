'use strict';
const sharp=require('sharp'),fs=require('node:fs'),{execFileSync}=require('node:child_process');
const {boards}=require('./strings.cjs');
const {rows,regent}=require('./pack.cjs');
const dir='build/art31/local/covers40/oil47/';
const docs='docs/verification/art47/';
const previous='cd00d425747b885542d8c5953e127aa70f303ad2';
const baseline={
 'record-179.webp':'a45efb89615aa8cdc224f05463722a6244e1ed00'
};
for(const id of [...Object.keys(boards),'record-007','ganlu'])baseline[id+'.webp']=previous;
const old=f=>execFileSync('git',['show',(baseline[f.split('/').pop()]||
 '5f8129bd652e9d2aaa1e04358acc4537785b1e2d')+':'+f],{maxBuffer:8<<20});
const src='game/assets/loading/history/';
const sequence=['191-10','record-179','record-155','record-163',...rows.map(r=>r.id)];
const ids=[...new Set(sequence)];
const crops={'record-007':[1674,352,386],ganlu:[2930,88,866],'record-155':[2480,65,1200],'191-10':[3120,420,616]};
async function grid(out,images,width,height,n){
 const layers=await Promise.all(images.map(async (file,j)=>({
   input:await sharp(file).resize(width,height,{fit:'contain'}).png().toBuffer(),
   left:(width+2)*(j%n),top:(height+2)*Math.floor(j/n)
 })));
 await sharp({create:{width:(width+2)*n-2,height:(height+2)*Math.ceil(images.length/n)-2,channels:3,background:'#1a1b17'}})
   .composite(layers).jpeg({quality:95,chromaSubsampling:'4:4:4'}).toFile(docs+out+'.jpg');
}
async function run(){
 for(const sub of ['before','after','large','detail','prior'])fs.mkdirSync(dir+sub,{recursive:true});
 fs.copyFileSync(src+'record-183.webp',dir+'style.webp');
 await sharp('build/art47/input/model.png').webp({quality:95}).toFile(dir+'crown.webp');
 const interim=await regent(false),final=await regent();
 // The second pass is restricted to the headdress, leaving the eyes,
 // mouth, hand, collar and clothing byte-identical before compression.
 const rgb=im=>sharp(im).removeAlpha().raw().toBuffer();
 const [a,b]=await Promise.all([rgb(interim.scene),rgb(final.scene)]);
 let changed=0;
 for(let i=0;i<a.length;i+=3){
   if(a[i]===b[i]&&a[i+1]===b[i+1]&&a[i+2]===b[i+2])continue;
   const x=i/3%1672,y=Math.floor(i/3/1672);
   // Both brows slope down to the right. Stop the correction above their
   // inner ends, allowing the crown to follow the temple towards the ear.
   const forehead=316+Math.max(0,x-1280)*0.44;
   if(x<1215||x>1490||y<116||y>370||(x<1330&&y>forehead))throw Error('outside crown '+[x,y]);
   changed++;
 }
 if(!changed)throw Error('missing crown correction');
 console.log('Fitting correction pixels',changed);
 const [x,y,size]=crops['record-155'];
 await sharp(interim.largeScene).extract({left:x,top:y,width:size,height:size})
   .webp({lossless:true}).toFile(dir+'first-fit.webp');
 fs.writeFileSync(dir+'original.webp',execFileSync('git',['show','b0fb8a1ee17540b07b8ee4eb98a9aea8e7c6cb81:'+src+'191-10.webp']));
 const data=[],crowns=[];
 for(const id of ids){
   const {cn,target,large}=rows.find(r=>r.id===id);
   const file=id+'.webp';
   fs.writeFileSync(dir+'before/'+file,old(target));
   fs.copyFileSync(target,dir+'after/'+file);
   fs.copyFileSync(large,dir+'large/'+file);
   const crop=id==='record-179'?[1010,91,947]:crops[id]||boards[id]?.crop.map(v=>Math.round(v*3840/1672));
   if(crop){
     const [left,top,width]=crop;
     const prior=id==='191-10'?await sharp('build/art47/input/191-10.png').resize(3840,2160).png().toBuffer():old(large);
     for(const [folder,image] of [['prior',prior],['detail',large]]){
       const out=dir+folder+'/'+file;
       const x=id==='record-179'&&folder==='prior'?1190:left;
       await sharp(image).extract({left:x,top,width,height:width}).webp({lossless:true}).toFile(out);
       if(!['record-155','record-179','191-10'].includes(id))crowns.push(out);
     }
   }
   data.push({id,title:cn,detail:!!crop});
 }
 for(const [i,b] of Object.entries(require('../../docs/verification/art37/base.json'))){
   if(!/royal/i.test(b.group))continue;
   const id='royal-'+i,file=id+'.webp',asset='game/'+b.path;
   fs.writeFileSync(dir+'before/'+file,execFileSync('git',['show',previous+':'+asset]));
   fs.copyFileSync(asset,dir+'after/'+file);
   data.push({id,title:b.name+' · '+b.look,portrait:true,mirror:b.mirror});
 }
 fs.writeFileSync(dir+'index.html',fs.readFileSync(__dirname+'/gallery.html','utf8').replace('/*DATA*/',JSON.stringify(data)));
 await grid('courts',crowns,408,408,4);
 const focus=data.slice(0,3).flatMap(({id})=>[dir+'before/'+id+'.webp',dir+'after/'+id+'.webp']);
 await grid('changes',[dir+'original.webp',dir+'style.webp',...focus],744,419,2);
 await grid('regent',['prior','detail'].map(d=>dir+d+'/record-155.webp'),480,480,2);
 await grid('fit',[dir+'first-fit.webp',dir+'detail/record-155.webp'],640,640,2);
 await grid('eyes',['prior','detail'].map(d=>dir+d+'/191-10.webp'),480,480,2);
 await grid('didao',['prior','detail'].map(d=>dir+d+'/record-179.webp'),500,500,2);
 await grid('caopi',['prior','detail'].map(d=>dir+d+'/record-062.webp'),540,540,2);
 await grid('scale',['record-020','record-154','record-143'].flatMap(id=>
   ['prior','detail'].map(d=>dir+d+'/'+id+'.webp')),500,500,2);
 await grid('materials',['royal-7','royal-1173','royal-599'].flatMap(id=>
   ['before','after'].map(d=>dir+d+'/'+id+'.webp')),516,516,2);
 await grid('series',['record-011','191-10','record-012','record-178','record-179','record-180',
  'record-154','record-155','record-156','record-162','record-163','record-164'].map(id=>src+id+'.webp'),440,248,3);
 console.log(dir,ids.length,'covers');
}
run().catch(err=>{console.error(err);process.exitCode=1});
