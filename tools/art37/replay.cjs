// From this project root, run with the extracted archive's art37/raw path.
// Verify the annotated crop of every take without the landmark models.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const sharp=require('sharp'),hash=data=>require('node:crypto').createHash('sha256').update(data).digest('hex')
const doc='docs/verification/art37'
const read=k=>JSON.parse(fs.readFileSync(doc+'/'+k+'.json'))
const pages={...read('first'),...read('retakes')},all=read('all'),sheets=read('sheets')
const base=read('base'),prompts=read('prompts')
const {installed}=require('./proof.cjs')
async function run(){
 assert.deepEqual(Object.keys(pages).sort(),Object.keys(sheets).sort())
 const used=new Set(),checked=new Set()
 for(const [k,s] of Object.entries(sheets)){
  const src=fs.readFileSync(path.join(process.argv[2]||'build/art37/raw',k+'.png'))
  assert.equal(hash(src),s.sha,k)
  assert.equal(hash(prompts[k]),s.prompt,k)
  const {width,height}=await sharp(src).metadata()
  const {grid,ids}=pages[k]
  assert.equal(width,height)
  assert(ids.length<=grid*grid)
  const cuts=[]
  for(const [j,id] of ids.entries()){
   const name=k+'-'+String(j+1).padStart(2,'0'),rec=all[name]
   assert.equal(rec.id,id)
   checked.add(name)
   if(!rec.sha){assert.equal(rec.reason,'short');continue}
   const {left,top,side}=rec
   const centerX=(j%grid+.5)*width/grid,centerY=(Math.floor(j/grid)+.5)*height/grid
   assert(left<centerX&&left+side>centerX&&top<centerY&&top+side>centerY)
   for(const [x,y,w] of cuts)assert(x+w<=left||left+side<=x||y+w<=top||top+side<=y,name)
   cuts.push([left,top,side])
   const chip=await sharp(src).removeAlpha().extract({left,top,width:side,height:side}).webp({quality:96,smartSubsample:true}).toBuffer()
   assert.equal(hash(chip),rec.sha,name)
   const file='/'+base[id].path
   const t=installed[file]
   if(t.source===name){
    assert(!rec.reason)
    for(const [key,v] of Object.entries(rec))assert.equal(t[key],v)
    assert(fs.readFileSync('game'+file).equals(chip),name)
    used.add(name)
   }
  }
 }
 assert.equal(checked.size,Object.keys(all).length)
 assert.equal(used.size,1282)
 console.log(Object.keys(sheets).length,'originals',checked.size,'cells',used.size,'installed, byte-identical')
}
run().catch(e=>{console.error(e);process.exitCode=1})
