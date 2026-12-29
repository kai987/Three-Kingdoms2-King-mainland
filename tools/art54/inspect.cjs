'use strict';
const sharp=require('sharp'),fs=require('node:fs');
const {dir,docs,base,old,range}=require('./plan.cjs'),{collect,hasFace}=require('./results.cjs');
const {selected,missing,rows}=collect();
async function board(items,name,cols,w){
 let layers=[];
 if(!items.length)return;
 for(const [j,imgs] of items.entries()){
   const n=imgs.length-1,x=(j%cols)*(n*w+4),y=Math.floor(j/cols)*(w+20);
   for(const [c,item] of imgs.slice(1).entries()){
     if(!item)continue;
     const input=await sharp(item).resize(w,w).png().toBuffer();
     layers.push({input,left:x+c*w,top:y});
   }
   layers.push({input:Buffer.from('<svg width="'+n*w+'" height="20"><text x="2" y="15" font-size="13" fill="#ecd6a1">'+imgs[0]+'</text></svg>'),left:x,top:y+w});
 }
 await sharp({create:{width:cols*((items[0].length-1)*w+4),height:Math.ceil(items.length/cols)*(w+20),channels:3,background:'#162422'}}).composite(layers).jpeg({quality:90}).toFile(dir+'check/'+name+'.jpg');
}
const chip=t=>t&&dir+'chips/'+t.source+'.webp';
const filled=Object.values(selected);
async function main(){
 for(const [name,vec] of [['gap',filled.filter(r=>r.gap/r.side<.037||r.gap/r.side>.116)],['match',filled.filter(r=>r.match<.68)],['bad',missing.map(i=>rows[i].at(-1))]]){
  const items=vec.map(t=>[t.source+' '+t.id,chip(t)]);
  for(let k=0;k<items.length;k+=80)await board(items.slice(k,k+80),name+k,10,104);
  console.log(name,vec.length);
 }
 const featured=range.filter(hasFace).map(i=>[i+' '+(selected[i]?.source||'unselected'),old(i),dir+'ref/cover-'+i+'.png',chip(selected[i]||rows[i]?.at(-1))]);
 for(let j=0;j<featured.length;j+=18)await board(featured.slice(j,j+18),'face'+j,3,116);
 const ages=range.filter(i=>base[i].group==='later').map(i=>{
    const other=range.find(n=>base[i].key===base[n].key&&base[n].group==='painting');
    return [other+' / '+i,chip(selected[other]||rows[other]?.at(-1)),chip(selected[i]||rows[i]?.at(-1))];
 });
 await board(ages,'ages',5,94);
 const report=process.argv.includes('--preview')?dir+'audit.json':docs+'audit.json';
 if(fs.existsSync(report)){
   const {review}=JSON.parse(fs.readFileSync(report));
   const current=i=>chip(selected[i])||'game/'+base[i].path;
   const grouped=review.filter(t=>t[2]>=.90).sort((a,b)=>b[2]-a[2]);
   await board(grouped.map(([i,j,m])=>[i+' / '+j+' '+m.toFixed(3),current(i),current(j)]),'close',5,94);
 }
 if(process.argv.includes('--all')){
   for(let k=0;k<range.length;k+=100){
     const chunk=range.slice(k,k+100).map(i=>[i+' '+(selected[i]?.source||'-'),chip(selected[i])]);
     await board(chunk,'all'+k,10,92);
   }
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
