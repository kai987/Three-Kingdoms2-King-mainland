// Run after gallery.py and the game web build. No network is needed for file mode.
const {chromium}=require('../browser-tests/node_modules/playwright')
const assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const {createHash}=require('node:crypto')
const fs=require('node:fs')
const out='build/art31/local/kin36/'
const chosen=require('../../docs/verification/art36/selected.json')
const slots=require('../../docs/verification/art36/slots.json')
const trials=require('../../build/art36/trials.json')
async function main(){
 for(const [n,k] of Object.entries(chosen)){
  for(const dir of ['game/assets/frontier/',out+'after/','build/art36/site/assets/frontier/']){
   const file=dir+'kin-'+n+'.webp'
   assert.equal(createHash('sha256').update(fs.readFileSync(file)).digest('hex'),trials[k].sha,file)
  }
 }
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage()
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  async function check(count,side){
   const got=await page.evaluate(async()=>{
    const imgs=Array.from(document.images)
    await Promise.all(imgs.map(img=>img.decode()))
    return [imgs.length,imgs.every(i=>i.naturalWidth===i.naturalHeight&&i.naturalWidth===(i.src.includes('/after/')?274:224)),
     [...new Set(imgs.map(i=>i.width))],document.documentElement.scrollWidth<=innerWidth]
   })
   assert.deepEqual(got,[count,true,[side],true])
  }
  for(const url of [pathToFileURL(out+'index.html').href,...process.argv.slice(2)]){
   await page.setViewportSize({width:1320,height:816})
   await page.goto(url)
   await check(328,160)
   await page.screenshot({path:'build/art36/preview.png'})
   for(const [n,count] of [[2,234],[3,52],[4,42]]){
    await page.selectOption('#arity',String(n))
    await check(count,160)
   }
   await page.selectOption('#arity','')
   for(const area of new Set(Object.values(slots).flatMap(s=>s.styles))){
    await page.selectOption('#area',area)
    await check(Object.values(slots).filter(s=>s.styles.includes(area)).length,160)
   }
   await page.selectOption('#area','')
   for(const sex of ['0','1']){
    await page.selectOption('#sex',sex)
    await check(164,160)
    for(const angle of ['LU','RU','L','F','R']){
     await page.selectOption('#angle',angle)
     await check(Object.entries(chosen).filter(([id,k])=>(+id+1)%2===+sex&&trials[k].z===angle).length,160)
    }
    await page.selectOption('#angle','')
   }
   await page.selectOption('#sex','')
   await page.fill('#search','kin-360')
   await check(1,160)
   await page.selectOption('#mode','before')
   await check(1,160)
   await page.selectOption('#mode','after')
   await page.fill('#search',chosen['360'])
   await check(1,160)
   assert.equal(await page.locator('article strong').innerText(),'kin-360')
   await page.fill('#search','')
   for(const width of [1320,390]){
    await page.setViewportSize({width,height:850})
    for(const size of [40,274,160]){
     await page.selectOption('#size',String(size))
     await page.selectOption('#mode','after')
     await check(328,size)
     await page.selectOption('#mode','both')
     await check(656,size)
    }
   }
   console.log('328 new and 328 baseline images, sizes, roles and directions passed',url)
  }
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1})
