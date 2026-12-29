// Package the entire master at the same size and quality as the current artwork.
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const sharp = require('sharp')
async function run(){
  const root = 'build/art33'
  const out = path.join(root,'preview')
  fs.mkdirSync(out, {recursive:true})
  for(const name of fs.readdirSync(path.join(root,'raw')).filter(f=>f.endsWith('.png')).sort()){
    const src = sharp(path.join(root,'raw',name))
    const {width,height} = await src.metadata()
    assert.equal(width,height,name)
    assert.ok(width>=512,name)
    await src.resize(274,274,{withoutEnlargement:true})
      .webp({quality:95,smartSubsample:true}).toFile(path.join(out,name.replace(/png$/,'webp')))
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
