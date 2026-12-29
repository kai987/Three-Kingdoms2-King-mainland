// A second framing trial from the *same original*. Only when both pose checks already passed.
// Headroom plus the original eye and jaw heights determine the top edge, never the angles.
const {cut}=require('./crop.cjs')
const {b,sha,save,get}=require('./plan.cjs')
const fs=require('fs')
async function main(){
 fs.mkdirSync(b+'frames',{recursive:true})
 for(const src of fs.readdirSync(b+'scores').filter(p=>p.endsWith('.json')).sort()){
  const page=src.slice(0,-5),dst=b+'frames/'+page
  if(fs.existsSync(dst+'.json'))continue
  const offsets=get(b+'offsets')
  if(!(page in offsets))continue
  const records=get(b+'scores/'+page),raw=fs.readFileSync(b+'raw/'+page+'.png')
  const candidates={}
  for(const [key,top] of Object.entries(offsets[page])){
   const {id,left,start,first}=records[key]
   const item={id,left,start,first,top}
   if(records[key].ochre)item.ochre=true
   const buf=await cut(raw,item)
   fs.writeFileSync(b+'chips/'+key+'-frame.webp',buf)
   candidates[key+'-frame']={...item,sha:sha(buf)}
  }
  save(dst,{sha:sha(raw),cells:candidates})
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})
