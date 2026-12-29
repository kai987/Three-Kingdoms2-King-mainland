// Each source has an edge-to-edge grid. Native square selection and WebP encoding only.
const fs=require('fs'),sharp=require('sharp'),h=require('crypto')
const b='build/art39/', d='docs/verification/art39/'
const read=name=>JSON.parse(fs.readFileSync(d+name+'.json'))
const pages=read('plan').pages
for(const [k,[id]] of Object.entries(read('crowns')))pages[k]=[id]
if(fs.existsSync(d+'slots.json'))for(const [key,slots] of Object.entries(read('slots')))pages[key]=slots.map(s=>pages[s.split('-')[0]][+s.split('-')[1]-1])
for(const [k,src] of Object.entries(read('single')))pages[k]=pages[src]
const frames=fs.existsSync(d+'frames.json')?read('frames'):{}
const sha=x=>h.createHash('sha256').update(x).digest('hex')
async function crop(k){
 const image=fs.readFileSync(b+'raw/'+k+'.png'),ids=pages[k],n=ids.length,cols=n===6?3:n===1?1:2
 const {width,height}=await sharp(image).metadata(),w=width/cols,h=height*cols/n
 const cells={},log={width,height,sha:sha(image),cells}
 for(const [j,id] of ids.entries()){
  const key=k+'-'+(j+1),x=Math.round(j%cols*w),y=Math.round(Math.floor(j/cols)*h)
  const [u,v,side,topOfHat]=frames[key]||[3,3,Math.floor(Math.min(w,h))-6,null]
  const target={left:x+u,top:y+v,width:side,height:side}
  if(side<274||u<0||v<0||u+side>w+1||v+side>h+1)throw Error(key)
  await sharp(image).extract({left:x,top:y,width:Math.floor(w),height:Math.floor(h)}).png().toFile(b+'measure/'+key+'.png')
  const data=await sharp(image).removeAlpha().extract(target).webp({quality:96,smartSubsample:true}).toBuffer()
  fs.writeFileSync(b+'chips/'+key+'.webp',data)
  cells[key]={id,left:x+u,top:y+v,side,topOfHat,sha:sha(data)}
 }
 fs.writeFileSync(b+'cuts/'+k+'.json',JSON.stringify(log)+'\n')
}
;(async()=>{for(const sub of ['cuts','chips','measure'])fs.mkdirSync(b+sub,{recursive:true})
 for(const k of process.argv.length>2?process.argv.slice(2):Object.keys(pages))await crop(k)
})().catch(e=>{console.error(e);process.exitCode=1})
