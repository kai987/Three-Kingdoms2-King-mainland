// Inspect the actual atlas. Changing the crop origin is the only geometry operation.
const fs=require('fs'),sharp=require('sharp'),crypto=require('crypto')
const b='build/art36/',d='docs/verification/art36/'
const get=n=>JSON.parse(fs.readFileSync(d+n+'.json'))
const pages=get('first')
if(fs.existsSync(d+'retakes.json')) Object.assign(pages,get('retakes'))
const sha=b=>crypto.createHash('sha256').update(b).digest('hex')
async function crop(name){
 const raw=fs.readFileSync(b+'raw/'+name+'.png')
 const {data,info:{width,height}}=await sharp(raw).removeAlpha().greyscale().raw().toBuffer({resolveWithObject:true})
 const log={sha:sha(raw),width,height,cells:{}}
 const narrow=width===1491 && height===1055
 if(!narrow && (Math.abs(width-1448)>3||Math.abs(height-1086)>3))log.error='layout'
 else for(const [idx,slot] of pages[name].entries()){
  const key=name+'-'+String(idx+1).padStart(2,'0')
  const n=Number.isInteger(slot)?slot:slot.n
  const x=narrow?[39,389,740,1090][idx%4]:362*(idx%4)
  const y=narrow?[0,350,701][Math.floor(idx/4)]:362*Math.floor(idx/4)
  const row=(dy,cut)=>{
   let count=0
   for(let i=86;i<276;i++)if(data[(y+dy)*width+x+i]<cut)count++
   return count
  }
  let start=1
  while(start<80&&row(start,178)>12)start++
  let first=start
  while(first<120&&row(first,165)<4)first++
  const min=Math.max(name<='k004'?39:25,start+1)
  const max=narrow?52:name<='k004'?48:61
  if(min>max||first<min+13||first>max+28){
    log.cells[key]={n,start,first,reject:'margin'}
    continue
  }
  let dy=Math.min(max,Math.max(min,first-20))
  let left=x+44,top=y+dy
  const chip=await sharp(raw).removeAlpha().extract({left,top,width:274,height:274}).webp({quality:95,smartSubsample:true}).toBuffer()
  fs.writeFileSync(b+'candidates/'+key+'.webp',chip)
  log.cells[key]={n,first,start,left,top,sha:sha(chip)}
 }
 fs.writeFileSync(b+'logs/'+name+'.json',JSON.stringify(log))
}
async function main(){
 for(const n of ['candidates','logs'])fs.mkdirSync(b+n,{recursive:true})
 const names=process.argv.slice(2)
 for(const p of (names.length?names:fs.readdirSync(b+'raw').filter(n=>n.endsWith('.png')).map(n=>n.slice(0,-4)).sort()))await crop(p)
}
main().catch(e=>{console.error(e);process.exitCode=1})
