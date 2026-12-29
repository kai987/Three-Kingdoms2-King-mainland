// Produce an offline gallery from verified originals and both 274 px encodings.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {createHash}=require('node:crypto')
const work='build/art33', docs='docs/verification/art33', dir=work+'/review'
const roster=Object.values(require('../../docs/verification/art31/portraits.json'))
const report=require('../../docs/verification/art33/results.json')
const subjects={
  'local-tsushima-2':'对马 02','clerk-12':'本土 12',
  'local-dayuan-2':'大宛 02','local-liangshao-1':'梁烧羌 01'
}
const pairs=[]
function copy(file,folder,name,sha){
  const target=folder+'/'+name
  const data=fs.readFileSync(file)
  if(sha)assert.equal(createHash('sha256').update(data).digest('hex'),sha)
  fs.mkdirSync(dir+'/'+folder,{recursive:true})
  fs.writeFileSync(dir+'/'+target,data)
  return target
}
for(const [id,name] of Object.entries(subjects)){
  const key=report.selected[id]
  const {crop,side,original,candidate,top,sha256,issues}=report.trials[key]
  assert.deepEqual(issues,[])
  const [[asset]]=roster.filter(row=>path.basename(row[0],'.webp')===id)
  const old=copy('game/assets/'+asset,'old',id+'.webp',sha256.original)
  const fresh=copy(work+'/preview/'+key+'.webp','fresh',id+'.webp',sha256.candidate)
  const raw=copy(work+'/raw/'+key+'.png','raw',id+'.png',sha256.master)
  const source=copy(work+'/input/'+id+'.png','input',id+'.png')
  pairs.push({name,crop,side,original,candidate,top,old,fresh,raw,source})
}
const page=fs.readFileSync(__dirname+'/review.html','utf8').replace('/*PAIRS*/[]',JSON.stringify(pairs))
fs.writeFileSync(dir+'/index.html',page)
