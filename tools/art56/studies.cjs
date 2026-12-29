const {b,d,get,save,guide,preview}=require('./plan.cjs')
async function main(){
 const tag=process.argv[2]||'u'
 const seek=get(d+(tag==='u'?'studies':tag==='ya'?'additional':'posture')),extra=get(d+'extra'),keys=[]
 for(let i=0;i<seek.length;i+=12){
  const k=tag+String(i/12+1).padStart(3,'0')
  keys.push(k)
  const people=extra[k]=seek.slice(i,i+12)
  await guide(k,people)
 }
 await preview(keys,tag)
 save(d+'extra',extra)
}
main().catch(e=>{console.error(e);process.exitCode=1})
