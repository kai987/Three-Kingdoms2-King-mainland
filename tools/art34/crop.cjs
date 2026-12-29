// Direct extraction only. No resizing at any stage from the original atlas.
const assert=require('node:assert/strict'),sharp=require('sharp'),fs=require('node:fs')
const root='build/art34/', people=JSON.parse(fs.readFileSync(root+'rows.json'))
const pages=Object.assign({},...fs.readdirSync(root).filter(n=>/^pages.*\.json$/.test(n)).map(n=>JSON.parse(fs.readFileSync(root+n))))
async function plate(name){
 const raw=fs.readFileSync(root+'raw/'+name+'.png')
 const {width,height}=await sharp(raw).metadata()
 // w002 has one extra background column at the far right. Cell origins are unchanged.
 assert.equal(width,name==='w002'?1449:1448,name)
 assert.equal(height,1086,name)
 for(const [i,id] of pages[name].entries()){
  const key=name+'-'+String(i+1).padStart(2,'0')
  assert(people[id] && people[id].n<274)
  const left=362*(i%4)+44,top=362*Math.floor(i/4)+44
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
