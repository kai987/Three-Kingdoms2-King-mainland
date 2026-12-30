const {chromium}=require('../browser-tests/node_modules/playwright')
const {pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
async function run(){
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const errors=[]
  const page=await browser.newPage()
  page.on('pageerror',e=>errors.push(String(e)))
  page.on('response',r=>{if(!r.ok()&&r.status()!==304)errors.push([r.status(),r.url()])})
  const url=process.argv[2]||pathToFileURL('build/art33/review/index.html').href
  let count=0
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:900})
   await page.goto(url)
   await page.evaluate(()=>Promise.all(Array.from(document.images,i=>i.decode())))
   await page.screenshot({path:'build/art33/screen-'+width+'.png',fullPage:true})
   for(const entry of await page.locator('nav button').all()){
    await entry.click()
    for(const mode of ['pair','wipe']){
     await page.locator('[value="'+mode+'"]').click()
     for(const size of ['40','160','274','full']){
      await page.locator('[value="'+size+'"]').click()
      const [old,fresh,w,h,w2,h2,scroll]=await page.evaluate(async(mode)=>{
       await Promise.all(Array.from(document.images,i=>i.decode()))
       const [a,b]=document.querySelectorAll('#'+mode+' img')
       return [a.naturalWidth,b.naturalWidth,a.width,a.height,b.width,b.height,document.body.scrollWidth]
      },mode)
      assert.ok(scroll<=width)
      assert.ok(w>0 && w===h && w===w2 && w2===h2)
      if(size==='full')assert.ok(old<274 && fresh===1254)
      else{
       assert.ok(old===274 && fresh===274)
       if(width>600 || Number(size)<=160)assert.equal(w,Number(size))
      }
      count++
     }
    }
   }
   await page.locator('#cut').fill('25')
   assert.ok((await page.locator('#split').evaluate(i=>getComputedStyle(i).clipPath)).includes('25%'))
   if(url.startsWith('file:')){
    await page.locator('#download').click()
    assert.ok(page.url().endsWith('/raw/local-liangshao-1.png'))
    assert.equal(await page.locator('img').evaluate(i=>i.naturalWidth),1254)
   }else{
    const dl=page.waitForEvent('download')
    await page.locator('#download').click()
    const download=await dl
    assert.equal(download.suggestedFilename(),'local-liangshao-1.png')
    assert.equal(await download.failure(),null)
   }
  }
  assert.deepEqual(errors,[])
  assert.equal(count,64)
  console.log(count+' desktop and mobile comparisons, slider and full-size link passed.')
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
