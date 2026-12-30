// Use the same original references for each new attempt, including repeat studies.
const fs=require('fs')
const {b,d,get,save,rows,guide,preview}=require('./plan.cjs')
async function main(){
 const [tag,repeat='1',limit='9999']=process.argv.slice(2)
 if(!/^[q-z][a-z]*$/.test(tag))throw Error(tag)
 const extra=fs.existsSync(d+'extra.json')?get(d+'extra'):{}
 const state=get(b+'selection')
 const keys=[],work=state.missing.slice(0,Number(limit))
 // For difficult chin and posture cases, compare two separately painted studies.
 if(tag==='w')for(const i of state.pending){
  if(!state.selected[i]&&Object.entries(extra).some(([k,ids])=>'st'.includes(k[0])&&ids.includes(i))&&!Object.entries(extra).some(([k,ids])=>k[0]==='v'&&ids.includes(i)))work.push(i)
 }
 if(tag==='x')for(const i of state.pending){
  // Retain the alternate even when the other pose study is still being measured.
  if(!state.selected[i]&&Object.entries(state.trials).some(([k,t])=>k.startsWith('w')&&t.id===i))work.push(i)
 }
 if(tag==='yb')for(const i of state.pending)if(!state.selected[i])work.push(i)
 if(tag>='v')work.sort((i,j)=>rows[i].z.localeCompare(rows[j].z)||rows[j].y-rows[i].y)
 const ids=Array.from({length:Number(repeat)},()=>work).flat()
 for(let i=0;i<ids.length;i+=12){
  const k=tag+String(keys.length+1).padStart(3,'0')
  if(k in extra)throw Error(k)
  keys.push(k)
  const list=extra[k]=ids.slice(i,i+12)
  await guide(k,list)
  console.log(k,list.map(id=>rows[id].z).join(' '))
 }
 await preview(keys,tag)
 save(d+'extra',extra)
}
main().catch(e=>{console.error(e);process.exitCode=1})
