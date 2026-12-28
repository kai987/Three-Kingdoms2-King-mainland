const fs=require('node:fs'), path=require('node:path'), sharp=require('sharp')
const {execFileSync}=require('node:child_process'), assert=require('node:assert/strict'), crypto=require('node:crypto')
const base='2f89e6e4a1320311965024b16ba1504d24559ffb'
const root='build/art34/'
const registry=JSON.parse(execFileSync('git',['show',base+':docs/verification/art31/portraits.json']))
function sha(b){return crypto.createHash('sha256').update(b).digest('hex')}
async function run(){
 for(const folder of ['raw','ref','before','candidates'])fs.mkdirSync(root+folder,{recursive:true})
 const rows={}
 for(const [h,[file,key,x,y,sheet,i,left,top,n,out]] of Object.entries(registry)){
  if(!/^((court\/people\/bust\/clerk-)|(frontier\/bust\/local-))/.test(file))continue
  const id=path.basename(file,'.webp')
  const dest=root+'before/'+id+'.webp'
  if(!fs.existsSync(dest)){
   const content=fs.readFileSync('game/assets/'+file)
   fs.writeFileSync(dest,sha(content)===h?content:execFileSync('git',['show',base+':game/assets/'+file]))
  }
  assert.equal(sha(fs.readFileSync(dest)),h)
  rows[id]={file,key,x,y,n,h}
 }
 const ids=Object.keys(rows).filter(key=>rows[key].n<274)
 assert.equal(ids.length,1139);assert.equal(Object.keys(rows).length,1240)
 fs.writeFileSync(root+'rows.json',JSON.stringify(rows))
 const replay=process.argv[2]
 let pages={}
 if(replay)pages=JSON.parse(fs.readFileSync(replay))
 else{
  // Place the four home references on the same sheet with eight regional subjects.
  const order=ids.filter(k=>k.startsWith('clerk-')).concat(ids.filter(k=>!k.startsWith('clerk-')))
  for(let j=0;j<order.length;j+=12)pages['p'+String(1+j/12).padStart(3,'0')]=order.slice(j,j+12)
  fs.writeFileSync(root+'pages.json',JSON.stringify(pages,null,1)+'\n')
 }
 for(const [plate,people] of Object.entries(pages)){
  assert(people.length<=12)
  const tiles=[]
  for(const [i,person] of people.entries()){
   const input=root+'before/'+person+'.webp'
   assert.equal((await sharp(input).metadata()).width,274)
   // 6px of overscan on all sides of the exact orientation reference.
   const artwork=await sharp(input).extend({extendWith:'copy',top:6,bottom:6,left:6,right:6}).png().toBuffer()
   tiles.push({input:artwork,left:362*(i%4)+38,top:362*Math.floor(i/4)+38})
  }
  await sharp({create:{width:1448,height:1086,channels:3,background:'#49605c'}}).composite(tiles).png().toFile(root+'ref/'+plate+'.png')
 }
 console.log(ids.length,'targets',Object.keys(pages).length,'sheets')
}
run().catch(e=>{console.error(e);process.exitCode=1})
