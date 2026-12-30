// Compare the same subject area of standard and 4K images at equal scale.
const sharp=require('sharp'),fs=require('node:fs'),crypto=require('node:crypto')
const base='game/assets/loading/',sha=b=>crypto.createHash('sha256').update(b).digest('hex')
async function scan(f) {
 const bytes=fs.readFileSync(f),s=sharp(bytes),{width,height}=await s.metadata()
 const data=await s.resize(960,540,{fit:'fill'}).removeAlpha().toColourspace('srgb').raw().toBuffer()
 const luma=await sharp(data,{raw:{width:960,height:540,channels:3}}).extract({left:300,top:70,width:630,height:400}).greyscale().raw().toBuffer()
 let edges=0,sat=0
 for(let i=0;i<data.length;i+=3)sat+=Math.max(data[i],data[i+1],data[i+2])-Math.min(data[i],data[i+1],data[i+2])
 for(let i=631;i<luma.length-631;i++)if(i%630>0&&i%630<629)edges+=Math.abs(4*luma[i]-luma[i-1]-luma[i+1]-luma[i-630]-luma[i+630])
 return {width,height,edges:+(edges/luma.length).toFixed(2),chroma:+(sat*3/data.length).toFixed(2),sha:sha(bytes),luma}
}
async function run(){
 console.log('file,width,height,edge,chroma,large_width,large_height,large_edge,mae,sha,large_sha')
 for(const dir of ['history/','']){
  const keys=fs.readdirSync(base+dir).filter(k=>k.endsWith('.webp')).sort()
  for(const k of keys){
   const a=await scan(base+dir+k),b=await scan(base+dir+'4k/'+k)
   let difference=0
   for(let i=0;i<a.luma.length;i++)difference+=Math.abs(a.luma[i]-b.luma[i])
   console.log([dir+k,a.width,a.height,a.edges,a.chroma,b.width,b.height,b.edges,(difference/a.luma.length).toFixed(2),a.sha,b.sha].join(','))
  }
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
