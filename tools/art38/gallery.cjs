// Build a self-contained local review folder from the verified, unmodified game files.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const crypto = require('node:crypto')
const folder = 'build/art31/local/pairs38'
const docs = 'docs/verification/art38'
const base = Object.values(require('../../docs/verification/art37/base.json'))
const installed = require('../../docs/verification/art37/installed.json')
const audit = require('../../docs/verification/art38/scan.json')
const review = require('../../docs/verification/art38/review.json')
const people = require('../../game/config/campaigns/people.json').people
const sha = buffer => crypto.createHash('sha256').update(buffer).digest('hex')
const aliases = {'孙𬘭':'孙綝', '士𫷷':'士廞'}
// Index variant spellings for search only. Keep the actual names and person keys.
const simplified = new Map([['濕','湿']])
const traditional = new Map()
for(const line of fs.readFileSync('game/locales/opencc/STCharacters.txt','utf8').trim().split('\n')){
  const [simple,variants]=line.split('\t')
  if(!variants) continue
  traditional.set(simple,variants.split(' ')[0])
  for(const v of variants.split(' ')) if(v!==simple) simplified.set(v,simple)
}
const spell=(word,dict)=>[...word].map(c=>dict.get(c)||c).join('')
const marked = [...review.strong,...review.related]
const stages = ['原清单','五官补查','全库补查']
const tiers = ['特别相似','局部相似','未列入重点']
const keys = pair => pair.slice(0,2).map(i=>base[i].key).sort().join('|')
const pairKeys = audit.pairs.map(keys)
const unique = arr => new Set(arr).size
const ids = audit.pairs.flatMap(([i,j])=>[i,j])
const bust = new Set(review.bust)
const detail = new Set(review.detail)
assert.equal(unique(ids),base.length)
assert.equal(unique(pairKeys),2575)
assert.equal(unique(base.map(r=>r.key)),1245)
assert.equal(audit.eligible+audit.same,base.length*(base.length-1)/2)
assert.equal(audit.pairs.length,audit.primary+audit.supplement+audit.coverage)
assert.equal(unique(audit.pairs.map(([a,b])=>a+'|'+b)),audit.pairs.length)
assert.equal(marked.length,detail.size)
assert.equal(unique(marked.map(([n])=>pairKeys[n-1])),marked.length)
assert.equal(bust.size,review.bust.length)
assert.equal(detail.size,review.detail.length)
for(const n of bust)assert(Number.isInteger(n)&&audit.pairs[n-1])
for(const [n,note] of marked)assert(detail.has(n)&&bust.has(n)&&note)
fs.mkdirSync(folder+'/art',{recursive:true})
const images = base.map(({name,look,path,mirror,key,sha:old},i)=>{
  const source = 'game/'+path
  const hash = sha(fs.readFileSync(source))
  assert.equal(hash,installed['/'+path]?.sha || old)
  const dest = folder+'/art/'+i+'.webp'
  fs.copyFileSync(source,dest)
  assert.equal(sha(fs.readFileSync(dest)),hash)
  const display = aliases[name] || name
  const search = [...new Set([name,display,spell(display,simplified),spell(display,traditional),...(people[key]?.aliases || [])])].join(' ')
  const [x,y,w,yaw] = audit.cards[i]
  assert(w>0&&x>=0&&y>=0&&x+w<=1.000002&&y+w<=1.000002)
  return {name:display,look,mirror:!!mirror,search,x,y,w,flip:yaw<0}
})
const notes = new Map(marked)
const order = new Map(marked.map(([n],i)=>[n,i]))
const pairs = audit.pairs.map(([i,j,s,c],k)=>{
  assert(i<j && base[i].key!==base[j].key)
  const n = k+1, rank = order.get(n)??(marked.length+n)
  const tier = rank<review.strong.length ? 0 : rank<marked.length ? 1 : 2
  const stage = k<audit.primary ? 0 : k<audit.primary+audit.supplement ? 1 : 2
  return {i,j,n,tier,stage,rank,note:notes.get(n)||''}
}).sort((a,b)=>a.rank-b.rank)
const field = v => '"'+String(v).replaceAll('"','""')+'"'
const csv = [['配对编号','判读','人物甲','版本甲','人物乙','版本乙','辨认线索','检查方式','候选来源',
 'SFace 余弦值','面部局部相关值','人物键甲','人物键乙','文件甲','文件乙']]
for(const {i,j,n,tier,stage,note} of pairs){
  const a=base[i],b=base[j]
  csv.push([n,tiers[tier],a.name,a.look,b.name,b.look,note,
   detail.has(n)?'局部、胸像与放大复看':bust.has(n)?'局部和胸像':'局部',
   stages[stage],...audit.pairs[n-1].slice(2),a.key,b.key,a.path,b.path])
}
const csvText='\uFEFF'+csv.map(row=>row.map(field).join(',')).join('\n')+'\n'
fs.writeFileSync(folder+'/pairs.csv',csvText)
fs.writeFileSync(docs+'/pairs.csv',csvText)
const data={images,pairs,tiers,stages}
const template=fs.readFileSync(__dirname+'/gallery.html','utf8')
fs.writeFileSync(folder+'/index.html',template.replace('/*DATA*/null',()=>JSON.stringify(data).replaceAll('<','\\u003c')))
console.log('Verified',images.length,'images,',pairs.length,'pairs,',marked.length,'notes')
