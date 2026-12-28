const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict')
const installed=require('../../docs/verification/art37/installed.json')
const base=require('../../docs/verification/art37/base.json')
const seen=new Set()
for(const [id,old] of Object.entries(base)){
 const p='/'+old.path
 const r=installed[p]
 const bytes=fs.readFileSync(path.join(__dirname,'../../game',p))
 const digest=crypto.createHash('sha256').update(bytes).digest('hex')
 assert(!seen.has(digest),p)
 seen.add(digest)
 if(old.advice==='暂留'){
  assert.equal(r,undefined)
  assert.equal(old.sha,digest)
  continue
 }
 assert(r,p)
 assert.equal(String(r.id),id)
 assert.equal(r.old,old.sha)
 assert.notEqual(r.old,r.sha)
 assert.equal(r.sha,digest)
 assert.equal(r.key,old.key)
 assert(r.side>=274&&r.side===(bytes.readUInt16LE(26)&16383)&&r.side===(bytes.readUInt16LE(28)&16383),p)
 assert(Math.abs(r.yaw)<=25&&r.pitch>-10&&r.pitch<=16&&(Math.abs(r.yaw)>=10||r.pitch<=0),p)
 assert(r.match>=.55&&r.passes>=1&&r.passes<=2)
}
assert.equal(seen.size,1316)
assert.equal(Object.keys(installed).length,1282)
function current(row){
 const r=installed[row.path]
 if(!r)return row
 assert.equal(r.old,row.sha,row.path)
 return {...row,sha:r.sha,side:r.side,frame:[500,500,1000,row.frame[3]]}
}
function hash(p,previous){
 const r=installed[p]
 if(!r)return previous
 assert.equal(previous,r.old,p)
 return r.sha
}
module.exports={installed,current,hash}
