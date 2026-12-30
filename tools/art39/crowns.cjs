// Separate face and headgear references for ceremonial costume corrections.
const sharp=require('sharp'),fs=require('fs'),{execFileSync}=require('child_process')
const b='build/art39/',d='docs/verification/',read=f=>JSON.parse(fs.readFileSync(d+f+'.json'))
const base=read('art37/base'),{commit}=read('art39/plan')
const old=i=>execFileSync('git',['show',commit+':game/'+base[i].path])
;(async()=>{
 for(const [k,[id,ref,cap]] of Object.entries(read('art39/crowns'))){
  const data=old(id)
  fs.writeFileSync(b+'old/'+id+'.webp',data)
  await sharp(ref==='old'?data:fs.readFileSync(b+'chips/'+ref+'.webp')).png().toFile(b+'ref/'+k+'.png')
  const image=sharp(old(cap)),{width:w}=await image.metadata()
  await image.extract({left:0,top:0,width:w,height:Math.round(w*.40)}).png().toFile(b+'ref/cap'+cap+'.png')
 }
})()
