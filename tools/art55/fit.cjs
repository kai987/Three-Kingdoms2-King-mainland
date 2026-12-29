// Refine headroom on native square crops with an otherwise clean first measurement.
// Never reframe an angle, detection, identity, or resemblance failure.
const fs=require('node:fs'),assert=require('node:assert/strict'),sharp=require('sharp')
const {dir,docs,sha}=require('./plan.cjs')
const {collect}=require('./results.cjs')
const archive=docs+'first-framing.json'
const initial=fs.existsSync(archive)?JSON.parse(fs.readFileSync(archive)):{}
async function run(){
 if(process.argv.includes('--record')){
  const {missing,rows}=collect()
  for(const id of missing){
   for(const t of rows[id]){
    if(t.reason!=='edge'||initial[t.source]||t.side>=1080)continue
    const key=t.source.split('-')[0]
    initial[t.source]=JSON.parse(fs.readFileSync(dir+'scores/'+key+'.json'))[t.source]
   }
  }
 }
 const changed=new Set()
 for(const [source,t] of Object.entries(initial)){
  const [key,slot]=source.split('-')
  const file=dir+'cuts/'+key+'.json',sheet=JSON.parse(fs.readFileSync(file)),idx=+slot-1,n=sheet.x.length-1
  const cell=sheet.cells[source]
  if(cell.sha!==t.sha){assert(cell.initial===t.sha);continue}
  assert(!t.reason||t.reason==='edge')
  const x=idx%n,y=Math.floor(idx/n)
  const left0=sheet.x[x]+3,top0=sheet.y[y]+3
  const bottom=sheet.y[y+1]-3,right=sheet.x[x+1]-3
  const head=t.top+t.gap
  const side=Math.floor(Math.min(t.side-1,(head-top0)/.051,(bottom-head)/.93))
  if(side<Math.max(274,t.side*.81)){delete initial[source];continue}
  const top=Math.max(top0,Math.min(bottom-side,Math.round(head-side*.065)))
  const left=Math.floor((right+left0-side)/2),gap=head-top
  assert(gap>=.05*side&&gap<=.10*side)
  const src=fs.readFileSync(dir+'raw/'+key+'.png')
  assert.equal(sha(src),sheet.sha)
  const data=await sharp(src).removeAlpha().extract({left,top,width:side,height:side}).webp({quality:96,smartSubsample:true}).toBuffer()
  fs.writeFileSync(dir+'chips/'+source+'.webp',data)
  sheet.cells[source]={...cell,left,top,side,gap,initial:t.sha,sha:sha(data)}
  fs.writeFileSync(file,JSON.stringify(sheet)+'\n')
  changed.add(key)
 }
 if(process.argv.includes('--record'))fs.writeFileSync(archive,JSON.stringify(initial,null,1)+'\n')
 for(const k of changed)fs.rmSync(dir+'scores/'+k+'.json',{force:true})
 console.log('Reframed for headroom',Object.keys(initial).length,'reassess',changed.size)
}
run().catch(e=>{console.error(e);process.exitCode=1})
