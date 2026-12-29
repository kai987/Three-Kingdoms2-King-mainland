const {chromium}=require('../browser-tests/node_modules/playwright')
const assert=require('node:assert/strict')
const {pathToFileURL}=require('node:url')
const url=process.argv[2]||pathToFileURL('build/art31/local/v34/index.html').href
async function run(){
 const browser=await chromium.launch({channel:'chromium'})
 try{
  const errors=[]
  const page=await browser.newPage({viewport:{width:1440,height:960}})
  page.on('pageerror',err=>errors.push(String(err)))
  await page.goto(url)
  const result=await page.evaluate(async()=>{
   const menu=document.querySelector('#group'),seen=new Set()
   for(let i=0;i<menu.length;i++){
    menu.selectedIndex=i
    menu.dispatchEvent(new Event('change'))
    const imgs=[...document.images]
    if(!imgs.length||imgs.length%2)throw Error(menu.value)
    await Promise.all(imgs.map(async img=>{
     await img.decode()
     if(img.naturalWidth!==274||img.naturalHeight!==274||img.width!==274)throw Error(img.src)
     seen.add(img.src)
    }))
   }
   return [menu.length,seen.size]
  })
  assert.deepEqual(result,[62,2*1139])
  await page.click('#next')
  assert.equal(await page.inputValue('#group'),'home')
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:930})
   for(const size of [274,160,40]){
    await page.selectOption('#size',String(size))
    assert.ok(await page.evaluate(size=>{
     const a=document.images[0],b=document.images[1]
     return a.width===b.width && a.width===Math.min(size,Math.floor((innerWidth-50)/2)) &&
            document.body.scrollWidth<=innerWidth
    },size))
   }
  }
  await page.click('#direction')
  assert.equal(await page.locator('figcaption small').count(),0)
  await page.click('header a')
  await page.waitForSelector('main img')
  assert.equal(await page.evaluate(()=>document.images.length),20)
  assert.deepEqual(errors,[])
  console.log('Compared',result[1]/2,'pairs across',result[0],'groups in Chromium',url)
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
