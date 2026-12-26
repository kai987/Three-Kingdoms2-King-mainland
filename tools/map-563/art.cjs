// Package two original source paintings. Keep portraits single-source.
const fs=require('node:fs'),sharp=require('sharp');
sharp.concurrency(1);
const [sheet,event]=process.argv.slice(2);
async function pack(){
 const file='game/officer-paintings.js',items=[];
 for(const [i,city] of ['ujjain','paithan','vijayapuri'].entries()){
  for(const [j,job] of ['chief','guard'].entries()){
   const key='world-'+city+'-'+job,k=2*i+j;
   const image=await sharp(sheet).extract({top:512*Math.floor(k/3),left:512*(k%3),width:512,height:512})
    .webp({quality:94}).toFile('game/assets/officers/'+key+'.webp');
   items.push(' "'+key+'": '+image.width+',');
  }
 }
 const registry=fs.readFileSync(file,'utf8');
 const centers=[[500,410,800,0],[510,400,780,0],[493,413,800,0],
                [510,435,830,0],[498,412,808,0],[527,419,800,0]];
 const framing=items.map((v,i)=>v.replace(' 512,',JSON.stringify(centers[i])+',')).join('\n');
 if(!registry.includes('"world-ujjain-chief"'))
  fs.writeFileSync(file,registry
   .replace(' "world-anuradhapura-guard"',items.join('\n')+'\n "world-anuradhapura-guard"')
   .replace(' "world-anuradhapura-chief"',framing+'\n "world-anuradhapura-chief"'));
 const img=await sharp(event).webp({quality:94}).toFile('game/assets/event-scenes/historical-arc-pallava.webp');
 console.log(items,img.width,img.height);
}
pack().catch(e=>{console.error(e);process.exitCode=1;});
