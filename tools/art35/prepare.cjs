// Prepare reference sheets from a fixed commit, never from regenerated assets.
const fs = require('node:fs'), path = require('node:path'), sharp = require('sharp')
const assert = require('node:assert/strict'), crypto = require('node:crypto')
const {execFileSync} = require('node:child_process')
const base = '760bb5702a64b973dece22fbdc6b11f8dce4cf4a'
const docs = 'docs/verification/art35/', dir = 'build/art35/'
const git = file => execFileSync('git',['show', base+':'+file])
const hash = b => crypto.createHash('sha256').update(b).digest('hex')
const groups = fs.readFileSync(docs+'groups.txt','utf8').trim().split('\n').map(line=>{
  const [group,...ids] = line.split(' ')
  return ids.map(id=>'local-'+group+'-'+id)
})
const targets = groups.flatMap(g=>g.slice(1))
assert.equal(new Set(groups.flat()).size,groups.flat().length)
const pages = {}
for(let j=0;j<targets.length;j+=12)pages['d'+String(j/12+1).padStart(3,'0')]=targets.slice(j,j+12)
async function run(){
 for(const name of ['raw','candidates','ref','before']) fs.mkdirSync(dir+name,{recursive:true})
 const rows={}
 for(const [h,[file,key,x,y]] of Object.entries(JSON.parse(git('docs/verification/art31/portraits.json')))){
  const id=path.basename(file,'.webp')
  if(!/^(local-|clerk-)/.test(id))continue
  const active=fs.readFileSync('game/assets/'+file)
  const before=hash(active)===h?active:git('game/assets/'+file)
  assert.equal(hash(before),h)
  fs.writeFileSync(dir+'before/'+id+'.webp',before)
  rows[id]={file,key,x,y,h}
 }
 assert.equal(Object.keys(rows).length,1240)
 fs.writeFileSync(dir+'rows.json',JSON.stringify(rows))
 if(fs.existsSync(docs+'retakes.json')) Object.assign(pages,JSON.parse(fs.readFileSync(docs+'retakes.json')))
 fs.writeFileSync(dir+'pages.json',JSON.stringify(pages,null,1)+'\n')
 for(const [page,people]of Object.entries(pages)){
  const tiles=[]
  for(const [i,id] of people.entries()){
   assert(targets.includes(id) && rows[id] && i<12)
   const input=await sharp(dir+'before/'+id+'.webp').extend({extendWith:'copy',top:6,bottom:6,left:6,right:6}).png().toBuffer()
   tiles.push({input,left:362*(i%4)+38,top:362*Math.floor(i/4)+38})
  }
  await sharp({create:{width:1448,height:1086,channels:3,background:'#49605c'}}).composite(tiles).png().toFile(dir+'ref/'+page+'.png')
  console.log(page, people.map(p=>p.slice(6)).join(' '))
 }
 console.log(groups.length,targets.length)
}
run().catch(e=>{console.error(e);process.exitCode=1})
