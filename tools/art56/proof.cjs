// Offline verification of the finished portraits. Replay can also check the archived master PNGs.
const assert=require('node:assert/strict'),fs=require('fs')
const {createHash}=require('node:crypto')
const root='docs/verification/art56/'
const read=f=>JSON.parse(fs.readFileSync(root+f+'.json'))
function proof(){
 const poses=require('../faces90/proof.cjs')
 const base=read('base'),chosen=read('chosen'),sheets={...read('first'),...read('extra')},family=new Map()
 const masters=read('sheets'),inputs=new Map(fs.readFileSync(root+'inputs.sha256','utf8').trim().split('\n').map(line=>{
  const [sha,path]=line.split(/\s+/)
  return [path,sha]
 }))
 assert.deepEqual(Object.keys(masters).sort(),Object.keys(sheets).sort())
 assert.equal(inputs.size,2*Object.keys(sheets).length)
 for(const [key,ids] of Object.entries(sheets)){
  assert(ids.length>0&&ids.length<=12,key)
  assert.deepEqual([masters[key].width,masters[key].height],[1448,1086])
  assert.equal(inputs.get('art56/raw/'+key+'.png'),masters[key].hash)
  assert(inputs.has('art56/raw/'+key+'.json'))
 }
 const reg=JSON.parse(fs.readFileSync('docs/verification/art31/portraits.json'))
 const selected=JSON.parse(fs.readFileSync('docs/verification/art31/selected.json'))
 const hashes=new Set(),old=new Set(Object.values(base).map(r=>r.h)),cells=new Set()
 assert.equal(old.size,1568)
 assert.deepEqual(Object.keys(base).sort(),Object.keys(chosen).sort())
 const totals=[0,0,0],pools=new Map()
 for(const [id,r] of Object.entries(base)){
  const t=chosen[id],{x,y,gap,chin,sha,cell}=t
  const [page,k]=cell.split('-')
  const i=Number(k)-1
  assert.equal(sheets[page][i],id)
  const originX=i%4*362,originY=Math.floor(i/4)*362
  assert(Number.isInteger(t.left)&&t.left>=originX&&t.left+274<=originX+362,id)
  assert(Number.isInteger(t.top)&&t.top>=originY&&t.top+274<=originY+362,id)
  assert.equal(t.id,id)
  assert(!t.reason&&!cells.has(cell)&&!hashes.has(sha)&&!old.has(sha),id)
  hashes.add(sha);cells.add(cell)
  assert(t.passes===2&&t.match>=.55&&t.edge<=90,id)
  assert(Math.abs(x)<=25&&y>-10&&y<=16&&(Math.abs(x)>=10||y<=0),id)
  assert(gap>=14&&gap<=27&&chin>=.48*274&&chin<=.80*274,id)
  const zone=(x,y)=>(x<=-10?'L':x>=10?'R':'F')+(y>=10?'U':'')
  assert.equal(zone(x,y),zone(r.x,r.y),id)
  const buf=fs.readFileSync(r.path)
  const next=poses.get(r.path.slice(4))
  if(next)assert.equal(next.before,sha,id)
  assert.equal(createHash('sha256').update(buf).digest('hex'),next?.after??sha,id)
  assert.equal(buf.toString('ascii',8,16),'WEBPVP8 ')
  assert.equal(buf.readUInt16LE(26)&16383,274)
  assert.equal(buf.readUInt16LE(28)&16383,274)
  if(id.startsWith('kin-')){
   totals[2]++
   assert.equal(r.path,'game/assets/frontier/'+id+'.webp')
   family.set(r.path,{old:r.h,sha})
  }else{
   totals[Number(r.pool!=='home')]++
   const sex=pools.get(r.pool)||[0,0]
   sex[r.sex]++
   pools.set(r.pool,sex)
   assert.deepEqual(reg[sha],[r.path.slice(12),'art56/'+cell,x,y,'art56/'+page,i,t.left,t.top,274,274])
   if(r.pool!=='home')assert.deepEqual(selected[id].slice(0,5),['art56/'+cell,4+(x>=10)-(x<=-10)-3*(y>=10),x,y,sha])
  }
 }
 assert.deepEqual(totals,[20,1220,328])
 assert.equal(pools.size,62)
 for(const [p,counts] of pools)assert.deepEqual(counts,p==='home'?[7,13]:[6,14])
 const comparisons=Object.values(read('family'))
 assert.equal(comparisons.reduce((sum,t)=>sum+t.total,0),hashes.size*(hashes.size-1)/2)
 for(const result of comparisons)assert(result.peak<.85&&!result.review.length)
 return family
}
if(require.main===module)console.log('1240 clerks,',proof().size,'mixed family portraits checked')
module.exports={proof}
