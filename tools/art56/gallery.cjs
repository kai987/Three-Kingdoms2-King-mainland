const {b,d,rows,get,sha}=require('./plan.cjs')
const fs=require('fs'),assert=require('node:assert/strict')
const dir='build/art31/local/officers56/'
for(const n of ['old','new'])fs.mkdirSync(dir+n,{recursive:true})
const {selected,trials}=get(b+'selection')
const names=JSON.parse(fs.readFileSync('docs/verification/art31/gallery.html','utf8').split('const groups=')[1].split(';\nconst menu')[0])
const families=get('docs/verification/art36/slots')
const titles={}
for(const [region,items] of Object.values(names))for(const [path,label] of items)
 titles[path]={region,name:label.split(' · ')[1]||label}
const data=[]
for(const [id,cell] of Object.entries(selected)){
 const t=trials[cell],{pool,path,sex,h}=rows[id]
 const type=id.startsWith('kin-')?'kin':id.startsWith('local-')?'local':'home'
 const old=b+'old/'+id+'.webp',current=b+'chips/'+cell+'.webp'
 assert.equal(sha(fs.readFileSync(old)),h)
 assert.equal(sha(fs.readFileSync(current)),t.sha)
 for(const [mode,file] of [['old',old],['new',current]])fs.copyFileSync(file,dir+mode+'/'+id+'.webp')
 const title=titles[path.slice(12)]
 const styles={han:'汉地',steppe:'草原',west:'西域',south:'南方',east:'海东',india:'天竺'}
 const region=type==='kin'?pool.split('+').map(k=>styles[k]||k).join(' × '):type==='home'?'本土':title?.region||pool
 const labels={x:'转头',y:'俯仰',eyes:'眼位',chin:'下巴',gap:'顶空'}
 const drift=Object.entries(t.drift).filter(([k,v])=>v>(k.length===1?2:5.48))
  .map(([k,v])=>labels[k]+'差 '+v.toFixed(2)+(k.length===1?'°':'px')).join('、')
 data.push({id,cell,type,region,sex,pool,name:type==='kin'?families[id.slice(4)].arity+' 方来源':title?.name||id,angle:t.z,hash:t.sha.slice(0,12),drift})
}
console.log('Preview',data.length,new Set(data.filter(r=>r.type==='kin').flatMap(r=>r.pool.split('+'))),data[0],data[21])
fs.writeFileSync(dir+'index.html',fs.readFileSync(__dirname+'/gallery.html','utf8').replace('/*DATA*/[]',JSON.stringify(data)))
