// Recover an unscaled square from the archived sheet with the shipping frame.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const sharp = require('sharp')
const crypto = require('node:crypto')
const rows = Object.values(require('../../docs/verification/art31/portraits.json'))
async function run(){
  const dir = 'build/art33/input'
  fs.mkdirSync(dir,{recursive:true})
  const originals = ['art31','art32'].flatMap(version=>
    fs.readFileSync('docs/verification/'+version+'/originals.sha256','utf8').trim().split('\n'))
  const wanted = new Set(process.argv.slice(2))
  for (const [file,,,,sheet,,left,top,width] of rows){
    if (!file.includes('/bust/')) continue
    const id = file.split('/').pop().replace('.webp','')
    if (!wanted.delete(id)) continue
    const name = sheet+'.png'
    const bytes = fs.readFileSync('build/art32/raw/'+name)
    assert(originals.includes(crypto.createHash('sha256').update(bytes).digest('hex')+'  '+name))
    await sharp(bytes).extract({left,top,width,height:width}).png().toFile(dir+'/'+id+'.png')
  }
  assert.equal(wanted.size,0)
}
run().catch(e=>{console.error(e);process.exitCode=1})
