// Build manifests from the frozen roster, object provenance and final measurements.
const fs=require('fs'),assert=require('node:assert/strict')
const {b,d,sha,rows,first,pages,get,save,frozen}=require('./plan.cjs')
const {cut}=require('./crop.cjs')
async function main(){
 const install=process.argv.includes('--install'), replay=process.argv.includes('--replay')
 const {trials,selected,missing,pending}=get(b+'selection')
 const reg=frozen('portraits'),active=frozen('selected'),catalog={},chosen={},sources={}
 assert(!missing.length&&!pending.length)
 assert.deepEqual(rows,get(d+'base'))
 assert.deepEqual(first,get(d+'first'))
 const sheets=pages(),old=new Set(Object.values(rows).map(r=>r.h))
 let tries='cell,id,result,left,top,sha256,yaw,pitch,gap,chin,eyes,match,edge,passes\n'
 for(const [page,people] of Object.entries(sheets)){
  const source=fs.readFileSync(b+(replay?'replay/art56/':'')+'raw/'+page+'.png')
  const hdr=get(b+'cuts/'+page)
  assert.equal(sha(source),hdr.sha)
  const {sha:hash,width,height}=hdr
  sources[page]={hash,width,height,guide:sha(fs.readFileSync(b+'ref/'+page+'.png'))}
  for(const [j,id] of people.entries()){
   const original=page+'-'+String(j+1).padStart(2,'0')
   for(const cell of [original,original+'-frame']){
    if(!trials[cell])continue
    const t=trials[cell],r=rows[id]
    const use=selected[id]===cell
    assert.equal(t.id,id)
    tries+=[cell,id,use?'use':t.reason||'alternate',t.left,t.top,t.sha,t.x,t.y,t.gap,t.chin,t.eyes,t.match,t.edge,t.passes].join(',')+'\n'
    if(!use)continue
    assert(!t.reason&&!chosen[id]&&!old.has(t.sha))
    assert(t.left>=0&&t.left+274<=width&&t.top>=0&&t.top+274<=height)
    const encoded=fs.readFileSync(b+'chips/'+cell+'.webp')
    assert.equal(sha(encoded),t.sha)
    if(replay)assert.deepEqual(await cut(source,t),encoded)
    const cur=sha(fs.readFileSync(r.path))
    assert(cur===r.h||cur===t.sha)
    chosen[id]={cell,...t}
    if(!id.startsWith('kin-')){
     assert.equal(reg[r.h][0],r.path.slice(12))
     reg[r.h]=[r.path.slice(12),'art56/'+cell,t.x,t.y,'art56/'+page,j,t.left,t.top,274,274]
     if(id.startsWith('local-')){
      assert.equal(active[id][4],r.h)
      active[id]=['art56/'+cell,4+(t.x>=10)-(t.x<=-10)-3*(t.y>=10),t.x,t.y,t.sha,active[id][5]]
     }
    }
   }
  }
 }
 assert.equal(Object.keys(chosen).length,1568)
 for(const [h,row] of Object.entries(reg)){
  const id=row[0].split('/').pop().slice(0,-5)
  catalog[chosen[id]?.sha||h]=row
 }
 assert.equal(Object.keys(catalog).length,1275)
 const lines=obj=>JSON.stringify(obj).replaceAll('],"','],\n"')+'\n'
 const files={
  'docs/verification/art31/portraits.json':lines(catalog),
  'docs/verification/art31/selected.json':lines(active),
  [d+'chosen.json']:JSON.stringify(chosen,null,1)+'\n',
  [d+'sheets.json']:JSON.stringify(sources,null,1)+'\n',
  [d+'trials.csv']:tries,
  [d+'pairs.json']:fs.readFileSync(b+'pairs.json','utf8')
 }
 if(install){
  for(const [i,t] of Object.entries(chosen))fs.copyFileSync(b+'chips/'+t.cell+'.webp',rows[i].path)
  for(const [file,content] of Object.entries(files))fs.writeFileSync(file,content)
 }
 for(const [file,content] of Object.entries(files))assert.equal(sha(Buffer.from(content)),sha(fs.readFileSync(file)),file)
 require('./proof.cjs').proof()
 console.log(Object.keys(chosen).length,'selected from',Object.keys(sheets).length,'sheets;',Object.keys(trials).length,'trials. Replay',replay)
}
main().catch(e=>{console.error(e);process.exitCode=1})
