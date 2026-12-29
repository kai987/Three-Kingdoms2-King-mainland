const fs=require('node:fs'),{dir,docs,base,range}=require('./plan.cjs'),{scope,byKey}=require('./choices.cjs')
const {first,retakes,collect,hasFace}=require('./results.cjs'),{guide}=require('./guides.cjs')
async function run(){
 const {missing,selected,rows,sheets}=collect(),prior=retakes()
 const pending=new Set(Object.entries({...first,...prior}).flatMap(([k,p])=>sheets[k]?[]:p.ids))
 const blocked=missing.filter(i=>!pending.has(i))
 const prefix=process.argv[2],force=process.argv.slice(3).map(Number)
 const next={},ids=force.length?force:blocked
 const grouped={}
 for(const i of ids){
  if(!range.includes(i))throw Error('out of scope '+i)
  const label=scope.includes(i)?'k':hasFace(i)||byKey[base[i].key].length>1?'c':'a'
  ;(grouped[label]??=[]).push(i)
 }
 for(const [label,ids] of Object.entries(grouped)){
  while(ids.length){
   const g=label==='k'||ids.length===1?1:ids.length<=4?2:ids.length>9&&label==='a'?4:3
   const page=ids.splice(0,g*g)
   const k=prefix+label+String(Object.keys(next).length+1).padStart(2,'0')
   if(first[k]||prior[k])throw Error('duplicate '+k)
   next[k]={grid:g,ids:page,framing:3,inset:g===4?15:g===3?21:g===2?34:68}
   await guide(k,next[k])
  }
 }
 fs.writeFileSync(docs+'retakes.json',JSON.stringify({...prior,...next},null,1)+'\n')
 console.log(JSON.stringify(next))
}
run().catch(e=>{console.error(e);process.exitCode=1})
