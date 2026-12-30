const {base,scope}=require('../art46/scope.cjs'),{pairs}=require('../../docs/verification/art55/scan.json'),strong=require('../../docs/verification/art55/strong.json'),refs=require('../../docs/verification/art54/references.json');
const byKey={};for(const i in base)(byKey[base[i].key]??=[]).push(+i)
function groups(kin=[]){
 const m=new Map()
 for(const n of Object.keys(strong).map(Number)){
  if(kin.includes(n))continue
  const keys=pairs[n-1].slice(1,3).map(i=>base[i].key)
  const g=new Set([...keys,...m.get(keys[0])||[],...m.get(keys[1])||[]])
  for(const k of g)m.set(k,g)
 }
 return [...new Set(m.values())].map(g=>[...g].flatMap(k=>byKey[k]).sort((a,b)=>a-b)).sort((a,b)=>a[0]-b[0])
}
if(require.main===module){
 const g=groups(process.argv.slice(2).map(Number)); console.log(Object.keys(strong).length,g.length,g.flat().length)
 for(const a of g)console.log(a.map(i=>i+base[i].name+(scope.includes(i)?'*':'')+(refs[i]?'!':'')).join(' '))
}
module.exports={groups,base,scope,byKey,pairs,strong,refs}
const policy=require('../../docs/verification/art55/policy.json')
const clusters=groups(Object.keys(policy.kin).map(Number)).map(ids=>{
 const keep=policy.keep.filter(i=>ids.includes(i))
 if(keep.length!==1)throw Error('keeper '+ids)
 return {keep:keep[0],ids,redo:ids.filter(i=>base[i].key!==base[keep[0]].key)}
})
module.exports.clusters=clusters
module.exports.range=clusters.flatMap(g=>g.redo)
