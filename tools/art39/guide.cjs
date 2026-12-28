const fs=require('fs'),sharp=require('sharp'),{execFileSync}=require('child_process')
const d='docs/verification/',b='build/art39/'
const read=n=>JSON.parse(fs.readFileSync(d+n+'.json'))
const base=read('art37/base'), plan=read('art39/plan'), old=read('art37/installed')
const {pages,commit}=plan
async function main(){
 for(const sub of ['ref','raw','chips','measure','old']) fs.mkdirSync(b+sub,{recursive:true})
 for(const k of process.argv.length>2?process.argv.slice(2):Object.keys(pages)){
  const ids=pages[k],s=384,cols=ids.length===6?3:ids.length===1?1:2,layers=[]
  for(const [n,i] of ids.entries()){
   const r=base[i], data=execFileSync('git',['show',commit+':game/'+r.path])
   if(require('crypto').createHash('sha256').update(data).digest('hex')!==(old['/'+r.path]||r).sha)throw Error('baseline '+i)
   fs.writeFileSync(b+'old/'+i+'.webp',data)
   layers.push({input:await sharp(data).resize(s).png().toBuffer(),left:n%cols*s,top:Math.floor(n/cols)*s})
  }
  await sharp({create:{width:s*cols,height:s*ids.length/cols,channels:3,background:'#10191c'}}).composite(layers).png().toFile(b+'ref/'+k+'.png')
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
