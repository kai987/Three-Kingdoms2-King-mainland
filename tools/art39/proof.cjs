const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict')
const edition87=require('../faces87/proof.cjs')
const likeness=require('../art55/proof.cjs')
const officers=require('../art54/proof.cjs')
const prior=require('../../docs/verification/art37/installed.json')
const base=require('../../docs/verification/art37/base.json')
const changes=require('../../docs/verification/art39/installed.json')
const plan=require('../../docs/verification/art39/plan.json')
const sheets=require('../../docs/verification/art39/sheets.json')
const selected=new Set(require('../../docs/verification/art39/selection.json'))
const repairs=require('../../docs/verification/art44/portraits.json')
const oils=require('../../docs/verification/art45/installed.json')
const newRulers=require('../../docs/verification/art46/installed.json')
assert.equal(Object.keys(newRulers).length,183)
const allOils={...oils,...newRulers}
assert.equal(Object.keys(allOils).length,195)
const regalia=require('../../docs/verification/art53/edition.json')
const fittings=require('../../docs/verification/art53/poses.json')
const crowns=new Map(regalia.items.filter(r=>!r.cover).map(r=>['/'+base[r.id.slice(6)].path,r]))
assert.equal(crowns.size,19)
const poses={...require('../../docs/verification/art45/audit.json').portraits,...require('../../docs/verification/art46/audit.json').portraits}
assert.equal(Object.keys(oils).length,12)
const corrected=new Set([1170,1173,1177,1178,1200])
assert.equal(Object.keys(repairs).length,corrected.size)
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
 const latest=crypto.createHash('sha256').update(bytes).digest('hex')
 const edit=edition87.changes.get(p)
 if(edit)assert.equal(latest,edit.after,p)
 const digest55=edit?.before??latest
 assert(!seen.has(digest55),p)
 seen.add(digest55)
 // Follow the previous digest through the ceremonial headdress repair and
 // the complete three-ruler repaint, without revising the earlier reports.
 const oil=allOils[p]
 assert.equal(!!oils[p],+id>=1169&&+id<=1180,p)
 const nativeWidth=bytes.readUInt16LE(26)&16383
 assert.equal(nativeWidth,bytes.readUInt16LE(28)&16383,p)
 const width55=edit?.priorSide??nativeWidth
 const edition=likeness.installed[p]
 if(edition)likeness.verify(p,id,old,digest55,width55)
 const actual=edition?.base??digest55,currentWidth=edition?.baseSide??width55
 const portrait=officers.installed[p]
 if(oil)assert.equal(portrait,undefined,p)
 else officers.verify(p,id,old,actual,currentWidth)
 // Resolve the previous edition for the historical checks below.
 const digest=oil?.old??portrait.base
 const width=oil?currentWidth:portrait.baseSide
 if(oil){
  const pose=poses[id]
  assert.deepEqual([oil.id,oil.key,oil.group,oil.mirror],[+id,old.key,old.group,old.mirror],p)
  const crown=crowns.get(p)
  assert.equal(!!crown,/royal/i.test(old.group),p)
  if(crown){
   const file=regalia.assets['game'+p],now=fittings[crown.id]
   assert.equal(file.base,oil.sha,p)
   assert.equal(file.sha,actual,p)
   assert.equal(file.file,'after/'+crown.id+'.webp',p)
   assert.notEqual(actual,oil.sha,p)
   assert(crown.headroom>=54&&crown.headroom<=108,p)
   assert(now.pose_ok&&Math.abs(now.yaw)<=25&&now.pitch> -10&&now.pitch<=16&&(Math.abs(now.yaw)>=10||now.pitch<=0),p)
  }else assert.equal(actual,oil.sha,p)
  assert.notEqual(oil.old,actual,p)
  assert.equal(pose.sha,oil.sha,p)
  assert.equal(width,oil.side,p)
  assert(width>=274&&oil.topOfHat/width>=.05&&oil.topOfHat/width<=.10,p)
  assert(Math.abs(pose.yaw)<=25&&pose.pitch>-10&&pose.pitch<=16&&(Math.abs(pose.yaw)>=10||pose.pitch<=0),p)
  assert(pose.passes>=1&&pose.passes<=2,p)
  assert.equal(oil.side,1080,p)
  if(old.group.toLowerCase().includes('royal')){
   assert.equal(oil.front.length,12)
   assert.equal(oil.rear.length,12)
   for(const k of [0,1])assert.equal(oil.center[k]*2,oil.frontMid[k]+oil.rearMid[k])
  }
 }
 // This pass repaints only the headdress. Check both links without
 // changing historical pose, framing or the art39 selection counts.
 const repair=repairs[p]
 assert.equal(!!repair,corrected.has(+id),p)
 if(repair){
  assert.equal(repair.id,+id)
  assert.equal(repair.old,r?.sha??old.sha,p)
  assert.equal(repair.sha,digest,p)
  assert.notEqual(repair.sha,repair.old)
  assert.equal(repair.side,r?.side??old.out,p)
  assert.equal(width,oil?.side??repair.side)
  assert.equal(repair.front.length,12)
  assert.equal(repair.rear.length,12)
  for(const k of [0,1])assert.equal(repair.center[k]*2,repair.frontMid[k]+repair.rearMid[k])
  assert(repair.topOfHat/repair.side>=.05&&repair.topOfHat/repair.side<=.10)
 }
 if(!change&&old.advice==='暂留'){
  assert.equal(r,undefined)
  assert.equal(repair?.old??digest,old.sha)
  continue
 }
 assert(r,p)
 assert.equal(String(r.id),id)
 assert.equal(r.old,old.sha)
 assert.notEqual(r.old,r.sha)
 assert.equal(r.sha,repair?.old??digest)
 assert.equal(r.key,old.key)
 assert(r.side>=274&&(oil?.side??r.side)===width,p)
 assert(Math.abs(r.yaw)<=25&&r.pitch>-10&&r.pitch<=16&&(Math.abs(r.yaw)>=10||r.pitch<=0),p)
 assert(r.passes>=1&&r.passes<=2)
}
assert.equal(seen.size,1316)
assert.equal(Object.keys(installed).length,1289)
for(const [p,row] of Object.entries(allOils)){
 const crown=crowns.get(p)
 const current=crown?{...fittings[crown.id],sha:regalia.assets['game'+p].sha,topOfHat:crown.headroom}:{}
 installed[p]={...row,...poses[row.id],...current,old:base[row.id].sha}
}
assert.equal(officers.available.size,0)
for(const [p,row] of Object.entries(officers.installed)){
 installed[p]={...row,old:base[row.id].sha}
}
assert.equal(Object.keys(installed).length,1316)
assert.equal(likeness.available.size,0)
for(const [p,row] of Object.entries(likeness.installed)){
 installed[p]={...installed[p],...row,old:base[row.id].sha}
}
for(const [p,edit] of edition87.changes){
 if(!installed[p]){
  if(p.startsWith('/assets/frontier/bust/kin-')||p.startsWith('/assets/frontier/bust/local-')){
   installed[p]={old:edit.before,sha:edit.after,side:edit.side}
  }
  continue
 }
 assert.equal(installed[p].sha,edit.before,p)
 assert.equal(installed[p].side,edit.priorSide,p)
 installed[p]={...installed[p],side:edit.side,sha:edit.after}
}
function current(row){
 const r=installed[row.path]
 if(repairs[row.path]&&!r)return {...row,sha:hash(row.path,row.sha)}
 if(!r)return row
 assert.equal(r.old,row.sha,row.path)
 return {...row,sha:hash(row.path,row.sha),side:r.side,frame:[500,500,1000,row.frame[3]]}
}
function hash(p,previous){
 const r=installed[p]
 if(!r){
  if(!repairs[p])return previous
  assert.equal(previous,repairs[p].old,p)
  return repairs[p].sha
 }
 assert.equal(previous,r.old,p)
 return allOils[p]?r.sha:repairs[p]?.sha??r.sha
}
module.exports={installed,current,hash}
