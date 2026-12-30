const {chromium}=require('../browser-tests/node_modules/playwright')
const assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const {createHash}=require('node:crypto')
const fs=require('node:fs')
const out='build/art31/local/v35/'
const files=require('../../docs/verification/art31/portraits.json')
async function run(){
 for (const [h,[file]] of Object.entries(files)){
  for (const dir of ['game/',out,'build/art31/site/']){
   assert.equal(createHash('sha256').update(fs.readFileSync(dir+'assets/'+file)).digest('hex'),h,file)
  }
 }
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const page=await browser.newPage({viewport:{width:1230,height:900}})
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  const assertImages=async(n,side)=>{
   const result=await page.evaluate(async()=>{
    const imgs=Array.from(document.images)
    await Promise.all(imgs.map(img=>img.decode()))
    return [imgs.length,imgs.every(i=>i.naturalWidth===274&&i.naturalHeight===274),
     Array.from(new Set(imgs.map(i=>i.width))),document.documentElement.scrollWidth<=innerWidth]
   })
   assert.deepEqual(result,[n,true,[side],true])
  }
  for (const url of [pathToFileURL(out+'index.html').href,...process.argv.slice(2)]){
   await page.goto(url)
   await page.setViewportSize({width:1230,height:900})
   await assertImages(280,160)
   assert.equal(await page.locator('article').count(),57)
   await page.screenshot({path:'build/art35/preview.png'})
   for(const size of [40,274,160]){
    await page.selectOption('#size',String(size))
    await assertImages(280,size)
    await page.selectOption('#mode','after')
    await assertImages(140,size)
    if(size===40)await page.screenshot({path:'build/art35/small.png',fullPage:true})
    await page.selectOption('#mode','both')
   }
   const groups=await page.locator('#pool option').evaluateAll(els=>els.slice(1).map(el=>el.value))
   assert.equal(groups.length,39)
   for(const g of groups){
    await page.selectOption('#pool',g)
    await page.waitForFunction(k=>location.hash==='#'+k,g)
    await page.evaluate(()=>Promise.all(Array.from(document.images,i=>i.decode())))
    assert(await page.locator('article').count()>0)
   }
   await page.setViewportSize({width:390,height:844})
   await page.selectOption('#pool','')
   await assertImages(280,160)
   await page.selectOption('#size','274')
   await assertImages(280,274)
   await page.goto(new URL('gallery.html',url).href)
   const gallery=await page.evaluate(async()=>{
    const sel=document.querySelector('select')
    let total=0
    for(const opt of sel.options){
     sel.value=opt.value
     sel.dispatchEvent(new Event('change'))
     await Promise.all(Array.from(document.images,i=>i.decode()))
     total+=document.images.length
    }
    return [sel.length,total]
   })
   assert.deepEqual(gallery,[64,1288])
   console.log('57 comparisons, 39 pools, 3 sizes, mobile, 1288 gallery entries decoded',url)
  }
  assert.deepEqual(errors,[])
 }finally{await browser.close()}
}
run().catch(err=>{console.error(err);process.exitCode=1})
