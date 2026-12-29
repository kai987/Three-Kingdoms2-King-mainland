// Assemble pose references only. The game never uses pixels from these guides.
const sharp=require('sharp'),fs=require('node:fs'),assert=require('node:assert/strict')
const b='build/art36/',d='docs/verification/art36/'
const get=n=>JSON.parse(fs.readFileSync(d+n+'.json'))
const pages=get('first'), slots=get('slots'),registry=JSON.parse(fs.readFileSync('docs/verification/art31/selected.json'))
if(fs.existsSync(d+'retakes.json')) Object.assign(pages,get('retakes'))
async function main(){
 fs.mkdirSync(b+'ref',{recursive:true})
 for(const p of process.argv.length>2?process.argv.slice(2):Object.keys(pages)){
  const chips=[]
  for(const [i,n] of pages[p].entries()){
   const id=typeof n==='number'?slots[n].ref:n.ref
   const buf=fs.readFileSync('game/assets/frontier/bust/'+id+'.webp')
   assert.equal(require('crypto').createHash('sha256').update(buf).digest('hex'),registry[id][4])
   const pad=p<='k004'?6:20
   const input=await sharp(buf).extend({extendWith:'copy',top:pad,bottom:pad,left:pad,right:pad}).png().toBuffer()
   chips.push({input,left:i%4*362+44-pad,top:Math.floor(i/4)*362+44-pad})
  }
  await sharp({create:{width:1448,height:1086,channels:3,background:'#49605c'}}).composite(chips).png().toFile(b+'ref/'+p+'.png')
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
