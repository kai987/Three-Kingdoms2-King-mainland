const fs=require('fs'),sharp=require('sharp'),assert=require('node:assert/strict')
const b='build/art56/',d='docs/verification/art56/',rev='efa70a988d6eed16557b8d5d979efa78458fef6d'
const sha=x=>require('crypto').createHash('sha256').update(x).digest('hex')
const get=f=>JSON.parse(fs.readFileSync(f+'.json'))
const save=(f,x)=>fs.writeFileSync(f+'.json',JSON.stringify(x,null,1)+'\n')
const frozen=name=>JSON.parse(require('child_process').execFileSync('git',['show',rev+':docs/verification/art31/'+name+'.json']))
const roster=get('tools/art31/roster'),reg=frozen('portraits'),kin=get('docs/verification/art36/slots')
const zone=(x,y)=>(x<=-10?'L':x>=10?'R':'F')+(y>=10?'U':'')
const rows={},first={}
function add(id,pool,sex,path,h,x,y){
 rows[id]={pool,sex,path:'game/assets/'+path,h,x,y,z:zone(x,y)}
}
const local=Object.fromEntries(Object.entries(reg).map(([h,[file,key,x,y]])=>[file.split('/').pop().slice(0,-5),[file,h,x,y]]))
const home=Array.from({length:20},(_,i)=>'clerk-'+String(i+1).padStart(2,'0'))
for(const [pool,sexes] of Object.entries(roster))sexes[1].splice(6,8,...Array.from({length:8},(_,i)=>"local-"+pool+"-"+(18+i)))
for(const [pool,sexes] of Object.entries({home:[home.slice(0,7),home.slice(7)],...roster}))
 for(const [sex,list] of sexes.entries())for(const id of list)add(id,pool,sex,...local[id])
for(const line of fs.readFileSync('docs/verification/art36/trials.csv','utf8').trim().split('\n')){
 const [,id,status,,,,x,y,z,,,,h]=line.split(',')
 if(status!=='use')continue
 const info=kin[id.slice(4)]
 add(id,info.styles.join('+'),info.sex,'frontier/'+id+'.webp',h,+x,+y)
 assert.equal(z,rows[id].z)
}
const ids=Object.keys(rows).sort((a,c)=>a.startsWith('kin-')&&c.startsWith('kin-')?+a.slice(4)-(+c.slice(4)):0)
assert.equal(ids.length,1568)
for(let j=0;j<ids.length;j+=12)first['p'+String(1+j/12).padStart(3,'0')]=ids.slice(j,j+12)
const pages=()=>({...first,...(fs.existsSync(d+'extra.json')?get(d+'extra'):{})})
async function guide(key,people){
 const layers=[]
 for(const [i,id] of people.entries()){
  const data=fs.readFileSync(b+'old/'+id+'.webp')
  assert.equal(sha(data),rows[id].h)
  // Only the reference board uses thumbnails. Finished paintings never go through this branch.
  const inset=key[0]>='v' ? 12 : 0
  const m=key[0]==='p'?14:20
  const border=m+inset
  const guideImage=inset?sharp(data).resize(274-2*inset):sharp(data)
  const input=await guideImage.extend({extendWith:'copy',left:border,right:border,top:border,bottom:border}).png().toBuffer()
  layers.push({left:i%4*362+44-m,top:Math.floor(i/4)*362+44-m,input})
 }
 const out=await sharp({create:{width:1448,height:1086,channels:3,background:'#49605c'}}).composite(layers).png().toBuffer()
 fs.writeFileSync(b+'ref/'+key+'.png',out)
 await sharp(out).resize(312).jpeg({quality:90}).toFile(b+'small/'+key+'.jpg')
}
async function preview(keys,tag){
 for(let i=0;i<keys.length;i+=16){
  const layers=keys.slice(i,i+16).map((k,j)=>({input:b+'small/'+k+'.jpg',left:j%4*312,top:Math.floor(j/4)*234}))
  await sharp({create:{width:1248,height:234*Math.ceil(layers.length/4),channels:3,background:'#253934'}}).composite(layers).jpeg({quality:90}).toFile(b+'small/'+tag+(i/16)+'.jpg')
 }
}
async function main(){
 for(const n of ['old','ref','small','raw','chips','cuts','scores','vectors','poses','review'])fs.mkdirSync(b+n,{recursive:true})
 for(const [id,r] of Object.entries(rows)){
  const p=b+'old/'+id+'.webp'
  if(!fs.existsSync(p)){
   const current=fs.readFileSync(r.path)
   fs.writeFileSync(p,sha(current)===r.h?current:require('child_process').execFileSync('git',['show',rev+':'+r.path]))
  }
  assert.equal(sha(fs.readFileSync(p)),r.h,id)
 }
 await sharp('game/assets/loading/history/record-183.webp').resize(960).png().toFile(b+'ref/oil.png')
 save(d+'base',rows);save(d+'first',first)
 for(const [name,list] of Object.entries(pages()))await guide(name,list)
 await preview(Object.keys(first),'initial')
 console.log(ids.length,Object.keys(first).length)
}
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1})
module.exports={frozen,b,d,sha,get,save,rev,rows,first,pages,guide,preview}
