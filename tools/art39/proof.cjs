const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict')
const prior=require('../../docs/verification/art37/installed.json')
const base=require('../../docs/verification/art37/base.json')
const changes=require('../../docs/verification/art39/installed.json')
const plan=require('../../docs/verification/art39/plan.json')
const sheets=require('../../docs/verification/art39/sheets.json')
const selected=new Set(require('../../docs/verification/art39/selection.json'))
const report=require('../../docs/verification/art39/report.json')
assert.equal(report.pairs.length,42)
assert.equal(report.checked,60705)
assert.deepEqual(report.review,[])
assert.equal(selected.size,47)
const expected=new Set([...Object.values(plan.pages).flat(),4,7,11,12,1261])
const installed={...prior},seen=new Set()
assert.equal(expected.size,47)
assert.equal(Object.keys(changes).length,expected.size)
assert.equal(Object.keys(prior).length,1282)
for(const [id,old] of Object.entries(base)){
 const p='/'+old.path
 const last=prior[p],change=changes[p]
 assert.equal(!!last,old.advice!=='暂留',p)
 if(last){
  assert.equal(last.old,old.sha)
  assert.equal(String(last.id),id)
  assert(last.match>=.55)
 }
 assert.equal(!!change,expected.has(+id),p)
 if(change){
  assert.equal(change.old,last?.sha??old.sha)
  assert.notEqual(change.old,change.sha)
  assert.equal(change.group,old.group)
  assert(selected.delete(change.source))
  const page=sheets[change.source.split('-')[0]],cell=page.cells[change.source]
  assert.equal(cell.state,'selected')
  for(const prop of ['id','sha','side','yaw','pitch','topOfHat','left','top'])assert.equal(change[prop],cell[prop])
  assert(cell.left>=0&&cell.top>=0&&cell.left+cell.side<=page.width&&cell.top+cell.side<=page.height)
  assert(change.topOfHat/change.side>=.05&&change.topOfHat/change.side<=.10)
  assert(!change.fail&&change.match>=.55)
  // Expose the original pre-art37 hash for the older wardrobe and era fixtures.
  installed[p]={...change,old:old.sha}
 }
 const r=installed[p]
 const bytes=fs.readFileSync(path.join(__dirname,'../../game',p))
 const digest=crypto.createHash('sha256').update(bytes).digest('hex')
 assert(!seen.has(digest),p)
 seen.add(digest)
 if(!change&&old.advice==='暂留'){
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
 assert(r.passes>=1&&r.passes<=2)
}
assert.equal(seen.size,1316)
assert.equal(Object.keys(installed).length,1289)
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
