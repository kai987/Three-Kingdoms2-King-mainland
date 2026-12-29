// Locate individual divisions in the painted atlas. All installed pixels come
// directly from a single square region at the original resolution.
const sharp=require('sharp'),fs=require('fs'),crypto=require('crypto')
const proc=require('child_process')
const d='docs/verification/art54/',b='build/art54/'
const load=k=>JSON.parse(fs.readFileSync(d+k+'.json'))
const {old}=require('./plan.cjs'),pages=load('first')
if(fs.existsSync(d+'retakes.json'))Object.assign(pages,load('retakes'))
const digest=data=>crypto.createHash('sha256').update(data).digest('hex')
function cuts(pixels,size,grid,swap){
 const positions=[0]
 for(let i=1;i<grid;i++){
  const want=i*size/grid,r=Math.round(size/grid*.07)
  const score=[]
  for(let u=Math.round(want)-r;u<=want+r;u++){
   let v=0
   for(let k=0;k<size;k++){
    const a=(swap?u*size+k:u+k*size)*3,prev=a-(swap?size:1)*3
    for(let c=0;c<3;c++)v+=Math.abs(pixels[a+c]-pixels[prev+c])
   }
   score.push([v/size/3-0.24*Math.abs(want-u),u])
  }
  positions.push(score.sort((l,r)=>r[0]-l[0])[0][1])
 }
 return [...positions,size]
}
async function crop(name){
 const src=b+'raw/'+name+'.png'
 const bytes=fs.readFileSync(src)
 const {grid,ids}=pages[name]
 const {data,info:{width:w,height:h}}=await sharp(bytes).removeAlpha().raw().toBuffer({resolveWithObject:true})
 const log={width:w,height:h,sha:digest(bytes),cells:{}}
 if(w!==h)log.error='aspect'
 else{
  const X=log.x=cuts(data,w,grid,false),Y=log.y=cuts(data,w,grid,true)
  const list=[]
  for(const [idx,id] of ids.entries()){
   const key=name+'-'+String(idx+1).padStart(2,'0')
   const col=idx%grid,row=Math.floor(idx/grid),pad=grid===1?0:3
   const x=X[col]+pad,y=Y[row]+pad,dx=X[col+1]-pad-x,dy=Y[row+1]-pad-y
   const max=Math.min(dx,dy)
   if(max<274){log.cells[key]={id,reason:'short'};continue}
   const file=b+'measure/'+key+'.png'
   await sharp(bytes).extract({left:x,top:y,width:dx,height:dy}).png().toFile(file)
   list.push({id,key,x,y,dx,dy,max,file})
  }
  if(list.length){
   const raw=proc.execFileSync('build/art54/head',list.map(t=>t.file),{encoding:'utf8'})
   const gaps=Object.fromEntries(raw.trim().split('\n').map(line=>line.split(' ')))
   for(const {id,key,x,y,dx,dy,max,file} of list){
    const gap=+gaps[file]*dy
    // A later version or a cover can put a formerly small portrait in a
    // larger cell. Keep the whole bust, independent of last edition's size.
    const prior=Math.max(274,old(id).readUInt16LE(26)&16383)
    const side=grid===1?max:Math.min(max,grid===4||process.env.ART54_FIRST_FRAME?prior:Math.max(prior,Math.floor(max*.942)))
    const left=x+Math.floor((dx-side)/2),top=y+Math.max(0,Math.min(dy-side,Math.round(gap-.065*side)))
    const chip=await sharp(bytes).removeAlpha().extract({left,top,width:side,height:side}).webp({quality:96,smartSubsample:true}).toBuffer()
    fs.writeFileSync(b+'chips/'+key+'.webp',chip)
    log.cells[key]={id,left,top,side,sha:digest(chip),gap:Math.round(gap-top+y)}
   }
  }
 }
 fs.writeFileSync(b+'cuts/'+name+'.json',JSON.stringify(log)+'\n')
}
async function main(){
 for(const name of ['measure','cuts','chips'])fs.mkdirSync(b+name,{recursive:true})
 for(const name of process.argv.length>2?process.argv.slice(2):fs.readdirSync(b+'raw').filter(n=>n.endsWith('.png')).map(n=>n.slice(0,-4)).sort()){
  if(!fs.existsSync(b+'cuts/'+name+'.json'))await crop(name)
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
