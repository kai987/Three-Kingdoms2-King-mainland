// Direct extraction only. No resizing at any stage from the original atlas.
const assert=require('node:assert/strict'),sharp=require('sharp'),fs=require('node:fs')
const root='build/art35/', people=JSON.parse(fs.readFileSync(root+'rows.json'))
const pages=Object.assign({},...fs.readdirSync(root).filter(n=>/^pages.*\.json$/.test(n)).map(n=>JSON.parse(fs.readFileSync(root+n))))
const yOffsets=JSON.parse(fs.readFileSync("docs/verification/art35/crops.json"))
async function plate(name){
 const raw=fs.readFileSync(root+'raw/'+name+'.png')
 const {width,height}=await sharp(raw).metadata()
 assert(Math.abs(width-1448)<=2,name)
 assert(Math.abs(height-1086)<=2,name)
 for(const [i,id] of pages[name].entries()){
  const key=name+'-'+String(i+1).padStart(2,'0')
  assert(people[id])
  const left=362*(i%4)+44,top=362*Math.floor(i/4)+(yOffsets[key]??44)
  assert(top%362>=41 && top%362<=47)
  await sharp(raw).removeAlpha().extract({left,top,width:274,height:274})
   .webp({quality:95,smartSubsample:true}).toFile(root+'candidates/'+key+'.webp')
 }
}
async function run(){
 const names=process.argv.slice(2)
 for(const name of (names.length?names:fs.readdirSync(root+'raw').filter(n=>n.endsWith('.png')).sort().map(s=>s.slice(0,-4)))){
  await plate(name)
 }
}
run().catch(e=>{console.error(e);process.exitCode=1})
