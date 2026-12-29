// Locate the painted inset, never resample it. Border tests run again after encoding.
const fs=require('fs')
// Freeze the palette used for edge detection at each session, independently of the filename.
const darkSheets=new Set(require('../../docs/verification/art56/ochre.json')),sharp=require('sharp')
const {b,pages,sha,save}=require('./plan.cjs')
async function cut(source,box){
 const {left,top}=box
 return sharp(source).removeAlpha().extract({left,top,width:274,height:274})
  .webp({quality:96,smartSubsample:true}).toBuffer()
}
async function crop(page,people){
 const raw=fs.readFileSync(b+'raw/'+page+'.png')
 const {data,info:{width:w,height:h}}=await sharp(raw).removeAlpha().greyscale().raw().toBuffer({resolveWithObject:true})
 const log={sha:sha(raw),width:w,height:h,cells:{}}
 if(w<1096||h<822){log.error='layout';return log}
 const step=Math.min(w/4,h/3)
 for(const [n,id] of people.entries()){
  const key=page+'-'+String(n+1).padStart(2,'0')
  const cx=Math.round(w/2+(n%4-1.5)*step),cy=Math.round(h/2+(Math.floor(n/4)-1)*step)
  const left=cx-137,home=id.startsWith('clerk-')
  const cell=log.cells[key]={id,left}
  const count=(y,predicate)=>{
   let sum=0
   for(let x=cx-95;x<cx+95;x++)if(predicate(data[y*w+x]))sum++
   return sum
  }
  // Darker ochre in some correction sheets. Inspect the unpainted corner instead of treating it as hair.
  const ochre=darkSheets.has(page) && !home && data[(cy-132)*w+cx-120]<198
  if(ochre)cell.ochre=true
  const bg=home?g=>g<62:g=>g>(ochre?132:175)
  const hair=home?g=>g>59||g<12:g=>g<(ochre?129:165)
  let start=Math.ceil(cy-step/2)
  while(start<cy-100&&count(start,bg)<175)start++
  let first=start+2
  while(first<cy-50&&count(first,hair)<4)first++
  const top=Math.max(start+2,Math.min(first-20,Math.floor(cy+step/2)-276))
  Object.assign(cell,{start,first,top})
  if(first-top<13||first-top>28||top+274>h){
   cell.reason='margin';continue
  }
  const chip=await cut(raw,cell)
  cell.sha=sha(chip)
  fs.writeFileSync(b+'chips/'+key+'.webp',chip)
 }
 return log
}
async function main(){
 for(const [k,people] of Object.entries(pages())){
  if(fs.existsSync(b+'cuts/'+k+'.json')||!fs.existsSync(b+'raw/'+k+'.png'))continue
  save(b+'cuts/'+k,await crop(k,people))
 }
}
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1})
module.exports={cut,crop}
