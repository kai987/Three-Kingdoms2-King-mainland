// Layout for the image model only. Never used as a source for a shipping crop.
const fs=require('fs'),sharp=require('sharp'),b='build/art39/'
async function guide(key,slots){
 const n=slots.length,cols=n===6?3:n===1?1:2,rows=n/cols,s=400,layers=[]
 for(const [i,slot] of slots.entries()){
  let input=b+'measure/'+slot+'.png',w=310
  if(!fs.existsSync(input))throw Error(slot)
  layers.push({input:await sharp(input).resize(w).png().toBuffer(),left:i%cols*s+(s-w)/2,top:Math.floor(i/cols)*s+62})
 }
 await sharp({create:{width:s*cols,height:s*rows,channels:3,background:'#677f81'}}).composite(layers).png().toFile(b+'ref/'+key+'.png')
}
(async()=>{for(const [key,slots] of Object.entries(require('../../docs/verification/art39/slots.json')))await guide(key,slots)})()
