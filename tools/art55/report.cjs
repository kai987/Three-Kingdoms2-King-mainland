// Retain both the original art54 order and the closer visual comparison order.
const fs=require('node:fs'),assert=require('node:assert/strict')
const {base,scope,range,clusters,pairs,strong}=require('./choices.cjs')
const {docs,sha}=require('./plan.cjs')
const read=k=>JSON.parse(fs.readFileSync(docs+k+'.json'))
const {kin}=read('policy'),second=new Set(read('second')),tight=new Set(read('tight'))
const {cards}=read('scan'),audit=read('audit'),installed=read('installed')
const distinct=read('distinct')
const {review:input}=require('../../docs/verification/art54/audit.json')
const touched=new Set(range)
assert.equal(second.size,1169)
assert.equal(tight.size,381)
assert.equal(clusters.length,57)
assert.equal(touched.size,166)
assert.equal(pairs.length,2776)
assert.equal(new Set(pairs.map(x=>x[0])).size,2776)
assert.equal(audit.pairs.length,2776)
assert.deepEqual([...tight].filter(n=>!second.has(n)),[])
assert.deepEqual(Object.keys(strong).filter(n=>!tight.has(+n)),[])
for(const [n,r] of Object.entries(base)){
 const record=installed['/'+r.path],actual=sha(fs.readFileSync('game/'+r.path))
 assert.equal(!!record,touched.has(+n),r.path)
 if(record){
  assert.equal(record.base,cards[n][0])
  assert.equal(record.sha,actual)
  assert.notEqual(actual,cards[n][0])
  if(scope.includes(+n))assert.equal(record.side,1080)
 }else assert.equal(actual,cards[n][0])
}
const review=pairs.map(([original,i,j,before,texture],k)=>{
 const rank=k+1
 assert.deepEqual(input[original-1],[i,j,before])
 const [o,x,y,after]=audit.pairs[k]
 assert.deepEqual([o,x,y],[original,i,j])
 const status=kin[rank]?'kin':strong[rank]?'redraw':'distinct'
 let keep='',group=''
 if(status==='redraw'){
   const g=clusters.find(g=>g.ids.includes(i)&&g.ids.includes(j))
   assert(g)
   group=clusters.indexOf(g)+1
   keep=base[g.keep].name
   assert(!touched.has(g.keep))
   assert(touched.has(i)||touched.has(j))
   assert(after<.85)
 }
 if(status==='kin')assert(!touched.has(i)&&!touched.has(j))
 const changed=[i,j].filter(n=>touched.has(n)).map(n=>base[n].name).join('、')
 const stage=tight.has(rank)?3:second.has(rank)?2:1
 return {rank,original,i,j,before,after,texture,stage,status,group,keep,changed,why:kin[rank]||strong[rank]||distinct[original]||''}
})
assert.equal(review.filter(r=>r.status==='redraw').length,181)
assert.deepEqual(new Set(Object.keys(distinct).map(Number)),new Set(review.filter(r=>r.status==='distinct'&&r.after>.885).map(r=>r.original)))
assert.equal(audit.checked,204591)
assert.deepEqual(audit.review,[])
assert.equal(Object.keys(audit.nearest).length,touched.size)
for(const i of touched)assert(audit.nearest[i][1]<.85)
const stats=values=>[Math.min(...values),Math.max(...values)]
const histogram=entries=>entries.reduce((acc,k)=>{acc[k]=(acc[k]||0)+1;return acc},{})
const editions=Object.values(installed),sheets=read('sheets'),cells=Object.values(sheets).flatMap(s=>Object.values(s.cells))
const summary={
 stages:[pairs.length,second.size,tight.size],verdicts:histogram(review.map(t=>t.status)),groups:clusters.length,
 people:new Set(editions.map(r=>r.key)).size,versions:editions.length,unchanged:cards.length-editions.length,
 pairsTouched:review.filter(t=>t.changed).length,remaining:review.filter(t=>t.after>=.85).length,
 strongAfter:stats(review.filter(t=>t.status==='redraw').map(t=>t.after)),allPairs:audit.checked,
 masters:Object.keys(sheets).length,cells:cells.length,decisions:histogram(cells.map(c=>c.reason||'selected')),
 sides:stats(editions.filter(t=>!scope.includes(t.id)).map(t=>t.side)),rulers:editions.filter(t=>scope.includes(t.id)).length,
 match:stats(editions.map(t=>t.match)),nearest:stats(Object.values(audit.nearest).map(t=>t[1])),
 directions:histogram(editions.map(t=>t.direction)),yaw:stats(editions.map(t=>t.yaw)),
 pitch:stats(editions.map(t=>t.pitch)),headroom:stats(editions.map(t=>t.gap/t.side)),
 passes:histogram(editions.map(t=>t.passes)),linked:editions.filter(t=>t.cover).length
}
if(require.main===module){
 const lines=review.slice().sort((a,b)=>a.original-b.original).map(t=>[t.original,t.rank,...[t.i,t.j].flatMap(i=>[i,base[i].name,base[i].look]),t.before,t.after,t.texture,t.stage,({redraw:'特別相似',kin:'血親保留',distinct:'可區分'})[t.status],t.why,t.group,t.keep,t.changed])
 const csv='\ufeff原序,複核序,圖號甲,姓名甲,服別甲,圖號乙,姓名乙,服別乙,舊相似度,新相似度,局部相關,複核輪次,判定,外貌判讀或親屬依據,組,組內保留,本對已重繪\n'+lines.map(row=>row.map(v=>JSON.stringify(v)).join(',')).join('\n')+'\n'
 for(const [f,text] of Object.entries({'pairs.csv':csv,'summary.json':JSON.stringify(summary,null,1)+'\n','groups.json':JSON.stringify(clusters,null,1)+'\n'})){
  if(process.argv.includes('--record'))fs.writeFileSync(docs+f,text)
  else assert.equal(fs.readFileSync(docs+f,'utf8'),text,f)
 }
 console.log(summary)
}
module.exports={review,summary}
