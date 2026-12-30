const {b,d,get,save,guide,preview,rows}=require('./plan.cjs')
async function main(){
 const [tag,count]=process.argv.slice(2),state=get(b+'selection')
 const extra=get(d+'extra'),keys=[]
 const needs=Object.keys(rows).filter(id=>!state.selected[id])
 const groups=[i=>rows[i].z==='F'&&rows[i].y>=0,i=>rows[i].z==='F'&&rows[i].y<0,i=>rows[i].z==='L'&&rows[i].x<-22,i=>rows[i].z!=='F'&&(rows[i].z!=='L'||rows[i].x>=-22)]
 for(const condition of groups){
  const group=needs.filter(condition)
  if(!group.length)continue
  let ids=Array.from({length:+count},()=>group).flat()
  for(let j=0;j<ids.length;j+=12){
   const k=tag+String(keys.length+1).padStart(3,'0')
   if(k in extra)throw Error(k)
   const people=extra[k]=ids.slice(j,j+12)
   console.log(k,people.map(i=>i+' '+rows[i].z).join(' '))
   await guide(k,people)
   keys.push(k)
  }
 }
 await preview(keys,tag)
 save(d+'extra',extra)
}
main().catch(e=>{console.error(e);process.exitCode=1})
